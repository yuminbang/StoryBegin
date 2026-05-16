import re

with open("/Users/bytedance/PythonProject/StoryBegin/frontend/src/views/NovelWorkflowView.jsx", "r", encoding="utf-8") as f:
    content = f.read()

# Remove outline_chapter_ready_check
content = re.sub(r'  createConditionNodeDef\(\{\n    id: \'outline_chapter_ready_check\'.*?\}\),\n', '', content, flags=re.DOTALL)
# Remove outline_chapter_info_pack
content = re.sub(r'  \{\n    id: \'outline_chapter_info_pack\'.*?\}\n    \],\n  \},\n', '', content, flags=re.DOTALL)
content = re.sub(r'  \{\n    id: \'outline_chapter_info_pack\'.*?outputFields: \[\{ name: \'chapter_design_context\', type: \'Obj\' \}\],\n  \},\n', '', content, flags=re.DOTALL)

# Remove outline_loop_source
content = re.sub(r'  \{\n    id: \'outline_loop_source\'.*?outputFields: \[\{ name: \'loop_input\', type: \'Arr<Obj>\' \}\],\n  \},\n', '', content, flags=re.DOTALL)

# Remove edge definitions
content = re.sub(r'  \{ id: \'e-outline-intent-chapter-create\', source: \'outline_ctx_gate\', sourceHandle: \'intent-create_chapter\', target: \'outline_chapter_ready_check\', label: \'细纲创作\' \},\n', 
                 "  { id: 'e-outline-intent-chapter-create', source: 'outline_ctx_gate', sourceHandle: 'intent-create_chapter', target: 'outline_loop', label: '细纲创作' },\n", content)
content = re.sub(r'  \{ id: \'e-outline-chapter-ready-pack\'.*?\n', '', content)
content = re.sub(r'  \{ id: \'e-outline-chapter-block-end\'.*?\n', '', content)
content = re.sub(r'  \{ id: \'e-outline-chapter-pack-loop-source\'.*?\n', '', content)
content = re.sub(r'  \{ id: \'e-outline-loop-source-loop\'.*?\n', '', content)

with open("/Users/bytedance/PythonProject/StoryBegin/frontend/src/views/NovelWorkflowView.jsx", "w", encoding="utf-8") as f:
    f.write(content)

