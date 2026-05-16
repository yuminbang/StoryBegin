import os

file_path = "/Users/bytedance/PythonProject/StoryBegin/mcp/src/index.ts"

with open(file_path, "r") as f:
    content = f.read()

# Add volume_list and volume_create before chapter_list
old_str = """server.tool("chapter_list", "获取某分卷下的所有章节基本信息", {"""
new_str = """server.tool("volume_list", "获取小说的所有分卷(物理卷)列表", {
    novel_id: z.string().describe("小说ID")
}, async ({ novel_id }) => {
    try {
        const response = await apiClient.get(`/volumes/novel/${novel_id}`);
        const simplifiedVolumes = response.data.map((vol: any) => ({
            id: vol.id,
            novel_id: vol.novel_id,
            title: vol.title,
            order: vol.order,
            created_at: vol.created_at
        }));
        return { content: [{ type: "text", text: JSON.stringify(simplifiedVolumes, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("volume_create", "创建小说的分卷(物理卷)", {
    novel_id: z.string().describe("小说ID"),
    title: z.string().describe("分卷标题"),
    order: z.number().optional().describe("排序号")
}, async ({ novel_id, title, order }) => {
    try {
        const response = await apiClient.post(`/volumes/`, { novel_id, title, order: order || 0 });
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `创建失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("chapter_list", "获取某分卷下的所有章节基本信息", {"""

content = content.replace(old_str, new_str)

with open(file_path, "w") as f:
    f.write(content)

print("Patch applied successfully for volumes.")
