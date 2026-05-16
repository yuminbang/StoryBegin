import re

with open("/Users/bytedance/PythonProject/StoryBegin/frontend/src/views/OutlineManagementView.jsx", "r", encoding="utf-8") as f:
    content = f.read()

new_fields_code = '''
            {/* 开篇与结尾钩子 */}
            {(selectedOutline.foreshadow_actions?.hook_start || selectedOutline.foreshadow_actions?.hook_end) && (
              <div className="grid grid-cols-2 gap-4">
                {selectedOutline.foreshadow_actions.hook_start && (
                  <div className="bg-blue-50/50 p-4 rounded-lg border border-blue-100">
                    <span className="text-xs font-semibold text-blue-600 block mb-1">开场钩子 (Hook Start)</span>
                    <p className="text-gray-700 text-sm">{selectedOutline.foreshadow_actions.hook_start}</p>
                  </div>
                )}
                {selectedOutline.foreshadow_actions.hook_end && (
                  <div className="bg-purple-50/50 p-4 rounded-lg border border-purple-100">
                    <span className="text-xs font-semibold text-purple-600 block mb-1">结尾悬念 (Hook End)</span>
                    <p className="text-gray-700 text-sm">{selectedOutline.foreshadow_actions.hook_end}</p>
                  </div>
                )}
              </div>
            )}

            {/* 摘要 */}
'''

content = content.replace('{/* 摘要 */}', new_fields_code)

with open("/Users/bytedance/PythonProject/StoryBegin/frontend/src/views/OutlineManagementView.jsx", "w", encoding="utf-8") as f:
    f.write(content)

