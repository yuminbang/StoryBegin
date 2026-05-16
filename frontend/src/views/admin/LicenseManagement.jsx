import React, { useState, useEffect } from 'react';
import { adminLicenseApi } from '../../lib/api';
import { Plus, Trash2, Copy, Edit2 } from 'lucide-react';
import { Modal } from '../../components/Modal';
import { ConfirmModal } from '../../components/ConfirmModal';
import { useToast } from '../../components/Toast';
import { useAuth } from '../../contexts/AuthContext';

const MODULES = [
    { id: 'dashboard', label: '工作台' },
    { id: 'editor', label: '写作编辑器' },
    { id: 'characters', label: '角色管理' },
    { id: 'outline', label: '小说大纲' },
    { id: 'author-styles', label: '写作风格库' },
    { id: 'worldbuilding', label: '世界观设定' },
    { id: 'statistics', label: '数据统计' },
    { id: 'inspiration', label: '灵感库' },
    { id: 'system', label: '系统配置' }
];

export const LicenseManagement = () => {
    const [licenses, setLicenses] = useState([]);
    const [loading, setLoading] = useState(true);
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [revokeId, setRevokeId] = useState(null);
    const [editLicense, setEditLicense] = useState(null);
    const [formData, setFormData] = useState({
        count: 1,
        permissions: { modules: MODULES.map(m => m.id), features: [], maxUsers: 1, allowedIPs: [] },
        validity: { type: 'usage_time', totalDuration: 365 }
    });
    const { addToast } = useToast();
    const { user: currentUser } = useAuth();

    useEffect(() => {
        fetchLicenses();
    }, []);

    const fetchLicenses = async () => {
        try {
            const response = await adminLicenseApi.getAll();
            setLicenses(response.data);
        } catch (error) {
            console.error(error);
            addToast('获取License列表失败', 'error');
        } finally {
            setLoading(false);
        }
    };

    const handleRevoke = async () => {
        try {
            await adminLicenseApi.revoke(revokeId);
            addToast('吊销License成功', 'success');
            fetchLicenses();
            setRevokeId(null);
        } catch (error) {
            addToast('吊销失败', 'error');
        }
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        try {
            if (editLicense) {
                // Update
                // Need to filter out empty/null values if not changing
                const updateData = {
                    permissions: formData.permissions,
                    validity: formData.validity
                };
                await adminLicenseApi.update(editLicense.id, updateData);
                addToast('更新License成功', 'success');
            } else {
                // Create
                await adminLicenseApi.create(formData);
                addToast('生成License成功', 'success');
            }
            setIsModalOpen(false);
            setEditLicense(null);
            fetchLicenses();
        } catch (error) {
            addToast('操作失败', 'error');
        }
    };

    const openCreateModal = () => {
        setEditLicense(null);
        setFormData({
            count: 1,
            permissions: { modules: MODULES.map(m => m.id), features: [], maxUsers: 1, allowedIPs: [] },
            validity: { type: 'usage_time', totalDuration: 365 }
        });
        setIsModalOpen(true);
    };

    const openEditModal = (license) => {
        setEditLicense(license);
        setFormData({
            count: 1, // Not used in edit
            permissions: license.permissions,
            validity: license.validity
        });
        setIsModalOpen(true);
    };

    const copyToClipboard = (text) => {
        navigator.clipboard.writeText(text);
        addToast('已复制到剪贴板', 'success');
    };

    const toggleModule = (moduleId) => {
        const currentModules = formData.permissions.modules;
        const newModules = currentModules.includes(moduleId)
            ? currentModules.filter(id => id !== moduleId)
            : [...currentModules, moduleId];
        setFormData({
            ...formData,
            permissions: { ...formData.permissions, modules: newModules }
        });
    };

    const toggleAllModules = () => {
        if (formData.permissions.modules.length === MODULES.length) {
            setFormData({
                ...formData,
                permissions: { ...formData.permissions, modules: [] }
            });
        } else {
            setFormData({
                ...formData,
                permissions: { ...formData.permissions, modules: MODULES.map(m => m.id) }
            });
        }
    };

    return (
        <div className="p-4 text-gray-900">
            <div className="flex justify-between items-center mb-4">
                <h3 className="text-lg font-semibold text-gray-900">License 管理</h3>
                <button 
                    onClick={openCreateModal}
                    className="flex items-center gap-2 px-3 py-2 bg-brand-600 text-white rounded hover:bg-brand-700 shadow-sm"
                >
                    <Plus size={16} /> 生成 License
                </button>
            </div>

            <div className="bg-white rounded-lg shadow-md overflow-hidden border border-gray-200 overflow-x-auto">
                <table className="min-w-full divide-y divide-gray-200">
                    <thead className="bg-gray-100">
                        <tr>
                            <th className="px-6 py-3 text-left text-xs font-bold text-gray-700 uppercase tracking-wider">License Key</th>
                            <th className="px-6 py-3 text-left text-xs font-bold text-gray-700 uppercase tracking-wider">状态</th>
                            <th className="px-6 py-3 text-left text-xs font-bold text-gray-700 uppercase tracking-wider">绑定用户</th>
                            <th className="px-6 py-3 text-left text-xs font-bold text-gray-700 uppercase tracking-wider">模块权限</th>
                            <th className="px-6 py-3 text-left text-xs font-bold text-gray-700 uppercase tracking-wider">有效期 (天)</th>
                            <th className="px-6 py-3 text-left text-xs font-bold text-gray-700 uppercase tracking-wider">创建时间</th>
                            <th className="px-6 py-3 text-right text-xs font-bold text-gray-700 uppercase tracking-wider">操作</th>
                        </tr>
                    </thead>
                    <tbody className="bg-white divide-y divide-gray-200">
                        {licenses.map(license => (
                            <tr key={license.id} className="hover:bg-gray-50 transition-colors">
                                <td className="px-6 py-4 whitespace-nowrap font-mono text-sm text-gray-900 font-medium">
                                    {license.key}
                                    <button onClick={() => copyToClipboard(license.key)} className="ml-2 text-gray-400 hover:text-brand-600 inline-block align-middle">
                                        <Copy size={14} />
                                    </button>
                                </td>
                                <td className="px-6 py-4 whitespace-nowrap">
                                    <span className={`px-2 inline-flex text-xs leading-5 font-semibold rounded-full 
                                        ${license.status === 'active' ? 'bg-green-100 text-green-800' : 
                                          license.status === 'unused' ? 'bg-blue-100 text-blue-800' : 'bg-gray-100 text-gray-800'}`}>
                                        {license.status}
                                    </span>
                                </td>
                                <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-700">{license.bound_user_id || '-'}</td>
                                <td className="px-6 py-4 text-sm text-gray-500 max-w-xs truncate" title={license.permissions.modules?.join(', ')}>
                                    {license.permissions.modules?.length === MODULES.length ? '全部' : license.permissions.modules?.length + ' 个模块'}
                                </td>
                                <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-700">{license.validity.totalDuration}</td>
                                <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{new Date(license.created_at).toLocaleString()}</td>
                                <td className="px-6 py-4 whitespace-nowrap text-right text-sm font-medium">
                                    {currentUser?.is_superuser && (
                                        <>
                                            <button onClick={() => openEditModal(license)} className="text-brand-600 hover:text-brand-900 mr-4 font-medium">
                                                <Edit2 size={16} />
                                            </button>
                                            {license.status !== 'revoked' && (
                                                <button onClick={() => setRevokeId(license.id)} className="text-red-600 hover:text-red-900 font-medium">
                                                    吊销
                                                </button>
                                            )}
                                        </>
                                    )}
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>

            <Modal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} title={editLicense ? "编辑 License" : "生成 License"}>
                <form onSubmit={handleSubmit} className="space-y-6">
                    {!editLicense && (
                        <div>
                            <label className="block text-sm font-bold text-gray-800 mb-1">生成数量</label>
                            <input type="number" min="1" max="100" value={formData.count} onChange={e => setFormData({...formData, count: parseInt(e.target.value)})} className="w-full border border-gray-300 p-2 rounded focus:ring-2 focus:ring-brand-500 focus:outline-none text-gray-900" />
                        </div>
                    )}
                    
                    <div>
                        <label className="block text-sm font-bold text-gray-800 mb-1">{editLicense ? "有效期 (天) - 将从激活日重新计算过期时间" : "有效期 (天)"}</label>
                        <input type="number" min="1" value={formData.validity.totalDuration} onChange={e => setFormData({...formData, validity: {...formData.validity, totalDuration: parseInt(e.target.value)}})} className="w-full border border-gray-300 p-2 rounded focus:ring-2 focus:ring-brand-500 focus:outline-none text-gray-900" />
                    </div>

                    <div>
                        <div className="flex justify-between items-center mb-2">
                            <label className="block text-sm font-bold text-gray-800">模块权限</label>
                            <button 
                                type="button" 
                                onClick={toggleAllModules}
                                className="text-xs text-brand-600 hover:text-brand-800 font-medium"
                            >
                                {formData.permissions.modules.length === MODULES.length ? '取消全选' : '全选'}
                            </button>
                        </div>
                        <div className="grid grid-cols-2 gap-2 bg-gray-50 p-3 rounded-md border border-gray-200 max-h-48 overflow-y-auto">
                            {MODULES.map(module => (
                                <label key={module.id} className="flex items-center space-x-2 cursor-pointer hover:bg-gray-100 p-1 rounded">
                                    <input 
                                        type="checkbox" 
                                        checked={formData.permissions.modules.includes(module.id)}
                                        onChange={() => toggleModule(module.id)}
                                        className="rounded text-brand-600 focus:ring-brand-500"
                                    />
                                    <span className="text-sm text-gray-700">{module.label}</span>
                                </label>
                            ))}
                        </div>
                    </div>

                    <div className="flex justify-end pt-4 gap-3">
                        <button type="button" onClick={() => setIsModalOpen(false)} className="px-4 py-2 bg-gray-100 text-gray-700 rounded hover:bg-gray-200 font-medium">取消</button>
                        <button type="submit" className="px-4 py-2 bg-brand-600 text-white rounded hover:bg-brand-700 font-medium shadow-sm">{editLicense ? "保存修改" : "生成"}</button>
                    </div>
                </form>
            </Modal>

            <ConfirmModal
                isOpen={!!revokeId}
                onClose={() => setRevokeId(null)}
                onConfirm={handleRevoke}
                title="吊销 License"
                message="确定要吊销该 License 吗？"
                isDangerous={true}
            />
        </div>
    );
};
