import axios from 'axios';
import { getPublicKey, generateAESKey, encryptAESKey, decryptData } from './crypto';

const getBaseURL = () => {
  if (typeof window !== 'undefined' && window.electron?.isDesktop) {
    return 'http://127.0.0.1:8000/api';
  }
  return '/api';
};

const api = axios.create({
  baseURL: getBaseURL(),
});

// Add request interceptor to add token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

export const authApi = {
    login: (formData) => api.post('/auth/login', formData),
    register: (data) => api.post('/auth/register', data),
    me: async () => {
        try {
            const pubKey = await getPublicKey();
            if (pubKey) {
                const aesKey = generateAESKey();
                const encryptedKey = encryptAESKey(aesKey, pubKey);
                
                const response = await api.get('/auth/me', {
                    headers: { 'X-Encrypted-Key': encryptedKey }
                });
                
                if (response.data && response.data.encrypted_data) {
                    response.data = decryptData(response.data.encrypted_data, aesKey);
                }
                return response;
            }
        } catch (e) {
            console.warn("Encryption failed", e);
        }
        return api.get('/auth/me');
    },
    changePassword: (newPassword) => api.post('/auth/change-password', { new_password: newPassword }),
    getPublicKey: () => api.get('/auth/public-key'),
};

export const adminUserApi = {
    getAll: (params) => api.get('/admin/users/', { params }),
    create: (data) => api.post('/admin/users/', data),
    update: (id, data) => api.put(`/admin/users/${id}`, data),
    delete: (id) => api.delete(`/admin/users/${id}`),
};

export const adminLicenseApi = {
    getAll: async (params) => {
        try {
            const pubKey = await getPublicKey();
            if (pubKey) {
                const aesKey = generateAESKey();
                const encryptedKey = encryptAESKey(aesKey, pubKey);
                
                const response = await api.get('/admin/licenses/', { 
                    params,
                    headers: { 'X-Encrypted-Key': encryptedKey }
                });
                
                if (response.data && response.data.encrypted_data) {
                    response.data = decryptData(response.data.encrypted_data, aesKey);
                }
                return response;
            }
        } catch (e) {
            console.warn("Encryption failed, falling back to plain", e);
        }
        return api.get('/admin/licenses/', { params });
    },
    create: async (data) => {
        try {
            const pubKey = await getPublicKey();
            if (pubKey) {
                const aesKey = generateAESKey();
                const encryptedKey = encryptAESKey(aesKey, pubKey);
                
                const response = await api.post('/admin/licenses/', data, {
                    headers: { 'X-Encrypted-Key': encryptedKey }
                });
                
                if (response.data && response.data.encrypted_data) {
                    response.data = decryptData(response.data.encrypted_data, aesKey);
                }
                return response;
            }
        } catch (e) {
            console.warn("Encryption failed", e);
        }
        return api.post('/admin/licenses/', data);
    },
    update: (id, data) => api.put(`/admin/licenses/${id}`, data),
    revoke: (id) => api.delete(`/admin/licenses/${id}`),
};

export const characterApi = {
  create: (data) => api.post('/characters/', data),
  getAllByNovel: (novelId, params) => api.get(`/characters/novel/${novelId}`, { params }),
  get: (id) => api.get(`/characters/${id}`),
  update: (id, data) => api.put(`/characters/${id}`, data),
  delete: (id) => api.delete(`/characters/${id}`),
};

export const relationshipApi = {
  create: (data) => api.post('/relationships/', data),
  getAll: (params) => api.get('/relationships/', { params }),
  update: (id, data) => api.put(`/relationships/${id}`, data),
  delete: (id) => api.delete(`/relationships/${id}`),
};

export const novelApi = {
    getAll: () => api.get('/novels/'),
    get: (id) => api.get(`/novels/${id}`),
    getStatistics: (id) => api.get(`/novels/${id}/statistics`),
    updateOutline: (id, outline) => api.put(`/novels/${id}/outline`, outline),
}

