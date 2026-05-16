import React, { useState, useEffect } from 'react';
import { useToast } from '../../components/Toast';
import { useAuth } from '../../contexts/AuthContext';
import api from '../../lib/api';

const CONFIG_MODULE_MAP = {
    'auto_save_interval': 'editor',
    'summary_auto_gen_enabled': 'editor',
    'writing_context_recent_chapters': 'editor',
    'writing_context_realtime_chapters': 'editor',
    'summary_batch_check_interval': 'dashboard',
    'style_validation_threshold': 'author-styles',
    'style_validation_max_retries': 'author-styles'
};

export const SettingsManagement = () => {
  const [configs, setConfigs] = useState([]);
  const [loading, setLoading] = useState(true);
  const { addToast } = useToast();
  const { user, isAdmin } = useAuth();

  useEffect(() => {
    fetchConfigs();
  }, []);

  const hasPermission = (moduleId) => {
    if (isAdmin) return true;
    if (!user?.license_binding) return false;
    return user.license_binding.permissions.modules.includes(moduleId);
  };

  const fetchConfigs = async () => {
    try {
      const response = await api.get('/admin/configs');
      setConfigs(response.data);
    } catch (error) {
      console.error('Failed to fetch configs:', error);
      addToast('获取配置失败', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleUpdate = async (key, value) => {
    try {
      await api.put(`/admin/configs/${key}`, { value });
      addToast('配置更新成功', 'success');
      fetchConfigs();
    } catch (error) {
      console.error('Failed to update config:', error);
      addToast('更新失败', 'error');
    }
  };

  const visibleConfigs = configs.filter(config => {
      const requiredModule = CONFIG_MODULE_MAP[config.key];
      if (!requiredModule) return true; // No specific module required (other than 'system' implied by page access)
      return hasPermission(requiredModule);
  });

  if (loading) return <div>加载中...</div>;

  return (
    <div>
      <h3 className="text-lg font-semibold text-gray-700 mb-4 flex items-center gap-2">
        常用配置
        <span className="text-sm font-normal text-gray-500 bg-gray-100 px-2 py-0.5 rounded-full">
          {visibleConfigs.length} 项
        </span>
      </h3>
      <div className="bg-white rounded-lg border border-gray-200 p-6 max-w-2xl">
        <div className="space-y-6">
          {visibleConfigs.map((config) => (
            <div key={config.key} className="border-b border-gray-100 pb-4 last:border-0">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                {config.description || config.key}
              </label>
              <div className="flex items-center gap-4">
                {config.key === 'summary_auto_gen_enabled' ? (
                  <select
                    className="flex-1 p-2 border border-gray-300 rounded focus:ring-2 focus:ring-brand-500 focus:outline-none bg-white"
                    defaultValue={config.value}
                    onChange={(e) => {
                      if (e.target.value !== config.value) {
                        handleUpdate(config.key, e.target.value);
                      }
                    }}
                  >
                    <option value="true">开启</option>
                    <option value="false">关闭</option>
                  </select>
                ) : (
                  <input
                    type="text"
                    className="flex-1 p-2 border border-gray-300 rounded focus:ring-2 focus:ring-brand-500 focus:outline-none"
                    defaultValue={config.value}
                    onBlur={(e) => {
                      if (e.target.value !== config.value) {
                        handleUpdate(config.key, e.target.value);
                      }
                    }}
                  />
                )}
                <span className="text-sm text-gray-500 w-16">
                   {config.key === 'auto_save_interval' ? '秒' : ''}
                   {config.key === 'summary_batch_check_interval' ? '小时' : ''}
                </span>
              </div>
              <p className="text-xs text-gray-500 mt-1">
                 {config.key === 'auto_save_interval' && '设置为 0 可关闭自动保存。修改后在下次加载编辑器时生效。'}
              </p>
            </div>
          ))}
          
          {visibleConfigs.length === 0 && (
             <div className="text-center text-gray-500">暂无配置项</div>
          )}
        </div>
      </div>
    </div>
  );
};
