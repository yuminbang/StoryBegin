/**
 * CreationChainPanel - 创作链路展示组件
 *
 * 显示创作过程中的：
 * - 智能体决策
 * - 工具调用记录
 * - 伏笔处理
 * - 字数检查
 * - 爽点记录
 * - 风格应用
 */

import React, { useState, useEffect } from 'react';
import {
  GitBranch, Settings2, Zap, FileText, Users, CheckCircle,
  AlertCircle, ChevronDown, ChevronRight, Clock, Bot,
  Target, TrendingUp, Sparkles, BookOpen, PenTool, Eye
} from 'lucide-react';
import api from '../lib/api';

// 日志类型配置
const LOG_TYPE_CONFIG = {
  decision: { label: '决策', icon: GitBranch, color: 'blue' },
  tool_call: { label: '工具调用', icon: Settings2, color: 'purple' },
  foreshadow: { label: '伏笔', icon: Zap, color: 'amber' },
  word_count: { label: '字数', icon: FileText, color: 'green' },
  cool_point: { label: '爽点', icon: Sparkles, color: 'red' },
  style: { label: '风格', icon: PenTool, color: 'pink' },
  error: { label: '错误', icon: AlertCircle, color: 'red' },
  progress: { label: '进度', icon: TrendingUp, color: 'cyan' }
};

// 伏笔动作标签
const FORESHADOW_ACTION_LABELS = {
  create: { label: '埋设', color: 'bg-blue-100 text-blue-700' },
  strengthen: { label: '强化', color: 'bg-amber-100 text-amber-700' },
  payoff: { label: '回收', color: 'bg-green-100 text-green-700' },
  close: { label: '关闭', color: 'bg-slate-100 text-slate-700' }
};

// 爽点类型标签
const COOL_POINT_TYPES = {
  打脸: 'bg-red-100 text-red-700',
  逆袭: 'bg-orange-100 text-orange-700',
  装逼: 'bg-purple-100 text-purple-700',
  升级: 'bg-green-100 text-green-700',
  反转: 'bg-blue-100 text-blue-700'
};

