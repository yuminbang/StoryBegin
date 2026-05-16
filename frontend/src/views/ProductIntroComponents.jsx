import React from 'react';
import { 
    Layout, FileText, Settings, Sparkles, 
    ChevronRight, MoreHorizontal, User, 
    BookOpen, BarChart3, Search, Menu,
    BrainCircuit, Layers, History, Wand2,
    Fingerprint, ScanLine, ArrowRight
} from 'lucide-react';

// Common Window Frame
export const WindowFrame = ({ children, title = "StoryBegin", className = "" }) => (
    <div className={`bg-white rounded-xl overflow-hidden shadow-2xl border border-slate-200/60 font-sans ${className}`}>
        <div className="bg-slate-50 border-b border-slate-100 px-4 py-3 flex items-center gap-4">
            <div className="flex gap-2">
                <div className="w-3 h-3 rounded-full bg-red-400/80"></div>
                <div className="w-3 h-3 rounded-full bg-amber-400/80"></div>
                <div className="w-3 h-3 rounded-full bg-green-400/80"></div>
            </div>
            <div className="flex-1 text-center text-xs text-slate-400 font-medium">{title}</div>
            <div className="w-10"></div>
        </div>
        <div className="bg-slate-50/50 min-h-[300px] md:min-h-[400px]">
            {children}
        </div>
    </div>
);

// 1. Dashboard Mockup
export const DashboardMockup = () => (
    <div className="flex h-full text-slate-800">
        <div className="w-16 md:w-64 bg-white border-r border-slate-200 flex flex-col p-4 hidden md:flex">
            <div className="flex items-center gap-2 mb-8 text-indigo-600 font-bold">
                <div className="w-8 h-8 bg-indigo-100 rounded-lg flex items-center justify-center">
                    <Sparkles size={18} />
                </div>
                <span className="hidden md:inline">墨语</span>
            </div>
            <div className="space-y-1">
                {['工作台', '我的作品', '素材库', '世界观', '统计'].map((item, i) => (
                    <div key={item} className={`p-2 rounded-lg flex items-center gap-3 text-sm font-medium ${i === 0 ? 'bg-indigo-50 text-indigo-700' : 'text-slate-600 hover:bg-slate-50'}`}>
                        <div className="w-5 h-5 bg-current opacity-20 rounded" />
                        <span className="hidden md:inline">{item}</span>
                    </div>
                ))}
            </div>
        </div>
        <div className="flex-1 p-4 md:p-8 overflow-hidden">
            <div className="flex justify-between items-center mb-8">
                <div>
                    <h3 className="text-xl font-bold text-slate-800">早安，创作者</h3>
                    <p className="text-sm text-slate-500">今天也是充满灵感的一天</p>
                </div>
                <div className="flex items-center gap-3">
                    <div className="px-3 py-1 bg-white border border-slate-200 rounded-full text-xs font-medium text-slate-600 shadow-sm">
                        今日目标: 500/2000字
                    </div>
                    <div className="w-8 h-8 bg-indigo-100 rounded-full border-2 border-white shadow-sm" />
                </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {[
                    { title: "星际编年史", wordCount: "12.5万字", update: "10分钟前", color: "bg-blue-500" },
                    { title: "长安夜行录", wordCount: "4.2万字", update: "2天前", color: "bg-emerald-500" },
                    { title: "新建作品...", wordCount: "", update: "", color: "bg-slate-200", isNew: true }
                ].map((novel, i) => (
                    <div key={i} className="bg-white p-4 rounded-xl border border-slate-100 shadow-sm hover:shadow-md transition-shadow group cursor-pointer relative overflow-hidden">
                        {novel.isNew ? (
                            <div className="h-full flex flex-col items-center justify-center text-slate-400 py-8 border-2 border-dashed border-slate-100 rounded-lg">
                                <div className="w-10 h-10 rounded-full bg-slate-50 flex items-center justify-center mb-2 text-2xl font-light">+</div>
                                <span className="text-sm font-medium">创建新书</span>
                            </div>
                        ) : (
                            <>
                                <div className={`absolute top-0 left-0 w-1 h-full ${novel.color}`} />
                                <div className="flex justify-between items-start mb-4">
                                    <div className={`w-10 h-14 ${novel.color} opacity-20 rounded-md`} />
                                    <MoreHorizontal size={16} className="text-slate-300" />
                                </div>
                                <h4 className="font-bold text-slate-800 mb-1">{novel.title}</h4>
                                <div className="flex justify-between text-xs text-slate-500">
                                    <span>{novel.wordCount}</span>
                                    <span>{novel.update}</span>
                                </div>
                            </>
                        )}
                    </div>
                ))}
            </div>
        </div>
    </div>
);