export const worldApi = {
  // 新的世界观 API (v2)
  // 分类
  getCategories: (novelId) => api.get(`/worlds/novel/${novelId}/categories`),
  createCategory: (data) => api.post('/worlds/categories', data),
  updateCategory: (id, data) => api.put(`/worlds/categories/${id}`, data),
  deleteCategory: (id) => api.delete(`/worlds/categories/${id}`),
  initPresetCategories: (novelId) => api.post(`/worlds/novel/${novelId}/init`),

  // 条目
  getEntriesByCategory: (categoryId) => api.get(`/worlds/categories/${categoryId}/entries`),
  getEntriesByNovel: (novelId) => api.get(`/worlds/novel/${novelId}/entries`),
  getEntry: (id) => api.get(`/worlds/entries/${id}`),
  createEntry: (data) => api.post('/worlds/entries', data),
  updateEntry: (id, data) => api.put(`/worlds/entries/${id}`, data),
  deleteEntry: (id) => api.delete(`/worlds/entries/${id}`),
  searchEntries: (novelId, query) => api.get(`/worlds/novel/${novelId}/search`, { params: { q: query } }),

  // 关联关系
  getRelations: (novelId) => api.get(`/worlds/novel/${novelId}/relations`),
  createRelation: (data) => api.post('/worlds/relations', data),
  deleteRelation: (id) => api.delete(`/worlds/relations/${id}`),

  // 旧的地图 API (保留用于地图视图)
  getAllByNovel: (novelId) => api.get(`/worlds/novel/${novelId}/maps`),
  getMap: (id) => api.get(`/worlds/maps/${id}`),
  create: (data) => api.post('/worlds/maps', data),
  update: (id, data) => api.put(`/worlds/maps/${id}`, data),
  delete: (id) => api.delete(`/worlds/maps/${id}`),
  createNode: (data) => api.post('/worlds/nodes', data),
  updateNode: (id, data) => api.put(`/worlds/nodes/${id}`, data),
  deleteNode: (id) => api.delete(`/worlds/nodes/${id}`),
};

export const systemApi = {
  getConfig: (key) => api.get(`/admin/configs/${key}`),
  getTags: (type) => api.get('/admin/tags', { params: { type } }),
  createTag: (data) => api.post('/admin/tags', data),
  deleteTag: (id) => api.delete(`/admin/tags/${id}`),
};

export const materialApi = {
    create: (data) => api.post('/materials/', data),
    getAll: (tags) => api.get('/materials/', { params: { tags } }),
    get: (id) => api.get(`/materials/${id}`),
    update: (id, data) => api.put(`/materials/${id}`, data),
    delete: (id) => api.delete(`/materials/${id}`),
};

export const techniqueApi = {
    create: (data) => api.post('/techniques/', data),
    getAll: (tags) => api.get('/techniques/', { params: { tags } }),
    get: (id) => api.get(`/techniques/${id}`),
    update: (id, data) => api.put(`/techniques/${id}`, data),
    delete: (id) => api.delete(`/techniques/${id}`),
};

export const desktopApi = {
    activate: (licenseKey) => api.post('/desktop/activate', { license_key: licenseKey }),
    getStatus: () => api.get('/desktop/status'),
};

// =========================================================================
// Phase C APIs
// =========================================================================

// 三级大纲 API
export const outlineApi = {
    // 总大纲 (L1)
    getMasterOutline: (novelId) => api.get(`/outlines/master/${novelId}`),
    createMasterOutline: (novelId, data) => api.post(`/outlines/master/${novelId}`, data),
    updateMasterOutline: (novelId, data) => api.put(`/outlines/master/${novelId}`, data),
    deleteMasterOutline: (novelId) => api.delete(`/outlines/master/${novelId}`),
    generateMasterOutline: (novelId) => api.post(`/outlines/master/${novelId}/generate`),

    // 分卷大纲 (L2)
    getVolumeOutlines: (novelId) => api.get(`/outlines/volume/${novelId}`),
    getVolumeOutline: (novelId, volumeNumber) => api.get(`/outlines/volume/${novelId}/${volumeNumber}`),
    createVolumeOutline: (novelId, data) => api.post(`/outlines/volume/${novelId}`, data),
    updateVolumeOutline: (novelId, volumeNumber, data) => api.put(`/outlines/volume/${novelId}/${volumeNumber}`, data),
    deleteVolumeOutline: (novelId, volumeNumber) => api.delete(`/outlines/volume/${novelId}/${volumeNumber}`),
    generateVolumeOutlines: (novelId) => api.post(`/outlines/volume/${novelId}/generate`),

    // 章节细纲 (L3)
    getChapterOutlines: (novelId, volumeNumber = null) =>
      api.get(`/outlines/chapter/${novelId}`, { params: volumeNumber ? { volume_number: volumeNumber } : {} }),
    getChapterOutline: (novelId, chapterNumber) => api.get(`/outlines/chapter/${novelId}/${chapterNumber}`),
    createChapterOutline: (novelId, data) => api.post(`/outlines/chapter/${novelId}`, data),
    updateChapterOutline: (novelId, chapterNumber, data) => api.put(`/outlines/chapter/${novelId}/${chapterNumber}`, data),
    deleteChapterOutline: (novelId, chapterNumber) => api.delete(`/outlines/chapter/${novelId}/${chapterNumber}`),
    deleteChapterOutlinesBatch: (novelId, chapterNumbers) =>
      api.delete(`/outlines/chapter/batch/${novelId}`, { data: { chapter_numbers: chapterNumbers } }),
    generateChapterOutline: (novelId, chapterNumber, additionalContext = null) =>
      api.post(`/outlines/chapter/${novelId}/${chapterNumber}/generate`, { additional_context: additionalContext }),
    reviewChapterOutline: (novelId, chapterNumber) => api.post(`/outlines/chapter/${novelId}/${chapterNumber}/review`),
    getWritingContext: (novelId, chapterNumber) => api.get(`/outlines/chapter/${novelId}/${chapterNumber}/context`),
};

