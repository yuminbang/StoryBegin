import React, { useState, useEffect } from 'react';
import { Tag, Trash2, Plus, Edit2 } from 'lucide-react';
import { Modal } from '../../components/Modal';
import { ConfirmModal } from '../../components/ConfirmModal';
import api from '../../lib/api';

const getColorClasses = (color) => {
  const colorMap = {
    blue: 'bg-blue-500',
    green: 'bg-green-500',
    red: 'bg-red-500',
    yellow: 'bg-yellow-500',
    purple: 'bg-purple-500',
    pink: 'bg-pink-500',
    brand: 'bg-brand-500',
    gray: 'bg-gray-500'
  };
  return colorMap[color] || 'bg-gray-500';
};

export const TagManagement = ({ tagType = 'novel', setTagType }) => {
  const [tags, setTags] = useState([]);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [deleteId, setDeleteId] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [formData, setFormData] = useState({ name: '', color: 'blue' });

  const colors = ['blue', 'green', 'red', 'yellow', 'purple', 'pink', 'brand', 'gray'];

  useEffect(() => {
    fetchTags();
  }, [tagType]);

  const fetchTags = async () => {
    try {
      const response = await api.get('/admin/tags', { params: { type: tagType } });
      setTags(response.data);
    } catch (error) {
      console.error('Failed to fetch tags:', error);
    }
  };

  const confirmDelete = async () => {
    if (!deleteId) return;
    try {
      await api.delete(`/admin/tags/${deleteId}`);
      fetchTags();
      setDeleteId(null);
    } catch (error) {
      console.error('Failed to delete tag:', error);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      if (editingId) {
        await api.put(`/admin/tags/${editingId}`, { ...formData, type: tagType });
      } else {
        await api.post('/admin/tags', { ...formData, type: tagType });
      }
      setIsModalOpen(false);
      setFormData({ name: '', color: 'blue' });
      setEditingId(null);
      fetchTags();
    } catch (error) {
      console.error('Failed to save tag:', error);
    }
  };

  const handleEdit = (tag) => {
    setEditingId(tag.id);
    setFormData({ name: tag.name, color: tag.color });
    setIsModalOpen(true);
  };

  const openCreateModal = () => {
    setEditingId(null);
    setFormData({ name: '', color: 'blue' });
    setIsModalOpen(true);
  };

  return (
    <div>
      <div className="flex justify-between items-center mb-4">
        <div className="flex items-center gap-4">
            <h3 className="text-lg font-semibold text-gray-700">标签管理</h3>
            <div className="flex bg-gray-100 rounded-lg p-1 text-xs font-medium">
                <button 
                    onClick={() => setTagType && setTagType('novel')}
                    className={`px-3 py-1 rounded-md transition-colors ${tagType === 'novel' ? 'bg-white text-brand-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                >
                    小说标签
                </button>
                <button 
                    onClick={() => setTagType && setTagType('material')}
                    className={`px-3 py-1 rounded-md transition-colors ${tagType === 'material' ? 'bg-white text-brand-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                >
                    素材标签
                </button>
                <button 
                    onClick={() => setTagType && setTagType('technique')}
                    className={`px-3 py-1 rounded-md transition-colors ${tagType === 'technique' ? 'bg-white text-brand-600 shadow-sm' : 'text-gray-500 hover:text-gray-700'}`}
                >
                    技巧标签
                </button>
            </div>
        </div>
        <button
          onClick={openCreateModal}
          className="flex items-center gap-2 px-3 py-2 bg-brand-600 text-white rounded hover:bg-brand-700"
        >
          <Plus className="w-4 h-4" />
          添加标签
        </button>
      </div>

      <div className="bg-white rounded-lg border border-gray-200 overflow-hidden">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">名称</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">颜色</th>
              <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">操作</th>
            </tr>
          </thead>
          <tbody className="bg-white divide-y divide-gray-200">
            {tags.map((tag) => (
              <tr key={tag.id}>
                <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">{tag.name}</td>
                <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                  <span className={`inline-block w-4 h-4 rounded-full ${getColorClasses(tag.color)}`}></span>
                  <span className="ml-2 capitalize">{tag.color}</span>
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-right text-sm font-medium">
                  <button onClick={() => handleEdit(tag)} className="text-brand-600 hover:text-brand-900 mr-4">
                    <Edit2 className="w-4 h-4" />
                  </button>
                  <button onClick={() => setDeleteId(tag.id)} className="text-red-600 hover:text-red-900">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </td>
              </tr>
            ))}
            {tags.length === 0 && (
              <tr>
                <td colSpan="3" className="px-6 py-8 text-center text-gray-500">
                  暂无标签
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title={editingId ? "编辑标签" : "添加标签"}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">标签名称</label>
            <input
              type="text"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">颜色标记</label>
            <div className="flex gap-2 flex-wrap">
              {colors.map((color) => (
                <button
                  key={color}
                  type="button"
                  onClick={() => setFormData({ ...formData, color })}
                  className={`w-8 h-8 rounded-full ${getColorClasses(color)} transition-transform ${
                    formData.color === color ? 'ring-2 ring-offset-2 ring-brand-500 scale-110' : ''
                  }`}
                />
              ))}
            </div>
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
              保存
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmModal
        isOpen={!!deleteId}
        onClose={() => setDeleteId(null)}
        onConfirm={confirmDelete}
        title="删除标签"
        message="确定要删除这个标签吗？此操作无法撤销。"
        isDangerous={true}
        confirmText="删除"
      />
    </div>
  );
};