// 2. Editor Mockup
export const EditorMockup = () => (
    <div className="flex h-full bg-white">
        <div className="w-48 border-r border-slate-100 hidden md:flex flex-col bg-slate-50/30">
            <div className="p-3 border-b border-slate-100 font-bold text-xs text-slate-500 uppercase tracking-wider">
                目录
            </div>
            <div className="p-2 space-y-1">
                {['第一章：苏醒', '第二章：异变', '第三章：逃离', '第四章：旧友'].map((ch, i) => (
                    <div key={i} className={`px-3 py-2 rounded-md text-sm cursor-pointer ${i === 1 ? 'bg-indigo-50 text-indigo-700 font-medium' : 'text-slate-600 hover:bg-slate-100'}`}>
                        {ch}
                    </div>
                ))}
            </div>
        </div>
        <div className="flex-1 flex flex-col relative">
            <div className="h-10 border-b border-slate-100 flex items-center px-4 gap-4 text-slate-400">
                <div className="w-4 h-4 bg-slate-200 rounded" />
                <div className="w-4 h-4 bg-slate-200 rounded" />
                <div className="w-px h-4 bg-slate-200" />
                <div className="w-24 h-4 bg-slate-100 rounded-full" />
            </div>
            <div className="p-8 md:p-12 overflow-hidden bg-white">
                <h1 className="text-2xl font-serif font-bold text-slate-900 mb-6">第二章：异变</h1>
                <div className="space-y-4 text-slate-700 font-serif leading-relaxed">
                    <p>
                        窗外的雨还在下，淅淅沥沥的敲打着玻璃。李明揉了揉惺忪的睡眼，昨天夜里发生的一切就像一场光怪陆离的梦。
                    </p>
                    <p>
                        <span className="bg-indigo-50 border-b-2 border-indigo-200">他走到镜子前，看着里面的自己。那双原本黑色的瞳孔，此刻竟然泛着幽幽的蓝光。这不是错觉，他能感觉到体内有一股陌生的力量在涌动。</span>
                    </p>
                    <p className="text-slate-300">
                        [正在思考...]
                    </p>
                </div>
            </div>
            <div className="absolute bottom-8 right-8 bg-white shadow-lg border border-indigo-100 rounded-full px-4 py-2 flex items-center gap-2 text-sm text-indigo-600 animate-pulse">
                <Sparkles size={14} />
                <span>AI 正在续写后续剧情...</span>
            </div>
        </div>
        <div className="w-64 border-l border-slate-100 hidden lg:flex flex-col bg-slate-50">
            <div className="p-3 border-b border-slate-100 font-bold text-xs text-slate-500">
                AI 助手
            </div>
            <div className="p-4 space-y-4">
                <div className="flex gap-2">
                    <div className="w-6 h-6 rounded-full bg-indigo-600 flex-shrink-0" />
                    <div className="bg-white p-3 rounded-2xl rounded-tl-none text-xs text-slate-600 shadow-sm border border-slate-100">
                        这段关于“瞳孔变色”的描写非常有张力！建议在这里增加一些环境反应的描写，比如镜子因为能量波动而产生裂纹。
                    </div>
                </div>
                <div className="flex gap-2 flex-row-reverse">
                    <div className="w-6 h-6 rounded-full bg-slate-300 flex-shrink-0" />
                    <div className="bg-indigo-600 p-3 rounded-2xl rounded-tr-none text-xs text-white shadow-sm">
                        好主意，帮我生成一段镜子碎裂的描写。
                    </div>
                </div>
            </div>
        </div>
    </div>
);

