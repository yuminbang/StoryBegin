import React, { useState, useEffect } from 'react';
import { Edit3, FileText, Clock, Target, Plus, Upload, Check, ChevronDown, Sparkles, Image as ImageIcon } from 'lucide-react';
import { StatCard } from '../components/StatCard';
import { NovelCard } from '../components/NovelCard';
import { RecentItem } from '../components/RecentItem';
import { Modal } from '../components/Modal';
import { SafetyDeleteModal } from '../components/SafetyDeleteModal';
import { useToast } from '../components/Toast';
import api from '../lib/api';

export const DashboardView = ({ novels, selectedNovel, setSelectedNovel, fetchNovels }) => {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingNovel, setEditingNovel] = useState(null);
  const [deleteModalState, setDeleteModalState] = useState({
      isOpen: false,
      novel: null
  });
  
  const { addToast } = useToast();
  
  const [formData, setFormData] = useState({
    title: '',
    synopsis: '',
    expected_word_count: '',
    genres: [],
    status: '连载中',
    cover_image: null
  });

  const [availableGenres, setAvailableGenres] = useState([]);
  const [recentChapters, setRecentChapters] = useState([]);
  const [hasImageModel, setHasImageModel] = useState(false);
  const [isGeneratingCover, setIsGeneratingCover] = useState(false);

  useEffect(() => {
    fetchTags();
    fetchRecentChapters();
    fetchNovels();
    checkImageModel();
  }, []);

  const checkImageModel = async () => {
    try {
        const res = await api.get('/image/status');
        setHasImageModel(res.data.has_image_model);
    } catch (e) {
        console.error("Failed to check image model status", e);
    }
  };

  const handleGenerateCover = async () => {
      if (!formData.title || !formData.synopsis) {
          addToast("请先填写小说名称和简介", "error");
          return;
      }
      setIsGeneratingCover(true);
      try {
          const res = await api.post('/image/generate_cover', {
              title: formData.title,
              synopsis: formData.synopsis
          });
          
          const imgRes = await fetch(res.data.url);
          const blob = await imgRes.blob();
          const file = new File([blob], "generated_cover.png", { type: "image/png" });
          
          setFormData(prev => ({ ...prev, cover_image: file }));
          addToast("封面生成成功", "success");
      } catch (e) {
          console.error(e);
          addToast("生成失败: " + (e.response?.data?.detail || e.message), "error");
      } finally {
          setIsGeneratingCover(false);
      }
  };

  const fetchRecentChapters = async () => {
    try {
      const response = await api.get('/chapters/recent?limit=3');
      setRecentChapters(response.data);
    } catch (error) {
      console.error('Failed to fetch recent chapters:', error);
    }
  };

  const formatTimeAgo = (dateString) => {
    const date = new Date(dateString);
    const now = new Date();
    const diffInSeconds = Math.floor((now - date) / 1000);

    if (diffInSeconds < 60) {
      return '刚刚';
    } else if (diffInSeconds < 3600) {
      return `${Math.floor(diffInSeconds / 60)}分钟前`;
    } else if (diffInSeconds < 86400) {
      return `${Math.floor(diffInSeconds / 3600)}小时前`;
    } else {
      return `${Math.floor(diffInSeconds / 86400)}天前`;
    }
  };

  const fetchTags = async () => {
    try {
      const response = await api.get('/admin/tags');
      setAvailableGenres(response.data);
    } catch (error) {
      console.error('Failed to fetch tags:', error);
    }
  };

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setFormData(prev => ({
        ...prev,
        cover_image: e.target.files[0]
      }));
    }
  };

  const handleGenreToggle = (genreName) => {
    setFormData(prev => {
      const currentGenres = prev.genres;
      if (currentGenres.includes(genreName)) {
        return { ...prev, genres: currentGenres.filter(g => g !== genreName) };
      } else {
        if (currentGenres.length >= 3) return prev;
        return { ...prev, genres: [...currentGenres, genreName] };
      }
    });
  };

  const openCreateModal = () => {
    setEditingNovel(null);
    setFormData({
      title: '',
      synopsis: '',
      expected_word_count: '',
      genres: [],
      status: '连载中',
      cover_image: null
    });
    setIsModalOpen(true);
  };

  const openEditModal = (novel) => {
    setEditingNovel(novel);
    setFormData({
      title: novel.title,
      synopsis: novel.synopsis || '',
      expected_word_count: novel.expected_word_count || '',
      genres: novel.genres || [],
      status: novel.status || '连载中',
      cover_image: null // Don't pre-fill file input
    });
    setIsModalOpen(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const data = new FormData();
      data.append('title', formData.title);
      data.append('synopsis', formData.synopsis);
      data.append('expected_word_count', formData.expected_word_count || 0);
      data.append('status', formData.status);
      
      formData.genres.forEach(genre => {
        data.append('genres', genre);
      });

      if (formData.cover_image) {
        data.append('cover_image', formData.cover_image);
      }

      if (editingNovel) {
        await api.put(`/novels/${editingNovel.id}`, data, {
          headers: { 'Content-Type': 'multipart/form-data' },
        });
        addToast('小说更新成功', 'success');
      } else {
        await api.post('/novels/', data, {
          headers: { 'Content-Type': 'multipart/form-data' },
        });
        addToast('小说创建成功', 'success');
      }

      setIsModalOpen(false);
      fetchNovels(); // Refresh list via prop
    } catch (error) {
      console.error('Failed to save novel:', error);
      addToast('保存失败，请重试', 'error');
    }
  };

  const handleOpenDelete = (novel) => {
    setDeleteModalState({
        isOpen: true,
        novel: novel
    });
  };

  const handleConfirmDelete = async () => {
    const { novel } = deleteModalState;
    if (!novel) return;

    try {
        await api.delete(`/novels/${novel.id}`);
        addToast('小说删除成功', 'success');
        
        // If deleted novel was selected, clear selection
        if (selectedNovel && selectedNovel.id === novel.id) {
            setSelectedNovel(null);
        }
        
        fetchNovels();
        setDeleteModalState({ isOpen: false, novel: null });
    } catch (error) {
        console.error('Failed to delete novel:', error);
        addToast('删除失败，请重试', 'error');
    }
  };


  // Calculate stats
  const currentWords = selectedNovel ? selectedNovel.current_words : 0;
  const expectedWords = selectedNovel && selectedNovel.expected_word_count ? selectedNovel.expected_word_count : 1;
  const completionRate = selectedNovel ? Math.round((currentWords / expectedWords) * 100) : 0;
  const formattedRate = completionRate > 100 ? 100 : completionRate;

  // Helper for dynamic genre tag styles
  const getGenreStyle = (color, isSelected) => {
    const colorMap = {
      blue: { bg: 'bg-blue-100', text: 'text-blue-700', border: 'border-blue-200' },
      green: { bg: 'bg-green-100', text: 'text-green-700', border: 'border-green-200' },
      red: { bg: 'bg-red-100', text: 'text-red-700', border: 'border-red-200' },
      yellow: { bg: 'bg-yellow-100', text: 'text-yellow-700', border: 'border-yellow-200' },
      purple: { bg: 'bg-purple-100', text: 'text-purple-700', border: 'border-purple-200' },
      pink: { bg: 'bg-pink-100', text: 'text-pink-700', border: 'border-pink-200' },
      indigo: { bg: 'bg-indigo-100', text: 'text-indigo-700', border: 'border-indigo-200' },
      gray: { bg: 'bg-gray-100', text: 'text-gray-700', border: 'border-gray-200' }
    };
    
    const style = colorMap[color] || colorMap.gray;
    
    if (isSelected) {
      return `${style.bg} ${style.text} ${style.border}`;
    }
    return 'bg-white text-gray-600 border-gray-200 hover:bg-gray-50';
  };

  return (
    <div className="p-8 max-w-7xl mx-auto">
      <div className="mb-8 flex justify-between items-end">
        <div>
          <h2 className="text-3xl font-serif font-bold text-slate-900 mb-2 tracking-tight">工作台</h2>
          <p className="text-slate-500 font-medium">欢迎回来，继续你的创作之旅</p>
        </div>
        
        {/* Novel Selector */}
        <div className="relative">
            {novels.length > 0 && (
                <div className="relative inline-block text-left min-w-[200px]">
                    <select
                        className="block w-full pl-4 pr-10 py-2.5 text-sm border-literary-200 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 rounded-lg bg-white shadow-sm appearance-none border cursor-pointer text-slate-700 font-medium transition-shadow hover:shadow-md"
                        value={selectedNovel ? selectedNovel.id : ''}
                        onChange={(e) => {
                            const novel = novels.find(n => n.id === e.target.value);
                            setSelectedNovel(novel);
                        }}
                    >
                        {novels.map((novel) => (
                            <option key={novel.id} value={novel.id}>
                                {novel.title}
                            </option>
                        ))}
                    </select>
                    <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-3 text-slate-500">
                        <ChevronDown className="h-4 w-4" />
                    </div>
                </div>
            )}
        </div>
      </div>

      {/* 统计卡片 */}
      <div className="grid grid-cols-4 gap-6 mb-10">
        <StatCard 
            title="当前字数" 
            value={selectedNovel ? selectedNovel.current_words.toLocaleString() : '0'} 
            icon={<Edit3 />} 
            color="bg-brand-500" 
        />
        <StatCard 
            title="预期字数" 
            value={selectedNovel ? selectedNovel.expected_word_count.toLocaleString() : '0'} 
            icon={<Target />} 
            color="bg-emerald-500" 
        />
        <StatCard 
            title="当前章节" 
            value={selectedNovel ? `${selectedNovel.current_chapters}章` : '0章'} 
            icon={<FileText />} 
            color="bg-violet-500" 
        />
        <StatCard 
            title="完成度" 
            value={selectedNovel ? `${formattedRate}%` : '0%'} 
            icon={<Clock />} 
            color="bg-amber-500" 
        />
      </div>

      {/* 我的小说 */}
      <div className="mb-10">
        <div className="flex items-center justify-between mb-6">
          <h3 className="text-xl font-serif font-bold text-slate-900 flex items-center gap-2">
            <span className="w-1.5 h-6 bg-brand-500 rounded-full"></span>
            我的小说
          </h3>
          <button 
            onClick={openCreateModal}
            className="flex items-center gap-2 px-5 py-2.5 bg-brand-600 text-white rounded-lg hover:bg-brand-700 transition-all shadow-sm hover:shadow-md font-medium text-sm"
          >
            <Plus className="w-4 h-4" />
            新建小说
          </button>
        </div>
        <div className="grid grid-cols-3 gap-6">
          {novels.length > 0 ? (
            novels.map(novel => (
              <NovelCard
                key={novel.id}
                title={novel.title}
                chapters={novel.current_chapters}
                words={novel.current_words.toLocaleString()}
                status={novel.status}
                updated={new Date(novel.updated_at).toLocaleDateString()}
                coverImage={novel.cover_image}
                genres={novel.genres}
                onEdit={() => openEditModal(novel)}
                onDelete={() => handleOpenDelete(novel)}
              />
            ))
          ) : (
             <div className="col-span-3 text-center py-16 text-slate-400 bg-white rounded-xl border-2 border-dashed border-literary-200 hover:border-brand-200 transition-colors cursor-pointer group" onClick={openCreateModal}>
                <div className="w-16 h-16 bg-literary-50 rounded-full flex items-center justify-center mx-auto mb-4 group-hover:bg-brand-50 transition-colors">
                    <Plus className="w-8 h-8 text-slate-300 group-hover:text-brand-400" />
                </div>
                <p>暂无小说，点击新建开始创作</p>
             </div>
          )}
        </div>
      </div>

      {/* Create/Edit Novel Modal */}
      <Modal 
        isOpen={isModalOpen} 
        onClose={() => setIsModalOpen(false)}
        title={editingNovel ? "编辑小说" : "新建小说"}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">小说封面</label>
            <div className="flex items-center justify-center w-full gap-4">
              <label className="flex flex-col items-center justify-center w-full h-32 border-2 border-literary-200 border-dashed rounded-lg cursor-pointer bg-literary-50 hover:bg-white hover:border-brand-300 transition-colors flex-1">
                {formData.cover_image ? (
                  <div className="flex flex-col items-center">
                    <Check className="w-8 h-8 text-emerald-500 mb-2" />
                    <p className="text-sm text-slate-600 font-medium">
                        {formData.cover_image instanceof File ? formData.cover_image.name : '已选择封面'}
                    </p>
                    <p className="text-xs text-slate-400">点击更换</p>
                  </div>
                ) : (
                  <div className="flex flex-col items-center justify-center pt-5 pb-6">
                    <Upload className="w-8 h-8 text-slate-400 mb-2" />
                    <p className="text-sm text-slate-500"><span className="font-semibold text-brand-600">点击上传</span> 或拖拽图片</p>
                    <p className="text-xs text-slate-400">SVG, PNG, JPG (最大 2MB)</p>
                  </div>
                )}
                <input type="file" className="hidden" accept="image/*" onChange={handleFileChange} />
              </label>
              
              <div className="flex flex-col justify-center">
                  <button
                    type="button"
                    onClick={handleGenerateCover}
                    disabled={!hasImageModel || isGeneratingCover}
                    className={`p-3 rounded-lg flex flex-col items-center justify-center gap-1 w-24 h-32 border border-literary-200 transition-all ${
                        hasImageModel 
                        ? 'bg-white hover:border-brand-300 hover:text-brand-600 text-slate-600 shadow-sm' 
                        : 'bg-slate-50 text-slate-400 cursor-not-allowed'
                    }`}
                    title={hasImageModel ? "AI自动生成封面" : "An image generation model needs to be configured in Model Management under System Administration"}
                  >
                      {isGeneratingCover ? (
                          <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-brand-600"></div>
                      ) : (
                          <Sparkles className="w-6 h-6" />
                      )}
                      <span className="text-xs font-medium">AI生成</span>
                  </button>
              </div>
            </div>
            {editingNovel && !formData.cover_image && editingNovel.cover_image && (
                <p className="text-xs text-slate-500 mt-1">当前已有封面，如不修改请留空</p>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">小说名称</label>
            <input
              type="text"
              name="title"
              value={formData.title}
              onChange={handleInputChange}
              className="w-full px-3 py-2 border border-literary-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 transition-shadow"
              placeholder="请输入小说名称"
              required
            />
          </div>
          
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">小说简介</label>
            <textarea
              name="synopsis"
              value={formData.synopsis}
              onChange={handleInputChange}
              rows="3"
              className="w-full px-3 py-2 border border-literary-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 transition-shadow"
              placeholder="请输入故事梗概..."
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">预期字数</label>
            <input
              type="number"
              name="expected_word_count"
              value={formData.expected_word_count}
              onChange={handleInputChange}
              className="w-full px-3 py-2 border border-literary-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 transition-shadow"
              placeholder="例如：200000"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">连载状态</label>
            <select
              name="status"
              value={formData.status}
              onChange={handleInputChange}
              className="w-full px-3 py-2 border border-literary-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 transition-shadow bg-white"
            >
              <option value="连载中">连载中</option>
              <option value="已完结">已完结</option>
              <option value="暂停中">暂停中</option>
            </select>
          </div>
            
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">
              小说类型 <span className="text-slate-400 font-normal">(最多选3项)</span>
            </label>
            <div className="flex flex-wrap gap-2">
              {availableGenres.map(tag => (
                <button
                  key={tag.id}
                  type="button"
                  onClick={() => handleGenreToggle(tag.name)}
                  className={`px-3 py-1 rounded-full text-sm transition-colors border ${getGenreStyle(tag.color, formData.genres.includes(tag.name))} ${
                    !formData.genres.includes(tag.name) && formData.genres.length >= 3
                      ? 'opacity-50 cursor-not-allowed'
                      : ''
                  }`}
                  disabled={!formData.genres.includes(tag.name) && formData.genres.length >= 3}
                >
                  {tag.name}
                </button>
              ))}
            </div>
          </div>

          <div className="flex justify-end gap-3 mt-6">
            <button
              type="button"
              onClick={() => setIsModalOpen(false)}
              className="px-4 py-2 text-sm font-medium text-slate-700 bg-literary-100 rounded-lg hover:bg-literary-200 transition-colors"
            >
              取消
            </button>
            <button
              type="submit"
              className="px-4 py-2 text-sm font-medium text-white bg-brand-600 rounded-lg hover:bg-brand-700 shadow-sm hover:shadow transition-all"
            >
              {editingNovel ? "保存修改" : "创建小说"}
            </button>
          </div>
        </form>
      </Modal>

      <SafetyDeleteModal
        isOpen={deleteModalState.isOpen}
        onClose={() => setDeleteModalState({ isOpen: false, novel: null })}
        onConfirm={handleConfirmDelete}
        title="删除小说"
        itemName={deleteModalState.novel?.title || ''}
        itemType="小说"
      />

      {/* 最近编辑 */}
      <div>
        <h3 className="text-xl font-serif font-bold text-slate-900 mb-4 flex items-center gap-2">
           <span className="w-1.5 h-6 bg-brand-500 rounded-full"></span>
           最近编辑
        </h3>
        <div className="bg-white rounded-xl border border-literary-200 shadow-sm overflow-hidden">
          {recentChapters.length > 0 ? (
            recentChapters.map(chapter => (
              <RecentItem 
                key={chapter.id}
                title={chapter.title} 
                novel={chapter.novel_title} 
                time={formatTimeAgo(chapter.updated_at)} 
              />
            ))
          ) : (
            <div className="p-8 text-center text-slate-400">
              暂无最近编辑记录
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
