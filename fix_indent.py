import re

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "r", encoding="utf-8") as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    if "existing_volumes = _pick_first_array(outline_context.get(\"volume_outlines\"))" in line:
        lines[i] = "        existing_volumes = _pick_first_array(outline_context.get(\"volume_outlines\"))\n"
    if "if not existing_volumes or getattr(self, \"route_level\", None) == \"volume\":" in line:
        lines[i] = "        if not existing_volumes or getattr(self, \"route_level\", None) == \"volume\":\n"

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "w", encoding="utf-8") as f:
    f.writelines(lines)

