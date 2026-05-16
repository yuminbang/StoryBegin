import React, { useState, useEffect } from 'react';
import { Plus, Edit2, Trash2, ChevronDown, LayoutGrid, Map as MapIcon, Search, Sparkles, X, Link2, BookOpen, Zap, Users, Scroll, Calendar, MapPin, Heart } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { WorldMap } from '../components/WorldMap';
import { Modal } from '../components/Modal';
import { ConfirmModal } from '../components/ConfirmModal';
import { worldApi } from '../lib/api';

// 图标映射
const CATEGORY_ICONS = {
  epoch: BookOpen,
  power: Zap,
  faction: Users,
  race: Users,
  rule: Scroll,
  event: Calendar,
  location: MapPin,
  culture: Heart,
  default: BookOpen
};

const CATEGORY_ALIAS_MAP = {
  '时代背景': ['时代背景', '历史背景', '社会背景', '时代设定', '背景设定', '世界背景'],
  '力量体系': ['力量体系', '能力体系', '修炼体系', '魔法体系', '超能体系', '规则体系', '法则体系'],
  '势力组织': ['势力组织', '阵营组织', '组织势力', '门派组织', '政权组织'],
  '种族物种': ['种族物种', '种族', '物种', '生物种族'],
  '规则法则': ['规则法则', '规则', '法则', '底层规则'],
  '历史事件': ['历史事件', '关键事件', '历史节点', '重大事件'],
  '地理位置': ['地理位置', '地图', '区域版图', '地点设定', '地理设定'],
  '文化习俗': ['文化习俗', '文化', '风俗', '礼俗信仰'],
};

const normalizeCategoryKey = (value) =>
  String(value || '')
    .trim()
    .toLowerCase()
    .replace(/[\s\-_，,。.!！?？:：;；/\\()（）【】\[\]]+/g, '');

const canonicalizeCategoryName = (value) => {
  const raw = String(value || '').trim();
  if (!raw) {
    return '';
  }
  const key = normalizeCategoryKey(raw);
  const matched = Object.entries(CATEGORY_ALIAS_MAP).find(([, aliases]) =>
    aliases.some((alias) => normalizeCategoryKey(alias) === key),
  );
  return matched ? matched[0] : raw;
};

// 预设分类图标映射
const getIconComponent = (iconName) => {
  return CATEGORY_ICONS[iconName] || CATEGORY_ICONS.default;
};

// Markdown 组件样式映射
const MarkdownComponents = {
  table: ({node, ...props}) => <div className="overflow-x-auto my-4"><table className="min-w-full divide-y divide-gray-200 border" {...props} /></div>,
  thead: ({node, ...props}) => <thead className="bg-gray-50" {...props} />,
  th: ({node, ...props}) => <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase tracking-wider border-b" {...props} />,
  td: ({node, ...props}) => <td className="px-4 py-2 whitespace-nowrap text-sm text-gray-700 border-b" {...props} />,
  p: ({node, ...props}) => <p className="mb-3 text-gray-700 leading-relaxed" {...props} />,
  ul: ({node, ...props}) => <ul className="list-disc list-inside mb-3 space-y-1 text-gray-700" {...props} />,
  ol: ({node, ...props}) => <ol className="list-decimal list-inside mb-3 space-y-1 text-gray-700" {...props} />,
  h1: ({node, ...props}) => <h1 className="text-2xl font-bold mb-3 mt-5 text-gray-900" {...props} />,
  h2: ({node, ...props}) => <h2 className="text-xl font-bold mb-3 mt-4 text-gray-900" {...props} />,
  h3: ({node, ...props}) => <h3 className="text-lg font-bold mb-2 mt-3 text-gray-900" {...props} />,
  a: ({node, ...props}) => <a className="text-indigo-600 hover:text-indigo-800 underline" {...props} />,
  blockquote: ({node, ...props}) => <blockquote className="border-l-4 border-indigo-200 pl-4 italic text-gray-600 my-3" {...props} />,
  code: ({node, inline, className, children, ...props}) => {
    return inline ? 
      <code className="bg-gray-100 text-indigo-600 px-1.5 py-0.5 rounded text-sm font-mono" {...props}>{children}</code> : 
      <pre className="bg-gray-800 text-gray-50 p-3 rounded-lg overflow-x-auto my-3 text-sm font-mono" {...props}><code className={className}>{children}</code></pre>;
  },
};

