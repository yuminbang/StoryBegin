import React, { useState, useEffect } from 'react';
import { Plus, ChevronDown, Upload, Check, LayoutGrid, Network, ChevronLeft, ChevronRight, Sparkles } from 'lucide-react';
import { CharacterCard } from '../components/CharacterCard';
import { Modal } from '../components/Modal';
import { ConfirmModal } from '../components/ConfirmModal';
import { RelationshipModal } from '../components/RelationshipModal';
import { CharacterDetailModal } from '../components/CharacterDetailModal';
import CharacterGraph from '../components/CharacterGraph';
import api, { characterApi, novelApi, relationshipApi } from '../lib/api';

const DEFAULT_DESCRIPTION_TEMPLATE = `外貌：
性格：
家庭：
社会关系：
基本能力：
成长轨迹：
角色特殊自定义：`;

export const CharactersView = ({ novels, selectedNovel, setSelectedNovel }) => {
  const [characters, setCharacters] = useState([]);
  const [relationships, setRelationships] = useState([]);
  
  const [viewMode, setViewMode] = useState('card'); // 'card' or 'graph'

  const [pagination, setPagination] = useState({ page: 1, size: 20, total: 0 });
  const [detailCharacter, setDetailCharacter] = useState(null);

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingId, setEditingId] = useState(null);
  
  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  
  const [isRelModalOpen, setIsRelModalOpen] = useState(false);
  const [relInitialData, setRelInitialData] = useState(null);

  const initialFormState = {
    name: '',
    aliases: '', 
    gender: '',
    initial_age: '',
    current_age: '',
    role: '主角',
    faction: '',
    description: DEFAULT_DESCRIPTION_TEMPLATE,
    avatar: null
  };
  
  const [formData, setFormData] = useState(initialFormState);
  const [hasImageModel, setHasImageModel] = useState(false);
  const [isGeneratingAvatar, setIsGeneratingAvatar] = useState(false);
  const [isGeneratingName, setIsGeneratingName] = useState(false);

  const handleGenerateName = async () => {
      if (!formData.description || formData.description === DEFAULT_DESCRIPTION_TEMPLATE) {
          alert("请先填写角色简介");
          return;
      }
      setIsGeneratingName(true);
      try {
          const res = await api.post('/characters/generate-name', {
              description: formData.description
          });
          if (res.data.name) {
              setFormData(prev => ({ ...prev, name: res.data.name }));
          }
      } catch (e) {
          console.error(e);
          alert("生成失败: " + (e.response?.data?.detail || e.message));
      } finally {
          setIsGeneratingName(false);
      }
  };

  const handleGenerateAvatar = async () => {
      if (!formData.name || !formData.description) {
          // Just simple alert or use toast if available in this context? 
          // CharactersView doesn't use useToast explicitly in props/context? 
          // Ah, MainLayout usually provides ToastProvider but here we don't import useToast.
          // Wait, DashboardView used `useToast`.
          // Let me check if CharactersView imports useToast. No.
          // I should add import { useToast } from '../components/Toast'; or just use alert.
          // Let's use alert for simplicity or assume useToast is not available.
          alert("请先填写角色姓名和简介");
          return;
      }
      setIsGeneratingAvatar(true);
      try {
          const res = await api.post('/image/generate_avatar', {
              name: formData.name,
              role: formData.role,
              description: formData.description
          });
          
          const imgRes = await fetch(res.data.url);
          const blob = await imgRes.blob();
          const file = new File([blob], "generated_avatar.png", { type: "image/png" });
          
          setFormData(prev => ({ ...prev, avatar: file }));
      } catch (e) {
          console.error(e);
          alert("生成失败: " + (e.response?.data?.detail || e.message));
      } finally {
          setIsGeneratingAvatar(false);
      }
  };

  useEffect(() => {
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

  useEffect(() => {
    if (selectedNovel) {
      fetchCharacters(selectedNovel.id, 1, pagination.size);
      fetchRelationships(selectedNovel.id);

      // Update local storage context
      const lastContextStr = localStorage.getItem('last_visited_context');
      let newContext = { novelId: selectedNovel.id };
      if (lastContextStr) {
          try {
              const old = JSON.parse(lastContextStr);
              newContext = { ...old, novelId: selectedNovel.id };
          } catch(e) {}
      }
      localStorage.setItem('last_visited_context', JSON.stringify(newContext));
    } else {
        setCharacters([]);
        setRelationships([]);
        setPagination({ page: 1, size: 20, total: 0 });
    }
  }, [selectedNovel]);

  const fetchCharacters = async (novelId, page = 1, size = 20) => {
    try {
      const response = await characterApi.getAllByNovel(novelId, { skip: (page - 1) * size, limit: size });
      setCharacters(response.data);
      const total = parseInt(response.headers['x-total-count'] || '0', 10);
      setPagination(prev => ({ ...prev, page, size, total }));
    } catch (error) {
      console.error('Failed to fetch characters:', error);
    }
  };

  const handlePageChange = (newPage) => {
    if (selectedNovel) {
        fetchCharacters(selectedNovel.id, newPage, pagination.size);
    }
  };

  const handleSizeChange = (e) => {
    const newSize = parseInt(e.target.value, 10);
    if (selectedNovel) {
        fetchCharacters(selectedNovel.id, 1, newSize);
    }
  };

  const fetchRelationships = async (novelId) => {
      try {
          const response = await relationshipApi.getAll({ novel_id: novelId });
          setRelationships(response.data);
      } catch (error) {
          console.error('Failed to fetch relationships:', error);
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
        avatar: e.target.files[0]
      }));
    }
  };
  
  const handleEdit = (character) => {
    setEditingId(character.id);
    setFormData({
      name: character.name,
      aliases: character.aliases ? character.aliases.join(', ') : '',
      gender: character.gender || '',
      initial_age: character.initial_age || '',
      current_age: character.current_age || '',
      role: character.role || '主角',
      faction: character.faction || '',
      description: character.description || DEFAULT_DESCRIPTION_TEMPLATE,
      avatar: character.avatar 
    });
    setIsModalOpen(true);
  };

  const handleDelete = (id) => {
    setDeletingId(id);
    setIsDeleteModalOpen(true);
  };

  const confirmDelete = async () => {
    if (!deletingId) return;
    try {
      await characterApi.delete(deletingId);
      setIsDeleteModalOpen(false);
      setDeletingId(null);
      if (selectedNovel) {
        fetchCharacters(selectedNovel.id, pagination.page, pagination.size);
        fetchRelationships(selectedNovel.id);
      }
    } catch (error) {
      console.error('Failed to delete character:', error);
    }
  };
  
  const handleCloseModal = () => {
      setIsModalOpen(false);
      setEditingId(null);
      setFormData(initialFormState);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedNovel) return;

    try {
      const data = new FormData();
      data.append('name', formData.name);
      data.append('novel_id', selectedNovel.id);
      data.append('aliases', formData.aliases || '');
      data.append('gender', formData.gender || '');
      data.append('initial_age', formData.initial_age || '');
      data.append('current_age', formData.current_age || '');
      data.append('role', formData.role || '');
      data.append('faction', formData.faction || '');
      data.append('description', formData.description || '');

      if (formData.avatar instanceof File) {
        data.append('avatar', formData.avatar);
      }

      if (editingId) {
          await characterApi.update(editingId, data);
      } else {
          await characterApi.create(data);
      }
      
      handleCloseModal();
      fetchCharacters(selectedNovel.id, pagination.page, pagination.size);
    } catch (error) {
      console.error('Failed to save character:', error);
    }
  };

  const handleCreateRelationship = async (data) => {
      try {
          await relationshipApi.create(data);
          setIsRelModalOpen(false);
          setRelInitialData(null);
          fetchRelationships(selectedNovel.id);
      } catch (error) {
          console.error("Failed to create relationship:", error);
      }
  };

  const handleGraphNodeClick = (characterId) => {
      const character = characters.find(c => c.id === characterId);
      if (character) {
          handleEdit(character);
      }
  };

  const handleEdgeDelete = async (edgeId) => {
      try {
          await relationshipApi.delete(edgeId);
          fetchRelationships(selectedNovel.id);
      } catch (error) {
          console.error("Failed to delete relationship:", error);
      }
  };

  const handleGraphConnect = ({ source, target }) => {
      setRelInitialData({
          source_character_id: source,
          target_character_id: target,
          relation_type: '',
          description: ''
      });
      setIsRelModalOpen(true);
  };

  return (
    <div className="p-6 h-full flex flex-col">
      <div className="flex items-center justify-between mb-6 shrink-0">
        <div className="flex items-center gap-4">
            <h2 className="text-2xl font-bold text-gray-800">角色管理</h2>
            {/* Novel Selector */}
            <div className="relative inline-block text-left">
                {novels.length > 0 ? (
                    <div className="relative">
                        <select
                            className="block w-full pl-3 pr-10 py-2 text-base border-gray-300 focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm rounded-md bg-white shadow-sm appearance-none border cursor-pointer"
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
                        <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-gray-700">
                            <ChevronDown className="h-4 w-4" />
                        </div>
                    </div>
                ) : (
                    <span className="text-gray-500 text-sm">暂无小说，请先创建小说</span>
                )}
            </div>
        </div>

        <div className="flex items-center gap-3">
             <div className="flex bg-gray-100 rounded-lg p-1">
                <button
                    onClick={() => setViewMode('card')}
                    className={`p-2 rounded-md transition-all ${viewMode === 'card' ? 'bg-white shadow-sm text-indigo-600' : 'text-gray-500 hover:text-gray-700'}`}
                    title="卡片视图"
                >
                    <LayoutGrid className="w-5 h-5" />
                </button>
                <button
                    onClick={() => setViewMode('graph')}
                    className={`p-2 rounded-md transition-all ${viewMode === 'graph' ? 'bg-white shadow-sm text-indigo-600' : 'text-gray-500 hover:text-gray-700'}`}
                    title="关系图谱"
                >
                    <Network className="w-5 h-5" />
                </button>
            </div>

            <button 
                onClick={() => {
                    setRelInitialData(null);
                    setIsRelModalOpen(true);
                }}
                disabled={!selectedNovel || characters.length < 2}
                className={`flex items-center gap-2 px-4 py-2 text-white rounded-lg transition-colors ${
                    selectedNovel && characters.length >= 2 ? 'bg-indigo-500 hover:bg-indigo-600' : 'bg-gray-400 cursor-not-allowed'
                }`}
            >
              <Network className="w-4 h-4" />
              添加关系
            </button>

            <button 
                onClick={() => setIsModalOpen(true)}
                disabled={!selectedNovel}
                className={`flex items-center gap-2 px-4 py-2 text-white rounded-lg transition-colors ${
                    selectedNovel ? 'bg-indigo-600 hover:bg-indigo-700' : 'bg-gray-400 cursor-not-allowed'
                }`}
            >
              <Plus className="w-4 h-4" />
              新建角色
            </button>
        </div>
      </div>

      <div className="flex-1 min-h-0">
        {viewMode === 'card' ? (
            <div className="flex flex-col h-full">
                <div className="grid grid-cols-4 gap-4 overflow-y-auto flex-1 pb-4">
                    {characters.length > 0 ? (
                        characters.map(char => (
                            <CharacterCard
                                key={char.id}
                                name={char.name}
                                role={char.role}
                                status={char.faction}
                                description={char.description}
                                avatar={char.avatar}
                                onEdit={() => handleEdit(char)}
                                onDelete={() => handleDelete(char.id)}
                                onClick={() => setDetailCharacter(char)}
                            />
                        ))
                    ) : (
                        <div className="col-span-4 text-center py-12 text-gray-500 bg-white rounded-lg border border-dashed border-gray-300">
                            {selectedNovel ? "暂无角色，点击右上角新建" : "请先选择小说"}
                        </div>
                    )}
                </div>
                {characters.length > 0 && (
                     <div className="flex items-center justify-between border-t border-gray-200 pt-3 mt-2 shrink-0">
                          <div className="flex items-center gap-2 text-sm text-gray-700">
                              <span>共 {pagination.total} 条</span>
                              <select 
                                  value={pagination.size} 
                                  onChange={handleSizeChange}
                                  className="border border-gray-300 rounded px-2 py-1 focus:outline-none focus:ring-1 focus:ring-indigo-500 bg-white"
                              >
                                  <option value="10">10条/页</option>
                                  <option value="20">20条/页</option>
                                  <option value="50">50条/页</option>
                                  <option value="100">100条/页</option>
                              </select>
                          </div>
                          <div className="flex items-center gap-2">
                              <button 
                                  disabled={pagination.page === 1}
                                  onClick={() => handlePageChange(pagination.page - 1)}
                                  className="p-1 rounded hover:bg-gray-100 disabled:opacity-50 disabled:cursor-not-allowed"
                              >
                                  <ChevronLeft className="w-5 h-5" />
                              </button>
                              <span className="text-sm text-gray-700">
                                  {pagination.page} / {Math.ceil(pagination.total / pagination.size) || 1}
                              </span>
                              <button 
                                  disabled={pagination.page >= Math.ceil(pagination.total / pagination.size)}
                                  onClick={() => handlePageChange(pagination.page + 1)}
                                  className="p-1 rounded hover:bg-gray-100 disabled:opacity-50 disabled:cursor-not-allowed"
                              >
                                  <ChevronRight className="w-5 h-5" />
                              </button>
                          </div>
                      </div>
                )}
            </div>
        ) : (
            <div className="h-full w-full bg-white rounded-lg border border-gray-200 overflow-hidden">
                {characters.length > 0 ? (
                    <CharacterGraph 
                        characters={characters} 
                        relationships={relationships}
                        onNodeClick={handleGraphNodeClick}
                        onConnect={handleGraphConnect}
                        onEdgeDelete={handleEdgeDelete}
                    />
                ) : (
                     <div className="h-full flex items-center justify-center text-gray-500">
                        暂无角色数据
                    </div>
                )}
            </div>
        )}
      </div>

      <Modal
        isOpen={isModalOpen}
        onClose={handleCloseModal}
        title={editingId ? "编辑角色" : "新建角色"}
        maxWidth="max-w-2xl"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">角色画像</label>
              <div className="flex items-center justify-center w-full gap-4">
                <label className="flex flex-col items-center justify-center w-full h-32 border-2 border-gray-300 border-dashed rounded-lg cursor-pointer bg-gray-50 hover:bg-gray-100 overflow-hidden relative flex-1">
                  {formData.avatar ? (
                    typeof formData.avatar === 'string' ? (
                        <div className="relative w-full h-full">
                            <img src={formData.avatar} alt="Preview" className="h-full w-full object-contain" />
                            <div className="absolute inset-0 flex items-center justify-center bg-black bg-opacity-40 opacity-0 hover:opacity-100 transition-opacity">
                                <p className="text-white text-sm">点击更换</p>
                            </div>
                        </div>
                    ) : (
                        <div className="flex flex-col items-center">
                            <Check className="w-8 h-8 text-green-500 mb-2" />
                            <p className="text-sm text-gray-500">{formData.avatar.name}</p>
                            <p className="text-xs text-gray-400">点击更换</p>
                        </div>
                    )
                  ) : (
                    <div className="flex flex-col items-center justify-center pt-5 pb-6">
                      <Upload className="w-8 h-8 text-gray-400 mb-2" />
                      <p className="text-sm text-gray-500"><span className="font-semibold">点击上传</span> 或拖拽图片</p>
                      <p className="text-xs text-gray-500">PNG, JPG (最大 2MB)</p>
                    </div>
                  )}
                  <input type="file" className="hidden" accept="image/*" onChange={handleFileChange} />
                </label>

                <div className="flex flex-col justify-center">
                  <button
                    type="button"
                    onClick={handleGenerateAvatar}
                    disabled={!hasImageModel || isGeneratingAvatar}
                    className={`p-3 rounded-lg flex flex-col items-center justify-center gap-1 w-24 h-32 border border-gray-300 transition-all ${
                        hasImageModel 
                        ? 'bg-white hover:border-indigo-300 hover:text-indigo-600 text-gray-600 shadow-sm' 
                        : 'bg-gray-50 text-gray-400 cursor-not-allowed'
                    }`}
                    title={hasImageModel ? "AI自动生成头像" : "请先在模型管理中配置文生图模型"}
                  >
                      {isGeneratingAvatar ? (
                          <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-indigo-600"></div>
                      ) : (
                          <Sparkles className="w-6 h-6" />
                      )}
                      <span className="text-xs font-medium">AI生成</span>
                  </button>
                </div>
              </div>
            </div>

            <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">角色姓名 (本名)</label>
                <div className="flex gap-2">
                    <input
                        type="text"
                        name="name"
                        value={formData.name}
                        onChange={handleInputChange}
                        className="flex-1 px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                        required
                    />
                    <button
                        type="button"
                        onClick={handleGenerateName}
                        disabled={isGeneratingName}
                        className="px-3 py-2 bg-indigo-50 text-indigo-600 rounded-md hover:bg-indigo-100 disabled:opacity-50 border border-indigo-200 flex items-center gap-1 text-sm whitespace-nowrap"
                        title="根据简介自动生成名字"
                    >
                        {isGeneratingName ? (
                            <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-indigo-600"></div>
                        ) : (
                            <Sparkles className="w-4 h-4" />
                        )}
                        AI起名
                    </button>
                </div>
            </div>
            
            <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">别名 / 绰号 (逗号分隔)</label>
                <input
                    type="text"
                    name="aliases"
                    value={formData.aliases}
                    onChange={handleInputChange}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    placeholder="例如：暗夜, 独行侠"
                />
            </div>

            <div className="grid grid-cols-2 gap-4">
                <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">性别</label>
                    <input
                        type="text"
                        name="gender"
                        value={formData.gender}
                        onChange={handleInputChange}
                        className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                        placeholder="例如：男 / 女 / 机械生命"
                    />
                </div>
                <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">角色类型</label>
                    <select
                        name="role"
                        value={formData.role}
                        onChange={handleInputChange}
                        className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    >
                        <option value="主角">主角</option>
                        <option value="配角">配角</option>
                        <option value="反派">反派</option>
                        <option value="路人">路人</option>
                        <option value="功能型">功能型</option>
                    </select>
                </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
                <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">初始年龄</label>
                    <input
                        type="text"
                        name="initial_age"
                        value={formData.initial_age}
                        onChange={handleInputChange}
                        className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                        placeholder="例如：18"
                    />
                </div>
                <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">当前年龄</label>
                    <input
                        type="text"
                        name="current_age"
                        value={formData.current_age}
                        onChange={handleInputChange}
                        className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                        placeholder="例如：21"
                    />
                </div>
            </div>

            <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">阵营 / 立场</label>
                <input
                    type="text"
                    name="faction"
                    value={formData.faction}
                    onChange={handleInputChange}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    placeholder="例如：正义联盟 / 混乱邪恶"
                />
            </div>

            <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">角色简介</label>
                <textarea
                    name="description"
                    value={formData.description}
                    onChange={handleInputChange}
                    rows="3"
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
            </div>

            <div className="flex justify-end gap-3 mt-6">
                <button
                    type="button"
                    onClick={handleCloseModal}
                    className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 rounded-md hover:bg-gray-200"
                >
                    取消
                </button>
                <button
                    type="submit"
                    className="px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-md hover:bg-indigo-700"
                >
                    {editingId ? "保存" : "创建"}
                </button>
            </div>
        </form>
      </Modal>

      <RelationshipModal 
        isOpen={isRelModalOpen}
        onClose={() => {
            setIsRelModalOpen(false);
            setRelInitialData(null);
        }}
        characters={characters}
        onSave={handleCreateRelationship}
        initialData={relInitialData}
      />

      <CharacterDetailModal 
        isOpen={!!detailCharacter}
        onClose={() => setDetailCharacter(null)}
        character={detailCharacter}
      />

      <ConfirmModal
        isOpen={isDeleteModalOpen}
        onClose={() => setIsDeleteModalOpen(false)}
        onConfirm={confirmDelete}
        title="删除角色"
        message="确定要删除这个角色吗？此操作无法撤销。"
        isDangerous={true}
        confirmText="删除"
      />
    </div>
  );
};
