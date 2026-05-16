import os

file_path = "/Users/bytedance/PythonProject/StoryBegin/mcp/src/index.ts"

with open(file_path, "r") as f:
    content = f.read()

# Replace outline_chapter_create and outline_chapter_update
import re

content = re.sub(
    r'server\.tool\("outline_chapter_create",.*?\n\}\);',
    r'''server.tool("outline_chapter_create", "创建章节细纲(L3)", {
    novel_id: z.string().describe("小说ID"),
    chapter_number: z.number().describe("章节序号"),
    title: z.string().describe("章节标题"),
    summary: z.string().optional().describe("章节摘要内容")
}, async ({ novel_id, chapter_number, title, summary }) => {
    try {
        const payload: any = { chapter_number, title, summary };
        const response = await apiClient.post(`/outlines/chapter/${novel_id}`, payload);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `创建失败: ${e.response?.data?.detail || e.message}` }] };
    }
});''',
    content,
    flags=re.DOTALL
)

content = re.sub(
    r'server\.tool\("outline_chapter_update",.*?\n\}\);',
    r'''server.tool("outline_chapter_update", "更新指定章节细纲(L3)", {
    novel_id: z.string().describe("小说ID"),
    chapter_number: z.number().describe("章节序号"),
    title: z.string().optional().describe("章节标题"),
    summary: z.string().optional().describe("章节摘要内容")
}, async ({ novel_id, chapter_number, title, summary }) => {
    try {
        const payload: any = {};
        if (title !== undefined) payload.title = title;
        if (summary !== undefined) payload.summary = summary;
        const response = await apiClient.put(`/outlines/chapter/${novel_id}/${chapter_number}`, payload);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `更新失败: ${e.response?.data?.detail || e.message}` }] };
    }
});''',
    content,
    flags=re.DOTALL
)

# Also fix the volume_number query param in outline_chapter_list since there is no volume_number in schema?
# Wait, outline_chapter_list API signature:
# async def get_chapter_outlines(novel_id: str, volume_number: Optional[int] = None...)
# Oh, it DOES accept volume_number as a query param. That's fine.

with open(file_path, "w") as f:
    f.write(content)

print("L3 Fix Patch applied successfully.")
