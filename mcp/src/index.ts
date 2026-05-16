import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import axios from "axios";
import FormData from "form-data";

const API_BASE = process.env.API_BASE_URL || "http://localhost:8000/api";
const USERNAME = process.env.STORYBEGIN_MCP_USERNAME || "";
const PASSWORD = process.env.STORYBEGIN_MCP_PASSWORD || "";

let currentToken: string | null = null;

const apiClient = axios.create({
    baseURL: API_BASE,
});

// 请求拦截器：在发送请求前附加 token，如果不存在则先去登录
apiClient.interceptors.request.use(async (config) => {
    if (config.url !== "/auth/login") {
        if (!currentToken) {
            await login();
        }
        config.headers.Authorization = `Bearer ${currentToken}`;
    }
    return config;
}, (error) => Promise.reject(error));

// 响应拦截器：处理 401 错误并自动重试
apiClient.interceptors.response.use((response) => response, async (error) => {
    const originalRequest = error.config;
    if (error.response?.status === 401 && !originalRequest._retry && originalRequest.url !== "/auth/login") {
        originalRequest._retry = true;
        try {
            await login();
            originalRequest.headers.Authorization = `Bearer ${currentToken}`;
            // 重新发送原始请求
            return apiClient(originalRequest);
        } catch (loginError) {
            return Promise.reject(loginError);
        }
    }
    return Promise.reject(error);
});

async function login() {
    try {
        if (!USERNAME || !PASSWORD) {
            throw new Error("请先配置 STORYBEGIN_MCP_USERNAME 和 STORYBEGIN_MCP_PASSWORD 环境变量");
        }

        const form = new URLSearchParams();
        form.append("username", USERNAME);
        form.append("password", PASSWORD);

        const response = await axios.post(`${API_BASE}/auth/login`, form, {
            headers: {
                "Content-Type": "application/x-www-form-urlencoded"
            }
        });
        
        currentToken = response.data.access_token;
    } catch (e: any) {
        console.error("Login failed:", e.response?.data || e.message);
        throw new Error("Authentication failed");
    }
}

const server = new McpServer({
    name: "storybegin-mcp-server",
    version: "1.0.0"
});

