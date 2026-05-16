
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate
from langchain_core.messages import SystemMessage
from langchain_core.output_parsers import StrOutputParser
from app.core.config import get_settings
from app.models.admin import AIModel
from sqlalchemy.orm import Session
import logging

# Configure logger
logger = logging.getLogger(__name__)

from openai import AuthenticationError

class LLMService:
    def __init__(self):
        self.settings = get_settings()
        # Default fallback LLM (initialized with env vars)
        self._default_llm = self._create_llm_client(
            api_key=self.settings.OPENAI_API_KEY,
            base_url=self.settings.OPENAI_BASE_URL,
            model_name=self.settings.MODEL_NAME,
            temperature=self.settings.TEMPERATURE,
            top_p=self.settings.TOP_P,
            max_tokens=None,
            enable_thinking=False
        )

    def _create_llm_client(self, api_key, base_url, model_name, temperature, top_p, max_tokens=None, enable_thinking=False):
        """Helper to create a ChatOpenAI instance."""
        try:
            client_kwargs = {
                "api_key": api_key,
                "base_url": base_url,
                "model": model_name,
                "temperature": temperature,
                "top_p": top_p,
                "streaming": True,
            }
            if max_tokens is not None:
                client_kwargs["max_tokens"] = max_tokens
            if enable_thinking:
                # DashScope/Kimi OpenAI-compatible extension.
                client_kwargs["extra_body"] = {"enable_thinking": True}

            return ChatOpenAI(
                **client_kwargs
            )
        except Exception as e:
            logger.error(f"Failed to create LLM client: {str(e)}")
            # Return None or raise? If default fails, we might want to know.
            # For now, let's log and re-raise if it's critical, but here we might just return None if config is missing
            return None

    def get_active_llm(self, db: Session, user_id: str = None):
        """
        Public method to retrieve the active AIModel from the database.
        """
        return self._get_active_llm(db, user_id)

    def _get_active_llm(self, db: Session, user_id: str = None):
        """
        Retrieves the active AIModel from the database and returns a configured ChatOpenAI instance.
        If no active model is found or DB is not provided, returns the default LLM from settings.
        """
        if db:
            # Filter for text models only
            query = db.query(AIModel).filter(
                AIModel.is_active == True,
                (AIModel.category == 'text') | (AIModel.category == None) # Handle legacy/null as text
            )
            
            # 1. 尝试查询特定用户的 Active Model
            active_model = None
            if user_id:
                active_model = query.filter(AIModel.user_id == user_id).first()
            
            # 2. 如果没有找到特定用户的，或者 user_id 为 "system" 或 None，尝试查询任意 Active Model (System/Global)
            if not active_model:
                # 优先找 user_id 为空的 (全局/系统配置)
                # 这里的逻辑可以根据需求调整，比如是否允许 system 账号读取任意 active model
                # 为了 MVP 健壮性，我们允许回退到任意 active model
                active_model = query.order_by(AIModel.updated_at.desc()).first()
            
            if active_model:
                logger.info(f"Using active model from DB: {active_model.alias or active_model.name} (User: {user_id}, Owner: {active_model.user_id})")
                return self._create_llm_client(
                    api_key=active_model.api_key or self.settings.OPENAI_API_KEY, 
                    base_url=active_model.base_url or self.settings.OPENAI_BASE_URL,
                    model_name=active_model.name,
                    temperature=active_model.temperature if active_model.temperature is not None else self.settings.TEMPERATURE,
                    top_p=active_model.top_p if active_model.top_p is not None else self.settings.TOP_P,
                    max_tokens=active_model.max_tokens,
                    enable_thinking=bool(active_model.enable_thinking),
                )
        
        # 如果数据库没有 active model，回退到默认设置
        logger.info("Using default model from settings")
        return self._default_llm

    async def generate_response(self, user_input: str, system_prompt: str = None, db: Session = None, user_id: str = None, override_config: dict = None, tools: list = None, callbacks: list = None):
        """
        Generate a response from the LLM based on user input.
        
        Args:
            user_input (str): The input text from the user.
            system_prompt (str, optional): Override the default system prompt.
            db (Session, optional): Database session to fetch active model configuration.
            user_id (str, optional): User ID to fetch user-specific model configuration.
            override_config (dict, optional): Override LLM configuration (api_key, base_url, model_name).
            tools (list, optional): List of tools to bind to the LLM.
            callbacks (list, optional): List of LangChain callbacks.

        Returns:
            str: The generated response.
        """
        try:
            # Determine which LLM client to use
            if override_config:
                llm = self._create_llm_client(
                    api_key=override_config.get("api_key") or self.settings.OPENAI_API_KEY,
                    base_url=override_config.get("base_url") or self.settings.OPENAI_BASE_URL,
                    model_name=override_config.get("model_name") or self.settings.MODEL_NAME,
                    temperature=override_config.get("temperature") if override_config.get("temperature") is not None else self.settings.TEMPERATURE,
                    top_p=override_config.get("top_p") if override_config.get("top_p") is not None else self.settings.TOP_P,
                    max_tokens=override_config.get("max_tokens"),
                    enable_thinking=bool(override_config.get("enable_thinking", False)),
                )
            else:
                llm = self._get_active_llm(db, user_id)
            
            if not llm:
                raise ValueError("No valid LLM configuration found.")

            # Bind tools if provided
            if tools:
                llm = llm.bind_tools(tools)

            # Use provided system prompt or fallback to default from settings
            sys_prompt_text = system_prompt if system_prompt else self.settings.SYSTEM_PROMPT
            
            # Create prompt template
            # Use SystemMessage directly to avoid parsing curly braces in the content as variables
            prompt = ChatPromptTemplate.from_messages([
                SystemMessage(content=sys_prompt_text),
                HumanMessagePromptTemplate.from_template("{input}")
            ])
            
            # Create chain
            # Note: When using tools, we typically want the raw AIMessage to check for tool_calls
            # If tools are present, we don't use StrOutputParser immediately
            if tools:
                chain = prompt | llm
            else:
                chain = prompt | llm | StrOutputParser()
            
            # Execute chain with callbacks
            # 注意：LangChain 的 invoke/ainvoke 支持 config 参数传入 callbacks
            config = {}
            if callbacks:
                config["callbacks"] = callbacks
                
            response = await chain.ainvoke({"input": user_input}, config=config)
            
            # If tools were used, response is an AIMessage, potentially with tool_calls
            if tools and hasattr(response, "tool_calls") and response.tool_calls:
                # 返回包含 tool_calls 的 AIMessage 对象，让 BaseAgent 去处理
                return response
            
            # If response is AIMessage but no tool calls (or tools not used), return content
            if hasattr(response, "content"):
                return response.content
                
            return response
            
        except Exception as e:
            logger.error(f"Error generating response: {str(e)}")
            if isinstance(e, AuthenticationError):
                logger.error("AUTHENTICATION ERROR: The configured API Key is invalid or expired. Please update your .env file or Admin Panel with a valid API Key.")
            raise

    async def generate_response_stream(self, user_input: str, system_prompt: str = None, db: Session = None, user_id: str = None):
        """
        Generate a streaming response from the LLM based on user input.
        """
        try:
            # Determine which LLM client to use
            llm = self._get_active_llm(db, user_id)
            if not llm:
                raise ValueError("No valid LLM configuration found.")

            # Use provided system prompt or fallback to default from settings
            sys_prompt_text = system_prompt if system_prompt else self.settings.SYSTEM_PROMPT
            
            # Create prompt template
            prompt = ChatPromptTemplate.from_messages([
                SystemMessage(content=sys_prompt_text),
                HumanMessagePromptTemplate.from_template("{input}")
            ])
            
            # Create chain
            chain = prompt | llm | StrOutputParser()
            
            # Execute chain with streaming
            async for chunk in chain.astream({"input": user_input}):
                yield chunk
            
        except Exception as e:
            logger.error(f"Error generating stream response: {str(e)}")
            if isinstance(e, AuthenticationError):
                logger.error("AUTHENTICATION ERROR: The configured API Key is invalid or expired. Please update your .env file or Admin Panel with a valid API Key.")
            raise

# Singleton instance
llm_service = LLMService()

def get_llm(db: Session = None, user_id: str = None):
    """
    Exported function to get the active LLM client.
    Used by agent nodes.
    """
    if db:
        return llm_service.get_active_llm(db, user_id)
    return llm_service._default_llm

if __name__ == "__main__":
    import asyncio
    
    async def main():
        print("Testing LLM Service...")
        try:
            # Note: This will fail if API Key is not valid in .env
            response = await llm_service.generate_response("Hello, tell me a short story about a brave rabbit.")
            print(f"Response:\n{response}")
        except Exception as e:
            print(f"Test failed: {e}")

    asyncio.run(main())
