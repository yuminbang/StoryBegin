import os

file_path = "/Users/bytedance/PythonProject/StoryBegin/mcp/src/index.ts"

with open(file_path, "r") as f:
    content = f.read()

# Add outline_chapter tools after outline_volume_update
old_str = """server.tool("outline_volume_update", "更新指定分卷大纲(L2)", {"""
new_str = """server.tool("outline_chapter_list", "获取小说的所有章节细纲(L3)基本信息", {
    novel_id: z.string().describe("小说ID"),
    volume_number: z.number().optional().describe("按分卷序号过滤")
}, async ({ novel_id, volume_number }) => {
    try {
        let url = `/outlines/chapter/${novel_id}`;
        if (volume_number !== undefined) {
            url += `?volume_number=${volume_number}`;
        }
        const response = await apiClient.get(url);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("outline_chapter_get_detail", "获取指定章节细纲详细内容(L3)", {
    novel_id: z.string().describe("小说ID"),
    chapter_number: z.number().describe("章节序号")
}, async ({ novel_id, chapter_number }) => {
    try {
        const response = await apiClient.get(`/outlines/chapter/${novel_id}/${chapter_number}`);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("outline_chapter_create", "创建章节细纲(L3)", {
    novel_id: z.string().describe("小说ID"),
    volume_number: z.number().describe("分卷序号"),
    chapter_number: z.number().describe("章节序号"),
    title: z.string().describe("章节标题"),
    core_events: z.string().optional().describe("核心事件"),
    emotional_arc: z.string().optional().describe("情绪曲线"),
    foreshadowing: z.string().optional().describe("伏笔与收线")
}, async ({ novel_id, volume_number, chapter_number, title, core_events, emotional_arc, foreshadowing }) => {
    try {
        const payload: any = { volume_number, chapter_number, title, core_events, emotional_arc, foreshadowing };
        const response = await apiClient.post(`/outlines/chapter/${novel_id}`, payload);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `创建失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("outline_chapter_update", "更新指定章节细纲(L3)", {
    novel_id: z.string().describe("小说ID"),
    chapter_number: z.number().describe("章节序号"),
    title: z.string().optional().describe("章节标题"),
    core_events: z.string().optional().describe("核心事件"),
    emotional_arc: z.string().optional().describe("情绪曲线"),
    foreshadowing: z.string().optional().describe("伏笔与收线")
}, async ({ novel_id, chapter_number, title, core_events, emotional_arc, foreshadowing }) => {
    try {
        const payload: any = {};
        if (title !== undefined) payload.title = title;
        if (core_events !== undefined) payload.core_events = core_events;
        if (emotional_arc !== undefined) payload.emotional_arc = emotional_arc;
        if (foreshadowing !== undefined) payload.foreshadowing = foreshadowing;
        const response = await apiClient.put(`/outlines/chapter/${novel_id}/${chapter_number}`, payload);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `更新失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("outline_volume_update", "更新指定分卷大纲(L2)", {"""

content = content.replace(old_str, new_str)

with open(file_path, "w") as f:
    f.write(content)

print("Patch applied successfully for L3 outlines.")
