import re

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "r", encoding="utf-8") as f:
    content = f.read()

content = content.replace('if self.route_level == "chapter" and len(volume.get("chapter_plans") or []) > 0:', 
                          'if self.route_level in ("chapter", "create_chapter") and len(volume.get("chapter_plans") or []) > 0:')
content = content.replace('if self.route_level == "chapter":', 
                          'if self.route_level in ("chapter", "create_chapter"):')

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "w", encoding="utf-8") as f:
    f.write(content)

