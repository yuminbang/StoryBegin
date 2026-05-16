import asyncio
from typing import List, Dict

# 模拟的 Agent 类，实际项目中会使用 LangChain/LangGraph
class Agent:
    def __init__(self, name: str, role: str, system_prompt: str):
        self.name = name
        self.role = role
        self.system_prompt = system_prompt

    async def run(self, input_data: str) -> str:
        print(f"\n🤖 [{self.name} - {self.role}] is thinking...")
        # 这里会调用 LLMService
        # response = await llm_service.generate_response(input_data, system_prompt=self.system_prompt)
        await asyncio.sleep(1) # 模拟思考时间
        return f"Simulated output from {self.name} based on input: {input_data[:20]}..."

# 1. 定义智能体团队
director = Agent(
    name="Director", 
    role="总导演", 
    system_prompt="你是一个经验丰富的小说导演，负责统筹全书，根据用户灵感生成指令。"
)

outline_agent = Agent(
    name="Outliner", 
    role="大纲专家", 
    system_prompt="你是一个擅长构建剧情结构的大纲专家，请生成三幕式大纲。"
)

writer_agent = Agent(
    name="Writer", 
    role="撰稿人", 
    system_prompt="你是一个文笔优美的作家，请根据大纲撰写正文。"
)

reviewer_agent = Agent(
    name="Reviewer", 
    role="审核员", 
    system_prompt="你是一个严格的编辑，检查逻辑漏洞和文笔问题。"
)

# 2. 模拟工作流
async def run_novel_generation_flow(user_idea: str):
    print(f"🌟 用户灵感: {user_idea}")
    
    # Step 1: Director 分析灵感
    instruction = await director.run(f"分析这个灵感并给出大纲生成指令: {user_idea}")
    print(f"📝 Director 指令: {instruction}")
    
    # Step 2: Outline Agent 生成大纲
    outline = await outline_agent.run(instruction)
    print(f"📋 生成大纲: {outline}")
    
    # Step 3: Writer Agent 撰写第一章
    chapter_draft = await writer_agent.run(f"根据以下大纲写第一章: {outline}")
    print(f"✍️ 第一章初稿: {chapter_draft}")
    
    # Step 4: Reviewer 审核
    feedback = await reviewer_agent.run(f"审核这一章: {chapter_draft}")
    print(f"🧐 审核意见: {feedback}")
    
    # Step 5: Writer 修改 (模拟 Loop)
    final_draft = await writer_agent.run(f"根据意见修改: {feedback}")
    print(f"✅ 最终定稿: {final_draft}")

if __name__ == "__main__":
    asyncio.run(run_novel_generation_flow("一个古代剑客穿越到赛博朋克世界，用生锈的铁剑对抗激光武器"))
