import React, { useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { authApi } from '../lib/api';
import { useToast } from '../components/Toast';
import { Lock, ArrowRight, RotateCcw } from 'lucide-react';

export const FirstLoginModal = () => {
    const { user, logout } = useAuth();
    const { addToast } = useToast();
    const [isFlipped, setIsFlipped] = useState(false);
    const [newPassword, setNewPassword] = useState('');
    const [confirmPassword, setConfirmPassword] = useState('');
    const [loading, setLoading] = useState(false);

    if (!user || !user.is_initial_password) return null;

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (newPassword !== confirmPassword) {
            addToast('两次输入的密码不一致', 'error');
            return;
        }
        
        setLoading(true);
        try {
            await authApi.changePassword(newPassword);
            addToast('密码修改成功，请重新登录', 'success');
            // Force logout to re-authenticate with new password
            logout();
            window.location.href = '/login';
        } catch (error) {
            addToast(error.response?.data?.detail || '修改失败', 'error');
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm perspective-1000">
            <div className={`relative w-96 h-[400px] transition-transform duration-700 transform-style-3d ${isFlipped ? 'rotate-y-180' : ''}`}>
                
                {/* Front Side */}
                <div className="absolute inset-0 backface-hidden bg-white rounded-2xl shadow-2xl overflow-hidden flex flex-col">
                    <div className="h-32 bg-brand-600 flex items-center justify-center relative overflow-hidden">
                        <div className="absolute inset-0 bg-[url('https://www.transparenttextures.com/patterns/cubes.png')] opacity-20"></div>
                        <div className="w-16 h-16 bg-white/20 rounded-full flex items-center justify-center backdrop-blur-md">
                            <Lock className="text-white w-8 h-8" />
                        </div>
                    </div>
                    <div className="p-8 flex-1 flex flex-col items-center justify-center text-center">
                        <h2 className="text-2xl font-bold text-gray-800 mb-2">欢迎首次登录</h2>
                        <p className="text-gray-500 mb-8">为了您的账户安全，首次登录需要修改初始密码。</p>
                        <button 
                            onClick={() => setIsFlipped(true)}
                            className="w-full bg-brand-600 text-white py-3 rounded-xl hover:bg-brand-700 transition-all shadow-lg hover:shadow-xl hover:-translate-y-1 flex items-center justify-center gap-2 font-medium"
                        >
                            立即修改
                            <ArrowRight size={18} />
                        </button>
                    </div>
                </div>

                {/* Back Side */}
                <div className="absolute inset-0 backface-hidden rotate-y-180 bg-white rounded-2xl shadow-2xl overflow-hidden flex flex-col">
                    <div className="p-8 flex-1 flex flex-col">
                        <div className="flex items-center justify-between mb-6">
                            <h2 className="text-xl font-bold text-gray-800">设置新密码</h2>
                            <button onClick={() => setIsFlipped(false)} className="text-gray-400 hover:text-gray-600 transition-colors">
                                <RotateCcw size={18} />
                            </button>
                        </div>
                        
                        <form onSubmit={handleSubmit} className="flex-1 flex flex-col gap-4">
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">新密码</label>
                                <input 
                                    type="password" 
                                    value={newPassword}
                                    onChange={(e) => setNewPassword(e.target.value)}
                                    className="w-full border border-gray-300 p-2.5 rounded-lg focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 transition-all"
                                    placeholder="请输入新密码"
                                    required
                                    minLength={6}
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-1">确认密码</label>
                                <input 
                                    type="password" 
                                    value={confirmPassword}
                                    onChange={(e) => setConfirmPassword(e.target.value)}
                                    className="w-full border border-gray-300 p-2.5 rounded-lg focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 transition-all"
                                    placeholder="再次输入新密码"
                                    required
                                    minLength={6}
                                />
                            </div>
                            
                            <div className="mt-auto">
                                <button 
                                    type="submit" 
                                    disabled={loading}
                                    className="w-full bg-brand-600 text-white py-3 rounded-xl hover:bg-brand-700 transition-all shadow-lg disabled:opacity-70 flex items-center justify-center gap-2 font-medium"
                                >
                                    {loading ? '提交中...' : '确认修改'}
                                </button>
                            </div>
                        </form>
                    </div>
                </div>

            </div>
        </div>
    );
};
