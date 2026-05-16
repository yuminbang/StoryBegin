import React, { useState, useEffect } from 'react';
import { Plus, Edit2, Trash2 } from 'lucide-react';
import { Modal } from '../../components/Modal';
import { ConfirmModal } from '../../components/ConfirmModal';
import api from '../../lib/api';

export const PromptManagement = () => {
  const [prompts, setPrompts] = useState([]);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [deleteId, setDeleteId] = useState(null);
  const [editingPrompt, setEditingPrompt] = useState(null);
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    zh_content: '',
    en_content: '',
    tags: ''
  });
  const [viewLanguage, setViewLanguage] = useState('zh'); // 'zh' or 'en' for list view toggle

  useEffect(() => {
    fetchPrompts();
  }, []);

  const fetchPrompts = async () => {
    try {
      const response = await api.get('/prompts/');
      setPrompts(response.data);
    } catch (error) {
      console.error('Failed to fetch prompts:', error);
    }
  };

  const confirmDelete = async () => {
    if (!deleteId) return;
    try {
      await api.delete(`/prompts/${deleteId}`);
      fetchPrompts();
      setDeleteId(null);
    } catch (error) {
      console.error('Failed to delete prompt:', error);
    }
  };

  const openEditModal = (prompt) => {
    setEditingPrompt(prompt);
    setFormData({
      name: prompt.name,
      description: prompt.description || '',
      zh_content: prompt.zh_content || prompt.content || '',
      en_content: prompt.en_content || '',
      tags: prompt.tags ? prompt.tags.join(', ') : ''
    });
    setIsModalOpen(true);
  };

  const openCreateModal = () => {
    setEditingPrompt(null);
    setFormData({
      name: '',
      description: '',
      zh_content: '',
      en_content: '',
      tags: ''
    });
    setIsModalOpen(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        name: formData.name,
        description: formData.description,
        zh_content: formData.zh_content,
        en_content: formData.en_content,
        tags: formData.tags.split(',').map(t => t.trim()).filter(t => t)
      };

      if (editingPrompt) {
        await api.put(`/prompts/${editingPrompt.id}`, payload);
      } else {
        await api.post('/prompts/', payload);
      }
      
      setIsModalOpen(false);
      fetchPrompts();
    } catch (error) {
      console.error('Failed to save prompt:', error);
      alert(error.response?.data?.detail || "保存失败");
    }
  };

  const [translating, setTranslating] = useState({ zh: false, en: false });

  const handleTranslate = async (sourceLang) => {
      const text = sourceLang === 'zh' ? formData.zh_content : formData.en_content;
      if (!text) {
          alert("源语言内容为空");
          return;
      }
      
      const targetLang = sourceLang === 'zh' ? 'en' : 'zh';
      
      // Set loading state
      setTranslating(prev => ({ ...prev, [targetLang]: true }));

      try {
          const response = await api.post(`/prompts/translate?text=${encodeURIComponent(text)}&target_lang=${targetLang}`);
          const translated = response.data;
          
          if (targetLang === 'zh') {
              setFormData(prev => ({ ...prev, zh_content: translated }));
          } else {
              setFormData(prev => ({ ...prev, en_content: translated }));
          }
      } catch (error) {
          console.error("Translation failed", error);
          alert("翻译失败");
      } finally {
          // Clear loading state
          setTranslating(prev => ({ ...prev, [targetLang]: false }));
      }
  };

  const handleLanguageToggle = async (prompt, lang) => {
    try {
      await api.put(`/prompts/${prompt.id}`, {
        active_language: lang
      });
      fetchPrompts(); // Refresh to update UI state
    } catch (error) {
      console.error('Failed to update active language:', error);
    }
  };

  return (
    <div>
      <div className="flex justify-between items-center mb-4">
        <h3 className="text-lg font-semibold text-gray-700 flex items-center gap-2">
          系统提示词模版
          <span className="text-sm font-normal text-gray-500 bg-gray-100 px-2 py-0.5 rounded-full">
            {prompts.length} 个
          </span>
        </h3>
        <div className="flex items-center gap-4">
            <div className="flex bg-gray-100 rounded-lg p-1 text-xs font-medium">
                <button 
                    onClick={() => setViewLanguage('zh')}
                    className={`px-3 py-1 rounded-md transition-colors ${viewLanguage === 'zh' ? 'bg-white text-brand-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                >
                    中文
                </button>
                <button 
                    onClick={() => setViewLanguage('en')}
                    className={`px-3 py-1 rounded-md transition-colors ${viewLanguage === 'en' ? 'bg-white text-brand-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                >
                    English
                </button>
            </div>
            <button
              onClick={openCreateModal}
              className="flex items-center gap-2 px-3 py-2 bg-brand-600 text-white rounded hover:bg-brand-700"
            >
              <Plus className="w-4 h-4" />
              添加模版
            </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4">
        {prompts.map((prompt) => (
          <div key={prompt.id} className="bg-white rounded-lg border border-gray-200 p-4 shadow-sm">
            <div className="flex justify-between items-start mb-2">
              <div>
                <h4 className="font-bold text-gray-800 flex items-center gap-2">
                    {prompt.name}
                    <div className="flex bg-gray-100 rounded p-0.5 text-[10px]">
                        <button
                            onClick={() => handleLanguageToggle(prompt, 'zh')}
                            className={`px-1.5 py-0.5 rounded transition-colors ${prompt.active_language !== 'en' ? 'bg-white text-brand-600 shadow-sm' : 'text-gray-400 hover:text-gray-600'}`}
                            title="使用中文版"
                        >
                            中
                        </button>
                        <button
                            onClick={() => handleLanguageToggle(prompt, 'en')}
                            className={`px-1.5 py-0.5 rounded transition-colors ${prompt.active_language === 'en' ? 'bg-white text-brand-600 shadow-sm' : 'text-gray-400 hover:text-gray-600'}`}
                            title="Use English Version"
                        >
                            En
                        </button>
                    </div>
                </h4>
                <p className="text-sm text-gray-500">{prompt.description}</p>
              </div>
              <div className="flex gap-2">
                <button onClick={() => openEditModal(prompt)} className="text-gray-400 hover:text-brand-600">
                  <Edit2 className="w-4 h-4" />
                </button>
                <button onClick={() => setDeleteId(prompt.id)} className="text-gray-400 hover:text-red-600">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
            
            <div className="bg-gray-50 p-3 rounded text-xs font-mono text-gray-600 mb-2 max-h-32 overflow-y-auto whitespace-pre-wrap relative group">
              <div className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity">
                  <span className="bg-gray-200 text-gray-500 text-[10px] px-1.5 py-0.5 rounded">
                      Viewing: {viewLanguage === 'zh' ? '中文' : 'English'}
                  </span>
              </div>
              {viewLanguage === 'zh' 
                  ? (prompt.zh_content || prompt.content || <span className="text-gray-400 italic">暂无中文内容</span>) 
                  : (prompt.en_content || <span className="text-gray-400 italic">No English content available</span>)
              }
            </div>

            {prompt.tags && prompt.tags.length > 0 && (
              <div className="flex gap-2 flex-wrap">
                {prompt.tags.map((tag, idx) => (
                  <span key={idx} className="px-2 py-0.5 bg-brand-50 text-brand-700 text-xs rounded-full">
                    {tag}
                  </span>
                ))}
              </div>
            )}
          </div>
        ))}
        {prompts.length === 0 && (
          <div className="py-8 text-center text-gray-500 bg-white rounded-lg border border-dashed border-gray-300">
            暂无提示词模版
          </div>
        )}
      </div>

      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title={editingPrompt ? "编辑提示词模版" : "添加提示词模版"}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">模版名称 (唯一标识)</label>
            <input
              type="text"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500"
              placeholder="例如：style_extraction_prompt"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">描述</label>
            <input
              type="text"
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500"
              placeholder="用途说明..."
            />
          </div>
          
          <div>
            <div className="flex justify-between items-center mb-1">
                <label className="block text-sm font-medium text-gray-700">中文提示词 (默认)</label>
                <button
                    type="button"
                    onClick={() => handleTranslate('zh')}
                    disabled={translating.en}
                    className="text-xs text-brand-600 hover:text-brand-800 disabled:opacity-50"
                    title="Translate to English"
                >
                    {translating.en ? '正在生成...' : '自动生成英文版'}
                </button>
            </div>
            <textarea
              value={formData.zh_content}
              onChange={(e) => setFormData({ ...formData, zh_content: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500 h-40 font-mono text-sm"
              placeholder="你是一个AI助手..."
            />
          </div>

          <div>
            <div className="flex justify-between items-center mb-1">
                <label className="block text-sm font-medium text-gray-700">英文提示词 (English Version)</label>
                <button
                    type="button"
                    onClick={() => handleTranslate('en')}
                    disabled={translating.zh}
                    className="text-xs text-brand-600 hover:text-brand-800 disabled:opacity-50"
                    title="Translate to Chinese"
                >
                    {translating.zh ? '正在生成...' : '自动生成中文版'}
                </button>
            </div>
            <textarea
              value={formData.en_content}
              onChange={(e) => setFormData({ ...formData, en_content: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500 h-40 font-mono text-sm"
              placeholder="You are an AI assistant..."
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">标签 (逗号分隔)</label>
            <input
              type="text"
              value={formData.tags}
              onChange={(e) => setFormData({ ...formData, tags: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500"
              placeholder="analysis, writing, tool"
            />
          </div>
          <div className="flex justify-end gap-3 mt-6">
            <button
              type="button"
              onClick={() => setIsModalOpen(false)}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 rounded-md hover:bg-gray-200"
            >
              取消
            </button>
            <button
              type="submit"
              className="px-4 py-2 text-sm font-medium text-white bg-brand-600 rounded-md hover:bg-brand-700"
            >
              {editingPrompt ? '更新' : '保存'}
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmModal
        isOpen={!!deleteId}
        onClose={() => setDeleteId(null)}
        onConfirm={confirmDelete}
        title="删除模版"
        message="确定要删除这个提示词模版吗？这可能会影响依赖此模版的功能。"
        isDangerous={true}
        confirmText="删除"
      />
    </div>
  );
};
