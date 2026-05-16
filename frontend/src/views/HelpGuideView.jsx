import React, { useState } from 'react';
import { 
  BarChart3, Edit3, Users, GitBranch, PenTool, Globe, Sparkles, Settings, 
  BookOpen, LayoutDashboard, HelpCircle, Layers, Image as ImageIcon,
  Network, Search, Save, MessageSquare, Lightbulb, Tag, Server, Check, Filter
} from 'lucide-react';

export const HelpGuideView = () => {
  const [activeSection, setActiveSection] = useState('dashboard');

  const sections = [
    { id: 'dashboard', label: '工作台', icon: <LayoutDashboard className="w-4 h-4" /> },
    { id: 'editor', label: '写作编辑器', icon: <Edit3 className="w-4 h-4" /> },
    { id: 'characters', label: '角色管理', icon: <Users className="w-4 h-4" /> },
    { id: 'outline', label: '小说大纲', icon: <GitBranch className="w-4 h-4" /> },
    { id: 'author-styles', label: '写作风格库', icon: <PenTool className="w-4 h-4" /> },
    { id: 'worldbuilding', label: '世界观设定', icon: <Globe className="w-4 h-4" /> },
    { id: 'statistics', label: '数据统计', icon: <BarChart3 className="w-4 h-4" /> },
    { id: 'inspiration', label: '灵感库', icon: <Sparkles className="w-4 h-4" /> },
    { id: 'system', label: '系统配置', icon: <Settings className="w-4 h-4" /> },
  ];

  const renderContent = () => {
    switch (activeSection) {
      case 'dashboard':
        return (
            <div className="space-y-8 animate-in fade-in duration-500">
                <div className="border-b border-gray-200 pb-6">
                    <h2 className="text-3xl font-bold text-gray-900 flex items-center gap-3">
                        <LayoutDashboard className="w-8 h-8 text-brand-600" />
                        工作台 Dashboard
                    </h2>
                    <p className="mt-3 text-lg text-gray-600">您的创作指挥中心，概览所有项目进度与核心指标。</p>
                </div>
                
                <div className="grid gap-6">
                    <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm">
                        <h3 className="text-xl font-semibold text-gray-800 mb-4 flex items-center gap-2">
                            <Layers className="w-5 h-5 text-brand-500" />
                            核心功能概览
                        </h3>
                        <div className="grid md:grid-cols-2 gap-6">
                            <div className="space-y-4">
                                <h4 className="font-medium text-gray-900 border-l-4 border-brand-500 pl-3">项目管理</h4>
                                <ul className="space-y-2 text-gray-600 text-sm">
                                    <li className="flex items-start gap-2">
                                        <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-gray-400 flex-shrink-0"></span>
                                        <span><strong>新建小说：</strong> 点击右上角“新建”按钮，填写标题、简介、预期字数和题材标签。支持上传封面或使用 AI 自动生成封面。</span>
                                    </li>
                                    <li className="flex items-start gap-2">
                                        <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-gray-400 flex-shrink-0"></span>
                                        <span><strong>状态追踪：</strong> 实时查看当前字数、章节数、预期完成度和连载状态（连载中/已完结/暂停）。</span>
                                    </li>
                                    <li className="flex items-start gap-2">
                                        <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-gray-400 flex-shrink-0"></span>
                                        <span><strong>快速切换：</strong> 顶部下拉菜单可快速切换当前“焦点小说”，系统各模块（编辑器、角色等）会自动加载对应数据。</span>
                                    </li>
                                </ul>
                            </div>
                            <div className="space-y-4">
                                <h4 className="font-medium text-gray-900 border-l-4 border-emerald-500 pl-3">快捷入口</h4>
                                <ul className="space-y-2 text-gray-600 text-sm">
                                    <li className="flex items-start gap-2">
                                        <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-gray-400 flex-shrink-0"></span>
                                        <span><strong>最近编辑：</strong> 首页展示最近修改过的章节列表，点击即可直接跳转至编辑器对应位置。</span>
                                    </li>
                                    <li className="flex items-start gap-2">
                                        <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-gray-400 flex-shrink-0"></span>
                                        <span><strong>数据概览：</strong> 顶部卡片直观展示总字数、总章节及完成进度条。</span>
                                    </li>
                                </ul>
                            </div>
                        </div>
                    </div>

                    <div className="bg-gradient-to-r from-blue-50 to-indigo-50 p-6 rounded-xl border border-blue-100">
                        <h3 className="text-lg font-semibold text-blue-900 mb-3 flex items-center gap-2">
                            <Sparkles className="w-5 h-5 text-blue-600" />
                            特色功能：AI 封面生成
                        </h3>
                        <p className="text-blue-800 text-sm leading-relaxed">
                            在新建或编辑小说时，如果系统配置了图像生成模型（如 DALL-E 3），您可以直接点击封面上传区域旁的“AI生成”按钮。系统会根据您填写的小说标题和简介，自动设计并生成一张符合主题的封面图。
                        </p>
                    </div>
                </div>
            </div>
        );
      case 'editor':
        return (
            <div className="space-y-8 animate-in fade-in duration-500">
                <div className="border-b border-gray-200 pb-6">
                    <h2 className="text-3xl font-bold text-gray-900 flex items-center gap-3">
                        <Edit3 className="w-8 h-8 text-brand-600" />
                        写作编辑器 Editor
                    </h2>
                    <p className="mt-3 text-lg text-gray-600">全功能沉浸式写作环境，集成了大纲管理、AI 辅助与实时预览。</p>
                </div>

                <div className="grid gap-8">
                    {/* Layout */}
                    <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm">
                        <h3 className="text-xl font-semibold text-gray-800 mb-4">界面布局与基础操作</h3>
                        <div className="grid md:grid-cols-3 gap-6">
                            <div className="bg-gray-50 p-4 rounded-lg">
                                <strong className="block text-gray-900 mb-2 flex items-center gap-2">
                                    <Layers className="w-4 h-4" /> 左侧：目录管理
                                </strong>
                                <ul className="text-sm text-gray-600 space-y-1 list-disc list-inside">
                                    <li><strong>分卷/章节树：</strong> 清晰展示小说结构，支持折叠/展开分卷。</li>
                                    <li><strong>右键菜单：</strong> 在分卷或章节上右键（或使用操作图标）可进行删除操作。</li>
                                    <li><strong>快速创建：</strong> 底部工具栏支持快速新建分卷和章节。</li>
                                </ul>
                            </div>
                            <div className="bg-gray-50 p-4 rounded-lg">
                                <strong className="block text-gray-900 mb-2 flex items-center gap-2">
                                    <Edit3 className="w-4 h-4" /> 中间：编辑区域
                                </strong>
                                <ul className="text-sm text-gray-600 space-y-1 list-disc list-inside">
                                    <li><strong>实时保存：</strong> 内容修改会自动保存到本地草稿，并定时同步至服务器。</li>
                                    <li><strong>查找替换：</strong> 点击顶部工具栏的搜索图标，支持全文查找、替换及全部替换。</li>
                                    <li><strong>快捷键：</strong> Tab 键自动插入两个全角空格缩进。</li>
                                </ul>
                            </div>
                            <div className="bg-gray-50 p-4 rounded-lg">
                                <strong className="block text-gray-900 mb-2 flex items-center gap-2">
                                    <Sparkles className="w-4 h-4" /> 右侧：智能助手
                                </strong>
                                <ul className="text-sm text-gray-600 space-y-1 list-disc list-inside">
                                    <li><strong>章节摘要：</strong> 自动生成当前章节的剧情摘要，支持手动刷新。</li>
                                    <li><strong>AI 写作面板：</strong> 提供续写、润色、推荐等 AI 功能入口。</li>
                                    <li><strong>对话修改：</strong> 类似 ChatGPT 的对话模式，通过指令让 AI 修改文章。</li>
                                </ul>
                            </div>
                        </div>
                    </div>

                    {/* AI Features */}
                    <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm">
                        <h3 className="text-xl font-semibold text-gray-800 mb-4 flex items-center gap-2">
                            <Sparkles className="w-5 h-5 text-violet-600" />
                            AI 深度辅助写作
                        </h3>
                        <div className="grid md:grid-cols-2 gap-6">
                            <div className="space-y-4">
                                <div className="border-l-4 border-violet-500 pl-4 py-1">
                                    <h4 className="font-bold text-gray-900">智能续写 (Continue)</h4>
                                    <p className="text-sm text-gray-600 mt-1">AI 根据上文语境，自动延展后续剧情。支持选择特定的“写作风格”进行模仿。</p>
                                </div>
                                <div className="border-l-4 border-blue-500 pl-4 py-1">
                                    <h4 className="font-bold text-gray-900">优化章节 (Optimize)</h4>
                                    <p className="text-sm text-gray-600 mt-1">对当前章节进行全文润色，提升文笔流畅度，修正错别字，优化描写细节。</p>
                                </div>
                            </div>
                            <div className="space-y-4">
                                <div className="border-l-4 border-emerald-500 pl-4 py-1">
                                    <h4 className="font-bold text-gray-900">智能推荐 (Recommend)</h4>
                                    <p className="text-sm text-gray-600 mt-1">卡文了？AI 分析当前剧情，提供 3-5 个后续情节发展方向供您参考。</p>
                                </div>
                                <div className="border-l-4 border-amber-500 pl-4 py-1">
                                    <h4 className="font-bold text-gray-900">对话修改 (Chat Edit)</h4>
                                    <p className="text-sm text-gray-600 mt-1">选中一段文字或针对全文，输入指令（如“把这段对话改得更幽默点”），AI 将执行具体修改。</p>
                                </div>
                            </div>
                        </div>
                        <div className="mt-4 bg-gray-50 p-3 rounded-lg text-sm text-gray-500 flex items-center gap-2">
                            <Lightbulb className="w-4 h-4" />
                            <strong>提示：</strong> 所有 AI 生成的内容在确认前都支持“撤销”操作，确保您的创作安全。
                        </div>
                    </div>
                </div>
            </div>
        );
      case 'characters':
        return (
            <div className="space-y-8 animate-in fade-in duration-500">
                <div className="border-b border-gray-200 pb-6">
                    <h2 className="text-3xl font-bold text-gray-900 flex items-center gap-3">
                        <Users className="w-8 h-8 text-brand-600" />
                        角色管理 Characters
                    </h2>
                    <p className="mt-3 text-lg text-gray-600">全方位的角色档案库，支持 AI 辅助生成人设与关系图谱。</p>
                </div>

                <div className="grid md:grid-cols-2 gap-6">
                    <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm">
                        <h3 className="text-xl font-semibold text-gray-800 mb-4 flex items-center gap-2">
                            <Users className="w-5 h-5 text-brand-500" />
                            角色档案管理
                        </h3>
                        <p className="text-gray-600 mb-4 text-sm">
                            支持创建详细的角色卡片，包含基础信息、外貌性格、背景故事等。提供两种视图模式：
                        </p>
                        <ul className="space-y-3 text-gray-600 text-sm">
                            <li className="flex items-center gap-2">
                                <span className="p-1 bg-gray-100 rounded"><LayoutDashboard className="w-4 h-4" /></span>
                                <strong>卡片视图：</strong> 网格展示所有角色，方便快速浏览和编辑。
                            </li>
                            <li className="flex items-center gap-2">
                                <span className="p-1 bg-gray-100 rounded"><Network className="w-4 h-4" /></span>
                                <strong>图谱视图：</strong> 可视化展示角色间的人物关系网，支持拖拽节点和连线。
                            </li>
                        </ul>
                    </div>

                    <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm">
                        <h3 className="text-xl font-semibold text-gray-800 mb-4 flex items-center gap-2">
                            <Sparkles className="w-5 h-5 text-brand-500" />
                            AI 辅助功能
                        </h3>
                        <div className="space-y-4">
                            <div className="flex gap-3">
                                <div className="bg-indigo-50 p-2 rounded-lg h-fit"><ImageIcon className="w-5 h-5 text-indigo-600" /></div>
                                <div>
                                    <h4 className="font-bold text-gray-900 text-sm">AI 头像生成</h4>
                                    <p className="text-xs text-gray-600 mt-1">在编辑角色时，填写好外貌描述，点击头像旁的“AI生成”，系统将根据描述自动绘制角色立绘。</p>
                                </div>
                            </div>
                            <div className="flex gap-3">
                                <div className="bg-purple-50 p-2 rounded-lg h-fit"><Tag className="w-5 h-5 text-purple-600" /></div>
                                <div>
                                    <h4 className="font-bold text-gray-900 text-sm">AI 智能起名</h4>
                                    <p className="text-xs text-gray-600 mt-1">不知道取什么名字？填写好角色简介后，点击“AI起名”，系统会根据角色背景生成贴切的名字。</p>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div className="md:col-span-2 bg-slate-50 p-6 rounded-xl border border-slate-200">
                        <h3 className="text-lg font-semibold text-gray-900 mb-3 flex items-center gap-2">
                            <Network className="w-5 h-5 text-gray-600" />
                            关系图谱操作指南
                        </h3>
                        <div className="grid md:grid-cols-3 gap-4 text-sm text-gray-600">
                            <div className="bg-white p-3 rounded border border-gray-100">
                                <strong>建立关系：</strong> 点击顶部“添加关系”按钮，或在图谱模式下从一个节点拖拽连线到另一个节点。
                            </div>
                            <div className="bg-white p-3 rounded border border-gray-100">
                                <strong>编辑详情：</strong> 点击连接线，可修改关系类型（如：父子、敌对）和详细描述。
                            </div>
                            <div className="bg-white p-3 rounded border border-gray-100">
                                <strong>动态布局：</strong> 图谱采用力导向布局，您可以拖动角色节点调整位置，系统会自动保存布局。
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        );
      case 'outline':
        return (
            <div className="space-y-8 animate-in fade-in duration-500">
                <div className="border-b border-gray-200 pb-6">
                    <h2 className="text-3xl font-bold text-gray-900 flex items-center gap-3">
                        <GitBranch className="w-8 h-8 text-brand-600" />
                        小说大纲 Outline
                    </h2>
                    <p className="mt-3 text-lg text-gray-600">思维导图式的大纲编辑器，帮助您理清故事脉络与逻辑结构。</p>
                </div>
                
                <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm">
                    <h3 className="text-xl font-semibold text-gray-800 mb-4">思维导图功能</h3>
                    <div className="flex flex-col md:flex-row gap-8">
                        <div className="flex-1 space-y-4">
                            <p className="text-gray-600 leading-relaxed">
                                大纲模块采用无限画布的思维导图模式。默认包含一个根节点（小说标题）。
                            </p>
                            <ul className="space-y-3 text-gray-600 text-sm">
                                <li className="flex items-start gap-2">
                                    <span className="w-1.5 h-1.5 rounded-full bg-brand-500 mt-1.5"></span>
                                    <span><strong>添加节点：</strong> 选中任意节点，点击“+”号即可添加子节点（如卷、章、情节）。</span>
                                </li>
                                <li className="flex items-start gap-2">
                                    <span className="w-1.5 h-1.5 rounded-full bg-brand-500 mt-1.5"></span>
                                    <span><strong>编辑内容：</strong> 双击节点可修改标题；选中节点可在侧边栏（如有）添加详细备注。</span>
                                </li>
                                <li className="flex items-start gap-2">
                                    <span className="w-1.5 h-1.5 rounded-full bg-brand-500 mt-1.5"></span>
                                    <span><strong>拖拽重组：</strong> 自由拖拽节点位置，或将一个分支拖拽到另一个节点下，快速调整剧情结构。</span>
                                </li>
                                <li className="flex items-start gap-2">
                                    <span className="w-1.5 h-1.5 rounded-full bg-brand-500 mt-1.5"></span>
                                    <span><strong>自动保存：</strong> 所有操作都会自动保存，无需担心灵感丢失。</span>
                                </li>
                            </ul>
                        </div>
                        <div className="w-full md:w-1/3 bg-gray-100 rounded-lg flex items-center justify-center p-8 border border-dashed border-gray-300">
                            <GitBranch className="w-24 h-24 text-gray-300" />
                            <span className="sr-only">思维导图示意</span>
                        </div>
                    </div>
                </div>
            </div>
        );
      case 'author-styles':
        return (
            <div className="space-y-8 animate-in fade-in duration-500">
                <div className="border-b border-gray-200 pb-6">
                    <h2 className="text-3xl font-bold text-gray-900 flex items-center gap-3">
                        <PenTool className="w-8 h-8 text-brand-600" />
                        写作风格库 Style Library
                    </h2>
                    <p className="mt-3 text-lg text-gray-600">训练专属 AI 写作风格，让 AI 模仿特定作家或您自己的笔触。</p>
                </div>
                
                <div className="grid gap-6">
                    <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm">
                        <h3 className="text-xl font-semibold text-gray-800 mb-4">创建与训练流程</h3>
                        <ol className="relative border-l border-gray-200 ml-3 space-y-6">
                            <li className="ml-6">
                                <span className="absolute flex items-center justify-center w-8 h-8 bg-blue-100 rounded-full -left-4 ring-4 ring-white">
                                    <span className="text-blue-600 font-bold text-sm">1</span>
                                </span>
                                <h4 className="font-bold text-gray-900">创建风格</h4>
                                <p className="text-sm text-gray-600 mt-1">点击“创建风格”，填写风格名称（如“鲁迅风”）和作者名。</p>
                            </li>
                            <li className="ml-6">
                                <span className="absolute flex items-center justify-center w-8 h-8 bg-blue-100 rounded-full -left-4 ring-4 ring-white">
                                    <span className="text-blue-600 font-bold text-sm">2</span>
                                </span>
                                <h4 className="font-bold text-gray-900">上传样本</h4>
                                <p className="text-sm text-gray-600 mt-1">粘贴 1-2 段典型的文本样本（建议 500 字以上）。样本越典型，模仿效果越好。建议同时提供一段“验证样本”用于测试。</p>
                            </li>
                            <li className="ml-6">
                                <span className="absolute flex items-center justify-center w-8 h-8 bg-purple-100 rounded-full -left-4 ring-4 ring-white">
                                    <Sparkles className="w-4 h-4 text-purple-600" />
                                </span>
                                <h4 className="font-bold text-gray-900">AI 分析与优化</h4>
                                <p className="text-sm text-gray-600 mt-1">提交后，系统会自动分析样本的用词、句式、修辞和情感特征。它会生成一个系统提示词（System Prompt），并尝试重写验证样本进行自我评分和优化。</p>
                            </li>
                            <li className="ml-6">
                                <span className="absolute flex items-center justify-center w-8 h-8 bg-green-100 rounded-full -left-4 ring-4 ring-white">
                                    <Check className="w-4 h-4 text-green-600" />
                                </span>
                                <h4 className="font-bold text-gray-900">应用风格</h4>
                                <p className="text-sm text-gray-600 mt-1">分析完成后（状态变为“已完成”），您可以在编辑器的 AI 助手面板中选择该风格。AI 后续生成的所有内容都将尝试模仿该风格。</p>
                            </li>
                        </ol>
                    </div>

                    <div className="bg-gray-50 p-6 rounded-xl border border-gray-200">
                        <h4 className="font-bold text-gray-900 mb-2">风格详情查看</h4>
                        <p className="text-sm text-gray-600 mb-4">
                            点击风格卡片上的“查看详情”按钮，可以查看 AI 分析出的详细特征报告，包括：
                        </p>
                        <ul className="grid grid-cols-2 gap-4 text-sm">
                            <li className="bg-white p-3 rounded border border-gray-200"><strong>语言特征：</strong> 常用词汇、句长分布、语气词使用习惯。</li>
                            <li className="bg-white p-3 rounded border border-gray-200"><strong>叙事特征：</strong> 视角选择、描写侧重点（如重心理描写或环境描写）。</li>
                        </ul>
                    </div>
                </div>
            </div>
        );
      case 'worldbuilding':
        return (
            <div className="space-y-8 animate-in fade-in duration-500">
                <div className="border-b border-gray-200 pb-6">
                    <h2 className="text-3xl font-bold text-gray-900 flex items-center gap-3">
                        <Globe className="w-8 h-8 text-brand-600" />
                        世界观设定 Worldbuilding
                    </h2>
                    <p className="mt-3 text-lg text-gray-600">构建宏大的故事背景，管理地理、势力、魔法体系等百科条目。</p>
                </div>
                
                <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm">
                    <h3 className="text-xl font-semibold text-gray-800 mb-4">功能介绍</h3>
                    <p className="text-gray-600 mb-6 leading-relaxed">
                        世界观模块是一个内置的小型维基百科。您可以在此定义小说中的专有名词、地理位置、魔法规则等。这些设定不仅用于记录，未来还将作为 AI 写作的重要上下文来源（RAG）。
                    </p>
                    <div className="grid md:grid-cols-2 gap-6">
                        <div className="bg-blue-50 p-4 rounded-lg border border-blue-100">
                            <strong className="block text-blue-900 mb-2">常用分类</strong>
                            <div className="flex flex-wrap gap-2">
                                <span className="px-2 py-1 bg-white text-blue-700 rounded text-xs border border-blue-200">地理位置</span>
                                <span className="px-2 py-1 bg-white text-blue-700 rounded text-xs border border-blue-200">魔法/科技体系</span>
                                <span className="px-2 py-1 bg-white text-blue-700 rounded text-xs border border-blue-200">组织势力</span>
                                <span className="px-2 py-1 bg-white text-blue-700 rounded text-xs border border-blue-200">历史事件</span>
                                <span className="px-2 py-1 bg-white text-blue-700 rounded text-xs border border-blue-200">物品道具</span>
                            </div>
                        </div>
                        <div className="bg-purple-50 p-4 rounded-lg border border-purple-100">
                            <strong className="block text-purple-900 mb-2 flex items-center gap-2">
                                <Sparkles className="w-3 h-3" /> AI 联动机制
                            </strong>
                            <p className="text-sm text-purple-800">
                                当您在编辑器中让 AI 描写“火焰魔法”时，AI 会检索世界观中关于“火焰魔法”的设定，确保生成内容符合您的设定规则，避免吃书。
                            </p>
                        </div>
                    </div>
                </div>
            </div>
        );
      case 'statistics':
        return (
            <div className="space-y-8 animate-in fade-in duration-500">
                <div className="border-b border-gray-200 pb-6">
                    <h2 className="text-3xl font-bold text-gray-900 flex items-center gap-3">
                        <BarChart3 className="w-8 h-8 text-brand-600" />
                        数据统计 Statistics
                    </h2>
                    <p className="mt-3 text-lg text-gray-600">多维度可视化分析您的创作习惯与进度。</p>
                </div>
                
                <div className="grid gap-6">
                    <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm">
                        <h3 className="text-xl font-semibold text-gray-800 mb-4">图表类型</h3>
                        <div className="grid md:grid-cols-2 gap-4">
                            <div className="p-4 border border-gray-100 rounded-lg hover:bg-gray-50 transition-colors">
                                <h4 className="font-bold text-gray-900 flex items-center gap-2">
                                    <span className="w-2 h-2 bg-green-500 rounded-full"></span> 写作日历
                                </h4>
                                <p className="text-sm text-gray-600 mt-1">类似 GitHub 的热力图，颜色越深代表当天码字越多。直观展示您的坚持程度。</p>
                            </div>
                            <div className="p-4 border border-gray-100 rounded-lg hover:bg-gray-50 transition-colors">
                                <h4 className="font-bold text-gray-900 flex items-center gap-2">
                                    <span className="w-2 h-2 bg-blue-500 rounded-full"></span> 每日趋势
                                </h4>
                                <p className="text-sm text-gray-600 mt-1">柱状图展示近 7 天或 30 天的每日产量变化。</p>
                            </div>
                            <div className="p-4 border border-gray-100 rounded-lg hover:bg-gray-50 transition-colors">
                                <h4 className="font-bold text-gray-900 flex items-center gap-2">
                                    <span className="w-2 h-2 bg-purple-500 rounded-full"></span> 章节分布
                                </h4>
                                <p className="text-sm text-gray-600 mt-1">展示每章字数分布，帮助您把控章节节奏（如是否出现某些章节过短或过长）。</p>
                            </div>
                            <div className="p-4 border border-gray-100 rounded-lg hover:bg-gray-50 transition-colors">
                                <h4 className="font-bold text-gray-900 flex items-center gap-2">
                                    <span className="w-2 h-2 bg-orange-500 rounded-full"></span> 角色出场 & 词云
                                </h4>
                                <p className="text-sm text-gray-600 mt-1">统计角色名字出现的频率，以及全书的高频词汇，分析写作偏好。</p>
                            </div>
                        </div>
                    </div>
                    
                    <div className="bg-gray-50 p-4 rounded-xl border border-gray-200 flex items-center gap-4">
                        <Filter className="w-5 h-5 text-gray-500" />
                        <div className="text-sm text-gray-600">
                            <strong>交互提示：</strong> 点击任意图表右上角的“放大”按钮，可进入全屏模式查看更详细的数据。支持按日期范围、分卷进行筛选。
                        </div>
                    </div>
                </div>
            </div>
        );
      case 'inspiration':
        return (
            <div className="space-y-8 animate-in fade-in duration-500">
                <div className="border-b border-gray-200 pb-6">
                    <h2 className="text-3xl font-bold text-gray-900 flex items-center gap-3">
                        <Sparkles className="w-8 h-8 text-brand-600" />
                        灵感库 Inspiration
                    </h2>
                    <p className="mt-3 text-lg text-gray-600">收集写作素材与技巧，随取随用的知识库。</p>
                </div>
                
                <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm">
                    <div className="grid md:grid-cols-2 gap-8">
                        <div>
                            <h3 className="text-lg font-bold text-indigo-900 mb-3 flex items-center gap-2">
                                <BookOpen className="w-5 h-5" /> 素材库 (Materials)
                            </h3>
                            <p className="text-sm text-gray-600 mb-3">用于收集金句、环境描写片段、设定灵感等。</p>
                            <ul className="text-sm text-gray-600 list-disc list-inside space-y-1">
                                <li>支持添加来源出处。</li>
                                <li>通过标签（Tags）进行分类管理。</li>
                                <li>支持全文检索。</li>
                            </ul>
                        </div>
                        <div>
                            <h3 className="text-lg font-bold text-indigo-900 mb-3 flex items-center gap-2">
                                <Lightbulb className="w-5 h-5" /> 技巧库 (Techniques)
                            </h3>
                            <p className="text-sm text-gray-600 mb-3">用于收集写作方法论，如“三幕式结构”、“伏笔设置技巧”。</p>
                            <ul className="text-sm text-gray-600 list-disc list-inside space-y-1">
                                <li>包含标题和详细说明。</li>
                                <li><strong>启用开关：</strong> 启用的技巧可能会被作为上下文提示给 AI，让 AI 在写作时尝试遵循该技巧（实验性功能）。</li>
                            </ul>
                        </div>
                    </div>
                </div>
            </div>
        );
      case 'system':
        return (
            <div className="space-y-8 animate-in fade-in duration-500">
                <div className="border-b border-gray-200 pb-6">
                    <h2 className="text-3xl font-bold text-gray-900 flex items-center gap-3">
                        <Settings className="w-8 h-8 text-brand-600" />
                        系统配置 System Config
                    </h2>
                    <p className="mt-3 text-lg text-gray-600">管理 AI 模型连接、标签与其他全局设置。</p>
                </div>
                
                <div className="grid gap-6">
                    <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm">
                        <h3 className="text-xl font-semibold text-gray-800 mb-4">配置模块</h3>
                        <div className="space-y-4">
                            <div className="flex gap-4 p-3 bg-gray-50 rounded-lg border border-gray-100">
                                <div className="mt-1"><Server className="w-5 h-5 text-gray-600" /></div>
                                <div>
                                    <h4 className="font-bold text-gray-900 text-sm">模型管理</h4>
                                    <p className="text-xs text-gray-600 mt-1">
                                        配置 LLM（大语言模型）的 API Key 和 Base URL。
                                        <br />支持 OpenAI, Anthropic, Google Gemini 以及兼容 OpenAI 接口的本地模型（如 Ollama）。
                                        <br /><strong>注意：</strong> 图像生成功能需要配置支持文生图的模型（如 DALL-E 3）。
                                    </p>
                                </div>
                            </div>
                            <div className="flex gap-4 p-3 bg-gray-50 rounded-lg border border-gray-100">
                                <div className="mt-1"><Tag className="w-5 h-5 text-gray-600" /></div>
                                <div>
                                    <h4 className="font-bold text-gray-900 text-sm">标签管理</h4>
                                    <p className="text-xs text-gray-600 mt-1">
                                        管理系统中用到的所有标签，包括小说类型标签、素材标签等。支持自定义标签颜色。
                                    </p>
                                </div>
                            </div>
                            <div className="flex gap-4 p-3 bg-gray-50 rounded-lg border border-gray-100">
                                <div className="mt-1"><MessageSquare className="w-5 h-5 text-gray-600" /></div>
                                <div>
                                    <h4 className="font-bold text-gray-900 text-sm">提示词管理</h4>
                                    <p className="text-xs text-gray-600 mt-1">
                                        查看和编辑系统内置的 AI 提示词模版（System Prompts）。如果您对 AI 的默认表现不满意，可在此进行微调。
                                    </p>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        );
      default:
        return (
            <div className="flex flex-col items-center justify-center h-full text-center py-20">
                <div className="w-24 h-24 bg-brand-50 rounded-full flex items-center justify-center mb-6 shadow-sm">
                    <HelpCircle className="w-12 h-12 text-brand-500" />
                </div>
                <h3 className="text-2xl font-bold text-gray-900 mb-3">欢迎使用帮助指南</h3>
                <p className="text-gray-500 max-w-lg text-lg leading-relaxed">
                    这是您的专属产品说明书。请点击左侧的导航菜单，查看各个功能模块的详细介绍与使用技巧。
                </p>
            </div>
        );
    }
  };

  return (
    <div className="flex h-full bg-literary-50 overflow-hidden">
      {/* Sidebar */}
      <div className="w-64 bg-white border-r border-literary-200 flex flex-col shadow-sm z-10 flex-shrink-0">
        <div className="p-6 border-b border-literary-100">
            <h1 className="text-2xl font-serif font-bold text-gray-900 flex items-center gap-2">
                <BookOpen className="w-6 h-6 text-brand-600" />
                帮助指南
            </h1>
            <p className="text-xs text-gray-500 mt-1 uppercase tracking-wider font-medium">User Manual</p>
        </div>
        <nav className="flex-1 px-4 py-6 space-y-1 overflow-y-auto custom-scrollbar">
            {sections.map(section => (
                <button
                    key={section.id}
                    onClick={() => setActiveSection(section.id)}
                    className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-medium rounded-xl transition-all duration-200 group ${
                        activeSection === section.id 
                        ? 'bg-brand-50 text-brand-700 shadow-sm ring-1 ring-brand-200' 
                        : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                    }`}
                >
                    <span className={`transition-colors ${activeSection === section.id ? 'text-brand-600' : 'text-slate-400 group-hover:text-slate-600'}`}>
                        {section.icon}
                    </span>
                    {section.label}
                    {activeSection === section.id && (
                        <div className="ml-auto w-1.5 h-1.5 rounded-full bg-brand-500"></div>
                    )}
                </button>
            ))}
        </nav>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-8 md:p-12 scroll-smooth">
        <div className="max-w-5xl mx-auto">
            {renderContent()}
        </div>
      </div>
    </div>
  );
};
