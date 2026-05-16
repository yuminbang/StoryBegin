import re

with open("/Users/bytedance/PythonProject/StoryBegin/frontend/src/views/NovelWorkflowView.jsx", "r", encoding="utf-8") as f:
    content = f.read()

# find the block for outlineBranch === 'create_chapter'
pattern = re.compile(r"        if \(outlineBranch === 'create_chapter'\) \{.*?(?=        if \(outlineBranch === 'optimize'\))", re.DOTALL)

new_block = '''        if (outlineBranch === 'create_chapter') {
          markUnusedOutlineNodes(['outline_chapter_ready_check', 'outline_chapter_info_pack', 'outline_loop_source', 'outline_loop'], '当前执行章节细纲创建分支');
          
          await streamOutlinePipelineExecution({
            novelId: runnableNovelId,
            query: effectivePrompt,
            conversationHistory,
            routeLevel: 'create_chapter',
          });
          
          return {
            status: 'completed',
            branch: 'create_chapter',
            mode: 'create',
            route_level: 'create_chapter',
            outline_result: {},
            outline_loop: null,
            finalize: null,
          };
        }

'''

content = pattern.sub(new_block, content)

with open("/Users/bytedance/PythonProject/StoryBegin/frontend/src/views/NovelWorkflowView.jsx", "w", encoding="utf-8") as f:
    f.write(content)

