import React, { useState, useEffect } from 'react';
import { Plus, Trash2, Search, Tag, X, Save, Edit2, Check, BookOpen, Lightbulb } from 'lucide-react';
import { Modal } from '../components/Modal';
import { ConfirmModal } from '../components/ConfirmModal';
import { useToast } from '../components/Toast';
import { materialApi, systemApi, techniqueApi } from '../lib/api';

export const InspirationLibrary = () => {
  const [activeTab, setActiveTab] = useState('material'); // 'material' | 'technique'
  const [materials, setMaterials] = useState([]);
  const [techniques, setTechniques] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedTags, setSelectedTags] = useState([]);
  
  // Available tags for filter and selection
  const [availableTags, setAvailableTags] = useState([]);

  // Modal states
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [deleteId, setDeleteId] = useState(null);
  const [selectedItem, setSelectedItem] = useState(null);

  const [formData, setFormData] = useState({
    title: '', // For technique
    content: '',
    source: '',
    tags: []
  });

  const { addToast } = useToast();

  useEffect(() => {
    fetchData();
  }, [activeTab]);

  const fetchData = async () => {
    setLoading(true);
    try {
      if (activeTab === 'material') {
        await Promise.all([fetchMaterials(), fetchTags('material')]);
      } else {
        await Promise.all([fetchTechniques(), fetchTags('technique')]);
      }
    } catch (error) {
      console.error('Failed to fetch data:', error);
    } finally {
      setLoading(false);
    }
  };

  const fetchMaterials = async () => {
    try {
      const response = await materialApi.getAll();
      setMaterials(response.data);
    } catch (error) {
      console.error('Failed to fetch materials:', error);
      addToast('获取素材失败', 'error');
    }
  };

  const fetchTechniques = async () => {
    try {
      const response = await techniqueApi.getAll();
      setTechniques(response.data);
    } catch (error) {
      console.error('Failed to fetch techniques:', error);
      addToast('获取技巧失败', 'error');
    }
  };

  const fetchTags = async (type) => {
    try {
      const response = await systemApi.getTags(type);
      setAvailableTags(response.data);
    } catch (error) {
      console.error('Failed to fetch tags:', error);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      if (activeTab === 'material') {
        await materialApi.create({
          content: formData.content,
          source: formData.source,
          tags: formData.tags
        });
      } else {
        await techniqueApi.create({
          title: formData.title,
          content: formData.content,
          source: formData.source,
          tags: formData.tags
        });
      }
      addToast('创建成功', 'success');
      setIsCreateModalOpen(false);
      resetForm();
      fetchData();
    } catch (error) {
      console.error('Failed to create:', error);
      addToast('创建失败', 'error');
    }
  };

  const handleUpdate = async (e) => {
    e.preventDefault();
    if (!selectedItem) return;

    try {
      if (activeTab === 'material') {
        await materialApi.update(selectedItem.id, {
          content: formData.content,
          source: formData.source,
          tags: formData.tags
        });
      } else {
        await techniqueApi.update(selectedItem.id, {
          title: formData.title,
          content: formData.content,
          source: formData.source,
          tags: formData.tags
        });
      }
      addToast('更新成功', 'success');
      setIsEditModalOpen(false);
      setSelectedItem(null);
      resetForm();
      fetchData();
    } catch (error) {
      console.error('Failed to update:', error);
      addToast('更新失败', 'error');
    }
  };

  const handleDelete = async () => {
    if (!deleteId) return;
    try {
      if (activeTab === 'material') {
        await materialApi.delete(deleteId);
      } else {
        await techniqueApi.delete(deleteId);
      }
      addToast('删除成功', 'success');
      setDeleteId(null);
      fetchData();
    } catch (error) {
      console.error('Failed to delete:', error);
      addToast('删除失败', 'error');
    }
  };

  const handleToggleActive = async (item) => {
    try {
      const updatedItem = { ...item, is_active: !item.is_active };
      // Optimistic update
      setTechniques(prev => prev.map(t => t.id === item.id ? updatedItem : t));
      
      await techniqueApi.update(item.id, { is_active: !item.is_active });
      addToast(updatedItem.is_active ? '已启用该技巧' : '已停用该技巧', 'success');
    } catch (error) {
      console.error('Failed to toggle technique status:', error);
      addToast('状态更新失败', 'error');
      // Revert on failure
      setTechniques(prev => prev.map(t => t.id === item.id ? item : t));
    }
  };

  const openEditModal = (item) => {
    setSelectedItem(item);
    setFormData({
      title: item.title || '',
      content: item.content,
      source: item.source || '',
      tags: item.tags || []
    });
    setIsEditModalOpen(true);
  };

  const resetForm = () => {
    setFormData({
      title: '',
      content: '',
      source: '',
      tags: []
    });
  };

  // Filter Logic
  const currentItems = activeTab === 'material' ? materials : techniques;
  
  const filteredItems = currentItems.filter(item => {
    const matchesSearch = item.content.toLowerCase().includes(searchTerm.toLowerCase()) || 
                          (item.source && item.source.toLowerCase().includes(searchTerm.toLowerCase())) ||
                          (item.title && item.title.toLowerCase().includes(searchTerm.toLowerCase()));
    
    const matchesTags = selectedTags.length === 0 || selectedTags.every(t => (item.tags || []).includes(t));

    return matchesSearch && matchesTags;
  });

  const toggleTagSelection = (tagName) => {
    setSelectedTags(prev => 
      prev.includes(tagName) 
        ? prev.filter(t => t !== tagName) 
        : [...prev, tagName]
    );
  };

  // Tag Colors Mapping
  const tagColors = [ 
    'from-purple-500 to-pink-500', 
    'from-blue-500 to-cyan-500', 
    'from-green-500 to-emerald-500', 
    'from-yellow-500 to-orange-500', 
    'from-red-500 to-rose-500', 
    'from-indigo-500 to-purple-500', 
    'from-teal-500 to-green-500', 
    'from-orange-500 to-red-500', 
  ];

  const getTagColor = (index) => {
      return tagColors[index % tagColors.length];
  };

  const handleTagToggle = (tagName) => {
    setFormData(prev => ({
        ...prev,
        tags: prev.tags.includes(tagName)
            ? prev.tags.filter(t => t !== tagName)
            : [...prev.tags, tagName]
    }));
  };

  const renderForm = (onSubmit, submitText) => (
    <form onSubmit={onSubmit} className="space-y-4">
      {activeTab === 'technique' && (
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">标题</label>
          <input
            type="text"
            value={formData.title}
            onChange={(e) => setFormData({ ...formData, title: e.target.value })}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            placeholder="技巧名称..."
            required
          />
        </div>
      )}
      
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">内容</label>
        <textarea
          value={formData.content}
          onChange={(e) => setFormData({ ...formData, content: e.target.value })}
          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 min-h-[150px]"
          placeholder={activeTab === 'material' ? "输入名言、金句或灵感内容..." : "输入技巧描述、使用方法..."}
          required
        />
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">来源 (可选)</label>
        <input
          type="text"
          value={formData.source}
          onChange={(e) => setFormData({ ...formData, source: e.target.value })}
          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
          placeholder="例如：书籍名称、作者、网址等"
        />
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700 mb-3">标签</label>
        <div className="flex flex-wrap gap-3 p-4 border border-gray-100 rounded-xl bg-slate-50/50">
            {availableTags.map((tag, index) => {
                const isSelected = formData.tags.includes(tag.name);
                return (
                    <button
                        key={tag.id}
                        type="button"
                        onClick={() => handleTagToggle(tag.name)}
                        className={`
                            px-4 py-2 rounded-full font-medium text-sm 
                            transition-all duration-300 ease-in-out 
                            ${isSelected 
                                ? `bg-gradient-to-r ${getTagColor(index)} text-white shadow-lg transform scale-105` 
                                : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-100' 
                            }
                        `}
                    >
                        {tag.name}
                    </button>
                );
            })}
        </div>
      </div>

      <div className="flex justify-end gap-3 mt-6 pt-4 border-t border-gray-100">
        <button
          type="button"
          onClick={() => {
            setIsCreateModalOpen(false);
            setIsEditModalOpen(false);
            resetForm();
          }}
          className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200"
        >
          取消
        </button>
        <button
          type="submit"
          className="px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700 flex items-center gap-2"
        >
          <Save className="w-4 h-4" />
          {submitText}
        </button>
      </div>
    </form>
  );

  return (
    <div className="p-6 h-full flex flex-col bg-gray-50/50">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h2 className="text-2xl font-bold text-gray-800 flex items-center gap-2">
            灵感库
          </h2>
          <p className="text-gray-500 text-sm mt-1">
            积累写作素材与技巧，激发创作灵感
          </p>
        </div>
        <button
          onClick={() => {
            resetForm();
            setIsCreateModalOpen(true);
          }}
          className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors shadow-sm"
        >
          <Plus className="w-5 h-5" />
          {activeTab === 'material' ? '新建素材' : '新建技巧'}
        </button>
      </div>

      {/* Tabs */}
      <div className="flex gap-4 mb-6 border-b border-gray-200">
        <button
          onClick={() => {
              setActiveTab('material');
              setSelectedTags([]);
          }}
          className={`pb-2 px-4 font-medium transition-colors relative ${
            activeTab === 'material' 
              ? 'text-indigo-600' 
              : 'text-gray-500 hover:text-gray-700'
          }`}
        >
          <div className="flex items-center gap-2">
            <BookOpen className="w-4 h-4" />
            素材库
          </div>
          {activeTab === 'material' && (
            <div className="absolute bottom-0 left-0 w-full h-0.5 bg-indigo-600 rounded-t-full" />
          )}
        </button>
        <button
          onClick={() => {
              setActiveTab('technique');
              setSelectedTags([]);
          }}
          className={`pb-2 px-4 font-medium transition-colors relative ${
            activeTab === 'technique' 
              ? 'text-indigo-600' 
              : 'text-gray-500 hover:text-gray-700'
          }`}
        >
           <div className="flex items-center gap-2">
            <Lightbulb className="w-4 h-4" />
            技巧库
          </div>
          {activeTab === 'technique' && (
            <div className="absolute bottom-0 left-0 w-full h-0.5 bg-indigo-600 rounded-t-full" />
          )}
        </button>
      </div>

      {/* Filters */}
      <div className="flex flex-col gap-4 mb-6">
        {/* Search */}
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 w-5 h-5" />
          <input
            type="text"
            placeholder={activeTab === 'material' ? "搜索内容或来源..." : "搜索技巧标题、内容或来源..."}
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-10 pr-4 py-2 bg-white border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        {/* Tags Filter */}
        <div className="flex flex-wrap gap-2 items-center">
          <span className="text-sm text-gray-500 mr-2">标签筛选:</span>
          {availableTags.length > 0 ? (
            availableTags.map(tag => (
              <button 
                key={tag.id}
                onClick={() => toggleTagSelection(tag.name)}
                className={`px-3 py-1 rounded-full text-xs border transition-colors flex items-center gap-1 ${
                  selectedTags.includes(tag.name)
                    ? 'bg-indigo-600 text-white border-indigo-600'
                    : 'bg-white text-gray-600 border-gray-200 hover:bg-gray-50'
                }`}
              >
                {tag.name}
                {selectedTags.includes(tag.name) && <Check className="w-3 h-3" />}
              </button>
            ))
          ) : (
             <span className="text-xs text-gray-400">暂无标签，请在新建{activeTab === 'material' ? '素材' : '技巧'}时创建</span>
          )}
          {selectedTags.length > 0 && (
            <button 
              onClick={() => setSelectedTags([])}
              className="text-xs text-red-500 hover:underline ml-2"
            >
              清除筛选
            </button>
          )}
        </div>
      </div>

      {/* Content Grid */}
      {loading ? (
        <div className="flex-1 flex justify-center items-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-indigo-600"></div>
        </div>
      ) : filteredItems.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6 overflow-auto pb-6">
          {filteredItems.map(item => (
            <div key={item.id} className="bg-white rounded-xl border border-gray-200 shadow-sm hover:shadow-md transition-all p-5 flex flex-col group h-64 relative">
               {/* Hover Actions */}
               <div className="absolute top-4 right-4 flex gap-2 opacity-0 group-hover:opacity-100 transition-opacity bg-white/80 rounded-lg backdrop-blur-sm z-10">
                  <button 
                    onClick={() => openEditModal(item)}
                    className="p-1.5 text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 rounded"
                    title="编辑"
                  >
                    <Edit2 className="w-4 h-4" />
                  </button>
                  <button 
                    onClick={() => setDeleteId(item.id)}
                    className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded"
                    title="删除"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>

              <div className="flex-1 overflow-y-auto custom-scrollbar mb-4">
                {activeTab === 'technique' && (
                    <div className="flex items-center gap-2 mb-2">
                         <button
                            onClick={(e) => {
                                e.stopPropagation(); // Prevent opening modal if clicking the switch area
                                handleToggleActive(item);
                            }}
                            className={`
                                flex items-center justify-center w-5 h-5 rounded border transition-colors duration-200 ease-in-out focus:outline-none 
                                ${item.is_active ? 'bg-green-500 border-green-500' : 'bg-white border-gray-300 hover:border-green-500'}
                            `}
                            title={item.is_active ? "已启用：将在AI创作中生效" : "点击启用"}
                         >
                            {item.is_active && <Check className="w-3.5 h-3.5 text-white" />}
                         </button>
                         <h3 className="font-bold text-lg text-gray-800">{item.title}</h3>
                    </div>
                )}
                <p className={`text-gray-800 whitespace-pre-wrap leading-relaxed ${activeTab === 'material' ? 'font-serif text-base' : 'text-sm'}`}>
                  {item.content}
                </p>
              </div>

              <div className="pt-4 border-t border-gray-100">
                 {item.source && (
                   <p className="text-sm text-gray-500 italic mb-2 text-right">—— {item.source}</p>
                 )}
                 <div className="flex flex-wrap gap-1">
                   {(item.tags || []).map((tag, idx) => (
                     <span key={idx} className="px-2 py-0.5 bg-gray-100 text-gray-600 text-xs rounded-full">
                       #{tag}
                     </span>
                   ))}
                 </div>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="flex-1 flex flex-col justify-center items-center text-gray-400 bg-white rounded-xl border border-dashed border-gray-200 m-1">
          <div className="p-4 bg-gray-50 rounded-full mb-4">
            {activeTab === 'material' ? <Tag className="w-8 h-8 text-gray-400" /> : <Lightbulb className="w-8 h-8 text-gray-400" />}
          </div>
          <p className="text-lg font-medium text-gray-600">暂无{activeTab === 'material' ? '素材' : '技巧'}</p>
          <p className="text-sm mt-1">点击右上角添加你的第一个{activeTab === 'material' ? '素材' : '技巧'}</p>
        </div>
      )}

      {/* Create Modal */}
      <Modal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        title={activeTab === 'material' ? "新建素材" : "新建技巧"}
      >
        {renderForm(handleCreate, '创建')}
      </Modal>

      {/* Edit Modal */}
      <Modal
        isOpen={isEditModalOpen}
        onClose={() => setIsEditModalOpen(false)}
        title={activeTab === 'material' ? "编辑素材" : "编辑技巧"}
      >
        {renderForm(handleUpdate, '保存修改')}
      </Modal>

      {/* Delete Confirmation */}
      <ConfirmModal
        isOpen={!!deleteId}
        onClose={() => setDeleteId(null)}
        onConfirm={handleDelete}
        title={activeTab === 'material' ? "删除素材" : "删除技巧"}
        message={`确定要删除这个${activeTab === 'material' ? '素材' : '技巧'}吗？此操作无法撤销。`}
        isDangerous={true}
        confirmText="删除"
      />
    </div>
  );
};
