import React, { useState, useEffect } from 'react';
import { Plus, Edit2, Trash2, CheckCircle, XCircle, Users } from 'lucide-react';
import { Modal } from '../../components/Modal';
import { ConfirmModal } from '../../components/ConfirmModal';
import api, { adminUserApi } from '../../lib/api';
import { useAuth } from '../../contexts/AuthContext';
import { useToast } from '../../components/Toast';

export const ModelManagement = () => {
  const [models, setModels] = useState([]);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [deleteId, setDeleteId] = useState(null);
  const [editingModel, setEditingModel] = useState(null);
  const [warningMessage, setWarningMessage] = useState(null);
  
  // Assign feature states
  const [assignModalOpen, setAssignModalOpen] = useState(false);
  const [assignModel, setAssignModel] = useState(null);
  const [userList, setUserList] = useState([]);
  const [selectedUserId, setSelectedUserId] = useState('');
  
  const { user: currentUser } = useAuth();
  const { addToast } = useToast();

  const [formData, setFormData] = useState({
    name: '',
    alias: '',
    base_url: '',
    api_key: '',
    temperature: 0.7,
    top_p: 1.0,
    max_tokens: '',
    enable_thinking: false,
    category: 'text',
    is_active: false
  });

  const isAdmin = currentUser?.is_superuser || currentUser?.is_staff;

  useEffect(() => {
    fetchModels();
  }, []);

  const fetchModels = async () => {
    try {
      const response = await api.get('/admin/models');
      setModels(response.data);
    } catch (error) {
      console.error('Failed to fetch models:', error);
    }
  };

  const fetchUsers = async () => {
    try {
      const response = await adminUserApi.getAll();
      setUserList(response.data);
    } catch (error) {
      console.error('Failed to fetch users:', error);
      addToast('获取用户列表失败', 'error');
    }
  };

  const openAssignModal = async (model) => {
    setAssignModel(model);
    setSelectedUserId('');
    setAssignModalOpen(true);
    if (userList.length === 0) {
      await fetchUsers();
    }
  };

  const handleAssign = async (e) => {
    e.preventDefault();
    if (!selectedUserId || !assignModel) return;

    try {
      await api.post(`/admin/models/${assignModel.id}/assign`, {
        target_user_id: selectedUserId
      });
      addToast('模型分配成功', 'success');
      setAssignModalOpen(false);
      setAssignModel(null);
    } catch (error) {
      console.error('Failed to assign model:', error);
      addToast(error.response?.data?.detail || '模型分配失败', 'error');
    }
  };

  const confirmDelete = async () => {
    if (!deleteId) return;
    try {
      await api.delete(`/admin/models/${deleteId}`);
      fetchModels();
      setDeleteId(null);
      addToast('删除模型配置成功', 'success');
    } catch (error) {
      console.error('Failed to delete model:', error);
      if (error.response && error.response.status === 400) {
        setWarningMessage(error.response.data.detail);
      } else {
        addToast('删除模型配置失败', 'error');
      }
    }
  };

  const handleToggleActive = async (model) => {
    try {
      await api.put(`/admin/models/${model.id}`, {
        ...model,
        is_active: !model.is_active
      });
      fetchModels();
      addToast('更新模型状态成功', 'success');
    } catch (error) {
      console.error('Failed to update model status:', error);
      if (error.response && error.response.status === 400) {
        setWarningMessage(error.response.data.detail);
      } else {
        addToast('更新模型状态失败', 'error');
      }
    }
  };

  const openEditModal = (model) => {
    setEditingModel(model);
    setFormData({
      name: model.name,
      alias: model.alias || '',
      base_url: model.base_url || '',
      api_key: '', // Do not fill API key for security
      temperature: model.temperature,
      top_p: model.top_p,
      max_tokens: model.max_tokens ?? '',
      enable_thinking: !!model.enable_thinking,
      category: model.category || 'text',
      is_active: model.is_active
    });
    setIsModalOpen(true);
  };

  const openCreateModal = () => {
    setEditingModel(null);
    setFormData({
      name: '',
      alias: '',
      base_url: '',
      api_key: '',
      temperature: 0.7,
      top_p: 1.0,
      max_tokens: '',
      enable_thinking: false,
      category: 'text',
      is_active: false
    });
    setIsModalOpen(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        ...formData,
        temperature: Number(formData.temperature),
        top_p: Number(formData.top_p),
        max_tokens: formData.max_tokens === '' || formData.max_tokens === null
          ? null
          : Number(formData.max_tokens),
        enable_thinking: !!formData.enable_thinking,
      };
      if (editingModel && !payload.api_key) {
        delete payload.api_key; 
      }

      if (editingModel) {
        await api.put(`/admin/models/${editingModel.id}`, payload);
        addToast('更新模型配置成功', 'success');
      } else {
        await api.post('/admin/models', payload);
        addToast('添加模型配置成功', 'success');
      }
      
      setIsModalOpen(false);
      fetchModels();
    } catch (error) {
      console.error('Failed to save model:', error);
      if (error.response && error.response.status === 400) {
        setIsModalOpen(false);
        setWarningMessage(error.response.data.detail);
      } else {
        addToast('保存模型配置失败', 'error');
      }
    }
  };

  const textModels = models.filter(m => m.category === 'text' || !m.category);
  const imageModels = models.filter(m => m.category === 'image');

  const renderModelCard = (model) => (
    <div key={model.id} className={`bg-white rounded-lg border p-4 shadow-sm relative transition-all ${model.is_active ? 'border-brand-500 ring-1 ring-brand-500' : 'border-gray-200'}`}>
        <div className="flex justify-between items-start mb-2">
        <div>
            <h4 className="font-bold text-gray-800">{model.alias || model.name}</h4>
            {model.alias && <span className="text-xs text-gray-500 bg-gray-100 px-2 py-0.5 rounded">{model.name}</span>}
        </div>
        <div className="flex gap-2">
            {isAdmin && (
              <button onClick={() => openAssignModal(model)} className="text-gray-400 hover:text-indigo-600" title="分配给用户">
                <Users className="w-4 h-4" />
              </button>
            )}
            <button onClick={() => openEditModal(model)} className="text-gray-400 hover:text-brand-600" title="编辑">
              <Edit2 className="w-4 h-4" />
            </button>
            <button onClick={() => setDeleteId(model.id)} className="text-gray-400 hover:text-red-600" title="删除">
              <Trash2 className="w-4 h-4" />
            </button>
        </div>
        </div>
        {model.base_url && (
        <p className="text-sm text-gray-600 mb-1 truncate" title={model.base_url}>
            URL: {model.base_url}
        </p>
        )}
        <div className="text-xs text-gray-500 mb-2">
        <span className="mr-2">Temp: {model.temperature}</span>
        <span>Top P: {model.top_p}</span>
        </div>
        <div className="text-xs text-gray-500 mb-2">
          <span className="mr-2">Max Tokens: {model.max_tokens ?? '默认'}</span>
          {(model.category === 'text' || !model.category) && (
            <span>深度思考: {model.enable_thinking ? '开启' : '关闭'}</span>
          )}
        </div>
        <div className="flex items-center gap-2 mt-2">
        <button
            onClick={() => handleToggleActive(model)}
            className={`flex items-center gap-1 text-xs px-2 py-1 rounded transition-colors ${
            model.is_active 
                ? 'text-green-700 bg-green-50 hover:bg-green-100 font-medium' 
                : 'text-gray-500 bg-gray-50 hover:bg-gray-100'
            }`}
        >
            {model.is_active ? (
            <>
                <CheckCircle className="w-3 h-3" /> 已启用
            </>
            ) : (
            <>
                <XCircle className="w-3 h-3" /> 点击启用
            </>
            )}
        </button>
        </div>
    </div>
  );

  return (
    <div>
      <div className="flex justify-between items-center mb-4">
        <h3 className="text-lg font-semibold text-gray-700">AI 模型配置</h3>
        <button
          onClick={openCreateModal}
          className="flex items-center gap-2 px-3 py-2 bg-brand-600 text-white rounded hover:bg-brand-700"
        >
          <Plus className="w-4 h-4" />
          添加模型
        </button>
      </div>

      <div className="mb-8">
        <h4 className="text-md font-medium text-gray-600 mb-3 flex items-center gap-2">
            <span>📝 文本生成模型 (Text Generation)</span>
            <span className="text-xs bg-gray-100 px-2 py-0.5 rounded text-gray-500">
                当前启用: {textModels.find(m => m.is_active)?.alias || '无'}
            </span>
        </h4>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {textModels.map(renderModelCard)}
            {textModels.length === 0 && (
            <div className="col-span-full py-6 text-center text-gray-400 bg-gray-50 rounded-lg border border-dashed border-gray-300">
                暂无文本模型
            </div>
            )}
        </div>
      </div>

      <div>
        <h4 className="text-md font-medium text-gray-600 mb-3 flex items-center gap-2">
            <span>🎨 图像生成模型 (Image Generation)</span>
            <span className="text-xs bg-gray-100 px-2 py-0.5 rounded text-gray-500">
                当前启用: {imageModels.find(m => m.is_active)?.alias || '无'}
            </span>
        </h4>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {imageModels.map(renderModelCard)}
            {imageModels.length === 0 && (
            <div className="col-span-full py-6 text-center text-gray-400 bg-gray-50 rounded-lg border border-dashed border-gray-300">
                暂无图像模型
            </div>
            )}
        </div>
      </div>

      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title={editingModel ? "编辑模型配置" : "添加模型配置"}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">模型类别</label>
            <select
              value={formData.category}
              onChange={(e) => {
                const nextCategory = e.target.value;
                setFormData({
                  ...formData,
                  category: nextCategory,
                  enable_thinking: nextCategory === 'image' ? false : formData.enable_thinking,
                });
              }}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white"
            >
              <option value="text">文本生成 (Text Generation)</option>
              <option value="image">图像生成 (Image Generation)</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">模型名称 (后端调用参数)</label>
            <input
              type="text"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500"
              placeholder="e.g. gpt-4-turbo"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">模型别名 (前端显示名称)</label>
            <input
              type="text"
              value={formData.alias}
              onChange={(e) => setFormData({ ...formData, alias: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500"
              placeholder="e.g. 写作助手"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Base URL (可选)</label>
            <input
              type="text"
              value={formData.base_url}
              onChange={(e) => setFormData({ ...formData, base_url: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500"
              placeholder="https://api.openai.com/v1"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">API Key {editingModel && '(留空保持不变)'}</label>
            <input
              type="password"
              value={formData.api_key}
              onChange={(e) => setFormData({ ...formData, api_key: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500"
              required={!editingModel}
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Temperature</label>
              <input
                type="number"
                step="0.1"
                min="0"
                max="2"
                value={formData.temperature}
                onChange={(e) => setFormData({ ...formData, temperature: parseFloat(e.target.value) })}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Top P</label>
              <input
                type="number"
                step="0.1"
                min="0"
                max="1"
                value={formData.top_p}
                onChange={(e) => setFormData({ ...formData, top_p: parseFloat(e.target.value) })}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Max Tokens (可选)</label>
              <input
                type="number"
                min="1"
                value={formData.max_tokens}
                onChange={(e) => setFormData({ ...formData, max_tokens: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500"
                placeholder="留空使用模型默认值"
              />
            </div>
            <div className="flex items-end">
              <label className="flex items-center gap-2 text-sm text-gray-700">
                <input
                  type="checkbox"
                  checked={formData.enable_thinking}
                  disabled={formData.category === 'image'}
                  onChange={(e) => setFormData({ ...formData, enable_thinking: e.target.checked })}
                  className="rounded text-brand-600 focus:ring-brand-500 disabled:opacity-40"
                />
                启用深度思考（仅文本模型）
              </label>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="checkbox"
              id="is_active"
              checked={formData.is_active}
              onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
              className="rounded text-brand-600 focus:ring-brand-500"
            />
            <label htmlFor="is_active" className="text-sm text-gray-700">启用此模型</label>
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
              {editingModel ? '更新' : '保存'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Assign Modal */}
      <Modal
        isOpen={assignModalOpen}
        onClose={() => setAssignModalOpen(false)}
        title="分配模型给用户"
      >
        <form onSubmit={handleAssign} className="space-y-4">
          <div className="p-3 bg-blue-50 text-blue-800 rounded-md text-sm mb-4">
            正在分配模型: <strong>{assignModel?.alias || assignModel?.name}</strong>
            <br/>
            这将为目标用户创建一个新的模型配置副本。
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">选择用户</label>
            <select
              value={selectedUserId}
              onChange={(e) => setSelectedUserId(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white"
              required
            >
              <option value="">-- 请选择用户 --</option>
              {userList.map(u => (
                <option key={u.id} value={u.id}>
                  {u.username} {u.is_superuser ? '(超级管理员)' : ''}
                </option>
              ))}
            </select>
          </div>
          <div className="flex justify-end gap-3 mt-6">
            <button
              type="button"
              onClick={() => setAssignModalOpen(false)}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 rounded-md hover:bg-gray-200"
            >
              取消
            </button>
            <button
              type="submit"
              disabled={!selectedUserId}
              className="px-4 py-2 text-sm font-medium text-white bg-brand-600 rounded-md hover:bg-brand-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              确认分配
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmModal
        isOpen={!!deleteId}
        onClose={() => setDeleteId(null)}
        onConfirm={confirmDelete}
        title="删除模型配置"
        message="确定要删除这个模型配置吗？此操作无法撤销。"
        isDangerous={true}
        confirmText="删除"
      />

      <ConfirmModal
        isOpen={!!warningMessage}
        onClose={() => setWarningMessage(null)}
        onConfirm={() => setWarningMessage(null)}
        title="操作受限"
        message={warningMessage}
        confirmText="知道了"
        cancelText="关闭"
        isDangerous={false}
      />
    </div>
  );
};
