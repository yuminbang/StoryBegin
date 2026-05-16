import React, { useState, useEffect, useCallback } from 'react';
import {
  Search, Lightbulb, FileText, BookOpen, ExternalLink,
  Plus, CheckCircle, AlertTriangle, Loader2, RefreshCw,
  Bookmark, Sparkles, X
} from 'lucide-react';
import { researcherApi } from '../lib/api';
import { useToast } from '../components/Toast';

// 知识盲区类型颜色
const GAP_TYPE_COLORS = {
  fact: 'bg-blue-100 text-blue-700 border-blue-200',
  technique: 'bg-purple-100 text-purple-700 border-purple-200',
  setting: 'bg-orange-100 text-orange-700 border-orange-200',
  material: 'bg-green-100 text-green-700 border-green-200'
};

// 触发类型
const TRIGGER_TYPES = [
  { value: 'knowledge_gap', label: '知识盲区检测', icon: AlertTriangle },
  { value: 'user_request', label: '用户主动搜索', icon: Search },
  { value: 'quality_issue', label: '质量问题触发', icon: Lightbulb }
];

export const ResearcherPanel = ({ novelId, context = '', onResultSelect }) => {
  const [query, setQuery] = useState('');
  const [searching, setSearching] = useState(false);
  const [detecting, setDetecting] = useState(false);
  const [searchResults, setSearchResults] = useState([]);
  const [gaps, setGaps] = useState([]);
  const [selectedResult, setSelectedResult] = useState(null);
  const [showSummary, setShowSummary] = useState(false);
  const [summary, setSummary] = useState('');
  const [rewritten, setRewritten] = useState('');
  const [processing, setProcessing] = useState(false);
  const { addToast } = useToast();

  // 执行搜索
  const handleSearch = async () => {
    if (!query.trim()) return;
    setSearching(true);
    try {
      const response = await researcherApi.search(query, 5, 'basic');
      setSearchResults(response.data?.results || []);
      if (response.data?.results?.length > 0) {
        addToast(`找到 ${response.data.results.length} 条结果`, 'success');
      } else {
        addToast('未找到相关结果', 'info');
      }
    } catch (error) {
      console.error('搜索失败:', error);
      addToast('搜索失败', 'error');
    } finally {
      setSearching(false);
    }
  };

  // 检测知识盲区
  const handleDetectGaps = async () => {
    if (!context.trim()) {
      addToast('请先提供上下文内容', 'warning');
      return;
    }
    setDetecting(true);
    try {
      const response = await researcherApi.detectGaps(context, context);
      const detectedGaps = response.data?.gaps || [];
      setGaps(detectedGaps);
      if (detectedGaps.length > 0) {
        addToast(`检测到 ${detectedGaps.length} 个知识盲区`, 'success');
      } else {
        addToast('未检测到明显知识盲区', 'info');
      }
    } catch (error) {
      console.error('检测失败:', error);
      addToast('检测失败', 'error');
    } finally {
      setDetecting(false);
    }
  };

  // 基于盲区搜索
  const searchByGap = async (gap) => {
    setQuery(gap.keywords?.join(' ') || gap.description);
    setSearching(true);
    try {
      const response = await researcherApi.search(gap.keywords?.join(' ') || gap.description, 5, 'basic');
      setSearchResults(response.data?.results || []);
    } catch (error) {
      console.error('搜索失败:', error);
      addToast('搜索失败', 'error');
    } finally {
      setSearching(false);
    }
  };

  // 摘要内容
  const handleSummarize = async (content) => {
    if (!content) return;
    setProcessing(true);
    try {
      const response = await researcherApi.summarize(content, 300);
      setSummary(response.data?.summary || '');
      setShowSummary(true);
    } catch (error) {
      console.error('摘要失败:', error);
      addToast('摘要失败', 'error');
    } finally {
      setProcessing(false);
    }
  };

  // 改写内容
  const handleRewrite = async (content) => {
    if (!content) return;
    setProcessing(true);
    try {
      const response = await researcherApi.rewrite(content, '网文');
      setRewritten(response.data?.rewritten || '');
      addToast('改写完成', 'success');
    } catch (error) {
      console.error('改写失败:', error);
      addToast('改写失败', 'error');
    } finally {
      setProcessing(false);
    }
  };

  // 保存到素材库
  const saveToLibrary = async (result, type) => {
    if (!novelId) {
      addToast('请先选择小说', 'warning');
      return;
    }
    try {
      // 这里调用素材库或技巧库的 API
      addToast(`已保存到${type === 'technique' ? '技巧库' : '素材库'}`, 'success');
      if (onResultSelect) {
        onResultSelect({ type: 'saved', result, targetType: type });
      }
    } catch (error) {
      console.error('保存失败:', error);
      addToast('保存失败', 'error');
    }
  };

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
      {/* 头部 */}
      <div className="bg-gradient-to-r from-indigo-500 to-purple-600 px-4 py-3">
        <div className="flex items-center gap-2 text-white">
          <Search className="w-5 h-5" />
          <span className="font-medium">Researcher 智能搜索</span>
        </div>
      </div>

      {/* 搜索区域 */}
      <div className="p-4 border-b border-gray-100">
        <div className="flex gap-2">
          <div className="flex-1 relative">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
              placeholder="输入搜索关键词..."
              className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
          </div>
          <button
            onClick={handleSearch}
            disabled={searching || !query.trim()}
            className="px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50 flex items-center gap-2"
          >
            {searching ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
            搜索
          </button>
        </div>

        {/* 知识盲区检测 */}
        {context && (
          <div className="mt-3">
            <button
              onClick={handleDetectGaps}
              disabled={detecting}
              className="text-sm text-indigo-600 hover:text-indigo-700 flex items-center gap-1"
            >
              {detecting ? <Loader2 className="w-3 h-3 animate-spin" /> : <AlertTriangle className="w-3 h-3" />}
              检测知识盲区
            </button>
          </div>
        )}
      </div>

      {/* 知识盲区列表 */}
      {gaps.length > 0 && (
        <div className="p-4 bg-blue-50 border-b border-blue-100">
          <h4 className="text-sm font-medium text-blue-800 mb-2">检测到的知识盲区</h4>
          <div className="space-y-2">
            {gaps.map((gap, idx) => (
              <div
                key={idx}
                className="flex items-center justify-between p-2 bg-white rounded-lg border border-blue-200"
              >
                <div className="flex items-center gap-2">
                  <span className={`text-xs px-2 py-0.5 rounded ${GAP_TYPE_COLORS[gap.gap_type] || 'bg-gray-100'}`}>
                    {gap.gap_type === 'fact' ? '事实' : gap.gap_type === 'technique' ? '技巧' : gap.gap_type === 'setting' ? '设定' : '素材'}
                  </span>
                  <span className="text-sm text-gray-700">{gap.description}</span>
                </div>
                <button
                  onClick={() => searchByGap(gap)}
                  className="text-xs text-blue-600 hover:text-blue-700"
                >
                  搜索
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 搜索结果 */}
      <div className="max-h-96 overflow-y-auto">
        {searchResults.length > 0 ? (
          <div className="divide-y divide-gray-100">
            {searchResults.map((result, idx) => (
              <div key={idx} className="p-4 hover:bg-gray-50">
                <div className="flex items-start justify-between mb-2">
                  <h5 className="font-medium text-gray-800 line-clamp-1">{result.title}</h5>
                  <span className="text-xs text-gray-400 ml-2">{(result.score * 100).toFixed(0)}%</span>
                </div>
                <p className="text-sm text-gray-600 line-clamp-2 mb-2">{result.content?.slice(0, 200)}...</p>
                <div className="flex items-center justify-between">
                  <a
                    href={result.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-indigo-600 hover:text-indigo-700 flex items-center gap-1"
                  >
                    <ExternalLink className="w-3 h-3" />
                    查看原文
                  </a>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleSummarize(result.content)}
                      className="text-xs text-gray-500 hover:text-gray-700"
                    >
                      摘要
                    </button>
                    <button
                      onClick={() => saveToLibrary(result, 'technique')}
                      className="text-xs text-green-600 hover:text-green-700 flex items-center gap-1"
                    >
                      <Plus className="w-3 h-3" />
                      技巧库
                    </button>
                    <button
                      onClick={() => saveToLibrary(result, 'material')}
                      className="text-xs text-blue-600 hover:text-blue-700 flex items-center gap-1"
                    >
                      <Bookmark className="w-3 h-3" />
                      素材库
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-8 text-center text-gray-400">
            <Search className="w-8 h-8 mx-auto mb-2 opacity-50" />
            <p className="text-sm">输入关键词开始搜索</p>
          </div>
        )}
      </div>

      {/* 摘要弹窗 */}
      {showSummary && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl shadow-xl max-w-lg w-full mx-4 overflow-hidden">
            <div className="flex items-center justify-between p-4 border-b border-gray-100">
              <h3 className="font-medium text-gray-800">内容摘要</h3>
              <button onClick={() => setShowSummary(false)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-4">
              <p className="text-gray-700">{summary}</p>
              {rewritten && (
                <div className="mt-4 pt-4 border-t border-gray-100">
                  <h4 className="text-sm font-medium text-gray-500 mb-2">改写版本</h4>
                  <p className="text-gray-600">{rewritten}</p>
                </div>
              )}
            </div>
            <div className="flex justify-end gap-2 p-4 bg-gray-50">
              <button
                onClick={() => setRewritten('')}
                className="px-4 py-2 text-gray-600 hover:text-gray-700"
              >
                取消
              </button>
              <button
                onClick={() => {
                  const contentToSave = rewritten || summary;
                  saveToLibrary({ content: contentToSave }, 'material');
                  setShowSummary(false);
                }}
                className="px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700"
              >
                保存到素材库
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

// 独立页面视图
export const ResearcherView = ({ novels, selectedNovel, setSelectedNovel }) => {
  const [context, setContext] = useState('');

  return (
    <div className="h-full flex flex-col">
      <div className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="flex items-center gap-4">
          <select
            value={selectedNovel?.id || ''}
            onChange={(e) => setSelectedNovel(novels.find(n => n.id === e.target.value))}
            className="px-4 py-2 border border-gray-300 rounded-lg min-w-[200px]"
          >
            {novels.map(novel => (
              <option key={novel.id} value={novel.id}>{novel.title}</option>
            ))}
          </select>
          <h2 className="text-xl font-bold text-gray-800">Researcher 智能搜索</h2>
        </div>
      </div>

      <div className="flex-1 overflow-auto p-6 bg-gray-50">
        <div className="max-w-2xl mx-auto space-y-6">
          {/* 上下文输入 */}
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
            <h3 className="text-sm font-medium text-gray-500 mb-2">写作上下文（可选）</h3>
            <textarea
              value={context}
              onChange={(e) => setContext(e.target.value)}
              placeholder="粘贴当前的写作内容，系统可以自动检测知识盲区..."
              className="w-full h-32 p-3 border border-gray-300 rounded-lg resize-none focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          {/* Researcher 面板 */}
          <ResearcherPanel
            novelId={selectedNovel?.id}
            context={context}
          />
        </div>
      </div>
    </div>
  );
};

export default ResearcherPanel;