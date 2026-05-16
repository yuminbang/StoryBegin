import React, { useState } from 'react';
import { Tag, Users, Key, LogOut, Menu, Server, MessageSquare, Settings, ArrowLeft } from 'lucide-react';
import { NavItem } from '../components/NavItem';
import { useAuth } from '../contexts/AuthContext';
import { useNavigate } from 'react-router-dom';

export const OperationsLayout = ({ children, currentView, setCurrentView }) => {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const { logout, user } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const goBackToApp = () => {
    navigate('/');
  };

  return (
    <div className="flex h-screen bg-slate-50">
      {/* Sidebar */}
      <div className={`${sidebarOpen ? 'w-64' : 'w-0'} transition-all duration-300 bg-slate-900 text-slate-100 overflow-hidden shadow-xl z-10 flex flex-col`}>
        <div className="p-6 flex-1">
          <div className="flex items-center gap-3 mb-10">
            <div className="w-10 h-10 bg-indigo-600 rounded-lg flex items-center justify-center shadow-lg">
              <Settings className="text-white w-6 h-6" />
            </div>
            <div className={`transition-opacity duration-300 ${sidebarOpen ? 'opacity-100' : 'opacity-0'}`}>
                <h1 className="text-xl font-bold tracking-wide text-white">运营端</h1>
                <p className="text-[10px] text-slate-400 uppercase tracking-wider">Operations Portal</p>
            </div>
          </div>
          
          <nav className="space-y-1">
            <NavItem icon={<Users />} label="用户管理" active={currentView === 'users'} onClick={() => setCurrentView('users')} />
            <NavItem icon={<Key />} label="License管理" active={currentView === 'licenses'} onClick={() => setCurrentView('licenses')} />
            <NavItem icon={<Server />} label="模型配置" active={currentView === 'models'} onClick={() => setCurrentView('models')} />
          </nav>
        </div>
        
        <div className="p-4 bg-slate-800/50">
            <button 
                onClick={goBackToApp}
                className="w-full flex items-center gap-2 px-4 py-2 text-sm text-slate-300 hover:text-white hover:bg-slate-700 rounded-lg transition-colors mb-2"
            >
                <ArrowLeft size={16} /> 返回应用端
            </button>
            <button 
                onClick={handleLogout}
                className="w-full flex items-center gap-2 px-4 py-2 text-sm text-red-400 hover:text-red-300 hover:bg-red-900/20 rounded-lg transition-colors"
            >
                <LogOut size={16} /> 退出登录
            </button>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex flex-col overflow-hidden">
        <header className="bg-white border-b border-gray-200 px-8 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <button onClick={() => setSidebarOpen(!sidebarOpen)} className="p-2 hover:bg-gray-100 text-slate-600 rounded-lg transition-colors">
              <Menu className="w-5 h-5" />
            </button>
            <h2 className="text-lg font-semibold text-gray-700">
                {currentView === 'users' && '用户管理'}
                {currentView === 'licenses' && 'License管理'}
                {currentView === 'models' && '模型配置'}
            </h2>
          </div>
          <div className="flex items-center gap-3">
             <div className="text-right mr-2">
                <p className="text-sm font-medium text-gray-900">{user?.username}</p>
                <p className="text-xs text-gray-500">管理员</p>
             </div>
             <div className="w-10 h-10 bg-indigo-100 text-indigo-600 rounded-full flex items-center justify-center font-bold">
                {user?.username?.charAt(0).toUpperCase()}
             </div>
          </div>
        </header>

        <main className="flex-1 overflow-auto bg-slate-50 p-6">
          {children}
        </main>
      </div>
    </div>
  );
};
