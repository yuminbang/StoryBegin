import React, { useState, useEffect } from 'react';
import { Plus, Trash2, RefreshCw, PenTool, BookOpen, FileText, Loader2, CheckCircle, XCircle } from 'lucide-react';
import { Modal } from '../components/Modal';
import { ConfirmModal } from '../components/ConfirmModal';
import { useToast } from '../components/Toast';
import api from '../lib/api';

export const AuthorStyleLibrary = () => {
  const [styles, setStyles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [deleteId, setDeleteId] = useState(null);
  const [viewStyle, setViewStyle] = useState(null); // For viewing details
  const [isViewModalOpen, setIsViewModalOpen] = useState(false);
  
  const [formData, setFormData] = useState({
    name: '',
    author_name: '',
    description: '',
    sample_text_1: '',
    sample_text_2: '',
    test_sample_text: ''
  });

  const { addToast } = useToast();

  useEffect(() => {
    fetchStyles();
    // Poll for updates every 5 seconds if there are pending/processing tasks
    const interval = setInterval(() => {
      // Optimistic polling: simpler to just poll always or check if any are processing
      // For now, just poll always for simplicity in this MVP
      fetchStyles(true); 
    }, 5000);
    return () => clearInterval(interval);
  }, []);

  const fetchStyles = async (silent = false) => {
    try {
      if (!silent) setLoading(true);
      const response = await api.get('/author-styles/');
      setStyles(response.data);
    } catch (error) {
      console.error('Failed to fetch styles:', error);
      if (!silent) addToast('获取风格库失败', 'error');
    } finally {
      if (!silent) setLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      // Combine samples
      const samples = [];
      if (formData.sample_text_1) samples.push(formData.sample_text_1);
      if (formData.sample_text_2) samples.push(formData.sample_text_2);

      if (samples.length === 0) {
        addToast('请至少输入一段创作样本', 'error');
        return;
      }
      
      const testSamples = [];
      if (formData.test_sample_text) testSamples.push(formData.test_sample_text);

      await api.post('/author-styles/', {
        name: formData.name,
        author_name: formData.author_name,
        description: formData.description,
        sample_texts: samples,
        test_samples: testSamples
      });

      setIsModalOpen(false);
      setFormData({
        name: '',
        author_name: '',
        description: '',
        sample_text_1: '',
        sample_text_2: '',
        test_sample_text: ''
      });
      addToast('风格分析任务已创建', 'success');
      fetchStyles();
    } catch (error) {
      console.error('Failed to create style:', error);
      addToast('创建失败', 'error');
    }
  };

  const handleDelete = async () => {
    if (!deleteId) return;
    try {
      await api.delete(`/author-styles/${deleteId}`);
      addToast('删除成功', 'success');
      fetchStyles();
      setDeleteId(null);
    } catch (error) {
      console.error('Failed to delete style:', error);
      addToast('删除失败', 'error');
    }
  };

  const openViewModal = (style) => {
    setViewStyle(style);
    setIsViewModalOpen(true);
  };

  const handleReanalyze = async (style) => {
    try {
      await api.post(`/author-styles/${style.id}/re-analyze`);
      addToast('已触发重新分析任务', 'success');
      // If currently viewing this style, close modal to avoid confusion or update state
      if (viewStyle && viewStyle.id === style.id) {
        setIsViewModalOpen(false);
      }
      fetchStyles();
    } catch (error) {
      console.error('Failed to re-analyze style:', error);
      addToast('重新分析请求失败', 'error');
    }
  };

  const getStatusBadge = (status) => {
    // Handle complex statuses like "optimizing: Round 1"
    let displayStatus = status;
    let colorClass = "text-gray-600 bg-gray-50";
    let Icon = Loader2;

    if (status === 'completed') {
        return <span className="flex items-center gap-1 text-green-600 bg-green-50 px-2 py-1 rounded-full text-xs"><CheckCircle className="w-3 h-3" /> 分析完成</span>;
    } else if (status === 'failed') {
        return <span className="flex items-center gap-1 text-red-600 bg-red-50 px-2 py-1 rounded-full text-xs"><XCircle className="w-3 h-3" /> 失败</span>;
    } else if (status === 'analyzing') {
        displayStatus = "分析样本中";
        colorClass = "text-blue-600 bg-blue-50";
    } else if (status === 'generating') {
        displayStatus = "生成提示词中";
        colorClass = "text-indigo-600 bg-indigo-50";
    } else if (status === 'validating') {
        displayStatus = "验证效果中";
        colorClass = "text-purple-600 bg-purple-50";
    } else if (status && status.startsWith('optimizing')) {
        // Extract round number if present, e.g. "optimizing: Round 2"
        displayStatus = status.replace('optimizing', '优化中');
        colorClass = "text-orange-600 bg-orange-50";
    } else if (status === 'processing' || status === 'pending') {
        displayStatus = "处理中";
        colorClass = "text-gray-600 bg-gray-50";
    }

    return (
        <span className={`flex items-center gap-1 px-2 py-1 rounded-full text-xs ${colorClass}`}>
            <Icon className="w-3 h-3 animate-spin" /> {displayStatus}
        </span>
    );
  };

  return (
    <div className="p-6 h-full flex flex-col">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h2 className="text-2xl font-bold text-gray-800 flex items-center gap-2">
            <PenTool className="w-6 h-6" />
            写作风格库
          </h2>
          <p className="text-gray-500 text-sm mt-1">
            导入作者样本，分析写作风格，生成 AI 模仿提示词
          </p>
        </div>
        <button
          onClick={() => setIsModalOpen(true)}
          className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors shadow-sm"
        >
          <Plus className="w-5 h-5" />
          创建风格
        </button>
      </div>

      {loading ? (
        <div className="flex-1 flex justify-center items-center">
          <Loader2 className="w-8 h-8 animate-spin text-indigo-600" />
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 overflow-auto pb-6">
          {styles.map((style) => (
            <div key={style.id} className="bg-white rounded-xl border border-gray-200 shadow-sm hover:shadow-md transition-shadow p-5 flex flex-col">
              <div className="flex justify-between items-start mb-3">
                <div>
                  <h3 className="font-bold text-lg text-gray-900">{style.name}</h3>
                  <p className="text-sm text-indigo-600 font-medium">{style.author_name}</p>
                </div>
                {getStatusBadge(style.status)}
              </div>
              
              <p className="text-gray-500 text-sm mb-4 line-clamp-2 flex-1">
                {style.description || "无描述"}
              </p>

              <div className="flex items-center justify-between mt-auto pt-4 border-t border-gray-100">
                <span className="text-xs text-gray-400">
                  {new Date(style.created_at).toLocaleDateString()}
                </span>
                <div className="flex gap-2">
                  <button 
                    onClick={() => handleReanalyze(style)}
                    className="p-2 text-gray-400 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
                    title="重新分析"
                  >
                    <RefreshCw className="w-4 h-4" />
                  </button>
                  <button 
                    onClick={() => openViewModal(style)}
                    className="p-2 text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 rounded-lg transition-colors"
                    title="查看详情"
                  >
                    <BookOpen className="w-4 h-4" />
                  </button>
                  <button 
                    onClick={() => setDeleteId(style.id)}
                    className="p-2 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                    title="删除"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
          ))}
          
          {styles.length === 0 && (
            <div className="col-span-full py-16 text-center bg-white rounded-xl border border-dashed border-gray-300 flex flex-col items-center justify-center">
              <div className="bg-gray-50 p-4 rounded-full mb-4">
                <PenTool className="w-8 h-8 text-gray-400" />
              </div>
              <h3 className="text-lg font-medium text-gray-900">暂无风格数据</h3>
              <p className="text-gray-500 mt-1 max-w-sm mx-auto">
                点击右上角"创建风格"按钮，导入作者文本样本开始分析
              </p>
            </div>
          )}
        </div>
      )}

      {/* Create Modal */}
      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title="创建写作风格"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">风格名称</label>
            <input
              type="text"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              placeholder="例如：鲁迅风格"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">作者姓名</label>
            <input
              type="text"
              value={formData.author_name}
              onChange={(e) => setFormData({ ...formData, author_name: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              placeholder="例如：鲁迅"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">描述 (可选)</label>
            <textarea
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              rows="2"
            />
          </div>
          
          <div className="border-t border-gray-200 pt-4">
            <h4 className="text-sm font-medium text-gray-900 mb-3 flex items-center gap-2">
              <FileText className="w-4 h-4" />
              创作样本 (分析用)
            </h4>
            <p className="text-xs text-gray-500 mb-3">
              请提供1-2段典型的作者写作片段，用于分析风格特征。
            </p>
            
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">创作样本 1</label>
                <textarea
                  value={formData.sample_text_1}
                  onChange={(e) => setFormData({ ...formData, sample_text_1: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 text-sm"
                  rows="3"
                  placeholder="粘贴一段典型的描写、对话或叙事文本..."
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">创作样本 2 (可选)</label>
                <textarea
                  value={formData.sample_text_2}
                  onChange={(e) => setFormData({ ...formData, sample_text_2: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 text-sm"
                  rows="3"
                  placeholder="另一段不同类型的片段..."
                />
              </div>
            </div>
          </div>

          <div className="border-t border-gray-200 pt-4">
            <h4 className="text-sm font-medium text-gray-900 mb-3 flex items-center gap-2">
              <CheckCircle className="w-4 h-4" />
              验证样本 (测试用)
            </h4>
            <p className="text-xs text-gray-500 mb-3">
              请提供一段文本，系统将尝试模仿重写此段落，并自动评估效果以优化提示词。
            </p>
            <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">验证样本 (可选，推荐)</label>
                <textarea
                  value={formData.test_sample_text}
                  onChange={(e) => setFormData({ ...formData, test_sample_text: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 text-sm"
                  rows="3"
                  placeholder="用于验证和优化风格的文本片段..."
                />
            </div>
          </div>

          <div className="flex justify-end gap-3 mt-6">
            <button
              type="button"
              onClick={() => setIsModalOpen(false)}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200"
            >
              取消
            </button>
            <button
              type="submit"
              className="px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-lg hover:bg-indigo-700"
            >
              开始分析
            </button>
          </div>
        </form>
      </Modal>

      {/* View Detail Modal */}
      <Modal
        isOpen={isViewModalOpen}
        onClose={() => setIsViewModalOpen(false)}
        title={viewStyle?.name || "风格详情"}
      >
        {viewStyle && (
          <div className="space-y-6 max-h-[70vh] overflow-y-auto pr-2">
            <div className="flex items-center justify-between">
               <div>
                 <h3 className="text-lg font-bold">{viewStyle.author_name}</h3>
                 <p className="text-sm text-gray-500">{viewStyle.description}</p>
               </div>
               {getStatusBadge(viewStyle.status)}
            </div>

            {viewStyle.status === 'completed' && viewStyle.style_features && (
               <div className="space-y-4">
                 <div className="bg-indigo-50 p-4 rounded-lg">
                   <h4 className="text-sm font-bold text-indigo-900 mb-2">风格特征总结</h4>
                   <p className="text-sm text-indigo-800 leading-relaxed">
                     {viewStyle.style_features.summary || "暂无总结"}
                   </p>
                 </div>
                 
                 <div>
                   <h4 className="text-sm font-bold text-gray-900 mb-2">生成的提示词 (System Prompt)</h4>
                   <div className="bg-gray-50 p-4 rounded-lg border border-gray-200 font-mono text-xs text-gray-600 whitespace-pre-wrap">
                     {viewStyle.generated_prompt}
                   </div>
                   <p className="text-xs text-gray-400 mt-1">
                     * 此提示词已自动保存到系统提示词模版中。
                   </p>
                 </div>
                 
                 {viewStyle.best_score > 0 && (
                     <div className="bg-green-50 p-4 rounded-lg border border-green-200">
                        <div className="flex justify-between items-center mb-2">
                             <h4 className="text-sm font-bold text-green-900">优化结果</h4>
                             <span className="text-xs bg-green-200 text-green-800 px-2 py-1 rounded-full font-bold">
                                 得分: {viewStyle.best_score} / 100
                             </span>
                        </div>
                        <p className="text-xs text-green-800 mb-1">
                            经过 {viewStyle.iteration_count} 轮迭代优化。
                        </p>
                        
                        {viewStyle.validation_text && (
                            <div className="mt-3 pt-3 border-t border-green-200">
                                <h5 className="text-xs font-bold text-green-900 mb-1">最终验证生成文章:</h5>
                                <div className="bg-white p-3 rounded border border-green-100 text-xs text-gray-700 max-h-40 overflow-y-auto whitespace-pre-wrap">
                                    {viewStyle.validation_text}
                                </div>
                            </div>
                        )}

                        {viewStyle.optimization_log && viewStyle.optimization_log.length > 0 && (
                             <div className="mt-3 pt-3 border-t border-green-200">
                                <p className="text-xs font-bold text-green-900 mb-1">最新评价:</p>
                                <p className="text-xs text-green-800 italic">
                                    "{viewStyle.optimization_log[viewStyle.optimization_log.length - 1].critique}"
                                </p>
                             </div>
                        )}
                     </div>
                 )}

                 <div className="grid grid-cols-2 gap-4">
                    <div className="border p-3 rounded-lg">
                        <h5 className="font-bold text-xs mb-2">语言特征</h5>
                        <ul className="list-disc list-inside text-xs text-gray-600 space-y-1">
                            {viewStyle.style_features?.language_features?.vocabulary && Array.isArray(viewStyle.style_features.language_features.vocabulary) ? (
                                viewStyle.style_features.language_features.vocabulary.slice(0,3).map((item, i) => <li key={i}>{item}</li>)
                            ) : (
                                <li>暂无详细语言特征</li>
                            )}
                        </ul>
                    </div>
                    <div className="border p-3 rounded-lg">
                        <h5 className="font-bold text-xs mb-2">叙事特征</h5>
                        <ul className="list-disc list-inside text-xs text-gray-600 space-y-1">
                           {/* Handle if it's string or object */}
                           <li className="truncate">
                               {viewStyle.style_features?.narrative_features 
                                   ? (typeof viewStyle.style_features.narrative_features === 'string' 
                                       ? viewStyle.style_features.narrative_features.slice(0, 50) 
                                       : JSON.stringify(viewStyle.style_features.narrative_features).slice(0, 50))
                                   : "暂无叙事特征"}
                               ...
                           </li>
                        </ul>
                    </div>
                 </div>
               </div>
            )}
            
            {viewStyle.status === 'processing' && (
                <div className="text-center py-8">
                    <Loader2 className="w-8 h-8 animate-spin mx-auto text-indigo-500 mb-2" />
                    <p className="text-gray-500">AI 正在努力分析中，请稍候...</p>
                </div>
            )}
             {viewStyle.status === 'failed' && (
                <div className="text-center py-8 text-red-500">
                    <p>分析失败，请检查模型配置或重试。</p>
                </div>
            )}
          </div>
        )}
         <div className="flex justify-end gap-3 mt-6 pt-4 border-t border-gray-100">
            <button
              type="button"
              onClick={() => setIsViewModalOpen(false)}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200"
            >
              关闭
            </button>
          </div>
      </Modal>

      <ConfirmModal
        isOpen={!!deleteId}
        onClose={() => setDeleteId(null)}
        onConfirm={handleDelete}
        title="删除风格"
        message="确定要删除这个风格吗？生成的提示词模版不会被自动删除。"
        isDangerous={true}
        confirmText="删除"
      />
    </div>
  );
};