// Researcher Agent API
export const researcherApi = {
    // 搜索
    search: (query, maxResults = 5, searchDepth = 'basic') =>
        api.post('/researcher/search', { query, max_results: maxResults, search_depth: searchDepth }),

    // 知识盲区检测
    detectGaps: (context, content) =>
        api.post('/researcher/detect-gaps', { context, content }),

    // 关键词提取
    extractKeywords: (text, maxKeywords = 5) =>
        api.post('/researcher/extract-keywords', { text, max_keywords: maxKeywords }),

    // 内容摘要
    summarize: (content, maxLength = 500) =>
        api.post('/researcher/summarize', { content, max_length: maxLength }),

    // 内容改写
    rewrite: (content, style = '网文') =>
        api.post('/researcher/rewrite', { content, style }),

    // 检查并研究
    checkAndResearch: (triggerType, context, novelId) =>
        api.post('/researcher/check-and-research', { trigger_type: triggerType, context, novel_id: novelId }),
};

// 爽点节奏 API
export const coolPointApi = {
    // 枚举
    getTypes: () => api.get('/cool-points/types'),
    getRhythms: () => api.get('/cool-points/rhythms'),
    getIntensities: () => api.get('/cool-points/intensities'),

    // 爽点模板
    getTemplates: (novelId, pointType = null) =>
        api.get(`/cool-points/${novelId}/templates`, { params: { point_type: pointType } }),
    createTemplate: (novelId, data) => api.post(`/cool-points/${novelId}/templates`, data),
    initDefaultTemplates: (novelId) => api.post(`/cool-points/${novelId}/templates/init`),

    // 书级爽点规划
    getNovelPlan: (novelId) => api.get(`/cool-points/${novelId}/novel-plan`),
    createNovelPlan: (novelId, data) => api.post(`/cool-points/${novelId}/novel-plan`, data),
    generateNovelPlan: (novelId, totalChapters, rhythmMode = '升级流') =>
        api.post(`/cool-points/${novelId}/novel-plan/generate`, { total_chapters: totalChapters, rhythm_mode: rhythmMode }),

    // 卷级爽点规划
    getVolumePlan: (novelId, volumeNumber) => api.get(`/cool-points/${novelId}/volume-plan/${volumeNumber}`),
    createVolumePlan: (novelId, data) => api.post(`/cool-points/${novelId}/volume-plan`, data),

    // 章级爽点规划
    getChapterPlan: (novelId, chapterNumber) => api.get(`/cool-points/${novelId}/chapter-plan/${chapterNumber}`),
    createChapterPlan: (novelId, data) => api.post(`/cool-points/${novelId}/chapter-plan`, data),
    generateChapterCurve: (novelId, chapterNumber, beatCount = 5) =>
        api.post(`/cool-points/${novelId}/chapter-curve/generate`, { chapter_number: chapterNumber, beat_count: beatCount }),

    // 场景爽点
    createScenePoint: (novelId, data) => api.post(`/cool-points/${novelId}/scene-point`, data),
    getScenePoints: (novelId, chapterNumber) => api.get(`/cool-points/${novelId}/scene-points/${chapterNumber}`),

    // 节奏校验
    validateRhythm: (novelId, chapterNumber, beats) =>
        api.post(`/cool-points/${novelId}/validate-rhythm`, { chapter_number: chapterNumber, beats }),

    // 统计
    getStats: (novelId) => api.get(`/cool-points/${novelId}/stats`),
};

export default api;
