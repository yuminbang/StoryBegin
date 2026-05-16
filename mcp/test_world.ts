import axios from "axios";

const API_BASE = process.env.API_BASE_URL || "http://localhost:8000/api";
const USERNAME = process.env.STORYBEGIN_MCP_USERNAME || "";
const PASSWORD = process.env.STORYBEGIN_MCP_PASSWORD || "";

let currentToken: string | null = null;

const apiClient = axios.create({
    baseURL: API_BASE,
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
        apiClient.defaults.headers.common["Authorization"] = `Bearer ${currentToken}`;
        console.log("Login successful");
    } catch (e: any) {
        console.error("Login failed:", e.response?.data || e.message);
        throw new Error("Authentication failed");
    }
}

async function testNovelAndWorld() {
    await login();

    try {
        // 先获取一个 novel_id
        const novelsResponse = await apiClient.get("/novels/");
        if (novelsResponse.data.length === 0) {
            console.log("No novels found.");
            return;
        }
        
        const novelId = novelsResponse.data[0].id;
        console.log(`Using novel ID: ${novelId} (${novelsResponse.data[0].title})`);

        // 测试 world_category_list
        const response = await apiClient.get(`/worlds/novel/${novelId}/categories`);
        console.log("\n==== world_category_list Response Data ====");
        console.log(JSON.stringify(response.data, null, 2));
    } catch (e: any) {
        console.error("API Error:", e.response?.data || e.message);
    }
}

testNovelAndWorld();
