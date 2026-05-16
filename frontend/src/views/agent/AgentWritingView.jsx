
import React, { useState, useEffect, useRef, useMemo } from 'react';
import { Play, Pause, RefreshCw, Send, CheckCircle, AlertCircle, Edit3, MessageSquare, BookOpen, Clock, User, Bot, Sparkles, ChevronDown, ChevronRight, Loader2, Terminal, History, Plus, Trash2, FileText, PenTool, Lightbulb, Rocket, Zap, Globe, Users, GitBranch, Search, Wand2, FileEdit, Settings2, Eye, LayoutGrid } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import api from '../../lib/api';
import { useToast } from '../../components/Toast';
import CreationChainPanel from '../../components/CreationChainPanel';

// 进度步骤配置 - 更细化的步骤
const PROGRESS_STEPS = [
  { id: 'analyze', label: '分析需求', icon: Lightbulb, description: '理解用户意图' },
  { id: 'retrieve', label: '检索上下文', icon: Search, description: '获取小说、角色、章节等信息' },
  { id: 'plan', label: '规划结构', icon: GitBranch, description: '制定写作计划或大纲' },
  { id: 'tool_call', label: '执行工具', icon: Settings2, description: '调用工具处理数据' },
  { id: 'generate', label: '生成内容', icon: PenTool, description: 'AI创作文本内容' },
  { id: 'review', label: '审核优化', icon: CheckCircle, description: '检查并优化输出' },
];

// Agent节点名称映射（中文）
const AGENT_NAMES = {
  'director': '调度器',
  'outline_agent': '大纲专家',
  'world_builder': '世界观构建师',
  'character_agent': '角色设计师',
  'chapter_planner': '章节规划师',
  'writer_agent': '写作专家',
  'reviewer_agent': '审核专家',
  'editor_agent': '编辑专家',
  'general_assistant': '通用助手',
};

// 工具名称映射（中文）
const TOOL_NAMES = {
  'get_novel': '获取小说信息',
  'update_novel': '更新小说',
  'create_novel': '创建小说',
  'get_chapter': '获取章节',
  'create_chapter': '创建章节',
  'update_chapter': '更新章节',
  'get_character': '获取角色',
  'create_character': '创建角色',
  'update_character': '更新角色',
  'get_world': '获取世界观',
  'create_world_node': '创建世界节点',
  'update_world_node': '更新世界节点',
  'get_outline': '获取大纲',
  'generate_outline': '生成大纲',
  'update_outline': '更新大纲',
  'search_inspiration': '搜索灵感',
  'get_author_style': '获取写作风格',
  'web_search': '网络搜索',
  'write_chapter': '撰写章节',
};

// 获取工具的中文名称
const getToolDisplayName = (toolName) => {
  const name = toolName?.toLowerCase() || '';
  // 先尝试精确匹配
  if (TOOL_NAMES[name]) return TOOL_NAMES[name];
  // 模糊匹配
  for (const [key, value] of Object.entries(TOOL_NAMES)) {
    if (name.includes(key) || key.includes(name)) return value;
  }
  return toolName; // 返回原名
};