// 3. Graph Mockup
export const GraphMockup = () => (
    <div className="relative w-full h-full bg-slate-900 overflow-hidden flex items-center justify-center">
        <div className="absolute inset-0 opacity-10" style={{ 
            backgroundImage: 'radial-gradient(#ffffff 1px, transparent 1px)', 
            backgroundSize: '20px 20px' 
        }}></div>
        <div className="relative w-full max-w-md h-64">
            <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-16 h-16 bg-indigo-500 rounded-full border-4 border-slate-800 shadow-[0_0_30px_rgba(99,102,241,0.5)] z-10 flex items-center justify-center text-white font-bold text-xs animate-pulse-slow">
                李明
            </div>
            {[
                { label: '神秘人', x: '10%', y: '20%', color: 'bg-red-500' },
                { label: '张队长', x: '80%', y: '30%', color: 'bg-blue-500' },
                { label: '遗迹', x: '50%', y: '90%', color: 'bg-amber-500' },
            ].map((node, i) => (
                <div key={i} className={`absolute w-12 h-12 ${node.color} rounded-full border-2 border-slate-800 flex items-center justify-center text-white text-[10px] shadow-lg z-10 hover:scale-110 transition-transform`} style={{ left: node.x, top: node.y }}>
                    {node.label}
                </div>
            ))}
            <svg className="absolute inset-0 w-full h-full pointer-events-none">
                <line x1="50%" y1="50%" x2="15%" y2="25%" stroke="#6366f1" strokeWidth="2" strokeOpacity="0.5" />
                <line x1="50%" y1="50%" x2="85%" y2="35%" stroke="#6366f1" strokeWidth="2" strokeOpacity="0.5" />
                <line x1="50%" y1="50%" x2="55%" y2="90%" stroke="#6366f1" strokeWidth="2" strokeOpacity="0.5" strokeDasharray="4 4" />
            </svg>
            <div className="absolute top-[35%] left-[30%] bg-slate-800 text-slate-300 text-[10px] px-1 rounded">敌对</div>
            <div className="absolute top-[40%] right-[30%] bg-slate-800 text-slate-300 text-[10px] px-1 rounded">合作</div>
        </div>
        <div className="absolute bottom-4 left-1/2 -translate-x-1/2 bg-slate-800/90 backdrop-blur border border-slate-700 rounded-full px-4 py-2 flex gap-4">
            <div className="w-4 h-4 rounded-full bg-red-500 cursor-pointer" title="敌对"></div>
            <div className="w-4 h-4 rounded-full bg-blue-500 cursor-pointer" title="友善"></div>
            <div className="w-4 h-4 rounded-full bg-amber-500 cursor-pointer" title="中立"></div>
            <div className="w-px h-4 bg-slate-600"></div>
            <div className="text-xs text-slate-400 flex items-center">+ 添加节点</div>
        </div>
    </div>
);

// 4. Memory Architecture Mockup
export const MemoryArchitectureMockup = () => (
    <div className="w-full h-full bg-gradient-to-br from-slate-900 to-slate-800 p-8 flex flex-col items-center justify-center gap-6 text-white relative overflow-hidden">
        {/* Connection Lines Background */}
        <div className="absolute inset-0 opacity-10">
            <div className="absolute left-1/2 top-0 bottom-0 w-px bg-white"></div>
        </div>

        {/* Layer 1: Global */}
        <div className="w-64 bg-slate-800/80 backdrop-blur border border-indigo-500/50 rounded-xl p-4 relative z-10 transform hover:scale-105 transition-transform duration-500">
            <div className="absolute -left-3 top-1/2 -translate-y-1/2 w-6 h-6 bg-indigo-500 rounded-full flex items-center justify-center border-4 border-slate-900">
                <BookOpen size={12} />
            </div>
            <h4 className="font-bold text-indigo-300 mb-1 text-sm">全局记忆 (Global)</h4>
            <div className="text-xs text-slate-400 space-y-1">
                <div className="bg-slate-700/50 px-2 py-1 rounded">人物档案：李明, 神秘人...</div>
                <div className="bg-slate-700/50 px-2 py-1 rounded">世界观：2150年, 废土...</div>
            </div>
        </div>

        {/* Arrow */}
        <div className="text-slate-600 animate-bounce"><ArrowRight className="rotate-90" size={20} /></div>

        {/* Layer 2: Chapter Summary */}
        <div className="w-64 bg-slate-800/80 backdrop-blur border border-purple-500/50 rounded-xl p-4 relative z-10 transform hover:scale-105 transition-transform duration-500">
            <div className="absolute -left-3 top-1/2 -translate-y-1/2 w-6 h-6 bg-purple-500 rounded-full flex items-center justify-center border-4 border-slate-900">
                <History size={12} />
            </div>
            <h4 className="font-bold text-purple-300 mb-1 text-sm">章节记忆 (Context)</h4>
            <div className="text-xs text-slate-400 space-y-1">
                <div className="flex gap-1">
                    <span className="bg-purple-900/30 px-1 rounded border border-purple-500/20">Ch.1</span>
                    <span className="bg-purple-900/30 px-1 rounded border border-purple-500/20">Ch.2</span>
                    <span className="bg-purple-900/30 px-1 rounded border border-purple-500/20">...</span>
                </div>
                <div className="text-[10px] opacity-70">后台自动生成前情提要，保持剧情连贯</div>
            </div>
        </div>

        {/* Arrow */}
        <div className="text-slate-600 animate-bounce"><ArrowRight className="rotate-90" size={20} /></div>

        {/* Layer 3: Realtime */}
        <div className="w-64 bg-slate-800/80 backdrop-blur border border-green-500/50 rounded-xl p-4 relative z-10 shadow-[0_0_30px_rgba(34,197,94,0.1)] transform hover:scale-105 transition-transform duration-500">
            <div className="absolute -left-3 top-1/2 -translate-y-1/2 w-6 h-6 bg-green-500 rounded-full flex items-center justify-center border-4 border-slate-900">
                <BrainCircuit size={12} />
            </div>
            <h4 className="font-bold text-green-300 mb-1 text-sm">实时生成 (Focus)</h4>
            <div className="text-xs text-slate-400">
                <span className="text-white">"他感觉到体内有一股..."</span>
                <span className="animate-pulse">|</span>
            </div>
        </div>
    </div>
);