// ==========================================
// 角色管理 (Characters)
// ==========================================
server.tool("character_list", "获取小说的所有角色列表", {
    novel_id: z.string().describe("小说ID")
}, async ({ novel_id }) => {
    try {
        const response = await apiClient.get(`/characters/novel/${novel_id}`);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("character_create", "创建新角色", {
    novel_id: z.string().describe("小说ID"),
    name: z.string().describe("角色名字"),
    aliases: z.string().optional().describe("别名，逗号分隔"),
    gender: z.string().optional().describe("性别"),
    role: z.string().optional().describe("角色身份/定位"),
    description: z.string().optional().describe("角色描述")
}, async ({ novel_id, name, aliases, gender, role, description }) => {
    try {
        const form = new FormData();
        form.append("novel_id", novel_id);
        form.append("name", name);
        if (aliases) form.append("aliases", aliases);
        if (gender) form.append("gender", gender);
        if (role) form.append("role", role);
        if (description) form.append("description", description);

        const response = await apiClient.post(`/characters/`, form, { headers: form.getHeaders() });
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `创建失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("character_update", "更新角色信息", {
    character_id: z.string().describe("角色ID"),
    name: z.string().optional().describe("角色名字"),
    aliases: z.string().optional().describe("别名，逗号分隔"),
    role: z.string().optional().describe("角色身份/定位"),
    description: z.string().optional().describe("角色描述")
}, async ({ character_id, name, aliases, role, description }) => {
    try {
        const form = new FormData();
        if (name) form.append("name", name);
        if (aliases) form.append("aliases", aliases);
        if (role) form.append("role", role);
        if (description) form.append("description", description);

        const response = await apiClient.put(`/characters/${character_id}`, form, { headers: form.getHeaders() });
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `更新失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("character_delete", "删除角色", {
    character_id: z.string().describe("角色ID")
}, async ({ character_id }) => {
    try {
        const response = await apiClient.delete(`/characters/${character_id}`);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `删除失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

// ==========================================
// 小说与编辑器 (Novels & Chapters)
// ==========================================
server.tool("novel_list", "获取当前用户的所有小说", {}, async () => {
    try {
        const response = await apiClient.get(`/novels/`);
        // 过滤掉世界观、大纲等冗余信息，只保留基本信息
        const simplifiedNovels = response.data.map((novel: any) => ({
            id: novel.id,
            title: novel.title,
            synopsis: novel.synopsis,
            expected_word_count: novel.expected_word_count,
            status: novel.status,
            genres: novel.genres,
            created_at: novel.created_at,
            updated_at: novel.updated_at
        }));
        return { content: [{ type: "text", text: JSON.stringify(simplifiedNovels, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("novel_create", "创建新小说", {
    title: z.string().describe("小说标题"),
    synopsis: z.string().optional().describe("简介"),
    status: z.string().optional().describe("连载状态")
}, async ({ title, synopsis, status }) => {
    try {
        const form = new FormData();
        form.append("title", title);
        if (synopsis) form.append("synopsis", synopsis);
        if (status) form.append("status", status);

        const response = await apiClient.post(`/novels/`, form, { headers: form.getHeaders() });
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `创建失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("volume_list", "获取小说的所有分卷(物理卷)列表", {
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

server.tool("chapter_list", "获取某分卷下的所有章节基本信息", {
    volume_id: z.string().describe("分卷ID")
}, async ({ volume_id }) => {
    try {
        const response = await apiClient.get(`/chapters/volume/${volume_id}`);
        // 过滤掉 content 等可能很长的数据，只返回基础信息和摘要
        const simplifiedChapters = response.data.map((chapter: any) => ({
            id: chapter.id,
            volume_id: chapter.volume_id,
            chapter_number: chapter.chapter_number,
            title: chapter.title,
            word_count: chapter.word_count,
            status: chapter.status,
            summary: chapter.summary,
            created_at: chapter.created_at,
            updated_at: chapter.updated_at
        }));
        return { content: [{ type: "text", text: JSON.stringify(simplifiedChapters, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("chapter_get_content", "获取单个章节的详细内容", {
    chapter_id: z.string().describe("章节ID")
}, async ({ chapter_id }) => {
    try {
        const response = await apiClient.get(`/chapters/${chapter_id}`);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("chapter_create", "创建新章节", {
    volume_id: z.string().describe("分卷ID"),
    title: z.string().describe("章节标题"),
    content: z.string().optional().describe("章节正文内容")
}, async ({ volume_id, title, content }) => {
    try {
        const response = await apiClient.post(`/chapters/`, { volume_id, title, content: content || "" });
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `创建失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("chapter_update", "更新章节内容", {
    chapter_id: z.string().describe("章节ID"),
    title: z.string().optional().describe("章节标题"),
    content: z.string().optional().describe("章节正文内容")
}, async ({ chapter_id, title, content }) => {
    try {
        const payload: any = {};
        if (title) payload.title = title;
        if (content) payload.content = content;
        
        const response = await apiClient.put(`/chapters/${chapter_id}`, payload);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `更新失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("chapter_delete", "删除章节", {
    chapter_id: z.string().describe("章节ID")
}, async ({ chapter_id }) => {
    try {
        const response = await apiClient.delete(`/chapters/${chapter_id}`);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `删除失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

// ==========================================
// 世界观 (Worlds)
// ==========================================
server.tool("world_category_list", "获取小说的所有世界观分类", {
    novel_id: z.string().describe("小说ID")
}, async ({ novel_id }) => {
    try {
        const response = await apiClient.get(`/worlds/novel/${novel_id}/categories`);
        // 过滤掉内部空数组 entries，只返回基础信息和统计数据
        const simplifiedCategories = response.data.map((cat: any) => ({
            id: cat.id,
            name: cat.name,
            icon: cat.icon,
            entry_count: cat.entry_count,
            created_at: cat.created_at
        }));
        return { content: [{ type: "text", text: JSON.stringify(simplifiedCategories, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("world_category_create", "创建世界观分类", {
    novel_id: z.string().describe("小说ID"),
    name: z.string().describe("分类名称")
}, async ({ novel_id, name }) => {
    try {
        const response = await apiClient.post(`/worlds/categories`, { novel_id, name });
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `创建失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("world_entry_list", "获取某个世界观分类下的所有条目基本信息（不含长正文内容）", {
    category_id: z.string().describe("分类ID")
}, async ({ category_id }) => {
    try {
        const response = await apiClient.get(`/worlds/categories/${category_id}/entries`);
        // 过滤掉 content 等可能很长的设定数据，只返回基础信息和短简介
        const simplifiedEntries = response.data.map((entry: any) => ({
            id: entry.id,
            name: entry.name,
            category_id: entry.category_id,
            created_at: entry.created_at,
            updated_at: entry.updated_at
        }));
        return { content: [{ type: "text", text: JSON.stringify(simplifiedEntries, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("world_entry_get_content", "获取单个世界观条目的详细设定内容", {
    entry_id: z.string().describe("条目ID")
}, async ({ entry_id }) => {
    try {
        const response = await apiClient.get(`/worlds/entries/${entry_id}`);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("world_entry_create", "创建世界观条目", {
    category_id: z.string().describe("分类ID"),
    novel_id: z.string().describe("小说ID"),
    name: z.string().describe("条目名称"),
    content: z.string().describe("条目内容/设定")
}, async ({ category_id, novel_id, name, content }) => {
    try {
        const response = await apiClient.post(`/worlds/entries`, { 
            category_id, 
            novel_id, 
            name, 
            description: content  // 修改：将 content 映射到 description 字段
        });
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `创建失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("world_entry_update", "更新世界观条目", {
    entry_id: z.string().describe("条目ID"),
    name: z.string().optional().describe("条目名称"),
    content: z.string().optional().describe("条目内容/设定")
}, async ({ entry_id, name, content }) => {
    try {
        const payload: any = {};
        if (name) payload.name = name;
        if (content) payload.description = content; // 修改：将 content 映射到 description 字段
        
        const response = await apiClient.put(`/worlds/entries/${entry_id}`, payload);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `更新失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("world_entry_delete", "删除世界观条目", {
    entry_id: z.string().describe("条目ID")
}, async ({ entry_id }) => {
    try {
        const response = await apiClient.delete(`/worlds/entries/${entry_id}`);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `删除失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

// ==========================================
// 大纲 (Outlines)
// ==========================================
server.tool("outline_master_get", "获取小说的总大纲(L1)", {
    novel_id: z.string().describe("小说ID")
}, async ({ novel_id }) => {
    try {
        const response = await apiClient.get(`/outlines/master/${novel_id}`);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("outline_master_create", "创建小说的总大纲(L1)", {
    novel_id: z.string().describe("小说ID"),
    core_synopsis: z.string().describe("核心故事线"),
    ending_direction: z.string().describe("结局方向")
}, async ({ novel_id, core_synopsis, ending_direction }) => {
    try {
        const payload: any = { core_synopsis, ending_direction };
        const response = await apiClient.post(`/outlines/master/${novel_id}`, payload);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `创建失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("outline_master_update", "更新小说的总大纲(L1)", {
    novel_id: z.string().describe("小说ID"),
    core_synopsis: z.string().optional().describe("核心故事线"),
    ending_direction: z.string().optional().describe("结局方向")
}, async ({ novel_id, core_synopsis, ending_direction }) => {
    try {
        const payload: any = {};
        if (core_synopsis) payload.core_synopsis = core_synopsis;
        if (ending_direction) payload.ending_direction = ending_direction;
        
        const response = await apiClient.put(`/outlines/master/${novel_id}`, payload);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `更新失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("outline_volume_list", "获取小说的所有分卷大纲基本信息(L2)", {
    novel_id: z.string().describe("小说ID")
}, async ({ novel_id }) => {
    try {
        const response = await apiClient.get(`/outlines/volume/${novel_id}`);
        const simplifiedVolumes = response.data.map((vol: any) => ({
            id: vol.id,
            novel_id: vol.novel_id,
            volume_number: vol.volume_number,
            title: vol.title,
            theme: vol.theme,
            status: vol.status,
            word_budget: vol.word_budget,
            created_at: vol.created_at,
            updated_at: vol.updated_at
        }));
        return { content: [{ type: "text", text: JSON.stringify(simplifiedVolumes, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("outline_volume_get_detail", "获取指定分卷的详细大纲内容(L2)", {
    novel_id: z.string().describe("小说ID"),
    volume_number: z.number().describe("分卷序号")
}, async ({ novel_id, volume_number }) => {
    try {
        const response = await apiClient.get(`/outlines/volume/${novel_id}/${volume_number}`);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `获取失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("outline_volume_create", "创建指定分卷大纲(L2)", {
    novel_id: z.string().describe("小说ID"),
    volume_number: z.number().describe("分卷序号"),
    title: z.string().describe("分卷标题"),
    theme: z.string().describe("分卷主题")
}, async ({ novel_id, volume_number, title, theme }) => {
    try {
        const payload: any = { volume_number, title, theme };
        const response = await apiClient.post(`/outlines/volume/${novel_id}`, payload);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `创建失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

server.tool("outline_chapter_list", "获取小说的所有章节细纲(L3)基本信息", {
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
});

server.tool("outline_chapter_update", "更新指定章节细纲(L3)", {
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
});

server.tool("outline_volume_update", "更新指定分卷大纲(L2)", {
    novel_id: z.string().describe("小说ID"),
    volume_number: z.number().describe("分卷序号"),
    title: z.string().optional().describe("分卷标题"),
    theme: z.string().optional().describe("分卷主题")
}, async ({ novel_id, volume_number, title, theme }) => {
    try {
        const payload: any = {};
        if (title) payload.title = title;
        if (theme) payload.theme = theme;
        
        const response = await apiClient.put(`/outlines/volume/${novel_id}/${volume_number}`, payload);
        return { content: [{ type: "text", text: JSON.stringify(response.data, null, 2) }] };
    } catch (e: any) {
        return { content: [{ type: "text", text: `更新失败: ${e.response?.data?.detail || e.message}` }] };
    }
});

// ==========================================
// 启动服务
// ==========================================
async function main() {
    const transport = new StdioServerTransport();
    await server.connect(transport);
    console.error("StoryBegin MCP Server running on stdio");
}

main().catch((error) => {
    console.error("Fatal error in main():", error);
    process.exit(1);
});