// 任务进度面板组件
const TaskProgressPanel = ({ streamMessages, isProcessing }) => {
  // 使用 useMemo 优化性能
  const progressState = useMemo(() => {
    const completedSteps = [];
    const toolCalls = [];
    let currentAgent = null;

    // 从流消息中解析进度
    streamMessages.forEach(msg => {
      // 记录当前agent
      if (msg.type === 'agent') {
        currentAgent = msg.content;
      }

      // 记录工具调用
      if (msg.type === 'tool_call') {
        toolCalls.push({
          tool: msg.tool,
          status: msg.status,
          input: msg.input,
          output: msg.output
        });

        // 根据工具类型更新步骤进度
        const toolName = msg.tool?.toLowerCase() || '';

        // 检索类工具
        if (toolName.includes('get_') || toolName.includes('search')) {
          if (!completedSteps.includes('retrieve')) completedSteps.push('retrieve');
        }
        // 创建/生成类工具
        else if (toolName.includes('create_') || toolName.includes('generate_') || toolName.includes('update_')) {
          if (!completedSteps.includes('tool_call')) completedSteps.push('tool_call');
          if (!completedSteps.includes('generate')) completedSteps.push('generate');
        }
        // 规划类工具
        else if (toolName.includes('plan') || toolName.includes('outline')) {
          if (!completedSteps.includes('plan')) completedSteps.push('plan');
        }
      }
    });

    // 如果有处理中的消息，说明正在分析
    if (isProcessing && streamMessages.length === 0) {
      completedSteps.push('analyze');
    }

    // 如果有工具调用完成，说明执行了工具
    if (toolCalls.some(t => t.status === 'completed')) {
      if (!completedSteps.includes('tool_call')) completedSteps.push('tool_call');
    }

    // 如果有正在运行的工具
    if (toolCalls.some(t => t.status === 'running')) {
      if (!completedSteps.includes('retrieve')) completedSteps.push('retrieve');
    }

    // 获取当前正在运行的工具
    const runningTool = toolCalls.find(t => t.status === 'running');
    const completedToolCount = toolCalls.filter(t => t.status === 'completed').length;

    return {
      completedSteps,
      toolCalls,
      currentAgent,
      runningTool,
      completedToolCount,
      totalToolCalls: toolCalls.length
    };
  }, [streamMessages, isProcessing]);

  const { completedSteps, toolCalls, currentAgent, runningTool, completedToolCount, totalToolCalls } = progressState;

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
      {/* 标题 */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Loader2 className="w-5 h-5 text-brand-500 animate-spin" />
          <h4 className="font-semibold text-slate-800">AI 正在工作...</h4>
        </div>
        {currentAgent && (
          <span className="text-xs bg-violet-100 text-violet-700 px-2 py-1 rounded-full flex items-center gap-1">
            <Bot className="w-3 h-3" />
            {AGENT_NAMES[currentAgent] || currentAgent}
          </span>
        )}
      </div>

      {/* 步骤进度条 */}
      <div className="flex items-center gap-1 mb-6">
        {PROGRESS_STEPS.map((step, index) => {
          const isCompleted = completedSteps.includes(step.id);
          const isCurrent = isCompleted && index === completedSteps.length - 1;

          return (
            <React.Fragment key={step.id}>
              <div
                className={`flex-1 h-2 rounded-full transition-all duration-300 ${
                  isCompleted ? 'bg-green-400' : isCurrent ? 'bg-brand-400 animate-pulse' : 'bg-slate-200'
                }`}
              />
              {index < PROGRESS_STEPS.length - 1 && (
                <ChevronRight className={`w-3 h-3 ${isCompleted ? 'text-green-400' : 'text-slate-300'}`} />
              )}
            </React.Fragment>
          );
        })}
      </div>

      {/* 步骤详情 */}
      <div className="space-y-2 mb-4">
        {PROGRESS_STEPS.map((step) => {
          const isCompleted = completedSteps.includes(step.id);
          const isCurrent = isCompleted && completedSteps.indexOf(step.id) === completedSteps.length - 1;
          const Icon = step.icon;

          return (
            <div
              key={step.id}
              className={`flex items-center gap-3 p-2 rounded-lg transition-all duration-200 ${
                isCurrent ? 'bg-brand-50 border border-brand-100' : isCompleted ? 'bg-green-50/50' : ''
              }`}
            >
              <div className={`w-7 h-7 rounded-full flex items-center justify-center transition-colors ${
                isCurrent
                  ? 'bg-brand-500 text-white'
                  : isCompleted
                    ? 'bg-green-500 text-white'
                    : 'bg-slate-100 text-slate-400'
              }`}>
                {isCurrent ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : isCompleted ? (
                  <CheckCircle className="w-3.5 h-3.5" />
                ) : (
                  <Icon className="w-3.5 h-3.5" />
                )}
              </div>
              <div className="flex-1">
                <span className={`text-sm font-medium ${
                  isCurrent ? 'text-brand-700' : isCompleted ? 'text-green-700' : 'text-slate-400'
                }`}>
                  {step.label}
                </span>
                {isCurrent && (
                  <p className="text-xs text-slate-500">{step.description}</p>
                )}
              </div>
              {isCurrent && (
                <div className="flex gap-1">
                  <span className="w-1.5 h-1.5 bg-brand-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></span>
                  <span className="w-1.5 h-1.5 bg-brand-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></span>
                  <span className="w-1.5 h-1.5 bg-brand-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></span>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* 工具调用详情 */}
      {toolCalls.length > 0 && (
        <div className="border-t border-slate-100 pt-4">
          <div className="flex items-center justify-between mb-2">
            <h5 className="text-xs font-semibold text-slate-500 uppercase tracking-wider flex items-center gap-1">
              <Settings2 className="w-3 h-3" />
              工具调用
            </h5>
            <span className="text-xs text-slate-400">
              {completedToolCount}/{totalToolCalls} 完成
            </span>
          </div>

          <div className="space-y-2 max-h-40 overflow-y-auto">
            {toolCalls.map((tool, idx) => (
              <div
                key={idx}
                className={`flex items-center gap-2 p-2 rounded-lg text-xs ${
                  tool.status === 'running'
                    ? 'bg-blue-50 border border-blue-100'
                    : 'bg-slate-50 border border-slate-100'
                }`}
              >
                {tool.status === 'running' ? (
                  <Loader2 className="w-3 h-3 text-blue-500 animate-spin" />
                ) : (
                  <CheckCircle className="w-3 h-3 text-green-500" />
                )}
                <code className="bg-white px-1.5 py-0.5 rounded text-slate-600 font-mono text-[11px]">
                  {getToolDisplayName(tool.tool)}
                </code>
                {tool.status === 'running' && (
                  <span className="text-blue-500 animate-pulse">执行中...</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 当前正在运行的工具详情 */}
      {runningTool && (
        <div className="mt-3 p-3 bg-blue-50 rounded-lg border border-blue-100">
          <div className="flex items-center gap-2 text-sm text-blue-700">
            <Terminal className="w-4 h-4" />
            <span>正在执行: </span>
            <code className="bg-white px-2 py-0.5 rounded font-mono text-blue-600">
              {getToolDisplayName(runningTool.tool)}
            </code>
          </div>
        </div>
      )}
    </div>
  );
};
const QuickActionCard = ({ icon: Icon, title, description, onClick, color = 'brand' }) => (
  <button
    onClick={onClick}
    className={`group p-5 bg-white rounded-xl border border-slate-200 hover:border-${color}-300 hover:shadow-lg transition-all text-left`}
  >
    <div className={`w-12 h-12 rounded-lg bg-${color}-50 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform`}>
      <Icon className={`w-6 h-6 text-${color}-500`} />
    </div>
    <h4 className="font-semibold text-slate-800 mb-1">{title}</h4>
    <p className="text-sm text-slate-500">{description}</p>
  </button>
);

// 最近小说卡片
const RecentNovelCard = ({ novel, onClick }) => (
  <button
    onClick={onClick}
    className="w-full p-3 bg-white rounded-lg border border-slate-200 hover:border-brand-300 hover:shadow-md transition-all text-left group"
  >
    <div className="flex items-start gap-3">
      <div className="w-10 h-10 rounded-lg bg-brand-50 flex items-center justify-center shrink-0">
        <BookOpen className="w-5 h-5 text-brand-500" />
      </div>
      <div className="flex-1 min-w-0">
        <h5 className="font-medium text-slate-800 truncate group-hover:text-brand-600 transition-colors">{novel.title}</h5>
        <p className="text-xs text-slate-400 mt-0.5">
          {novel.current_words || 0} 字 · {novel.current_chapters || 0} 章
        </p>
      </div>
      <span className="text-[10px] text-slate-400 bg-slate-100 px-2 py-1 rounded-full">
        {novel.status}
      </span>
    </div>
  </button>
);

// 欢迎引导面板组件
const WelcomePanel = ({ novels, onQuickAction, onSelectNovel }) => {
  const recentNovels = novels?.slice(0, 3) || [];

  return (
    <div className="flex flex-col items-center justify-center p-8 min-h-full">
      <div className="max-w-2xl w-full py-4">
        {/* 欢迎标题 */}
        <div className="text-center mb-8">
          <div className="w-16 h-16 bg-gradient-to-br from-brand-500 to-brand-600 rounded-2xl flex items-center justify-center mx-auto mb-4 shadow-lg shadow-brand-500/30">
            <Sparkles className="w-8 h-8 text-white" />
          </div>
          <h3 className="text-2xl font-serif font-bold text-slate-800 mb-2">开始你的创作之旅</h3>
          <p className="text-slate-500">选择下方操作开始，或在右侧聊天框直接描述你的需求</p>
        </div>

        {/* 快捷操作 */}
        <div className="grid grid-cols-2 gap-4 mb-8">
          <QuickActionCard
            icon={PenTool}
            title="创建新小说"
            description="开始创作一部全新的小说"
            onClick={() => onQuickAction('create_novel')}
          />
          <QuickActionCard
            icon={Lightbulb}
            title="获取灵感"
            description="让AI帮你构思故事创意"
            onClick={() => onQuickAction('get_inspiration')}
            color="amber"
          />
          <QuickActionCard
            icon={FileText}
            title="续写章节"
            description="继续编写已有的章节"
            onClick={() => onQuickAction('continue_writing')}
            color="emerald"
          />
          <QuickActionCard
            icon={Rocket}
            title="智能大纲"
            description="生成小说整体框架"
            onClick={() => onQuickAction('generate_outline')}
            color="violet"
          />
        </div>

        {/* 最近编辑 */}
        {recentNovels.length > 0 && (
          <div className="bg-slate-50 rounded-xl p-4 border border-slate-100">
            <h4 className="text-sm font-semibold text-slate-600 mb-3 flex items-center gap-2">
              <Clock className="w-4 h-4" />
              最近编辑
            </h4>
            <div className="space-y-2">
              {recentNovels.map(novel => (
                <RecentNovelCard
                  key={novel.id}
                  novel={novel}
                  onClick={() => onSelectNovel(novel)}
                />
              ))}
            </div>
          </div>
        )}

        {/* 提示信息 */}
        <div className="mt-6 text-center">
          <p className="text-xs text-slate-400 flex items-center justify-center gap-1">
            <Zap className="w-3 h-3" />
            按 Enter 发送消息，Shift + Enter 换行
          </p>
        </div>
      </div>
    </div>
  );
};

const ToolMessage = ({ tool, input, output, status, startTime, endTime }) => {
  const [expanded, setExpanded] = useState(false);
  const duration = endTime && startTime ? ((endTime - startTime) / 1000).toFixed(2) + 's' : '';

  // Format input/output if they are objects
  const formatContent = (content) => {
      if (typeof content === 'object') return JSON.stringify(content, null, 2);
      return content;
  };

  return (
    <div className="w-full max-w-[85%] mx-auto my-2">
      <div
        className={`flex items-center gap-2 text-xs border rounded-lg px-3 py-2 cursor-pointer transition-colors ${
            status === 'running'
                ? 'bg-blue-50 border-blue-100 text-blue-700'
                : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
        }`}
        onClick={() => setExpanded(!expanded)}
      >
        {status === 'running' ? (
          <Loader2 className="w-3 h-3 animate-spin text-blue-500" />
        ) : (
          <CheckCircle className="w-3 h-3 text-green-500" />
        )}
        <span className="font-medium flex-1 flex items-center gap-2">
            {status === 'running' ? `正在调用工具 ${tool}...` : `工具调用完成: ${tool}`}
            {duration && <span className="text-[10px] text-slate-400 font-normal">({duration})</span>}
        </span>
        {expanded ? <ChevronDown className="w-3 h-3 text-slate-400" /> : <ChevronRight className="w-3 h-3 text-slate-400" />}
      </div>

      {expanded && (
        <div className="mt-1 ml-2 pl-3 border-l-2 border-slate-100 text-xs space-y-2 animate-in slide-in-from-top-1 duration-200">
          <div className="bg-slate-50 rounded p-2 font-mono text-slate-600 break-all overflow-x-auto">
            <div className="font-bold text-slate-400 text-[10px] mb-1 flex items-center gap-1">
                <Terminal className="w-3 h-3" /> INPUT
            </div>
            <pre className="whitespace-pre-wrap">{formatContent(input)}</pre>
          </div>
          {output && (
             <div className="bg-slate-50 rounded p-2 font-mono text-slate-600 break-all overflow-x-auto">
                <div className="font-bold text-slate-400 text-[10px] mb-1 flex items-center gap-1">
                    <Terminal className="w-3 h-3" /> OUTPUT
                </div>
                <pre className="whitespace-pre-wrap">{formatContent(output)}</pre>
             </div>
          )}
        </div>
      )}
    </div>
  );
};

export const AgentWritingView = ({ novels, selectedNovel, setSelectedNovel, fetchNovels }) => {
  const { addToast } = useToast();
  
  // State
  const [activeTaskId, setActiveTaskId] = useState(null);
  const activeTaskIdRef = useRef(activeTaskId);
  const [taskStatus, setTaskStatus] = useState(null);
  const [userInput, setUserInput] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const messagesEndRef = useRef(null);
  const scrollContainerRef = useRef(null);
  const shouldAutoScrollRef = useRef(true);
  
  // Sync Ref with State
  useEffect(() => {
      activeTaskIdRef.current = activeTaskId;
  }, [activeTaskId]);

  // Stream & Polling
  const [pollingInterval, setPollingInterval] = useState(null);
  const [streamMessages, setStreamMessages] = useState([]);
  const eventSourceRef = useRef(null);
  
  // History State
  const [historyTasks, setHistoryTasks] = useState([]);
  const [showHistory, setShowHistory] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);

  // 创作链路视图状态
  const [showChainView, setShowChainView] = useState(false);

  // Load active task when novel changes
  useEffect(() => {
      // 1. Cleanup previous state
      stopPolling();
      closeStream();
      setStreamMessages([]);
      setTaskStatus(null);
      setActiveTaskId(null);
      setUserInput('');
      shouldAutoScrollRef.current = true; // Reset scroll behavior
      setIsProcessing(false);
      setHistoryTasks([]); // Clear history list

      // 2. Load task for current novel
      if (selectedNovel) {
          fetchHistoryTasks(selectedNovel.id);
          const storedTaskId = localStorage.getItem(`agent_task_id_${selectedNovel.id}`);
          if (storedTaskId) {
              setActiveTaskId(storedTaskId);
              startPolling(storedTaskId);
              connectToStream(storedTaskId);
          }
      } else {
          // Load general task for creation flow
          const storedTaskId = localStorage.getItem('agent_task_id_general');
          if (storedTaskId) {
              setActiveTaskId(storedTaskId);
              startPolling(storedTaskId);
              connectToStream(storedTaskId);
          }
      }
  }, [selectedNovel]); // Re-run when novel changes

  const fetchHistoryTasks = async (novelId) => {
      setLoadingHistory(true);
      try {
          const response = await api.get('/agent/tasks', { params: { novel_id: novelId, limit: 10 } });
          setHistoryTasks(response.data.items);
      } catch (error) {
          console.error("Failed to fetch history:", error);
      } finally {
          setLoadingHistory(false);
      }
  };
  
  const handleSwitchTask = (taskId) => {
      if (taskId === activeTaskId) return;
      
      // Stop current
      stopPolling();
      closeStream();
      setStreamMessages([]);
      shouldAutoScrollRef.current = true;
      setIsProcessing(false);
      
      // Switch
      setActiveTaskId(taskId);
      if (selectedNovel) {
          localStorage.setItem(`agent_task_id_${selectedNovel.id}`, taskId);
      }
      
      // Start new
      fetchTaskStatus(taskId);
      // Optional: connect stream if it's still running, but usually history items are done.
      // However, user might switch back to a running task.
      connectToStream(taskId);
      
      setShowHistory(false);
  };
  
  const handleStartNewChat = () => {
      handleResetTask();
      setShowHistory(false);
      // Refresh history list so the previous one appears there
      fetchHistoryTasks(selectedNovel?.id);
  };

  const handleDeleteTask = async (e, taskId) => {
      e.stopPropagation(); // Prevent triggering switchTask
      if (!window.confirm("确定要删除这条对话记录吗？")) return;
      
      try {
          await api.delete(`/agent/tasks/${taskId}`);
          addToast("删除成功", "success");
          
          // Refresh list
          // Wait a bit to ensure deletion is processed
          setTimeout(() => fetchHistoryTasks(selectedNovel?.id), 200);
          
          // If deleted active task, reset
          if (activeTaskId === taskId) {
              handleResetTask();
          }
      } catch (error) {
          console.error("Failed to delete task:", error);
          addToast("删除失败", "error");
      }
  };

  // Handle user scroll behavior
  const handleScroll = () => {
      if (scrollContainerRef.current) {
          const { scrollTop, scrollHeight, clientHeight } = scrollContainerRef.current;
          // If user scrolls up more than 100px from bottom, stop auto-scrolling
          const isNearBottom = scrollHeight - scrollTop - clientHeight < 100;
          shouldAutoScrollRef.current = isNearBottom;
      }
  };

  // Scroll to bottom when new messages arrive, ONLY if user is already at bottom
  useEffect(() => {
    if (shouldAutoScrollRef.current) {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [taskStatus?.messages, streamMessages]);

  const connectToStream = (taskId) => {
      closeStream();
      const es = new EventSource(`/api/agent/tasks/${taskId}/stream`);
      eventSourceRef.current = es;
      
      es.addEventListener("token", (e) => {
          try {
              // Try parsing as JSON first (standard behavior)
              let token;
              try {
                  token = JSON.parse(e.data);
              } catch (parseError) {
                  console.warn("Token JSON parse failed, using raw data:", e.data, parseError);
                  // Fallback: use raw data if it looks like a string token (remove quotes if present)
                  token = e.data;
                  if (token.startsWith('"') && token.endsWith('"')) {
                      token = token.slice(1, -1);
                  }
              }
              
              setStreamMessages(prev => {
                  const last = prev[prev.length - 1];
                  if (last && last.type === 'token') {
                      return [...prev.slice(0, -1), { ...last, content: last.content + token }];
                  } else {
                      return [...prev, { type: 'token', content: token }];
                  }
              });
          } catch (err) {
              console.error("Error processing token event:", err);
          }
      });

      es.addEventListener("tool_start", (e) => {
          const data = JSON.parse(e.data);
          setStreamMessages(prev => [
              ...prev, 
              { 
                  type: 'tool_call', 
                  id: data.run_id, 
                  tool: data.tool, 
                  input: data.input, 
                  status: 'running',
                  startTime: Date.now()
              }
          ]);
      });
      
      es.addEventListener("tool_end", (e) => {
          const data = JSON.parse(e.data);
          const output = data.output || "";
          
          setStreamMessages(prev => {
              // Find the tool call with matching run_id
              const index = prev.findIndex(m => m.type === 'tool_call' && m.id === data.run_id);
              if (index !== -1) {
                  const newMsgs = [...prev];
                  newMsgs[index] = {
                      ...newMsgs[index],
                      status: 'completed',
                      output: output,
                      endTime: Date.now()
                  };
                  return newMsgs;
              }
              // If not found (fallback), append as result
              return [...prev, { type: 'tool_result', content: output }]; 
          });
          
          // If novel created, updated, or deleted, refresh the list
          if (output.includes("成功创建小说") || output.includes("成功更新小说信息") || output.includes("成功删除小说")) {
              fetchNovels();
          }
      });
      
      es.addEventListener("agent_start", (e) => {
          const data = JSON.parse(e.data);
          setStreamMessages(prev => [...prev, { type: 'agent', content: `${data.agent}` }]);
      });
      
      es.addEventListener("workflow_end", (e) => {
          // Close stream immediately to prevent browser from reporting connection error
          // when server closes the response.
          es.close();

          // Workflow finished this turn
          // ALWAYS set isProcessing to false first, then fetch status
          setIsProcessing(false);

          // Clear stream messages after a short delay to avoid flickering
          // and fetch final status
          setTimeout(() => {
              fetchTaskStatus(taskId).then(() => {
                  setStreamMessages([]);
              }).catch(err => {
                  console.error('Failed to fetch final status:', err);
                  // Still clear stream messages even if fetch fails
                  setStreamMessages([]);
              });
          }, 100);
      });
      
      // Handle explicit task errors from backend
      es.addEventListener("task_error", (e) => {
          console.error("Task Error Event:", e);
          setIsProcessing(false);
          es.close(); // Close on error
          
          try {
             // e.data is JSON string of the error message string
             const errorMsg = JSON.parse(e.data);
             addToast(`Task Error: ${errorMsg}`, 'error');
             setStreamMessages(prev => [...prev, { type: 'error', content: `❌ Error: ${errorMsg}` }]);
          } catch (err) {
             addToast(`Task Error: ${e.data}`, 'error');
             setStreamMessages(prev => [...prev, { type: 'error', content: `❌ Error: ${e.data}` }]);
          }
      });

      // Handle connection errors
      es.addEventListener("error", (e) => {
          if (e.target.readyState === EventSource.CLOSED) {
              // Normal closure
              console.log("SSE Connection Closed");
          } else {
              // If the connection was closed by our code (workflow_end), this might still fire 
              // depending on browser timing, so we check readyState.
              // We log as warn to differentiate from critical errors.
              console.warn("SSE Connection Signal:", e);
              setIsProcessing(false);
          }
      });
  };

  const closeStream = () => {
      if (eventSourceRef.current) {
          eventSourceRef.current.close();
          eventSourceRef.current = null;
      }
  };

  const startPolling = (taskId) => {
      stopPolling();
      const interval = setInterval(() => fetchTaskStatus(taskId), 3000);
      setPollingInterval(interval);
      fetchTaskStatus(taskId); // Initial fetch
  };

  const stopPolling = () => {
      if (pollingInterval) clearInterval(pollingInterval);
      setPollingInterval(null);
  };

  const fetchTaskStatus = async (taskId) => {
      try {
          const response = await api.get(`/agent/tasks/${taskId}`);
          
          // Guard: If task changed while fetching, ignore
          if (taskId !== activeTaskIdRef.current) return;
          
          setTaskStatus(response.data);
      } catch (error) {
          // If task changed while fetching, ignore error
          if (taskId !== activeTaskIdRef.current) return;
          
          console.error('Failed to fetch task status:', error);
          if (error.response && error.response.status === 404) {
              // Task might be deleted or belongs to another user
              // Stop polling to prevent infinite 404 loop
              stopPolling();
              
              // Clear invalid ID from storage
              if (selectedNovel) {
                  const storedId = localStorage.getItem(`agent_task_id_${selectedNovel.id}`);
                  if (storedId === taskId) {
                      localStorage.removeItem(`agent_task_id_${selectedNovel.id}`);
                  }
              } else {
                  const storedId = localStorage.getItem('agent_task_id_general');
                  if (storedId === taskId) {
                      localStorage.removeItem('agent_task_id_general');
                  }
              }
              setActiveTaskId(null);
              setTaskStatus(null); // Reset UI to empty state
          }
      }
  };
  
  const handleResetTask = () => {
      stopPolling();
      closeStream();
      setStreamMessages([]);
      setActiveTaskId(null);
      setTaskStatus(null);
      setIsProcessing(false);
      if (selectedNovel) {
          localStorage.removeItem(`agent_task_id_${selectedNovel.id}`);
      } else {
          localStorage.removeItem('agent_task_id_general');
      }
  };

  const handleSendMessage = async (content = null) => {
      const message = content || userInput;
      if (!message.trim() || isProcessing) return;

      if (!content) setUserInput('');

      setIsProcessing(true);

      // IMPORTANT: Clear stream messages first to avoid showing old content
      // from previous turns when starting a new message
      setStreamMessages([]);

      // Optimistic update: show user message immediately
      setStreamMessages([{ type: 'user', content: message }]);

      // Force scroll to bottom when user sends message
      shouldAutoScrollRef.current = true;
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });

      try {
          if (!activeTaskId) {
              // Create new task
              const payload = {
                  user_prompt: message
              };

              if (selectedNovel) {
                  payload.novel_id = selectedNovel.id;
              }

              const response = await api.post('/agent/tasks', payload);
              const newTask = response.data;
              setActiveTaskId(newTask.task_id);

              if (selectedNovel) {
                  localStorage.setItem(`agent_task_id_${selectedNovel.id}`, newTask.task_id);
              } else {
                  // Store temporary task ID for non-novel session
                  localStorage.setItem('agent_task_id_general', newTask.task_id);
              }

              setTaskStatus(newTask);
              if (showHistory) fetchHistoryTasks(selectedNovel?.id);
              startPolling(newTask.task_id);
              connectToStream(newTask.task_id);
          } else {
              // Continue conversation
              // Re-connect stream for subsequent turns to get real-time updates and agent events
              connectToStream(activeTaskId);

              await api.post(`/agent/tasks/${activeTaskId}/input`, {
                  action: 'revise',
                  feedback: message
              });

              // Start polling as backup
              startPolling(activeTaskId);
          }
      } catch (error) {
          console.error('Failed to send message:', error);
          addToast('发送失败', 'error');
          if (!content) setUserInput(message);
          setIsProcessing(false);
      }
  };

  // Combine history and stream for display with deduplication and structure parsing
  const displayMessages = (() => {
      const history = taskStatus?.messages || [];
      const result = [];
      const toolMap = new Map(); // id -> tool message object

      // Check if we have active stream tokens being received
      const hasActiveStreamTokens = streamMessages.some(m => m.type === 'token');
      // Get the accumulated stream content
      const streamTokenContent = streamMessages
          .filter(m => m.type === 'token')
          .map(m => m.content)
          .join('');

      // 1. Process History
      history.forEach((msg, index) => {
          // If we're actively streaming AND have stream content, skip the last AI message
          // to avoid showing partial/stale content
          if (hasActiveStreamTokens && streamTokenContent && msg.type === 'ai') {
              // Check if this is the last AI message in history
              const isLastAiMessage = history.slice(index + 1).every(m => m.type !== 'ai');
              if (isLastAiMessage) {
                  // Don't add this message - stream will provide the content
                  return;
              }
          }

          if (msg.type === 'ai' && msg.tool_calls && msg.tool_calls.length > 0) {
              // This AI message initiated tool calls
              if (msg.content) {
                  result.push({ type: 'ai', content: msg.content, name: msg.name, fromHistory: true });
              }

              // Add placeholder tool calls
              msg.tool_calls.forEach(tc => {
                  const toolMsg = {
                      type: 'tool_call',
                      id: tc.id,
                      tool: tc.name,
                      input: tc.args, // args is already object from backend
                      output: null,
                      status: 'running', // Will be updated by tool_result
                      startTime: null,
                      endTime: null,
                      fromHistory: true
                  };
                  toolMap.set(tc.id, toolMsg);
                  result.push(toolMsg);
              });
          } else if (msg.type === 'tool_result') {
              // Update corresponding tool call
              if (msg.tool_call_id && toolMap.has(msg.tool_call_id)) {
                  const toolMsg = toolMap.get(msg.tool_call_id);
                  toolMsg.status = 'completed';
                  toolMsg.output = msg.content;
              } else {
                  // Orphaned tool result? Or maybe from legacy data
                  // Only add if not matched (optional: could hide it)
                  result.push({ type: 'tool_result', content: msg.content, fromHistory: true });
              }
          } else {
              result.push({ ...msg, fromHistory: true });
          }
      });

      // 2. Process Stream (Deduplication Logic)
      streamMessages.forEach(msg => {
          // Skip user messages - they are already in history or added optimistically
          if (msg.type === 'user') {
              // Check if this user message is already in result
              const normalize = (str) => (str || '').replace(/\s+/g, ' ').trim();
              const normalizedMsgContent = normalize(msg.content);

              const isDuplicate = result.some(r =>
                  r.type === 'user' && normalize(r.content) === normalizedMsgContent
              );

              if (isDuplicate) return;
          }

          if (msg.type === 'token') {
              // Find or create AI message to append to
              // Look for the last AI message in result that is NOT from history
              // (to avoid modifying history messages)
              let targetIndex = -1;
              for (let i = result.length - 1; i >= 0; i--) {
                  if (result[i].type === 'ai' && !result[i].fromHistory) {
                      targetIndex = i;
                      break;
                  }
                  // Stop if we hit a user message (don't cross message boundary)
                  if (result[i].type === 'user') break;
              }

              if (targetIndex !== -1) {
                  // Append to existing AI message from stream
                  result[targetIndex] = {
                      ...result[targetIndex],
                      content: result[targetIndex].content + msg.content,
                      fromHistory: false
                  };
              } else {
                  // Create new AI message for stream content
                  result.push({ type: 'ai', content: msg.content, fromHistory: false });
              }
          } else {
              result.push({ ...msg, fromHistory: false });
          }
      });

      return result;
  })();

  return (
    <div className="flex h-full bg-literary-50 overflow-hidden">
      {/* Left Panel: Context (20%) */}
      <div className="w-64 bg-white border-r border-literary-200 flex flex-col">
          <div className="p-4 border-b border-literary-100">
              <h2 className="font-serif font-bold text-slate-800 flex items-center gap-2 mb-3">
                  <BookOpen className="w-5 h-5 text-brand-600" />
                  当前小说
              </h2>
              {/* Novel Selection Dropdown */}
              <div className="relative">
                  <select
                      className="w-full pl-3 pr-8 py-2 text-sm border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 bg-slate-50 appearance-none border cursor-pointer text-slate-700 font-medium transition-shadow"
                      value={selectedNovel ? selectedNovel.id : ''}
                      onChange={(e) => {
                          const val = e.target.value;
                          if (val === "") {
                              setSelectedNovel(null);
                          } else {
                              const novel = novels.find(n => String(n.id) === val);
                              if (novel) setSelectedNovel(novel);
                          }
                      }}
                  >
                      <option value="">未选择 (自由创作)</option>
                      {novels.map((novel) => (
                          <option key={novel.id} value={novel.id}>
                              {novel.title}
                          </option>
                      ))}
                  </select>
                  <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-slate-500">
                      <ChevronDown className="h-4 w-4" />
                  </div>
              </div>
          </div>
          <div className="p-4 flex-1 overflow-y-auto">
              {selectedNovel ? (
                  <div className="space-y-4">
                      <div>
                          <label className="text-xs text-slate-500 uppercase font-bold">标题</label>
                          <p className="font-medium text-slate-800">{selectedNovel.title}</p>
                      </div>
                      <div>
                          <label className="text-xs text-slate-500 uppercase font-bold">状态</label>
                          <span className="inline-block px-2 py-0.5 bg-green-100 text-green-700 text-xs rounded-full mt-1">
                              {selectedNovel.status}
                          </span>
                      </div>
                      <div>
                          <label className="text-xs text-slate-500 uppercase font-bold">简介</label>
                          <p className="text-sm text-slate-600 line-clamp-4 mt-1">{selectedNovel.synopsis}</p>
                      </div>
                      <div className="pt-4 border-t border-slate-100">
                           <button 
                              onClick={handleStartNewChat}
                              className="w-full py-2 px-3 bg-white border border-slate-200 text-slate-600 text-sm rounded-lg hover:bg-slate-50 flex items-center justify-center gap-2"
                           >
                               <RefreshCw className="w-3 h-3" />
                               开启新会话
                           </button>
                      </div>
                  </div>
              ) : (
                  <div className="text-center text-slate-400 mt-10 text-sm">
                      <p className="mb-2">未选择小说</p>
                      <p className="text-xs text-slate-300">你可以直接在右侧对话框输入内容，我们将协助你创建新的小说。</p>
                  </div>
              )}
          </div>
      </div>

      {/* Middle Panel: Workplace (Content/Outline) (50%) */}
      <div className="flex-1 flex flex-col bg-slate-50/50 relative">
           <div className="p-3 border-b border-literary-200 bg-white/80 backdrop-blur flex justify-between items-center px-6">
               <div className="flex items-center gap-4">
                   {/* 标签页切换 */}
                   <div className="flex items-center gap-1 bg-slate-100 rounded-lg p-1">
                       <button
                           onClick={() => setShowChainView(false)}
                           className={`px-3 py-1.5 text-sm rounded-md transition-colors flex items-center gap-1.5 ${
                               !showChainView ? 'bg-white text-brand-700 shadow-sm' : 'text-slate-500 hover:text-slate-700'
                           }`}
                       >
                           <FileEdit className="w-4 h-4" />
                           内容预览
                       </button>
                       <button
                           onClick={() => setShowChainView(true)}
                           className={`px-3 py-1.5 text-sm rounded-md transition-colors flex items-center gap-1.5 ${
                               showChainView ? 'bg-white text-brand-700 shadow-sm' : 'text-slate-500 hover:text-slate-700'
                           }`}
                       >
                           <GitBranch className="w-4 h-4" />
                           创作链路
                       </button>
                   </div>
               </div>
               {taskStatus?.updated_at && (
                   <span className="text-xs text-slate-400 flex items-center gap-1">
                       <Clock className="w-3 h-3" />
                       上次更新: {new Date(taskStatus.updated_at).toLocaleTimeString()}
                   </span>
               )}
           </div>

           {/* 创作链路视图 */}
           {showChainView ? (
               <CreationChainPanel
                   taskId={activeTaskId}
                   novelId={selectedNovel?.id}
               />
           ) : (
           <div className="flex-1 overflow-y-auto p-6">
               {/* 有生成内容时显示预览 */}
               {taskStatus?.chapter_content ? (
                   <div className="max-w-3xl mx-auto bg-white p-8 shadow-sm rounded-lg min-h-[400px]">
                       <h4 className="text-center text-slate-400 text-sm mb-6 uppercase tracking-widest border-b pb-3">正文预览</h4>
                       <article className="prose prose-lg prose-slate max-w-none font-serif leading-loose">
                           <ReactMarkdown>{taskStatus.chapter_content}</ReactMarkdown>
                       </article>
                   </div>
               ) : taskStatus?.outline ? (
                   <div className="max-w-3xl mx-auto bg-white p-8 shadow-sm rounded-lg min-h-[400px]">
                       <h4 className="text-center text-slate-400 text-sm mb-6 uppercase tracking-widest border-b pb-3">大纲预览</h4>
                       <article className="prose prose-slate max-w-none">
                           <ReactMarkdown>{taskStatus.outline}</ReactMarkdown>
                       </article>
                   </div>
               ) : isProcessing ? (
                   /* 正在处理时显示进度面板 */
                   <div className="max-w-lg mx-auto">
                       <TaskProgressPanel
                           streamMessages={streamMessages}
                           isProcessing={isProcessing}
                       />
                   </div>
               ) : (
                   /* 空闲时显示欢迎引导面板 */
                   <WelcomePanel
                       novels={novels}
                       onQuickAction={(action) => {
                           const prompts = {
                               create_novel: '我想创建一部新小说，请帮我开始。',
                               get_inspiration: '请给我一些小说创作的灵感和创意建议。',
                               continue_writing: '请帮我继续写作，选择一个章节开始。',
                               generate_outline: '请帮我生成小说的大纲框架。',
                           };
                           handleSendMessage(prompts[action]);
                       }}
                       onSelectNovel={(novel) => setSelectedNovel(novel)}
                   />
               )}
           </div>
           )}
      </div>

      {/* Right Panel: Chat Interface (30%) */}
      <div className="w-96 bg-white border-l border-literary-200 flex flex-col shadow-xl z-10 relative">
          <div className="p-4 border-b border-literary-100 bg-slate-50/50 flex justify-between items-center">
              <h3 className="font-bold text-slate-700 flex items-center gap-2">
                  <Bot className="w-5 h-5 text-brand-600" />
                  智能助手
              </h3>
              
              <div className="flex items-center gap-2">
                   {/* History Toggle */}
                   <button 
                      onClick={() => {
                          if (!showHistory) fetchHistoryTasks(selectedNovel?.id);
                          setShowHistory(!showHistory);
                      }}
                      title="历史对话"
                      className={`p-1.5 rounded-md transition-colors ${showHistory ? 'bg-slate-200 text-slate-800' : 'text-slate-400 hover:text-slate-600 hover:bg-slate-100'}`}
                   >
                       <History className="w-4 h-4" />
                   </button>
                   
                   {/* New Chat */}
                   <button 
                      onClick={handleStartNewChat}
                      title="新对话"
                      className="p-1.5 text-slate-400 hover:text-brand-600 hover:bg-brand-50 rounded-md transition-colors"
                   >
                       <Plus className="w-4 h-4" />
                   </button>
              </div>
          </div>
          
          {/* History Drawer Overlay */}
          {showHistory && (
              <div className="absolute top-[60px] left-0 right-0 bottom-0 bg-white z-20 shadow-inner overflow-y-auto animate-in slide-in-from-right-5 duration-200 border-t border-slate-100">
                  <div className="p-4">
                      <h4 className="text-xs font-bold text-slate-400 uppercase mb-3 flex items-center justify-between">
                          历史记录
                          <span className="text-[10px] font-normal cursor-pointer hover:text-brand-600" onClick={() => fetchHistoryTasks(selectedNovel?.id)}>刷新</span>
                      </h4>
                      
                      {loadingHistory ? (
                          <div className="flex justify-center py-4">
                              <Loader2 className="w-5 h-5 animate-spin text-slate-300" />
                          </div>
                      ) : historyTasks.length === 0 ? (
                          <div className="text-center text-slate-400 py-8 text-sm">
                              暂无历史记录
                          </div>
                      ) : (
                          <div className="space-y-2">
                              {historyTasks.map(task => (
                                  <div 
                                      key={task.task_id}
                                      onClick={() => handleSwitchTask(task.task_id)}
                                      className={`p-3 rounded-lg border cursor-pointer transition-all hover:shadow-md group relative ${
                                          activeTaskId === task.task_id 
                                              ? 'bg-brand-50 border-brand-200 ring-1 ring-brand-100' 
                                              : 'bg-white border-slate-100 hover:border-slate-300'
                                      }`}
                                  >
                                      <div className="flex justify-between items-start mb-1">
                                          <span className={`text-xs px-1.5 py-0.5 rounded-full ${
                                              task.status === 'writing' ? 'bg-green-100 text-green-700' :
                                              task.status === 'failed' ? 'bg-red-100 text-red-700' :
                                              'bg-slate-100 text-slate-600'
                                          }`}>
                                              {task.status}
                                          </span>
                                          <div className="flex items-center gap-2">
                                              <span className="text-[10px] text-slate-400">
                                                  {new Date(task.updated_at).toLocaleDateString()}
                                              </span>
                                              <button
                                                  onClick={(e) => handleDeleteTask(e, task.task_id)}
                                                  className="opacity-0 group-hover:opacity-100 p-1 text-slate-400 hover:text-red-600 transition-opacity"
                                                  title="删除"
                                              >
                                                  <Trash2 className="w-3 h-3" />
                                              </button>
                                          </div>
                                      </div>
                                      <p className="text-xs text-slate-600 line-clamp-1 font-mono mt-1 pr-6">
                                          {task.title || `ID: ${task.task_id.substring(0, 8)}`}
                                      </p>
                                  </div>
                              ))}
                          </div>
                      )}
                  </div>
              </div>
          )}
          
          {/* Messages Area */}
          <div 
            className="flex-1 overflow-y-auto p-4 space-y-4 bg-slate-50"
            ref={scrollContainerRef}
            onScroll={handleScroll}
          >
              {taskStatus?.status === 'failed' && (
                  <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-red-700 text-sm flex items-start gap-2">
                      <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
                      <div>
                          <p className="font-bold">任务执行失败</p>
                          <p className="text-xs mt-1">请检查后台日志或 API 配置。</p>
                      </div>
                  </div>
              )}
              
              {displayMessages.length === 0 && (
                  <div className="text-center text-slate-400 mt-10 text-sm">
                      <p>👋 你好！我是你的写作助手。</p>
                      <p className="mt-2">我可以帮你写大纲、正文，<br/>或者管理角色和设定。</p>
                  </div>
              )}
              
              {displayMessages.map((msg, idx) => {
                  const isUser = msg.type === 'user';
                  const isSystem = msg.type === 'system';
                  const isTool = msg.type === 'tool_call';
                  const isOldTool = msg.type === 'tool' || msg.type === 'tool_result'; // Legacy
                  const isAgent = msg.type === 'agent';
                  
                  if (isSystem) return null; // Skip system prompts in chat UI
                  
                  if (isAgent) {
                      return (
                          <div key={idx} className="flex justify-center my-2">
                              <span className="text-xs text-brand-600 bg-brand-50 px-3 py-1 rounded-full border border-brand-100 font-medium flex items-center gap-1 animate-pulse">
                                  <Sparkles className="w-3 h-3" />
                                  正在使用: {msg.content}
                              </span>
                          </div>
                      );
                  }
                  
                  if (isTool) {
                      return (
                          <ToolMessage 
                              key={idx}
                              tool={msg.tool}
                              input={msg.input}
                              output={msg.output}
                              status={msg.status}
                              startTime={msg.startTime}
                              endTime={msg.endTime}
                          />
                      );
                  }
                  
                  if (isOldTool) {
                       // Fallback for any unprocessed tool messages
                      return (
                          <div key={idx} className="flex justify-center">
                              <span className="text-[10px] text-slate-400 bg-slate-100 px-2 py-1 rounded-full border border-slate-200 font-mono">
                                  {msg.content}
                              </span>
                          </div>
                      );
                  }

                  return (
                      <div key={idx} className={`flex gap-3 ${isUser ? 'flex-row-reverse' : ''}`}>
                          <div className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 ${isUser ? 'bg-brand-100 text-brand-600' : 'bg-violet-100 text-violet-600'}`}>
                              {isUser ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
                          </div>
                          <div className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm ${
                              isUser 
                                  ? 'bg-brand-600 text-white rounded-tr-none' 
                                  : 'bg-white border border-slate-200 text-slate-700 rounded-tl-none'
                          }`}>
                              {/* Simple Markdown support for messages */}
                              <div className="whitespace-pre-wrap">{msg.content}</div>
                          </div>
                      </div>
                  );
              })}
              <div ref={messagesEndRef} />
          </div>

          {/* Input Area */}
          <div className="p-4 bg-white border-t border-literary-200">
              <div className="relative">
                  <textarea 
                      value={userInput}
                      onChange={(e) => setUserInput(e.target.value)}
                      onKeyDown={(e) => {
                          if (e.key === 'Enter' && !e.shiftKey) {
                              e.preventDefault();
                              handleSendMessage();
                          }
                      }}
                      placeholder={selectedNovel ? "输入指令，例如：'帮我创建第一章'..." : "请先选择小说，或直接输入开始创作（将引导创建新小说）..."}
                      disabled={isProcessing}
                      className="w-full pl-4 pr-12 py-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-brand-500 focus:bg-white outline-none resize-none text-sm shadow-inner transition-all"
                      rows="3"
                  />
                  <button 
                      onClick={() => handleSendMessage()}
                      disabled={!userInput.trim() || isProcessing}
                      className="absolute right-2 bottom-2 p-2 bg-brand-600 text-white rounded-lg hover:bg-brand-700 disabled:opacity-50 disabled:bg-slate-300 transition-colors shadow-sm"
                  >
                      {isProcessing ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                  </button>
              </div>
              <div className="text-center mt-2">
                   <p className="text-[10px] text-slate-400">Enter 发送，Shift + Enter 换行</p>
              </div>
          </div>
      </div>

    </div>
  );
};
