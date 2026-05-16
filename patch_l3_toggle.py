import re

with open("/Users/bytedance/PythonProject/StoryBegin/frontend/src/views/OutlineManagementView.jsx", "r", encoding="utf-8") as f:
    content = f.read()

toggle_code = '''
            <div className="flex items-center gap-4">
              <h3 className="text-lg font-semibold text-gray-800">章节细纲 (L3)</h3>
              <div className="flex items-center space-x-2 text-sm text-gray-600">
                <input 
                  type="checkbox" 
                  id="autoRefresh" 
                  checked={autoRefresh} 
                  onChange={(e) => setAutoRefresh(e.target.checked)}
                  className="rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                />
                <label htmlFor="autoRefresh" className="cursor-pointer">实时刷新</label>
              </div>
            </div>
'''

content = content.replace('<h3 className="text-lg font-semibold text-gray-800">章节细纲 (L3)</h3>', toggle_code)

with open("/Users/bytedance/PythonProject/StoryBegin/frontend/src/views/OutlineManagementView.jsx", "w", encoding="utf-8") as f:
    f.write(content)