// 分类侧边栏组件
const CategorySidebar = ({ categories, selectedCategoryId, onSelect, onAdd, onEdit, onDelete }) => {
  return (
    <div className="w-64 bg-white border-r border-gray-200 flex flex-col h-full">
      <div className="p-3 border-b border-gray-100">
        <button
          onClick={onAdd}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors"
        >
          <Plus className="w-4 h-4" />
          新建分类
        </button>
      </div>

      <div className="flex-1 overflow-y-auto">
        {categories.map((category) => {
          const IconComponent = getIconComponent(category.icon);
          const isSelected = selectedCategoryId === category.id;

          return (
            <div
              key={category.id}
              className={`group flex items-center justify-between px-4 py-3 cursor-pointer transition-colors ${
                isSelected ? 'bg-indigo-50 border-r-2 border-indigo-600' : 'hover:bg-gray-50'
              }`}
              onClick={() => onSelect(category.id)}
            >
              <div className="flex items-center gap-3">
                <IconComponent className={`w-5 h-5 ${isSelected ? 'text-indigo-600' : 'text-gray-400'}`} />
                <div>
                  <span className={`font-medium ${isSelected ? 'text-indigo-600' : 'text-gray-700'}`}>
                    {category.name}
                  </span>
                  <span className="ml-2 text-xs text-gray-400">
                    ({category.entry_count || 0})
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-1">
                {!category.is_preset && (
                  <button
                    onClick={(e) => { e.stopPropagation(); onEdit(category); }}
                    className="p-1 text-gray-400 hover:text-indigo-600"
                    title="编辑分类"
                  >
                    <Edit2 className="w-3.5 h-3.5" />
                  </button>
                )}
                <button
                  onClick={(e) => { e.stopPropagation(); onDelete(category); }}
                  className="p-1 text-gray-400 hover:text-red-600"
                  title="删除分类"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          );
        })}

        {categories.length === 0 && (
          <div className="p-4 text-center text-gray-400 text-sm">
            暂无分类，点击上方按钮创建
          </div>
        )}
      </div>
    </div>
  );
};

// 条目卡片组件
const EntryCard = ({ entry, onClick, onPreview, onEdit, onDelete, onAddRelation }) => {
  return (
    <div
      className="bg-white border border-gray-200 rounded-lg p-4 hover:shadow-md transition-shadow cursor-pointer"
      onClick={() => onPreview ? onPreview(entry) : onClick(entry)}
    >
      <div className="flex justify-between items-start mb-2">
        <h4 className="font-semibold text-gray-800 truncate flex-1">{entry.name}</h4>
        <div className="flex items-center gap-1 ml-2">
          <button
            onClick={(e) => { e.stopPropagation(); onAddRelation(entry); }}
            className="p-1 text-gray-400 hover:text-indigo-600"
            title="添加关联"
          >
            <Link2 className="w-4 h-4" />
          </button>
          <button
            onClick={(e) => { e.stopPropagation(); onEdit(entry); }}
            className="p-1 text-gray-400 hover:text-indigo-600"
          >
            <Edit2 className="w-4 h-4" />
          </button>
          <button
            onClick={(e) => { e.stopPropagation(); onDelete(entry); }}
            className="p-1 text-gray-400 hover:text-red-600"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </div>

      {entry.description && (
        <p className="text-sm text-gray-500 line-clamp-2 mb-2">{entry.description}</p>
      )}

      {entry.tags && entry.tags.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {entry.tags.slice(0, 3).map((tag, idx) => (
            <span key={idx} className="px-2 py-0.5 bg-gray-100 text-gray-500 text-xs rounded">
              {tag}
            </span>
          ))}
          {entry.tags.length > 3 && (
            <span className="px-2 py-0.5 bg-gray-100 text-gray-500 text-xs rounded">
              +{entry.tags.length - 3}
            </span>
          )}
        </div>
      )}
    </div>
  );
};