// 5. Style Imitation Mockup
export const StyleImitationMockup = () => (
    <div className="w-full h-full bg-white p-6 flex items-center justify-center">
        <div className="flex items-center gap-4 w-full max-w-2xl">
            {/* Input Style */}
            <div className="flex-1 bg-slate-50 border border-slate-200 rounded-xl p-4 relative group">
                <div className="absolute -top-3 left-4 bg-white px-2 text-xs font-bold text-slate-500 flex items-center gap-1 border border-slate-100 rounded-full">
                    <BookOpen size={10} /> 样本输入
                </div>
                <div className="space-y-2">
                    <div className="h-2 bg-slate-200 rounded w-3/4"></div>
                    <div className="h-2 bg-slate-200 rounded w-full"></div>
                    <div className="h-2 bg-indigo-100 rounded w-5/6 border border-indigo-200"></div>
                    <div className="h-2 bg-slate-200 rounded w-4/5"></div>
                </div>
                <div className="mt-4 flex gap-2">
                    <span className="text-[10px] bg-indigo-50 text-indigo-600 px-2 py-0.5 rounded-full border border-indigo-100">冷硬派</span>
                    <span className="text-[10px] bg-indigo-50 text-indigo-600 px-2 py-0.5 rounded-full border border-indigo-100">短句为主</span>
                </div>
            </div>

            {/* Processor */}
            <div className="flex flex-col items-center gap-2 text-indigo-500">
                <div className="w-10 h-10 bg-indigo-600 rounded-full flex items-center justify-center text-white shadow-lg animate-pulse-slow relative">
                    <Wand2 size={20} />
                    <div className="absolute inset-0 border-2 border-indigo-200 rounded-full animate-ping opacity-20"></div>
                </div>
                <ArrowRight size={20} className="text-slate-300" />
            </div>

            {/* Output */}
            <div className="flex-1 bg-gradient-to-br from-indigo-50 to-white border border-indigo-100 rounded-xl p-4 relative shadow-sm">
                <div className="absolute -top-3 left-4 bg-white px-2 text-xs font-bold text-indigo-600 flex items-center gap-1 border border-indigo-100 rounded-full shadow-sm">
                    <Sparkles size={10} /> AI 模仿生成
                </div>
                <p className="text-xs text-slate-700 leading-relaxed font-serif">
                    雨停了。街道像死鱼的鳞片一样闪着光。他点燃最后一支烟，火光照亮了那道疤痕。<br/>
                    <span className="bg-indigo-100/50">"结束了。"他说。声音像生锈的齿轮摩擦。</span>
                </p>
                <div className="mt-3 flex items-center gap-1 text-[10px] text-green-600 font-medium">
                    <ScanLine size={10} /> 风格相似度 98%
                </div>
            </div>
        </div>
    </div>
);
