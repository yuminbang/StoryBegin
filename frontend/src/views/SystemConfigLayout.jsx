import React, { useState } from 'react';
import { Tag, Server, MessageSquare, Settings } from 'lucide-react';
import { TagManagement } from './system/TagManagement';
import { ModelManagement } from './system/ModelManagement';
import { PromptManagement } from './system/PromptManagement';
import { SettingsManagement } from './system/SettingsManagement';

export const SystemConfigLayout = () => {
  const [activeTab, setActiveTab] = useState('tags');
  const [tagType, setTagType] = useState('novel');

  return (
    <div className="p-6 h-full flex flex-col">
      <h2 className="text-2xl font-bold text-gray-800 mb-6">系统配置</h2>
      
      <div className="flex border-b border-gray-200 mb-6 overflow-x-auto">
        <button
          onClick={() => setActiveTab('tags')}
          className={`px-4 py-2 flex items-center gap-2 border-b-2 transition-colors whitespace-nowrap ${
            activeTab === 'tags' 
              ? 'border-brand-600 text-brand-600' 
              : 'border-transparent text-gray-500 hover:text-gray-700'
          }`}
        >
          <Tag className="w-4 h-4" />
          标签管理
        </button>
        <button
          onClick={() => setActiveTab('models')}
          className={`px-4 py-2 flex items-center gap-2 border-b-2 transition-colors whitespace-nowrap ${
            activeTab === 'models' 
              ? 'border-brand-600 text-brand-600' 
              : 'border-transparent text-gray-500 hover:text-gray-700'
          }`}
        >
          <Server className="w-4 h-4" />
          模型管理
        </button>
        <button
          onClick={() => setActiveTab('prompts')}
          className={`px-4 py-2 flex items-center gap-2 border-b-2 transition-colors whitespace-nowrap ${
            activeTab === 'prompts' 
              ? 'border-brand-600 text-brand-600' 
              : 'border-transparent text-gray-500 hover:text-gray-700'
          }`}
        >
          <MessageSquare className="w-4 h-4" />
          提示词管理
        </button>
        <button
          onClick={() => setActiveTab('settings')}
          className={`px-4 py-2 flex items-center gap-2 border-b-2 transition-colors whitespace-nowrap ${
            activeTab === 'settings' 
              ? 'border-brand-600 text-brand-600' 
              : 'border-transparent text-gray-500 hover:text-gray-700'
          }`}
        >
          <Settings className="w-4 h-4" />
          常用配置管理
        </button>
      </div>

      <div className="flex-1 overflow-auto">
        {activeTab === 'tags' && <TagManagement tagType={tagType} setTagType={setTagType} />}
        {activeTab === 'models' && <ModelManagement />}
        {activeTab === 'prompts' && <PromptManagement />}
        {activeTab === 'settings' && <SettingsManagement />}
      </div>
    </div>
  );
};