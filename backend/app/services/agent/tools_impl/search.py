from langchain_core.tools import tool
import aiohttp
import asyncio
from typing import List, Dict

# 模拟搜索结果，实际项目中应替换为 Google Search API 或 Serper API
MOCK_SEARCH_RESULTS = {
    "打斗场景": [
        {"title": "小说打斗描写技巧 - 知乎", "snippet": "打斗描写要注重动词的使用，避免流水账。可以加入环境互动..."},
        {"title": "如何写好打斗戏？", "snippet": "拳拳到肉的感觉来自于对痛觉和打击感的侧面描写..."}
    ],
    "心理活动": [
        {"title": "人物心理描写的五种方法", "snippet": "直接剖析、动作暗示、环境烘托、幻觉梦境..."},
    ]
}

@tool
async def web_search_tool(query: str, num_results: int = 3) -> str:
    """
    联网搜索工具。用于查找写作素材、技巧、描写参考等。
    query: 搜索关键词
    num_results: 返回结果数量
    """
    # 实际集成建议使用 Serper.dev 或 Google Custom Search API
    # 这里仅做演示
    
    # 模拟网络延迟
    await asyncio.sleep(1)
    
    results = []
    
    # 简单的关键词匹配模拟
    found = False
    for key, items in MOCK_SEARCH_RESULTS.items():
        if key in query:
            results.extend(items)
            found = True
            
    if not found:
        # Fallback dummy result
        results.append({
            "title": f"关于 '{query}' 的搜索结果",
            "snippet": f"这是关于 {query} 的一些通用资料。在实际写作中，可以通过细节描写来增强画面感..."
        })
    
    # Format output
    output = f"🔍 搜索关键词: {query}\n\n"
    for i, res in enumerate(results[:num_results], 1):
        output += f"{i}. **{res['title']}**\n   {res['snippet']}\n\n"
        
    return output

@tool
async def extract_content_tool(url: str) -> str:
    """
    从指定 URL 提取详细内容。
    """
    # 实际可以使用 BeautifulSoup 或 trafilatura 库解析网页
    return f"已提取网页 {url} 的正文内容...（此处为模拟内容）"
