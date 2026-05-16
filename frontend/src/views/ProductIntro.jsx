import { useNavigate } from 'react-router-dom';
import { Download, Shield, PenTool, Share2, Database, Layout, Terminal, LogIn, Sparkles, Smartphone, BarChart3, CloudRain, BrainCircuit, Wand2, Package, HardDrive } from 'lucide-react';
import { WindowFrame, DashboardMockup, EditorMockup, GraphMockup, MemoryArchitectureMockup, StyleImitationMockup } from './ProductIntroComponents';
import html2canvas from 'html2canvas';
import jsPDF from 'jspdf';
import { useRef, useState } from 'react';

const ProductIntro = () => {
    const navigate = useNavigate();
    const contentRef = useRef(null);
    const [isExporting, setIsExporting] = useState(false);

    const handleExportPDF = async () => {
        if (!contentRef.current || isExporting) return;
        
        try {
            setIsExporting(true);
            const element = contentRef.current;
            const canvas = await html2canvas(element, {
                scale: 2,
                useCORS: true,
                logging: false,
                windowWidth: 1440 // Force desktop width for better layout
            });

            const imgData = canvas.toDataURL('image/png');
            const pdf = new jsPDF('p', 'mm', 'a4');
            const pdfWidth = pdf.internal.pageSize.getWidth();
            const pdfHeight = pdf.internal.pageSize.getHeight();
            const imgWidth = canvas.width;
            const imgHeight = canvas.height;
            const ratio = Math.min(pdfWidth / imgWidth, pdfHeight / imgHeight);
            
            // Calculate height for full page width
            const imgProps = pdf.getImageProperties(imgData);
            const pdfImgHeight = (imgProps.height * pdfWidth) / imgProps.width;
            
            // Handle multi-page
            let heightLeft = pdfImgHeight;
            let position = 0;
            
            // First page
            pdf.addImage(imgData, 'PNG', 0, position, pdfWidth, pdfImgHeight);
            heightLeft -= pdfHeight;
            
            // Subsequent pages
            while (heightLeft >= 0) {
                position = heightLeft - pdfImgHeight;
                pdf.addPage();
                pdf.addImage(imgData, 'PNG', 0, position, pdfWidth, pdfImgHeight);
                heightLeft -= pdfHeight;
            }

            pdf.save('StoryBegin-Product-Intro.pdf');
        } catch (error) {
            console.error('Export failed:', error);
            alert('导出 PDF 失败，请重试');
        } finally {
            setIsExporting(false);
        }
    };

    return (
        <div ref={contentRef} className="min-h-screen bg-white text-slate-900 font-sans selection:bg-indigo-100 selection:text-indigo-900 overflow-x-hidden">
            {/* Navigation / Header */}
            <header className="fixed top-0 w-full bg-white/80 backdrop-blur-md border-b border-slate-200 z-50 print:hidden" data-html2canvas-ignore>
                <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
                    <div className="flex items-center space-x-2 cursor-pointer" onClick={() => navigate('/')}>
                        <PenTool className="w-6 h-6 text-indigo-600" />
                        <span className="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-indigo-600 to-violet-600">
                            StoryBegin 墨语
                        </span>
                    </div>
                    <div className="flex items-center space-x-2 md:space-x-4">
                        <button 
                            onClick={() => navigate('/login')}
                            className="hidden md:inline-flex items-center px-4 py-2 text-slate-600 hover:text-indigo-600 font-medium transition-colors"
                        >
                            <LogIn className="w-4 h-4 mr-2" />
                            登录
                        </button>
                        <button 
                            onClick={handleExportPDF}
                            disabled={isExporting}
                            className="inline-flex items-center px-3 py-1.5 md:px-4 md:py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs md:text-sm font-medium rounded-lg transition-colors shadow-sm disabled:opacity-70 disabled:cursor-not-allowed"
                        >
                            {isExporting ? (
                                <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin md:mr-2"></div>
                            ) : (
                                <Download className="w-4 h-4 md:mr-2" />
                            )}
                            <span className="hidden md:inline">{isExporting ? '导出中...' : '导出为 PDF'}</span>
                            <span className="md:hidden">{isExporting ? '...' : '导出'}</span>
                        </button>
                    </div>
                </div>
            </header>

            <main className="pt-24 pb-16 print:pt-0">
                {/* Hero Section */}
                <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mb-24 md:mb-32 print:mb-12 text-center">
                    <div className="inline-block p-2 px-4 rounded-full bg-indigo-50 text-indigo-700 font-medium text-xs md:text-sm mb-6 border border-indigo-100 animate-fade-in-up">
                        🚀 专为创作者打造的私有化 AI 写作系统
                    </div>
                    <h1 className="text-4xl md:text-6xl lg:text-7xl font-extrabold tracking-tight text-slate-900 mb-6 leading-tight">
                        让灵感 <span className="text-indigo-600">无限延伸</span><br className="hidden md:block"/>
                        让创作 <span className="text-violet-600">回归纯粹</span>
                    </h1>
                    <p className="text-lg md:text-xl text-slate-600 max-w-3xl mx-auto mb-10 leading-relaxed px-4">
                        StoryBegin（墨语）是一个集成了大语言模型能力的现代化小说创作辅助系统。
                        它不仅是你的打字机，更是你的灵感缪斯、设定管家和剧情设计师。
                    </p>
                    
                    {/* Hero Mockup */}
                    <div className="relative max-w-5xl mx-auto px-4 md:px-0">
                        <div className="absolute -inset-1 bg-gradient-to-r from-indigo-500 to-purple-500 rounded-2xl blur opacity-20 animate-pulse"></div>
                        <WindowFrame className="relative z-10" title="StoryBegin - 创作台">
                            <DashboardMockup />
                        </WindowFrame>
                    </div>
                </section>

                {/* Core Features Grid */}
                <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mb-24 md:mb-32 print:mb-12 print:break-before-page">
                    <div className="text-center mb-16">
                        <h2 className="text-3xl font-bold text-slate-900 sm:text-4xl">核心功能亮点</h2>
                        <p className="mt-4 text-lg text-slate-600">从灵感到完稿，全流程智能辅助</p>
                    </div>

                    <div className="grid md:grid-cols-3 gap-8 md:gap-12">
                        {/* Feature 1 */}
                        <div className="bg-white p-6 rounded-2xl border border-slate-100 shadow-sm hover:shadow-md transition-all group">
                            <div className="w-12 h-12 bg-blue-100 rounded-xl flex items-center justify-center text-blue-600 mb-6 group-hover:scale-110 transition-transform">
                                <Sparkles className="w-6 h-6" />
                            </div>
                            <h3 className="text-xl font-bold text-slate-900 mb-3">AI 智能续写与润色</h3>
                            <p className="text-slate-600 leading-relaxed text-sm md:text-base">
                                深度集成大语言模型，支持根据上下文自动续写剧情、优化文笔、生成环境描写。无论是卡文时的灵感激发，还是文字的精细打磨，都能游刃有余。
                            </p>
                        </div>
                        {/* Feature 2 */}
                        <div className="bg-white p-6 rounded-2xl border border-slate-100 shadow-sm hover:shadow-md transition-all group">
                            <div className="w-12 h-12 bg-purple-100 rounded-xl flex items-center justify-center text-purple-600 mb-6 group-hover:scale-110 transition-transform">
                                <Share2 className="w-6 h-6" />
                            </div>
                            <h3 className="text-xl font-bold text-slate-900 mb-3">可视化世界观构建</h3>
                            <p className="text-slate-600 leading-relaxed text-sm md:text-base">
                                告别杂乱的设定文档。通过可视化的关系图谱管理人物关系，使用思维导图梳理剧情脉络，让复杂的世界观井井有条。
                            </p>
                        </div>
                        {/* Feature 3 */}
                        <div className="bg-white p-6 rounded-2xl border border-slate-100 shadow-sm hover:shadow-md transition-all group">
                            <div className="w-12 h-12 bg-green-100 rounded-xl flex items-center justify-center text-green-600 mb-6 group-hover:scale-110 transition-transform">
                                <Database className="w-6 h-6" />
                            </div>
                            <h3 className="text-xl font-bold text-slate-900 mb-3">数据私有，安全无忧</h3>
                            <p className="text-slate-600 leading-relaxed text-sm md:text-base">
                                支持完全的本地化部署，所有数据存储在您自己的设备上。无需担心云端数据泄露，给您的心血最坚实的保护。
                            </p>
                        </div>
                    </div>
                </section>

                {/* Feature Deep Dive 1: Writing */}
                <section className="bg-slate-50 py-24 print:py-12 print:bg-white print:break-inside-avoid">
                    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                        <div className="grid lg:grid-cols-2 gap-12 lg:gap-16 items-center">
                            <div className="order-2 lg:order-1">
                                <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-100 text-indigo-700 text-xs font-bold mb-4">
                                    <PenTool size={12} />
                                    <span>核心体验</span>
                                </div>
                                <h3 className="text-3xl md:text-4xl font-bold text-slate-900 mb-6">沉浸式创作体验</h3>
                                <p className="text-slate-600 text-lg mb-8 leading-relaxed">
                                    我们将干扰降到最低，只为保留最纯粹的写作乐趣。右侧的 AI 助手时刻待命，像一位经验丰富的编辑，随时为您提供建议。
                                </p>
                                <ul className="space-y-4">
                                    {[
                                        '极简优雅的编辑器，专注于文字本身',
                                        '右侧 AI 助手随时待命，提供灵感与建议',
                                        '支持多种写作模式：续写、扩写、润色',
                                        '实时字数统计与创作日报，记录每一次灵感迸发'
                                    ].map((item, i) => (
                                        <li key={i} className="flex items-start bg-white p-4 rounded-lg shadow-sm border border-slate-100 hover:-translate-y-1 transition-transform">
                                            <div className="flex-shrink-0 w-6 h-6 rounded-full bg-indigo-100 flex items-center justify-center text-indigo-600 mt-0.5 mr-3">
                                                <span className="text-xs font-bold">✓</span>
                                            </div>
                                            <span className="text-slate-700 font-medium">{item}</span>
                                        </li>
                                    ))}
                                </ul>
                            </div>
                            <div className="order-1 lg:order-2">
                                <WindowFrame title="编辑器 - 第二章：异变">
                                    <EditorMockup />
                                </WindowFrame>
                            </div>
                        </div>
                    </div>
                </section>

                {/* Feature Deep Dive 2: Memory Architecture */}
                <section className="py-24 print:py-12 print:break-inside-avoid bg-slate-900 text-white relative overflow-hidden">
                    <div className="absolute inset-0 bg-[url('https://grainy-gradients.vercel.app/noise.svg')] opacity-10"></div>
                    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
                        <div className="grid lg:grid-cols-2 gap-12 lg:gap-16 items-center lg:flex-row-reverse">
                            <div className="lg:order-2">
                                <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-green-500/20 text-green-300 text-xs font-bold mb-4 border border-green-500/30">
                                    <BrainCircuit size={12} />
                                    <span>核心科技</span>
                                </div>
                                <h3 className="text-3xl md:text-4xl font-bold mb-6">三层记忆架构：永不遗忘的 AI 助手</h3>
                                <p className="text-lg text-slate-300 mb-8 leading-relaxed">
                                    传统的 AI 往往写到后面就忘了前面。StoryBegin 独创的三层记忆架构，让 AI 能够精准掌握整本小说的节奏与伏笔。
                                </p>
                                <div className="space-y-6">
                                    <div className="bg-slate-800/50 p-6 rounded-xl border border-slate-700 hover:border-green-500/50 transition-colors">
                                        <h4 className="font-bold text-white mb-2">全局记忆 (Global Memory)</h4>
                                        <p className="text-slate-400 text-sm">始终牢记大纲设定、人物档案与世界观背景，确保角色性格不崩坏。</p>
                                    </div>
                                    <div className="bg-slate-800/50 p-6 rounded-xl border border-slate-700 hover:border-purple-500/50 transition-colors">
                                        <h4 className="font-bold text-white mb-2">动态摘要 (Dynamic Summary)</h4>
                                        <p className="text-slate-400 text-sm">后台自动生成章节摘要，构建长期记忆链条，让 AI 即使在第1000章也能回想起第1章的伏笔。</p>
                                    </div>
                                </div>
                            </div>
                            <div className="lg:order-1 h-[400px] lg:h-[500px] rounded-xl overflow-hidden border border-slate-700 shadow-2xl">
                                <MemoryArchitectureMockup />
                            </div>
                        </div>
                    </div>
                </section>

                {/* Feature Deep Dive 3: Style Imitation */}
                <section className="py-24 print:py-12 print:break-inside-avoid">
                    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                        <div className="text-center mb-16">
                            <div className="inline-flex items-center justify-center p-3 bg-indigo-100 rounded-full mb-6">
                                <Wand2 className="w-6 h-6 text-indigo-600" />
                            </div>
                            <h2 className="text-3xl font-bold text-slate-900 sm:text-4xl">写作风格复刻：学习大师的笔触</h2>
                            <p className="mt-4 text-lg text-slate-600 max-w-2xl mx-auto">
                                想要冷硬派的简练，还是史诗感的宏大？只需投喂少量片段，AI 即可精准分析并复刻目标文风。
                            </p>
                        </div>
                        
                        <div className="relative max-w-4xl mx-auto">
                            <div className="absolute -inset-4 bg-gradient-to-r from-indigo-100 via-purple-100 to-pink-100 rounded-2xl blur-xl opacity-70"></div>
                            <div className="relative z-10 shadow-2xl rounded-xl overflow-hidden border border-slate-200">
                                <WindowFrame title="风格分析实验室">
                                    <StyleImitationMockup />
                                </WindowFrame>
                            </div>
                        </div>
                    </div>
                </section>

                {/* Feature Deep Dive 4: World Building */}
                <section className="py-24 print:py-12 print:break-inside-avoid overflow-hidden bg-slate-50">
                    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                        <div className="grid lg:grid-cols-2 gap-12 lg:gap-16 items-center lg:flex-row-reverse">
                            <div className="lg:order-2">
                                <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-purple-100 text-purple-700 text-xs font-bold mb-4">
                                    <Share2 size={12} />
                                    <span>世界观管理</span>
                                </div>
                                <h3 className="text-3xl md:text-4xl font-bold text-slate-900 mb-6">复杂设定的可视化管理</h3>
                                <p className="text-lg text-slate-600 mb-8">
                                    面对宏大的世界观，单纯的文字记录往往力不从心。StoryBegin 提供直观的图形化工具，帮您理清千丝万缕的联系。
                                </p>
                                <div className="space-y-6">
                                    <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm hover:border-purple-200 transition-colors">
                                        <h4 className="font-bold text-slate-900 mb-2 flex items-center gap-2">
                                            <span className="w-2 h-2 rounded-full bg-purple-500"></span>
                                            人物关系图谱
                                        </h4>
                                        <p className="text-slate-600">拖拽节点，连接线条，自动布局。直观展示角色之间的爱恨情仇。</p>
                                    </div>
                                    <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm hover:border-purple-200 transition-colors">
                                        <h4 className="font-bold text-slate-900 mb-2 flex items-center gap-2">
                                            <span className="w-2 h-2 rounded-full bg-blue-500"></span>
                                            剧情思维导图
                                        </h4>
                                        <p className="text-slate-600">无限层级的树状结构，轻松规划从整书大纲到细分章节的每一个转折。</p>
                                    </div>
                                </div>
                            </div>
                            <div className="lg:order-1 relative">
                                <div className="absolute -inset-4 bg-gradient-to-tr from-purple-100 to-blue-50 rounded-full blur-3xl opacity-50 z-0"></div>
                                <div className="relative z-10 shadow-2xl rounded-xl overflow-hidden border border-slate-800">
                                    <GraphMockup />
                                </div>
                            </div>
                        </div>
                    </div>
                </section>

                {/* Privacy & Deployment */}
                <section className="bg-slate-900 text-white py-24 print:bg-white print:text-black print:py-12 print:break-before-page">
                    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                        <div className="text-center mb-16">
                            <div className="inline-flex items-center justify-center p-3 bg-indigo-500/20 rounded-xl mb-6 print:hidden">
                                <Shield className="w-8 h-8 text-indigo-400" />
                            </div>
                            <h2 className="text-3xl font-bold mb-4 print:text-slate-900">数据绝对掌控，离线运行无忧</h2>
                            <p className="text-xl text-slate-300 max-w-2xl mx-auto print:text-slate-600">
                                我们深知每一个字都凝聚着心血。StoryBegin 提供完整的本地化安装方案。
                            </p>
                        </div>

                        <div className="grid md:grid-cols-2 gap-8 mb-12">
                            <div className="bg-slate-800 p-8 rounded-2xl border border-slate-700 print:bg-slate-50 print:border-slate-200">
                                <div className="flex items-center mb-4">
                                    <HardDrive className="w-6 h-6 text-indigo-400 mr-3" />
                                    <h3 className="text-xl font-bold print:text-slate-900">本地数据存储</h3>
                                </div>
                                <p className="text-slate-400 print:text-slate-600">
                                    所有小说内容、设定资料、AI 对话记录均存储在您本地的数据库中。无需联网上传，彻底杜绝云端泄露风险，拔掉网线也能流畅写作。
                                </p>
                            </div>
                            <div className="bg-slate-800 p-8 rounded-2xl border border-slate-700 print:bg-slate-50 print:border-slate-200">
                                <div className="flex items-center mb-4">
                                    <Package className="w-6 h-6 text-green-400 mr-3" />
                                    <h3 className="text-xl font-bold print:text-slate-900">一键安装包 (EXE/DMG)</h3>
                                </div>
                                <p className="text-slate-400 print:text-slate-600">
                                    告别繁琐的命令行与环境配置。我们提供标准的桌面应用安装包，双击即用，像使用 Word 一样简单，却拥有服务器级的强大性能。
                                </p>
                            </div>
                        </div>

                        {/* Download CTA Mockup */}
                        <div className="max-w-xl mx-auto text-center mt-12">
                            <button className="bg-indigo-600 hover:bg-indigo-700 text-white text-lg font-bold py-4 px-8 rounded-xl shadow-lg hover:shadow-indigo-500/30 transition-all flex items-center justify-center gap-3 mx-auto">
                                <Download size={24} />
                                下载 Windows / macOS 客户端
                            </button>
                            <p className="text-slate-500 text-sm mt-4">
                                * 支持 Windows 10/11, macOS 12+ (Intel/M1/M2)
                            </p>
                        </div>
                    </div>
                </section>

                {/* Footer */}
                <footer className="bg-slate-50 border-t border-slate-200 py-12 print:bg-white print:border-t-2">
                    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col md:flex-row justify-between items-center">
                        <div className="mb-4 md:mb-0">
                            <span className="text-xl font-bold text-slate-900">StoryBegin 墨语</span>
                            <p className="text-sm text-slate-500 mt-2">赋能创作，守护灵感。</p>
                        </div>
                        <div className="text-slate-500 text-sm">
                            &copy; {new Date().getFullYear()} StoryBegin Project. All rights reserved.
                        </div>
                    </div>
                </footer>
            </main>

            <style>{`
                @keyframes fade-in-up {
                    from { opacity: 0; transform: translateY(20px); }
                    to { opacity: 1; transform: translateY(0); }
                }
                .animate-fade-in-up {
                    animation: fade-in-up 0.8s ease-out forwards;
                }
                
                @media print {
                    @page {
                        margin: 0;
                        size: auto;
                    }
                    body {
                        -webkit-print-color-adjust: exact;
                        print-color-adjust: exact;
                    }
                    .print\\:hidden {
                        display: none !important;
                    }
                    .print\\:text-black {
                        color: black !important;
                    }
                }
            `}</style>
        </div>
    );
};

export default ProductIntro;