// 单条日志组件
const LogItem = ({ log, isExpanded, onToggle }) => {
  const typeConfig = LOG_TYPE_CONFIG[log.log_type] || LOG_TYPE_CONFIG.progress;
  const Icon = typeConfig.icon;
  const colorClass = `text-${typeConfig.color}-600 bg-${typeConfig.color}-50`;

  return (
    <div className="border border-slate-100 rounded-lg overflow-hidden hover:shadow-sm transition-shadow">
      {/* 标题栏 */}
      <div
        className={`flex items-center gap-3 p-3 cursor-pointer ${isExpanded ? 'bg-slate-50' : 'bg-white'}`}
        onClick={onToggle}
      >
        <div className={`w-8 h-8 rounded-full flex items-center justify-center ${colorClass}`}>
          <Icon className="w-4 h-4" />
        </div>

        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="font-medium text-slate-800 text-sm truncate">{log.title}</span>
            {/* 伏笔动作标签 */}
            {log.foreshadow_action && (
              <span className={`text-[10px] px-1.5 py-0.5 rounded-full ${FORESHADOW_ACTION_LABELS[log.foreshadow_action]?.color || 'bg-slate-100'}`}>
                {FORESHADOW_ACTION_LABELS[log.foreshadow_action]?.label || log.foreshadow_action}
              </span>
            )}
            {/* 爽点类型标签 */}
            {log.cool_point_type && (
              <span className={`text-[10px] px-1.5 py-0.5 rounded-full ${COOL_POINT_TYPES[log.cool_point_type] || 'bg-slate-100'}`}>
                {log.cool_point_type}
              </span>
            )}
            {/* 字数状态标签 */}
            {log.word_count_status && (
              <span className={`text-[10px] px-1.5 py-0.5 rounded-full ${log.word_count_status === 'achieved' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}`}>
                {log.word_count_status === 'achieved' ? '达标' : '不足'}
              </span>
            )}
            {/* 工具状态标签 */}
            {log.tool_status && (
              <span className={`text-[10px] px-1.5 py-0.5 rounded-full ${log.tool_status === 'success' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}`}>
                {log.tool_status === 'success' ? '成功' : '失败'}
              </span>
            )}
          </div>
          {log.agent_name && (
            <div className="text-[10px] text-slate-400 mt-0.5 flex items-center gap-1">
              <Bot className="w-3 h-3" />
              {log.agent_name}
              {log.duration_ms && <span>· {log.duration_ms}ms</span>}
            </div>
          )}
        </div>

        <div className="flex items-center gap-2 text-slate-400">
          {log.created_at && (
            <span className="text-[10px]">
              {new Date(log.created_at).toLocaleTimeString()}
            </span>
          )}
          {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
        </div>
      </div>

      {/* 展开详情 */}
      {isExpanded && (
        <div className="border-t border-slate-100 bg-slate-50/50 p-3 text-xs space-y-2">
          {/* 描述 */}
          {log.description && (
            <div className="text-slate-600">
              {log.description}
            </div>
          )}

          {/* 工具调用详情 */}
          {log.log_type === 'tool_call' && (
            <div className="space-y-2">
              {log.tool_input && (
                <div className="bg-slate-100 rounded p-2">
                  <div className="font-bold text-slate-400 text-[10px] mb-1">输入参数</div>
                  <pre className="text-slate-600 whitespace-pre-wrap break-all font-mono text-[11px]">
                    {typeof log.tool_input === 'object' ? JSON.stringify(log.tool_input, null, 2) : log.tool_input}
                  </pre>
                </div>
              )}
              {log.tool_output && (
                <div className="bg-slate-100 rounded p-2">
                  <div className="font-bold text-slate-400 text-[10px] mb-1">输出结果</div>
                  <pre className="text-slate-600 whitespace-pre-wrap break-all font-mono text-[11px] max-h-40 overflow-y-auto">
                    {log.tool_output}
                  </pre>
                </div>
              )}
            </div>
          )}

          {/* 字数详情 */}
          {log.log_type === 'word_count' && (
            <div className="flex items-center gap-4">
              <div>
                <span className="text-slate-400">实际字数: </span>
                <span className={`font-bold ${log.word_count >= log.target_word_count ? 'text-green-600' : 'text-red-600'}`}>
                  {log.word_count}
                </span>
              </div>
              <div>
                <span className="text-slate-400">目标字数: </span>
                <span className="font-bold text-slate-700">{log.target_word_count}</span>
              </div>
              {log.word_count < log.target_word_count && (
                <div className="text-red-500">
                  差 {log.target_word_count - log.word_count} 字
                </div>
              )}
            </div>
          )}

          {/* 伏笔详情 */}
          {log.log_type === 'foreshadow' && (
            <div className="text-slate-600">
              <div className="flex items-center gap-2">
                <Zap className="w-3 h-3 text-amber-500" />
                <span>{log.foreshadow_title}</span>
              </div>
              {log.foreshadow_id && (
                <div className="text-[10px] text-slate-400 mt-1">ID: {log.foreshadow_id.substring(0, 8)}...</div>
              )}
            </div>
          )}

          {/* 爽点详情 */}
          {log.log_type === 'cool_point' && (
            <div className="flex items-center gap-2">
              <Sparkles className="w-3 h-3 text-red-500" />
              <span className="text-slate-600">{log.cool_point_type}</span>
              {log.cool_point_score && (
                <span className="text-amber-600 font-bold">评分: {log.cool_point_score}/5</span>
              )}
            </div>
          )}

          {/* 风格详情 */}
          {log.log_type === 'style' && (
            <div className="flex items-center gap-2">
              <PenTool className="w-3 h-3 text-pink-500" />
              <span className="text-slate-600">{log.style_name}</span>
              {log.style_intensity && (
                <span className="text-pink-600">强度: {Math.round(log.style_intensity * 100)}%</span>
              )}
            </div>
          )}

          {/* 错误信息 */}
          {log.error_message && (
            <div className="bg-red-50 text-red-600 rounded p-2 flex items-start gap-2">
              <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
              <div>{log.error_message}</div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

// 创作链路主组件
const CreationChainPanel = ({ taskId, novelId }) => {
  const [logs, setLogs] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);
  const [expandedIds, setExpandedIds] = useState(new Set());
  const [filterType, setFilterType] = useState(null);

  // 获取创作链路
  useEffect(() => {
    const fetchChain = async () => {
      if (!taskId && !novelId) return;

      setLoading(true);
      try {
        // 获取日志
        const logUrl = taskId
          ? `/agent/tasks/${taskId}/chain`
          : `/agent/tasks/novels/${novelId}/chain`;
        const logRes = await api.get(logUrl);
        setLogs(logRes.data.logs || []);

        // 获取摘要
        const summaryUrl = taskId
          ? `/agent/tasks/${taskId}/chain/summary`
          : `/agent/tasks/novels/${novelId}/chain/summary`;
        const summaryRes = await api.get(summaryUrl);
        setSummary(summaryRes.data);
      } catch (error) {
        console.error('Failed to fetch creation chain:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchChain();
    // 每 5 秒刷新一次
    const interval = setInterval(fetchChain, 5000);
    return () => clearInterval(interval);
  }, [taskId, novelId]);

  const toggleExpand = (logId) => {
    setExpandedIds(prev => {
      const next = new Set(prev);
      if (next.has(logId)) {
        next.delete(logId);
      } else {
        next.add(logId);
      }
      return next;
    });
  };

  // 过滤日志
  const filteredLogs = filterType
    ? logs.filter(log => log.log_type === filterType)
    : logs;

  return (
    <div className="h-full flex flex-col">
      {/* 标题栏 */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-200 bg-white">
        <h3 className="font-bold text-slate-800 flex items-center gap-2">
          <GitBranch className="w-5 h-5 text-brand-600" />
          创作链路
        </h3>
        {summary && (
          <div className="flex items-center gap-3 text-xs text-slate-500">
            <span className="flex items-center gap-1">
              <Settings2 className="w-3 h-3" />
              {summary.tool_calls} 工具
            </span>
            <span className="flex items-center gap-1">
              <Zap className="w-3 h-3 text-amber-500" />
              {summary.foreshadows} 伏笔
            </span>
            <span className="flex items-center gap-1">
              <Sparkles className="w-3 h-3 text-red-500" />
              {summary.cool_points} 爽点
            </span>
          </div>
        )}
      </div>

      {/* 过滤器 */}
      <div className="flex items-center gap-2 px-4 py-2 bg-slate-50 border-b border-slate-100 text-xs overflow-x-auto">
        <button
          onClick={() => setFilterType(null)}
          className={`px-2 py-1 rounded-full whitespace-nowrap ${!filterType ? 'bg-brand-100 text-brand-700' : 'bg-white text-slate-500 hover:bg-slate-100'}`}
        >
          全部
        </button>
        {Object.entries(LOG_TYPE_CONFIG).map(([type, config]) => (
          <button
            key={type}
            onClick={() => setFilterType(type)}
            className={`px-2 py-1 rounded-full whitespace-nowrap ${filterType === type ? 'bg-brand-100 text-brand-700' : 'bg-white text-slate-500 hover:bg-slate-100'}`}
          >
            {config.label}
          </button>
        ))}
      </div>

      {/* 统计摘要 */}
      {summary && (
        <div className="grid grid-cols-4 gap-2 px-4 py-3 bg-white border-b border-slate-100">
          <div className="text-center">
            <div className="text-lg font-bold text-brand-600">{summary.total_logs}</div>
            <div className="text-[10px] text-slate-400">总记录</div>
          </div>
          <div className="text-center">
            <div className="text-lg font-bold text-green-600">
              {Math.round(summary.word_count_achievement_rate * 100)}%
            </div>
            <div className="text-[10px] text-slate-400">字数达标率</div>
          </div>
          <div className="text-center">
            <div className="text-lg font-bold text-amber-600">
              {summary.foreshadow_actions?.created || 0}
            </div>
            <div className="text-[10px] text-slate-400">埋设伏笔</div>
          </div>
          <div className="text-center">
            <div className="text-lg font-bold text-purple-600">
              {summary.foreshadow_actions?.payoff || 0}
            </div>
            <div className="text-[10px] text-slate-400">回收伏笔</div>
          </div>
        </div>
      )}

      {/* 日志列表 */}
      <div className="flex-1 overflow-y-auto p-4 space-y-2 bg-slate-50">
        {loading ? (
          <div className="flex justify-center items-center h-32 text-slate-400">
            <div className="animate-spin w-6 h-6 border-2 border-brand-500 border-t-transparent rounded-full mr-2"></div>
            加载中...
          </div>
        ) : filteredLogs.length === 0 ? (
          <div className="text-center text-slate-400 py-8">
            <GitBranch className="w-12 h-12 mx-auto mb-2 text-slate-200" />
            <p className="text-sm">暂无创作链路记录</p>
            <p className="text-xs text-slate-300 mt-1">开始创作后会自动记录</p>
          </div>
        ) : (
          filteredLogs.map((log, index) => (
            <LogItem
              key={log.id || index}
              log={log}
              isExpanded={expandedIds.has(log.id)}
              onToggle={() => toggleExpand(log.id)}
            />
          ))
        )}
      </div>
    </div>
  );
};

export default CreationChainPanel;