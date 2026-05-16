import React from 'react';
import useMindMapStore from '../../stores/mindMapStore';
import { 
    Book, 
    Hash, 
    Flag, 
    StickyNote, 
    Layout, 
    Save, 
    Type,
    ArrowRight,
    Spline,
    Activity,
    Minus,
    User,
    Zap,
    Download,
    Upload,
    Image as ImageIcon
} from 'lucide-react';
import { useReactFlow } from 'reactflow';
import { toPng } from 'html-to-image';
import { useRef } from 'react';
import Tooltip from '../Tooltip';

const Toolbar = ({ onSave, isSaving }) => {
    const { addNode, layoutNodes, setDefaultEdgeType, defaultEdgeType, nodes, edges, setNodes, setEdges } = useMindMapStore();
    const { fitView, getViewport } = useReactFlow();
    const fileInputRef = useRef(null);

    const handleExportJSON = () => {
        const data = { nodes, edges };
        const jsonString = JSON.stringify(data, null, 2);
        const blob = new Blob([jsonString], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = `novel-outline-${Date.now()}.json`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(url);
    };

    const handleImportJSON = (event) => {
        const file = event.target.files[0];
        if (!file) return;

        const reader = new FileReader();
        reader.onload = (e) => {
            try {
                const data = JSON.parse(e.target.result);
                if (data.nodes && Array.isArray(data.nodes)) {
                    setNodes(data.nodes);
                    setEdges(data.edges || []);
                    // Optionally fit view after import
                    setTimeout(() => fitView(), 100);
                } else {
                    alert('Invalid JSON format: missing nodes array');
                }
            } catch (error) {
                console.error('Error parsing JSON:', error);
                alert('Failed to parse JSON file');
            }
        };
        reader.readAsText(file);
        // Reset file input
        event.target.value = '';
    };

    const handleExportImage = () => {
        // Target the main ReactFlow container to include background
        const flowElement = document.querySelector('.react-flow');
        if (!flowElement) return;

        toPng(flowElement, {
            backgroundColor: '#f9fafb',
            filter: (node) => {
                // Exclude controls and minimap if present
                const classList = node.classList;
                return !classList?.contains('react-flow__controls') && 
                       !classList?.contains('react-flow__minimap') &&
                       !classList?.contains('react-flow__panel');
            }
        })
        .then((dataUrl) => {
            const link = document.createElement('a');
            link.download = `novel-outline-${Date.now()}.png`;
            link.href = dataUrl;
            link.click();
        })
        .catch((err) => {
            console.error('Failed to export image:', err);
        });
    };


    const handleAddNode = (type) => {
        const id = `${type}-${Date.now()}`;
        
        // Calculate center of viewport
        const { x, y, zoom } = getViewport();
        const containerWidth = window.innerWidth; // Approximate container width
        const containerHeight = window.innerHeight; // Approximate container height
        
        // Transform screen center to flow coordinates
        const centerX = (-x + containerWidth / 2) / zoom;
        const centerY = (-y + containerHeight / 2) / zoom;

        const position = { 
            x: centerX + Math.random() * 40 - 20, 
            y: centerY + Math.random() * 40 - 20 
        };
        
        let label = 'New Node';
        if (type === 'chapter') label = '新章节';
        if (type === 'scene') label = '新场景';
        if (type === 'note') label = '新笔记';
        if (type === 'root') label = '根节点';
        if (type === 'character') label = '新角色';
        if (type === 'event') label = '新事件';

        addNode({
            id,
            type, 
            data: { label, type }, 
            position,
        });
    };

    const handleSetEdgeType = (type) => {
        setDefaultEdgeType(type);
    };

    return (
        <div className="absolute top-10 right-6 flex flex-col bg-white rounded-lg shadow-lg border border-gray-200 p-2 gap-3 z-10 w-12 items-center">
            {/* Save Button at Top */}
            <Tooltip content="保存">
                <button 
                    onClick={onSave} 
                    className={`p-2 rounded flex items-center justify-center w-full transition-colors ${isSaving ? 'bg-gray-100 text-gray-400' : 'bg-indigo-600 text-white hover:bg-indigo-700'}`}
                    disabled={isSaving}
                >
                    <Save className="w-5 h-5" />
                </button>
            </Tooltip>
            
            <div className="w-full border-b border-gray-200"></div>

            {/* Import/Export */}
            <div className="flex flex-col gap-2 w-full">
                <input 
                    type="file" 
                    ref={fileInputRef} 
                    style={{ display: 'none' }} 
                    accept=".json" 
                    onChange={handleImportJSON} 
                />
                <Tooltip content="导出 JSON">
                    <button onClick={handleExportJSON} className="p-2 hover:bg-gray-100 rounded text-gray-700">
                        <Download className="w-5 h-5" />
                    </button>
                </Tooltip>
                <Tooltip content="导入 JSON">
                    <button onClick={() => fileInputRef.current?.click()} className="p-2 hover:bg-gray-100 rounded text-gray-700">
                        <Upload className="w-5 h-5" />
                    </button>
                </Tooltip>
                <Tooltip content="导出图片">
                    <button onClick={handleExportImage} className="p-2 hover:bg-gray-100 rounded text-gray-700">
                        <ImageIcon className="w-5 h-5" />
                    </button>
                </Tooltip>
            </div>

            <div className="w-full border-b border-gray-200"></div>

            {/* Nodes */}
            <div className="flex flex-col gap-2 w-full">
                <Tooltip content="添加根节点 (核心主题/书名)">
                    <button onClick={() => handleAddNode('root')} className="p-2 hover:bg-indigo-50 rounded text-gray-700 hover:text-indigo-600">
                        <Book className="w-5 h-5" />
                    </button>
                </Tooltip>
                <Tooltip content="添加章节">
                    <button onClick={() => handleAddNode('chapter')} className="p-2 hover:bg-indigo-50 rounded text-gray-700 hover:text-indigo-600">
                        <Hash className="w-5 h-5" />
                    </button>
                </Tooltip>
                <Tooltip content="添加场景">
                    <button onClick={() => handleAddNode('scene')} className="p-2 hover:bg-green-50 rounded text-gray-700 hover:text-green-600">
                        <Flag className="w-5 h-5" />
                    </button>
                </Tooltip>
                <Tooltip content="添加出场角色">
                    <button onClick={() => handleAddNode('character')} className="p-2 hover:bg-blue-50 rounded text-gray-700 hover:text-blue-600">
                        <User className="w-5 h-5" />
                    </button>
                </Tooltip>
                <Tooltip content="添加关键事件">
                    <button onClick={() => handleAddNode('event')} className="p-2 hover:bg-red-50 rounded text-gray-700 hover:text-red-600">
                        <Zap className="w-5 h-5" />
                    </button>
                </Tooltip>
                <Tooltip content="添加笔记">
                    <button onClick={() => handleAddNode('note')} className="p-2 hover:bg-yellow-50 rounded text-gray-700 hover:text-yellow-600">
                        <StickyNote className="w-5 h-5" />
                    </button>
                </Tooltip>
                <Tooltip content="添加通用节点">
                    <button onClick={() => handleAddNode('section')} className="p-2 hover:bg-gray-100 rounded text-gray-700">
                        <Type className="w-5 h-5" />
                    </button>
                </Tooltip>
            </div>

            <div className="w-full border-b border-gray-200"></div>

            {/* Layout */}
            <div className="flex flex-col gap-2 w-full">
                <Tooltip content="向右布局">
                     <button onClick={() => { layoutNodes('LR'); setTimeout(fitView, 100); }} className="p-2 hover:bg-gray-100 rounded text-gray-700">
                        <ArrowRight className="w-5 h-5" />
                    </button>
                </Tooltip>
                <Tooltip content="向下布局">
                    <button onClick={() => { layoutNodes('TB'); setTimeout(fitView, 100); }} className="p-2 hover:bg-gray-100 rounded text-gray-700">
                        <Layout className="w-5 h-5" />
                    </button>
                </Tooltip>
            </div>

            <div className="w-full border-b border-gray-200"></div>

            {/* Lines */}
            <div className="flex flex-col gap-2 w-full">
                <Tooltip content="贝塞尔曲线 (默认，平滑自然)">
                    <button 
                        onClick={() => handleSetEdgeType('default')} 
                        className={`p-2 rounded hover:bg-gray-100 ${defaultEdgeType === 'default' ? 'bg-indigo-50 text-indigo-600' : 'text-gray-700'}`} 
                    >
                        <Spline className="w-5 h-5" />
                    </button>
                </Tooltip>
                <Tooltip content="圆角折线 (结构清晰，适合层级)">
                    <button 
                        onClick={() => handleSetEdgeType('smoothstep')} 
                        className={`p-2 rounded hover:bg-gray-100 ${defaultEdgeType === 'smoothstep' ? 'bg-indigo-50 text-indigo-600' : 'text-gray-700'}`} 
                    >
                        <Activity className="w-5 h-5" />
                    </button>
                </Tooltip>
                <Tooltip content="直线 (最短路径，适合紧凑布局)">
                    <button 
                        onClick={() => handleSetEdgeType('straight')} 
                        className={`p-2 rounded hover:bg-gray-100 ${defaultEdgeType === 'straight' ? 'bg-indigo-50 text-indigo-600' : 'text-gray-700'}`} 
                    >
                        <Minus className="w-5 h-5" />
                    </button>
                </Tooltip>
            </div>
        </div>
    );
};

export default Toolbar;
