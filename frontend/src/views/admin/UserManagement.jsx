import React, { useState, useEffect } from 'react';
import { adminUserApi } from '../../lib/api';
import { Plus, Edit2, Trash2, Search, RefreshCw, Shield } from 'lucide-react';
import { Modal } from '../../components/Modal';
import { ConfirmModal } from '../../components/ConfirmModal';
import { useToast } from '../../components/Toast';
import { useAuth } from '../../contexts/AuthContext';

export const UserManagement = () => {
    const [users, setUsers] = useState([]);
    const [loading, setLoading] = useState(true);
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [deleteId, setDeleteId] = useState(null);
    const [editUser, setEditUser] = useState(null);
    const [formData, setFormData] = useState({ username: '', password: '', license_key: '', is_staff: false });
    const { addToast } = useToast();
    const { user: currentUser } = useAuth();

    useEffect(() => {
        fetchUsers();
    }, []);

    const fetchUsers = async () => {
        try {
            const response = await adminUserApi.getAll();
            setUsers(response.data);
        } catch (error) {
            console.error(error);
            addToast('获取用户列表失败', 'error');
        } finally {
            setLoading(false);
        }
    };

    const handleDelete = async () => {
        try {
            await adminUserApi.delete(deleteId);
            addToast('删除用户成功', 'success');
            fetchUsers();
            setDeleteId(null);
        } catch (error) {
            addToast('删除用户失败', 'error');
        }
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        try {
            if (editUser) {
                // Edit mode (Update)
                // For now only password reset is supported in UI, but API supports more.
                // If password field is empty, don't send it? But required in form?
                // We'll make it optional for edit.
                const updateData = {};
                if (formData.password) updateData.password = formData.password;
                if (currentUser.is_superuser && formData.is_staff !== editUser.is_staff) updateData.is_staff = formData.is_staff;
                
                await adminUserApi.update(editUser.id, updateData);
                addToast('更新用户成功', 'success');
            } else {
                // Create mode
                await adminUserApi.create(formData);
                addToast('创建用户成功', 'success');
            }
            setIsModalOpen(false);
            setEditUser(null);
            setFormData({ username: '', password: '', license_key: '', is_staff: false });
            fetchUsers();
        } catch (error) {
            addToast(error.response?.data?.detail || '操作失败', 'error');
        }
    };

    const openCreateModal = () => {
        setEditUser(null);
        setFormData({ username: '', password: '', license_key: '', is_staff: false });
        setIsModalOpen(true);
    };

    const openEditModal = (user) => {
        setEditUser(user);
        setFormData({ 
            username: user.username, 
            password: '', // Password is not retrievable, user enters new one if resetting
            license_key: user.license_binding?.key || '', 
            is_staff: user.is_staff 
        });
        setIsModalOpen(true);
    };

    return (
        <div className="p-8 h-full flex flex-col">
            <h2 className="text-2xl font-bold text-gray-800 mb-6">用户管理</h2>
            
            <div className="flex justify-end mb-6">
                <button 
                    onClick={openCreateModal}
                    className="flex items-center gap-2 px-4 py-2 bg-brand-600 text-white rounded-lg hover:bg-brand-700 transition-colors shadow-sm"
                >
                    <Plus size={18} /> 创建用户
                </button>
            </div>

            <div className="bg-white rounded-xl shadow-card border border-literary-100 overflow-hidden flex-1 overflow-x-auto">
                <table className="min-w-full divide-y divide-gray-200">
                    <thead className="bg-gray-50">
                        <tr>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">用户名</th>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">状态</th>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">角色</th>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">License</th>
                            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">创建时间</th>
                            <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase">操作</th>
                        </tr>
                    </thead>
                    <tbody className="bg-white divide-y divide-gray-200">
                        {users.map(user => (
                            <tr key={user.id} className="hover:bg-gray-50 transition-colors">
                                <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">{user.username}</td>
                                <td className="px-6 py-4 whitespace-nowrap">
                                    <span className={`px-2 inline-flex text-xs leading-5 font-semibold rounded-full ${user.is_active ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}`}>
                                        {user.is_active ? '激活' : '禁用'}
                                    </span>
                                </td>
                                <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                                    {user.is_superuser ? 
                                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-purple-100 text-purple-800"><Shield size={12} /> 超级管理员</span> : 
                                        (user.is_staff ? 
                                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-blue-100 text-blue-800"><Shield size={12} /> 管理员</span> : 
                                            <span className="text-gray-500">普通用户</span>
                                        )
                                    }
                                </td>
                                <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500 font-mono">
                                    {user.license_binding ? user.license_binding.key : '-'}
                                </td>
                                <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{new Date(user.created_at).toLocaleString()}</td>
                                <td className="px-6 py-4 whitespace-nowrap text-right text-sm font-medium">
                                    {(!user.is_superuser || currentUser.is_superuser) && (
                                        <>
                                            <button onClick={() => openEditModal(user)} className="text-brand-600 hover:text-brand-900 mr-4 transition-colors">
                                                <Edit2 size={18} />
                                            </button>
                                            <button onClick={() => setDeleteId(user.id)} className="text-red-600 hover:text-red-900 transition-colors">
                                                <Trash2 size={18} />
                                            </button>
                                        </>
                                    )}
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>

            <Modal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} title={editUser ? "编辑用户" : "创建用户"}>
                <form onSubmit={handleSubmit} className="space-y-4">
                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">用户名</label>
                        <input type="text" value={formData.username} onChange={e => setFormData({...formData, username: e.target.value})} className="w-full border border-gray-300 p-2.5 rounded-lg focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500" required disabled={!!editUser} />
                    </div>
                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">{editUser ? "重置密码 (留空则不修改)" : "密码"}</label>
                        <input type="password" value={formData.password} onChange={e => setFormData({...formData, password: e.target.value})} className="w-full border border-gray-300 p-2.5 rounded-lg focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500" required={!editUser} />
                    </div>
                    
                    {currentUser?.is_superuser && (
                        <div className="flex items-center mb-4">
                            <input
                                id="is_staff"
                                type="checkbox"
                                checked={formData.is_staff}
                                onChange={(e) => setFormData({...formData, is_staff: e.target.checked})}
                                className="h-4 w-4 text-brand-600 focus:ring-brand-500 border-gray-300 rounded"
                            />
                            <label htmlFor="is_staff" className="ml-2 block text-sm text-gray-900">
                                设为管理员
                            </label>
                        </div>
                    )}

                    {!formData.is_staff && !editUser && (
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-1">License Key</label>
                            <input type="text" value={formData.license_key} onChange={e => setFormData({...formData, license_key: e.target.value})} className="w-full border border-gray-300 p-2.5 rounded-lg focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 font-mono" required={!formData.is_staff} placeholder="XXXX-XXXX-XXXX-XXXX" />
                            <p className="text-xs text-gray-500 mt-1">请先在License管理中生成</p>
                        </div>
                    )}

                    <div className="flex justify-end pt-4 gap-3">
                        <button type="button" onClick={() => setIsModalOpen(false)} className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition-colors">取消</button>
                        <button type="submit" className="px-4 py-2 bg-brand-600 text-white rounded-lg hover:bg-brand-700 transition-colors shadow-sm">保存</button>
                    </div>
                </form>
            </Modal>

            <ConfirmModal
                isOpen={!!deleteId}
                onClose={() => setDeleteId(null)}
                onConfirm={handleDelete}
                title="删除用户"
                message="确定要删除该用户吗？此操作无法撤销。"
                isDangerous={true}
            />
        </div>
    );
};
