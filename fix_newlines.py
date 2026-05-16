import re

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "r", encoding="utf-8") as f:
    content = f.read()

content = content.replace('f"用户指令：{self.query}\n"', 'f"用户指令：{self.query}\\n"')
content = content.replace('f"当前卷号：{volume_number}\n"', 'f"当前卷号：{volume_number}\\n"')
content = content.replace('f"当前卷核心主题：{volume_outline.get(\'core_theme\')}\n"', 'f"当前卷核心主题：{volume_outline.get(\'core_theme\')}\\n"')
content = content.replace('f"本批次需生成章节号列表：{[t[\'chapter_number\'] for t in chunk_targets]}\n"', 'f"本批次需生成章节号列表：{[t[\'chapter_number\'] for t in chunk_targets]}\\n"')
content = content.replace('f"剧情块设定：\n"', 'f"剧情块设定：\\n"')
content = content.replace('f"  - 第{t[\'chapter_number\']}章 目标：{t[\'block_theme\']} | 事件：{t[\'core_event\']} | 详细：{t[\'detail\']}\n"', 'f"  - 第{t[\'chapter_number\']}章 目标：{t[\'block_theme\']} | 事件：{t[\'core_event\']} | 详细：{t[\'detail\']}\\n"')
content = content.replace('f"\n前一章/卷尾钩子：{previous_hook}\n"', 'f"\\n前一章/卷尾钩子：{previous_hook}\\n"')

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "w", encoding="utf-8") as f:
    f.write(content)