// 条目预览模态框
const EntryPreviewModal = ({ isOpen, onClose, entry, onEdit }) => {
  if (!entry) return null;

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="条目详情" maxWidth="max-w-2xl">
      <div className="space-y-6">
        <div className="flex justify-between items-start border-b border-gray-100 pb-4">
          <div>
            <h2 className="text-2xl font-bold text-gray-900">{entry.name}</h2>
            {entry.aliases && entry.aliases.length > 0 && (
              <div className="flex flex-wrap gap-2 mt-2">
                {entry.aliases.map((alias, idx) => (
                  <span key={idx} className="px-2 py-0.5 bg-gray-100 text-gray-600 text-xs rounded-full">
                    {alias}
                  </span>
                ))}
              </div>
            )}
          </div>
          <button
            onClick={() => {
              onClose();
              onEdit(entry);
            }}
            className="px-3 py-1.5 text-sm text-white bg-indigo-600 rounded-md hover:bg-indigo-700 flex items-center gap-1 transition-colors"
          >
            <Edit2 className="w-4 h-4" />
            编辑
          </button>
        </div>

        <div>
          <h3 className="text-sm font-semibold text-gray-700 mb-2 flex items-center gap-2">
            <BookOpen className="w-4 h-4" />
            描述
          </h3>
          <div className="bg-gray-50/50 border border-gray-100 p-5 rounded-xl min-h-[12rem]">
            {entry.description ? (
              <ReactMarkdown 
                remarkPlugins={[remarkGfm]}
                components={MarkdownComponents}
              >
                {entry.description}
              </ReactMarkdown>
            ) : (
              <span className="text-gray-400 italic">暂无描述</span>
            )}
          </div>
        </div>

        {entry.tags && entry.tags.length > 0 && (
          <div>
            <h3 className="text-sm font-semibold text-gray-700 mb-2 flex items-center gap-2">
              <Sparkles className="w-4 h-4" />
              标签
            </h3>
            <div className="flex flex-wrap gap-2">
              {entry.tags.map((tag, idx) => (
                <span key={idx} className="px-2.5 py-1 bg-indigo-50 text-indigo-700 text-sm rounded-lg border border-indigo-100">
                  {tag}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
};

// 条目编辑模态框
const EntryModal = ({ isOpen, onClose, entry, categoryId, onSave, isGenerating, onGenerate }) => {
  const [activeTab, setActiveTab] = useState('write');
  const [formData, setFormData] = useState({
    name: '',
    aliases: '',
    description: '',
    tags: '',
    attributes: {}
  });

  useEffect(() => {
    if (entry) {
      setFormData({
        name: entry.name || '',
        aliases: (entry.aliases || []).join(', '),
        description: entry.description || '',
        tags: (entry.tags || []).join(', '),
        attributes: entry.attributes || {}
      });
    } else {
      setFormData({ name: '', aliases: '', description: '', tags: '', attributes: {} });
    }
  }, [entry, isOpen]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const data = {
      category_id: categoryId,
      name: formData.name,
      aliases: formData.aliases ? formData.aliases.split(',').map(s => s.trim()).filter(Boolean) : [],
      description: formData.description,
      tags: formData.tags ? formData.tags.split(',').map(s => s.trim()).filter(Boolean) : [],
      attributes: formData.attributes
    };

    if (entry) {
      await onSave(entry.id, data);
    } else {
      await onSave(null, data);
    }
    onClose();
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={entry ? '编辑条目' : '新建条目'} maxWidth="max-w-2xl">
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">名称 *</label>
          <div className="flex gap-2">
            <input
              type="text"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              className="flex-1 px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
              required
            />
            {onGenerate && (
              <button
                type="button"
                onClick={() => onGenerate(formData.description, (content) => setFormData({ ...formData, name: content }))}
                disabled={isGenerating || !formData.description}
                className="px-3 py-2 bg-indigo-50 text-indigo-600 rounded-md hover:bg-indigo-100 disabled:opacity-50 border border-indigo-200 flex items-center gap-1"
              >
                {isGenerating ? (
                  <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-indigo-600" />
                ) : (
                  <Sparkles className="w-4 h-4" />
                )}
                AI
              </button>
            )}
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">别名（逗号分隔）</label>
          <input
            type="text"
            value={formData.aliases}
            onChange={(e) => setFormData({ ...formData, aliases: e.target.value })}
            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
            placeholder="例如：别名1, 别名2"
          />
        </div>

        <div>
          <div className="flex items-center justify-between mb-1">
            <label className="block text-sm font-medium text-gray-700">描述 (支持 Markdown)</label>
            <div className="flex bg-gray-100 rounded-lg p-0.5">
              <button
                type="button"
                onClick={() => setActiveTab('write')}
                className={`px-3 py-1 text-xs rounded-md transition-colors ${activeTab === 'write' ? 'bg-white shadow-sm text-indigo-600 font-medium' : 'text-gray-500 hover:text-gray-700'}`}
              >
                编辑
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('preview')}
                className={`px-3 py-1 text-xs rounded-md transition-colors ${activeTab === 'preview' ? 'bg-white shadow-sm text-indigo-600 font-medium' : 'text-gray-500 hover:text-gray-700'}`}
              >
                预览
              </button>
            </div>
          </div>
          {activeTab === 'write' ? (
            <textarea
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              rows={8}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
              placeholder="支持 Markdown 语法，如表格、列表等..."
            />
          ) : (
            <div className="w-full px-4 py-3 border border-gray-200 rounded-md bg-gray-50 min-h-[13.5rem] overflow-y-auto">
              {formData.description ? (
                <ReactMarkdown 
                  remarkPlugins={[remarkGfm]}
                  components={MarkdownComponents}
                >
                  {formData.description}
                </ReactMarkdown>
              ) : (
                <span className="text-gray-400 italic">暂无内容，请切换到“编辑”标签输入</span>
              )}
            </div>
          )}
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">标签（逗号分隔）</label>
          <input
            type="text"
            value={formData.tags}
            onChange={(e) => setFormData({ ...formData, tags: e.target.value })}
            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
            placeholder="例如：魔法, 古老, 神秘"
          />
        </div>

        <div className="flex justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 text-gray-700 bg-gray-100 rounded-md hover:bg-gray-200"
          >
            取消
          </button>
          <button
            type="submit"
            className="px-4 py-2 text-white bg-indigo-600 rounded-md hover:bg-indigo-700"
          >
            {entry ? '保存' : '创建'}
          </button>
        </div>
      </form>
    </Modal>
  );
};

// 关联关系模态框
const RelationModal = ({ isOpen, onClose, sourceEntry, entries, relation, onSave, onDelete }) => {
  const [formData, setFormData] = useState({
    target_id: '',
    relation_type: '',
    description: ''
  });

  useEffect(() => {
    if (relation) {
      setFormData({
        target_id: relation.target_id,
        relation_type: relation.relation_type || '',
        description: relation.description || ''
      });
    } else {
      setFormData({ target_id: '', relation_type: '', description: '' });
    }
  }, [relation, isOpen]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    await onSave({
      source_id: sourceEntry.id,
      target_id: formData.target_id,
      relation_type: formData.relation_type,
      description: formData.description
    });
    onClose();
  };

  // 过滤掉当前条目
  const availableEntries = entries.filter(e => e.id !== sourceEntry?.id);

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="添加关联关系" maxWidth="max-w-md">
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">源条目</label>
          <input
            type="text"
            value={sourceEntry?.name || ''}
            className="w-full px-3 py-2 border border-gray-300 rounded-md bg-gray-50"
            disabled
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">目标条目 *</label>
          <select
            value={formData.target_id}
            onChange={(e) => setFormData({ ...formData, target_id: e.target.value })}
            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
            required
          >
            <option value="">选择条目...</option>
            {availableEntries.map(entry => (
              <option key={entry.id} value={entry.id}>{entry.name}</option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">关系类型</label>
          <input
            type="text"
            value={formData.relation_type}
            onChange={(e) => setFormData({ ...formData, relation_type: e.target.value })}
            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
            placeholder="例如：敌对、同盟、从属"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">关系描述</label>
          <textarea
            value={formData.description}
            onChange={(e) => setFormData({ ...formData, description: e.target.value })}
            rows={2}
            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        <div className="flex justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 text-gray-700 bg-gray-100 rounded-md hover:bg-gray-200"
          >
            取消
          </button>
          <button
            type="submit"
            className="px-4 py-2 text-white bg-indigo-600 rounded-md hover:bg-indigo-700"
          >
            保存
          </button>
        </div>
      </form>
    </Modal>
  );
};

// 主视图组件
export const WorldbuildingView = ({ selectedNovel, novels, setSelectedNovel }) => {
  const [viewMode, setViewMode] = useState('list'); // 'list' or 'map'
  const [categories, setCategories] = useState([]);
  const [entries, setEntries] = useState([]);
  const [relations, setRelations] = useState([]);
  const [selectedCategoryId, setSelectedCategoryId] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');

  // 模态框状态
  const [isEntryModalOpen, setIsEntryModalOpen] = useState(false);
  const [isCategoryModalOpen, setIsCategoryModalOpen] = useState(false);
  const [isRelationModalOpen, setIsRelationModalOpen] = useState(false);
  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  const [isPreviewModalOpen, setIsPreviewModalOpen] = useState(false);

  const [editingEntry, setEditingEntry] = useState(null);
  const [previewEntry, setPreviewEntry] = useState(null);
  const [editingCategory, setEditingCategory] = useState(null);
  const [deletingItem, setDeletingItem] = useState(null);
  const [relationSource, setRelationSource] = useState(null);
  const [categoryError, setCategoryError] = useState('');

  // 加载数据
  useEffect(() => {
    if (selectedNovel) {
      loadCategories();
      loadRelations();
    } else {
      setCategories([]);
      setEntries([]);
      setRelations([]);
    }
  }, [selectedNovel]);

  useEffect(() => {
    if (selectedCategoryId) {
      loadEntries(selectedCategoryId);
    } else {
      setEntries([]);
    }
  }, [selectedCategoryId]);

  const loadCategories = async () => {
    try {
      const res = await worldApi.getCategories(selectedNovel.id);
      setCategories(res.data);
      // 如果没有分类，提示初始化
      if (res.data.length === 0) {
        // 自动初始化预设分类
        const initRes = await worldApi.initPresetCategories(selectedNovel.id);
        setCategories(initRes.data);
        if (initRes.data.length > 0) {
          setSelectedCategoryId(initRes.data[0].id);
        }
      } else if (!selectedCategoryId) {
        setSelectedCategoryId(res.data[0]?.id);
      }
    } catch (error) {
      console.error('Failed to load categories:', error);
    }
  };

  const loadEntries = async (categoryId) => {
    try {
      const res = await worldApi.getEntriesByCategory(categoryId);
      setEntries(res.data);
    } catch (error) {
      console.error('Failed to load entries:', error);
    }
  };

  const loadRelations = async () => {
    try {
      const res = await worldApi.getRelations(selectedNovel.id);
      setRelations(res.data);
    } catch (error) {
      console.error('Failed to load relations:', error);
    }
  };

  // 分类操作
  const handleAddCategory = () => {
    setEditingCategory(null);
    setIsCategoryModalOpen(true);
  };

  const handleEditCategory = (category) => {
    setEditingCategory(category);
    setIsCategoryModalOpen(true);
  };

  const handleDeleteCategory = (category) => {
    if (!category) return;
    setDeletingItem({ type: 'category', item: category });
    setIsDeleteModalOpen(true);
  };

  const handleSaveCategory = async (data) => {
    try {
      setCategoryError('');
      if (editingCategory) {
        await worldApi.updateCategory(editingCategory.id, data);
      } else {
        await worldApi.createCategory({ ...data, novel_id: selectedNovel.id });
      }
      loadCategories();
      setIsCategoryModalOpen(false);
    } catch (error) {
      setCategoryError(error?.response?.data?.detail || '分类保存失败，请稍后重试');
      console.error('Failed to save category:', error);
    }
  };

  // 条目操作
  const handlePreviewEntry = (entry) => {
    setPreviewEntry(entry);
    setIsPreviewModalOpen(true);
  };

  const handleAddEntry = () => {
    if (!selectedCategoryId) return;
    setEditingEntry(null);
    setIsEntryModalOpen(true);
  };

  const handleEditEntry = (entry) => {
    setEditingEntry(entry);
    setIsEntryModalOpen(true);
  };

  const handleDeleteEntry = (entry) => {
    setDeletingItem({ type: 'entry', item: entry });
    setIsDeleteModalOpen(true);
  };

  const handleSaveEntry = async (entryId, data) => {
    try {
      if (entryId) {
        await worldApi.updateEntry(entryId, data);
      } else {
        await worldApi.createEntry(data);
      }
      loadEntries(selectedCategoryId);
      loadCategories(); // 更新计数
    } catch (error) {
      console.error('Failed to save entry:', error);
    }
  };

  // 关联操作
  const handleAddRelation = (entry) => {
    setRelationSource(entry);
    setIsRelationModalOpen(true);
  };

  const handleSaveRelation = async (data) => {
    try {
      await worldApi.createRelation({ ...data, novel_id: selectedNovel.id });
      loadRelations();
    } catch (error) {
      console.error('Failed to save relation:', error);
    }
  };

  // 删除确认
  const handleConfirmDelete = async () => {
    try {
      if (deletingItem.type === 'category') {
        await worldApi.deleteCategory(deletingItem.item.id);
        loadCategories();
        setSelectedCategoryId(null);
      } else if (deletingItem.type === 'entry') {
        await worldApi.deleteEntry(deletingItem.item.id);
        loadEntries(selectedCategoryId);
        loadCategories();
      }
      setIsDeleteModalOpen(false);
      setDeletingItem(null);
    } catch (error) {
      console.error('Failed to delete:', error);
    }
  };

  const selectedCategory = categories.find((item) => item.id === selectedCategoryId) || null;

  // 搜索
  const handleSearch = async (e) => {
    e.preventDefault();
    if (!searchQuery.trim()) {
      if (selectedCategoryId) loadEntries(selectedCategoryId);
      return;
    }
    try {
      const res = await worldApi.searchEntries(selectedNovel.id, searchQuery);
      setEntries(res.data);
    } catch (error) {
      console.error('Failed to search:', error);
    }
  };

  // 分类模态框的简单表单
  const CategoryFormModal = () => {
    const [name, setName] = useState(editingCategory?.name || '');
    const [localError, setLocalError] = useState('');

    useEffect(() => {
      setName(editingCategory?.name || '');
      setLocalError('');
      setCategoryError('');
    }, [editingCategory, isCategoryModalOpen]);

    const handleSubmit = async (e) => {
      e.preventDefault();
      const normalized = canonicalizeCategoryName(name);
      if (!normalized) {
        setLocalError('分类名称不能为空');
        return;
      }

      const duplicated = categories.some((item) => {
        if (editingCategory && item.id === editingCategory.id) {
          return false;
        }
        return normalizeCategoryKey(canonicalizeCategoryName(item.name)) === normalizeCategoryKey(normalized);
      });
      if (duplicated) {
        setLocalError(`分类“${normalized}”已存在，分类项必须唯一`);
        return;
      }

      setLocalError('');
      await handleSaveCategory({ name });
    };

    return (
      <Modal isOpen={isCategoryModalOpen} onClose={() => setIsCategoryModalOpen(false)} title={editingCategory ? '编辑分类' : '新建分类'}>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">分类名称</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
              required
            />
            {(localError || categoryError) && (
              <p className="mt-2 text-sm text-red-600">{localError || categoryError}</p>
            )}
          </div>
          <div className="flex justify-end gap-3">
            <button
              type="button"
              onClick={() => setIsCategoryModalOpen(false)}
              className="px-4 py-2 text-gray-700 bg-gray-100 rounded-md hover:bg-gray-200"
            >
              取消
            </button>
            <button
              type="submit"
              className="px-4 py-2 text-white bg-indigo-600 rounded-md hover:bg-indigo-700"
            >
              保存
            </button>
          </div>
        </form>
      </Modal>
    );
  };

  // 获取所有条目（用于关联选择）
  const allEntries = categories.reduce((acc, cat) => {
    // 这里简化处理，实际应该获取所有条目
    return acc.concat(entries);
  }, []);

  return (
    <div className="h-full flex flex-col">
      {/* 头部 */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 bg-white shrink-0">
        <div className="flex items-center gap-4">
          <h2 className="text-2xl font-bold text-gray-800">
            世界观设定{selectedNovel ? ` - ${selectedNovel.title}` : ''}
          </h2>

          {/* 小说选择器 */}
          <div className="relative">
            {novels && novels.length > 0 && (
              <div className="relative inline-block text-left w-64">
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
            )}
          </div>
        </div>

        {/* 视图切换 */}
        <div className="flex items-center gap-3">
          <div className="flex bg-gray-100 rounded-lg p-1">
            <button
              onClick={() => setViewMode('list')}
              className={`p-2 rounded-md transition-all ${viewMode === 'list' ? 'bg-white shadow-sm text-indigo-600' : 'text-gray-500 hover:text-gray-700'}`}
              title="列表视图"
            >
              <LayoutGrid className="w-5 h-5" />
            </button>
            <button
              onClick={() => setViewMode('map')}
              className={`p-2 rounded-md transition-all ${viewMode === 'map' ? 'bg-white shadow-sm text-indigo-600' : 'text-gray-500 hover:text-gray-700'}`}
              title="地图视图"
            >
              <MapIcon className="w-5 h-5" />
            </button>
          </div>
        </div>
      </div>

      {/* 内容区域 */}
      {!selectedNovel ? (
        <div className="flex-1 flex items-center justify-center bg-gray-50">
          <div className="text-center">
            <BookOpen className="w-16 h-16 text-gray-300 mx-auto mb-4" />
            <p className="text-gray-500">请先选择一个小说</p>
          </div>
        </div>
      ) : viewMode === 'map' ? (
        /* 地图视图 */
        <div className="flex-1 bg-white">
          <WorldMap novelId={selectedNovel.id} className="h-full w-full" />
        </div>
      ) : (
        /* 列表视图 */
        <div className="flex-1 flex overflow-hidden">
          {/* 分类侧边栏 */}
          <CategorySidebar
            categories={categories}
            selectedCategoryId={selectedCategoryId}
            onSelect={setSelectedCategoryId}
            onAdd={handleAddCategory}
            onEdit={handleEditCategory}
            onDelete={handleDeleteCategory}
          />

          {/* 条目列表 */}
          <div className="flex-1 flex flex-col bg-gray-50">
            {/* 工具栏 */}
            <div className="flex items-center justify-between p-4 bg-white border-b border-gray-200">
              <form onSubmit={handleSearch} className="flex items-center gap-2">
                <div className="relative">
                  <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="搜索条目..."
                    className="pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 w-64"
                  />
                </div>
                <button type="submit" className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200">
                  搜索
                </button>
              </form>

              <button
                onClick={handleAddEntry}
                disabled={!selectedCategoryId}
                className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-colors ${
                  selectedCategoryId
                    ? 'bg-indigo-600 text-white hover:bg-indigo-700'
                    : 'bg-gray-300 text-gray-500 cursor-not-allowed'
                }`}
              >
                <Plus className="w-4 h-4" />
                新建条目
              </button>
              <button
                onClick={() => handleDeleteCategory(selectedCategory)}
                disabled={!selectedCategory}
                className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-colors ${
                  selectedCategory
                    ? 'bg-red-600 text-white hover:bg-red-700'
                    : 'bg-gray-300 text-gray-500 cursor-not-allowed'
                }`}
              >
                <Trash2 className="w-4 h-4" />
                删除分类
              </button>
            </div>

            {/* 条目网格 */}
            <div className="flex-1 overflow-y-auto p-4">
              {entries.length > 0 ? (
                <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
                  {entries.map(entry => (
                    <EntryCard
                      key={entry.id}
                      entry={entry}
                      onClick={() => handlePreviewEntry(entry)}
                      onPreview={handlePreviewEntry}
                      onEdit={handleEditEntry}
                      onDelete={handleDeleteEntry}
                      onAddRelation={handleAddRelation}
                    />
                  ))}
                </div>
              ) : (
                <div className="h-full flex items-center justify-center">
                  <div className="text-center">
                    <BookOpen className="w-12 h-12 text-gray-300 mx-auto mb-4" />
                    <p className="text-gray-500">
                      {selectedCategoryId ? '暂无条目，点击右上角创建' : '请选择左侧分类'}
                    </p>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* 模态框 */}
      <CategoryFormModal />

      <EntryPreviewModal
        isOpen={isPreviewModalOpen}
        onClose={() => setIsPreviewModalOpen(false)}
        entry={previewEntry}
        onEdit={handleEditEntry}
      />

      <EntryModal
        isOpen={isEntryModalOpen}
        onClose={() => setIsEntryModalOpen(false)}
        entry={editingEntry}
        categoryId={selectedCategoryId}
        onSave={handleSaveEntry}
      />

      <RelationModal
        isOpen={isRelationModalOpen}
        onClose={() => setIsRelationModalOpen(false)}
        sourceEntry={relationSource}
        entries={allEntries}
        onSave={handleSaveRelation}
      />

      <ConfirmModal
        isOpen={isDeleteModalOpen}
        onClose={() => { setIsDeleteModalOpen(false); setDeletingItem(null); }}
        onConfirm={handleConfirmDelete}
        title={`删除${deletingItem?.type === 'category' ? '分类' : '条目'}`}
        message={`确定要删除 "${deletingItem?.item?.name}" 吗？${deletingItem?.type === 'category' ? '该分类下的所有条目也会被删除。' : ''}`}
        isDangerous={true}
        confirmText="删除"
      />
    </div>
  );
};
