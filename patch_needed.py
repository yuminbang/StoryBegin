import re

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "r", encoding="utf-8") as f:
    content = f.read()

new_needed = '''
    def _is_outline_create_needed(self, outline_context: Dict[str, Any]) -> bool:
        if not isinstance(outline_context, dict):
            return True
        explicit_flag = outline_context.get("is_outline_empty")
        if isinstance(explicit_flag, bool):
            return explicit_flag
        master = _pick_first_object(outline_context.get("master_outline"))
        volumes = _pick_first_array(outline_context.get("volume_outlines"))
        chapters = _pick_first_array(outline_context.get("chapter_outlines"))
        if getattr(self, "route_level", None) == "master":
            return not master
        if getattr(self, "route_level", None) == "volume":
            return len(volumes) == 0
        if getattr(self, "route_level", None) == "create_chapter":
            return True # 强制进入 create_branch 生成细纲
        return not master and len(volumes) == 0
'''

pattern = re.compile(r'    def _is_outline_create_needed\(self, outline_context: Dict\[str, Any\]\) -> bool:.*?return not master and len\(volumes\) == 0', re.DOTALL)
new_content = pattern.sub(new_needed.strip(), content)

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "w", encoding="utf-8") as f:
    f.write(new_content)

