import React, { useState } from 'react';
import { Book, Edit3, Users, Globe, BarChart3, Settings, Menu, Sparkles, Bookmark, PenTool, GitBranch, UserCog, LogOut, HelpCircle, Zap, Search, Layers } from 'lucide-react';
import { NavItem } from '../components/NavItem';
import { SearchBox } from '../components/SearchBox';
import { FirstLoginModal } from '../components/FirstLoginModal';
import { useAuth } from '../contexts/AuthContext';
import { useNavigate } from 'react-router-dom';

export const MainLayout = ({ children, currentView, setCurrentView, onNavigate }) => {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const { user, logout, isAdmin } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const hasPermission = (moduleId) => {
    // Admins (Superuser or Staff) have full access
    if (user?.is_superuser || user?.is_staff) return true;
    
    if (!user?.license_binding) return false; // No license, no access
    return user.license_binding.permissions?.modules?.includes(moduleId);
  };

  return (
    <div className="flex h-screen bg-literary-50">
      <FirstLoginModal />
      {/* 侧边栏 */}
      <div className={`${sidebarOpen ? 'w-64' : 'w-0'} transition-all duration-300 bg-slate-900 text-slate-100 overflow-hidden shadow-xl z-10`}>
        <div className="p-6">
          <div className="flex items-center gap-3 mb-10 group cursor-default select-none">
            <div className="relative w-10 h-10 flex-shrink-0 flex items-center justify-center bg-gradient-to-br from-brand-500 to-brand-700 rounded-xl shadow-lg shadow-brand-900/50 group-hover:shadow-brand-500/30 group-hover:scale-105 transition-all duration-300 border border-brand-400/20">
              <span className="font-serif text-2xl font-bold text-white leading-none mt-0.5">墨</span>
              <div className="absolute -top-1 -right-1 w-2.5 h-2.5 bg-amber-400 rounded-full border-2 border-slate-900 group-hover:bg-amber-300 transition-colors"></div>
            </div>
            <div className={`transition-opacity duration-300 ${sidebarOpen ? 'opacity-100' : 'opacity-0'}`}>
                <h1 className="text-xl font-serif font-bold text-transparent bg-clip-text bg-gradient-to-r from-white to-brand-200 tracking-wide">墨语</h1>
                <p className="text-[10px] text-brand-300/70 uppercase tracking-[0.2em] font-medium leading-none mt-0.5">InkWhisper</p>
            </div>
          </div>
          
          <nav className="space-y-1">
            {hasPermission('dashboard') && <NavItem icon={<BarChart3 />} label="工作台" active={currentView === 'dashboard'} onClick={() => setCurrentView('dashboard')} />}
            {hasPermission('editor') && <NavItem icon={<Edit3 />} label="写作编辑器" active={currentView === 'editor'} onClick={() => setCurrentView('editor')} />}
            {hasPermission('editor') && <NavItem icon={<Sparkles />} label="智能写作" active={currentView === 'agent-writing'} onClick={() => setCurrentView('agent-writing')} />}
            {hasPermission('editor') && <NavItem icon={<GitBranch />} label="小说工作流" active={currentView === 'novel-workflow'} onClick={() => setCurrentView('novel-workflow')} />}
            {hasPermission('characters') && <NavItem icon={<Users />} label="角色管理" active={currentView === 'characters'} onClick={() => setCurrentView('characters')} />}
            {hasPermission('outline') && <NavItem icon={<Layers />} label="三级大纲" active={currentView === 'outline-management'} onClick={() => setCurrentView('outline-management')} />}
            {hasPermission('outline') && <NavItem icon={<Zap />} label="爽点规划" active={currentView === 'cool-points'} onClick={() => setCurrentView('cool-points')} />}
            {hasPermission('editor') && <NavItem icon={<Search />} label="智能搜索" active={currentView === 'researcher'} onClick={() => setCurrentView('researcher')} />}
            {hasPermission('author-styles') && <NavItem icon={<PenTool />} label="写作风格库" active={currentView === 'author-styles'} onClick={() => setCurrentView('author-styles')} />}
            {hasPermission('worldbuilding') && <NavItem icon={<Globe />} label="世界观设定" active={currentView === 'worldbuilding'} onClick={() => setCurrentView('worldbuilding')} />}
            {hasPermission('statistics') && <NavItem icon={<BarChart3 />} label="数据统计" active={currentView === 'statistics'} onClick={() => setCurrentView('statistics')} />}
            {hasPermission('inspiration') && <NavItem icon={<Sparkles />} label="灵感库" active={currentView === 'inspiration'} onClick={() => setCurrentView('inspiration')} />}
            {hasPermission('system') && <NavItem icon={<Settings />} label="系统配置" active={currentView === 'system'} onClick={() => setCurrentView('system')} />}
          </nav>
        </div>
      </div>

      {/* 主内容区 */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* 顶部导航栏 */}
        <header className="bg-white/80 backdrop-blur-sm border-b border-literary-200 px-8 py-4 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-4">
            <button onClick={() => setSidebarOpen(!sidebarOpen)} className="p-2 hover:bg-literary-100 text-slate-600 rounded-lg transition-colors">
              <Menu className="w-5 h-5" />
            </button>
            <SearchBox setCurrentView={setCurrentView} onNavigate={onNavigate} />
          </div>
          <div className="flex items-center gap-4 relative">
            <button className="p-2 hover:bg-literary-100 text-slate-600 rounded-lg transition-colors">
              <Bookmark className="w-5 h-5" />
            </button>
            
            <div className="relative">
                <button 
                    onClick={() => setUserMenuOpen(!userMenuOpen)}
                    className="w-10 h-10 bg-brand-600 rounded-full flex items-center justify-center text-white font-serif font-bold shadow-md ring-4 ring-brand-100 hover:ring-brand-200 transition-all cursor-pointer"
                >
                  {user?.username?.charAt(0).toUpperCase() || '用'}
                </button>

                {userMenuOpen && (
                    <div className="absolute right-0 top-12 w-48 bg-white rounded-lg shadow-xl border border-literary-100 py-1 z-50">
                        <div className="px-4 py-3 border-b border-gray-100">
                            <p className="text-sm font-semibold text-gray-800">{user?.username}</p>
                            <p className="text-xs text-gray-500 truncate">
                                {user?.is_superuser ? '超级管理员' : (user?.is_staff ? '管理员' : '普通用户')}
                            </p>
                        </div>
                        {isAdmin && (
                            <button 
                                onClick={() => navigate('/ops')}
                                className="w-full text-left px-4 py-2 text-sm text-gray-700 hover:bg-gray-50 flex items-center gap-2"
                            >
                                <Settings className="w-4 h-4" />
                                进入运营端
                            </button>
                        )}
                        <button 
                            onClick={() => {
                                setCurrentView('help');
                                setUserMenuOpen(false);
                            }}
                            className="w-full text-left px-4 py-2 text-sm text-gray-700 hover:bg-gray-50 flex items-center gap-2"
                        >
                            <HelpCircle className="w-4 h-4" />
                            帮助指南
                        </button>
                        <button 
                            onClick={handleLogout}
                            className="w-full text-left px-4 py-2 text-sm text-red-600 hover:bg-red-50 flex items-center gap-2"
                        >
                            <LogOut className="w-4 h-4" />
                            退出登录
                        </button>
                    </div>
                )}
            </div>
            {/* Click outside listener could be added here for better UX */}
            {userMenuOpen && (
                <div className="fixed inset-0 z-40" onClick={() => setUserMenuOpen(false)}></div>
            )}
          </div>
        </header>

        {/* 视图内容 */}
        <main className="flex-1 overflow-auto bg-literary-50">
          {children}
        </main>
      </div>
    </div>
  );
};
