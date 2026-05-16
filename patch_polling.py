import re

with open("/Users/bytedance/PythonProject/StoryBegin/frontend/src/views/OutlineManagementView.jsx", "r", encoding="utf-8") as f:
    content = f.read()

# add polling logic
polling_code = '''
  const [autoRefresh, setAutoRefresh] = useState(true);

  // 定时轮询章节细纲以实现实时显示
  useEffect(() => {
    if (activeTab !== 'chapter' || !autoRefresh || !selectedNovel) return;
    const intervalId = setInterval(async () => {
      try {
        const res = await outlineApi.getChapterOutlines(selectedNovel.id);
        if (res.data) {
          setChapterOutlines(res.data);
        }
      } catch (error) {
        console.warn('轮询细纲失败:', error);
      }
    }, 5000);
    return () => clearInterval(intervalId);
  }, [activeTab, autoRefresh, selectedNovel]);
'''

# insert polling_code before the return statement of OutlineManagementView
pattern = re.compile(r'  return \(\n    <div className="h-full flex flex-col">')
new_content = pattern.sub(polling_code + '\n  return (\n    <div className="h-full flex flex-col">', content)

# add Auto Refresh toggle in the chapter tab header
toggle_code = '''
              <div className="flex items-center space-x-2 mr-4 text-sm text-gray-600">
                <input 
                  type="checkbox" 
                  id="autoRefresh" 
                  checked={autoRefresh} 
                  onChange={(e) => setAutoRefresh(e.target.checked)}
                  className="rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                />
                <label htmlFor="autoRefresh">实时刷新</label>
              </div>
'''

# find the place to insert toggle_code in the header of the chapter view
# the header usually has a 'Add Chapter' button.
button_pattern = re.compile(r'(<Button\s+onClick=\{.*?\bopenFormEditor\(\'chapter\', \'create\'\b.*?\}\s+className="flex items-center gap-2"\s*>\s*<Plus className="w-4 h-4" />\s*新增细纲\s*</Button>)', re.DOTALL)
new_content = button_pattern.sub(toggle_code + r'\1', new_content)

with open("/Users/bytedance/PythonProject/StoryBegin/frontend/src/views/OutlineManagementView.jsx", "w", encoding="utf-8") as f:
    f.write(new_content)

