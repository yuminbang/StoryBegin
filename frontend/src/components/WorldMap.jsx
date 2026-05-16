import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import { createPortal } from 'react-dom';
import { Plus, X, Edit2, Trash2, Map as MapIcon, MapPin, ChevronRight, ArrowLeft, LogIn, Search, Home, Move, ZoomIn, ZoomOut } from 'lucide-react';
import { worldApi, systemApi } from '../lib/api';
import { Modal } from './Modal';
import { ConfirmModal } from './ConfirmModal';

// --- Constants & Config ---
const NODE_BASE_SIZE = 1000; // The abstract coordinate size of a node's internal map
const INITIAL_SCALE = 1;
const MIN_SCALE = 0.1;
const MAX_SCALE = 100;
const DRILL_THRESHOLD = 5;
const POP_THRESHOLD = 0.4;
const ZOOM_SENSITIVITY = 0.001;
// CONTAINER_SIZE_PCT removed in favor of dynamic node size
const LOD_HIDDEN = 20; // px
const LOD_ICON = 40; // px
const LOD_CHILDREN = 150; // px

// --- Helper Functions ---

const buildTree = (nodes) => {
    const nodeMap = {};
    const tree = [];
    
    nodes.forEach(node => {
        nodeMap[node.id] = { ...node, children: [] };
    });
    
    nodes.forEach(node => {
        const mappedNode = nodeMap[node.id];
        if (node.parent_id && nodeMap[node.parent_id]) {
            nodeMap[node.parent_id].children.push(mappedNode);
        } else {
            tree.push(mappedNode);
        }
    });
    
    return { tree, nodeMap };
};

const calculateVisibleLabels = (nodes, transform) => {
    const visibleIds = new Set();
    const occupied = []; // { x, y, w, h }
    const candidates = [];

    // Traverse to collect all nodes with their projected screen coordinates
    // Start with Root World: TopLeft=(0,0), Size=1000
    
    const collect = (currentNodes, parentX, parentY, parentSize) => {
        currentNodes.forEach(node => {
            const w = node.width || 25;
            const size = parentSize * (w / 100);
            
            // Node Center relative to parent TopLeft
            const relCx = parentSize * (node.x / 100);
            const relCy = parentSize * (node.y / 100);
            
            // Absolute World Coordinates
            const absCx = parentX + relCx;
            const absCy = parentY + relCy;
            
            // TopLeft for children recursion
            const absTopLeftX = absCx - size / 2;
            const absTopLeftY = absCy - size / 2;
            
            // Project to Screen
            const screenCx = transform.x + absCx * transform.k;
            const screenCy = transform.y + absCy * transform.k;
            const screenSize = size * transform.k;
            
            candidates.push({
                id: node.id,
                screenCx,
                screenCy,
                screenSize,
                priority: screenSize,
                node
            });
            
            if (node.children && node.children.length > 0) {
                collect(node.children, absTopLeftX, absTopLeftY, size);
            }
        });
    };
    
    collect(nodes, 0, 0, 1000);
    
    // Sort by priority (larger size first)
    candidates.sort((a, b) => b.priority - a.priority);
    
    // Greedy placement
    candidates.forEach(c => {
        // Skip if too small (LOD)
        if (c.screenSize < LOD_HIDDEN) return;

        // Define Label Bounding Box
        // Heuristic: Width related to size but clamped, Height fixed
        const labelW = Math.min(Math.max(60, c.screenSize * 1.2), 150);
        const labelH = 30;
        
        const rect = {
            x: c.screenCx - labelW / 2,
            y: c.screenCy - labelH / 2, // Centered vertically
            w: labelW,
            h: labelH
        };
        
        let collision = false;
        // Check against occupied regions
        for (const occ of occupied) {
            if (rect.x < occ.x + occ.w &&
                rect.x + rect.w > occ.x &&
                rect.y < occ.y + occ.h &&
                rect.y + rect.h > occ.y) {
                collision = true;
                break;
            }
        }
        
        if (!collision) {
            visibleIds.add(c.id);
            occupied.push(rect);
        }
    });
    
    return visibleIds;
};

// --- Components ---

const StarBackground = () => {
    const stars = useMemo(() => {
        return Array.from({ length: 100 }).map((_, i) => ({
            cx: Math.random() * 1000,
            cy: Math.random() * 1000,
            r: Math.random() * 1.2 + 0.3,
            opacity: Math.random() * 0.7 + 0.1
        }));
    }, []);
    
    return (
        <g>
            {stars.map((s, i) => (
                <circle key={i} cx={s.cx} cy={s.cy} r={s.r} fill="white" fillOpacity={s.opacity} />
            ))}
        </g>
    );
};

const ContextMenu = ({ x, y, onClose, items }) => {
    // Use Portal to avoid z-index/overflow issues
    return createPortal(
        <>
            <div className="fixed inset-0 z-[9999]" onClick={onClose} />
            <div 
                className="fixed bg-slate-800 border border-slate-700 shadow-xl rounded-lg py-1 z-[10000] min-w-[160px] text-slate-200"
                style={{ left: x, top: y }}
                onClick={(e) => e.stopPropagation()}
            >
                {items.map((item, idx) => (
                    <button 
                        key={idx}
                        className={`w-full text-left px-4 py-2 text-sm hover:bg-slate-700 flex items-center gap-2 ${item.className || ''}`}
                        onClick={(e) => {
                            e.stopPropagation();
                            item.onClick();
                            onClose();
                        }}
                    >
                        {item.icon && <item.icon className="w-4 h-4" />}
                        {item.label}
                    </button>
                ))}
            </div>
        </>,
        document.body
    );
};

const MapNode = ({ 
    node, 
    parentProjectedSize, 
    onNodeClick, 
    onNodeDoubleClick,
    onNodeContextMenu, 
    onNodeDragEnd,
    depth = 0,
    globalScale,
    visibleLabelIds,
    isSelected
}) => {
    const widthPct = node.width || 25;
    const heightPct = node.height || widthPct; // Use height if available, else square

    const myProjectedSize = (parentProjectedSize * widthPct) / 100;
    const [isDragging, setIsDragging] = useState(false);

    // --- Smart Filtering / LOD ---
    const isVisibleByZoom = useMemo(() => {
        // Always show top levels (0, 1)
        if (depth <= 1) return true; 
        // Hide deep nodes if zoomed out
        if (globalScale < 2) return false;
        if (globalScale < 4 && depth > 2) return false;
        return true;
    }, [depth, globalScale]);

    const showChildren = myProjectedSize > LOD_CHILDREN;
    
    // Label Visibility: 
    // 1. Force show if selected or very large (> 200px)
    // 2. Otherwise respect collision detection & LOD
    const isLargeEnoughForLabel = myProjectedSize > 150; 
    const isLabelVisible = isSelected || isLargeEnoughForLabel || (visibleLabelIds.has(node.id) && myProjectedSize > LOD_ICON);
    
    const opacity = Math.min(1, (myProjectedSize - LOD_HIDDEN) / (LOD_ICON - LOD_HIDDEN));
    const childrenOpacity = Math.min(1, (myProjectedSize - LOD_CHILDREN) / 50);

    // --- Dynamic Sizing & Positioning ---
    const isLargeView = myProjectedSize > 200;
    
    const fontSize = useMemo(() => {
        if (isLargeView) {
            // Large mode: Header style
            return Math.min(32, Math.max(14, myProjectedSize * 0.06));
        } else {
            // Standard mode: Centered title
            return Math.min(120, Math.max(12, myProjectedSize * 0.15));
        }
    }, [isLargeView, myProjectedSize]);

    if (!isVisibleByZoom || myProjectedSize < LOD_HIDDEN) {
        return null;
    }

    const handleMouseDown = (e) => {
        if (e.button !== 0) return;
        e.stopPropagation();
        
        const startX = e.clientX;
        const startY = e.clientY;
        const startNodeX = node.x;
        const startNodeY = node.y;
        
        const pxPerPercent = parentProjectedSize / 100;
        
        setIsDragging(true);

        const handleMouseMove = (moveEvent) => {
            const dx = moveEvent.clientX - startX;
            const dy = moveEvent.clientY - startY;
            
            const dxPct = dx / pxPerPercent;
            const dyPct = dy / pxPerPercent;
            
            let newX = Math.max(0, Math.min(100, startNodeX + dxPct));
            let newY = Math.max(0, Math.min(100, startNodeY + dyPct));
            
            onNodeDragEnd(node.id, newX, newY, false);
        };
        
        const handleMouseUp = (upEvent) => {
            document.removeEventListener('mousemove', handleMouseMove);
            document.removeEventListener('mouseup', handleMouseUp);
            setIsDragging(false);
            
            const dx = upEvent.clientX - startX;
            const dy = upEvent.clientY - startY;
            
            if (Math.abs(dx) > 2 || Math.abs(dy) > 2) {
                const dxPct = dx / pxPerPercent;
                const dyPct = dy / pxPerPercent;
                const newX = Math.max(0, Math.min(100, startNodeX + dxPct));
                const newY = Math.max(0, Math.min(100, startNodeY + dyPct));
                onNodeDragEnd(node.id, newX, newY, true);
            } else {
                onNodeClick(node);
            }
        };
        
        document.addEventListener('mousemove', handleMouseMove);
        document.addEventListener('mouseup', handleMouseUp);
    };

    return (
        <div 
            className="absolute flex items-center justify-center transform -translate-x-1/2 -translate-y-1/2"
            style={{ 
                left: `${node.x}%`, 
                top: `${node.y}%`,
                width: `${widthPct}%`,
                height: `${heightPct}%`,
                zIndex: depth
            }}
            onContextMenu={(e) => {
                e.stopPropagation();
                onNodeContextMenu(e, node);
            }}
            onDoubleClick={(e) => {
                e.stopPropagation();
                onNodeDoubleClick(node);
            }}
        >
            {/* Unified Region Card Style */}
            <div 
                className={`
                    absolute inset-0 rounded-xl cursor-pointer transition-all duration-300
                    ${isDragging ? 'cursor-grabbing scale-105 shadow-2xl opacity-90' : 'hover:scale-105 hover:bg-slate-700/50'}
                    ${isSelected ? 'border-sky-400 ring-2 ring-sky-400/50 bg-slate-700/80' : 'border-slate-600 bg-slate-800/80'}
                    border-2 backdrop-blur-sm shadow-lg
                    ${isLargeView ? 'flex items-start justify-start p-3' : 'flex items-center justify-center'}
                `}
                onMouseDown={handleMouseDown}
                style={{ opacity }}
            >
                <div 
                    className={`text-slate-100 font-bold pointer-events-none select-none drop-shadow-md truncate transition-all duration-500
                        ${isLargeView ? 'w-auto max-w-[80%]' : 'w-full text-center px-2'}
                    `}
                    style={{ 
                        fontSize: `${fontSize}px`, 
                        opacity: isLabelVisible ? 1 : 0,
                        lineHeight: 1.2
                    }}
                >
                    {node.name}
                </div>
            </div>

            {/* Children Layer */}
            {showChildren && node.children && node.children.length > 0 && (
                <div 
                    className="absolute inset-0 transition-opacity duration-500"
                    style={{ opacity: childrenOpacity }}
                >
                    {node.children.map(child => (
                        <MapNode 
                            key={child.id}
                            node={child}
                            parentProjectedSize={myProjectedSize}
                            onNodeClick={onNodeClick}
                            onNodeDoubleClick={onNodeDoubleClick}
                            onNodeContextMenu={onNodeContextMenu}
                            onNodeDragEnd={onNodeDragEnd}
                            depth={depth + 1}
                            globalScale={globalScale}
                            visibleLabelIds={visibleLabelIds}
                            isSelected={isSelected && isSelected(child.id)}
                        />
                    ))}
                </div>
            )}
        </div>
    );
};

export const WorldMap = ({ novelId, className }) => {
    // --- State ---
    const [world, setWorld] = useState(null);
    const [rawNodes, setRawNodes] = useState([]);
    const [treeData, setTreeData] = useState({ tree: [], nodeMap: {} });
    
    // View State
    const [currentViewNodeId, setCurrentViewNodeId] = useState(null);

    // Zoom Engine
    const [transform, setTransform] = useState({ x: 0, y: 0, k: 1 });
    const [zoomSensitivity, setZoomSensitivity] = useState(ZOOM_SENSITIVITY);
    const containerRef = useRef(null);
    const [isDragging, setIsDragging] = useState(false);
    const [lastMouse, setLastMouse] = useState({ x: 0, y: 0 });
    
    // Interaction
    const [focusedNodeId, setFocusedNodeId] = useState(null);
    const [selectedNodeId, setSelectedNodeId] = useState(null); // Selection for Tooltip
    const [contextMenu, setContextMenu] = useState(null); // { x, y, parentId, node? }
    
    // Label Collision
    const [visibleLabelIds, setVisibleLabelIds] = useState(new Set());

    // Modals
    const [isNodeModalOpen, setIsNodeModalOpen] = useState(false);
    const [isCreateWorldModalOpen, setIsCreateWorldModalOpen] = useState(false);
    const [editingNode, setEditingNode] = useState(null);
    const [formData, setFormData] = useState({ name: '', description: '', width: 25 });
    const [worldFormData, setWorldFormData] = useState({ name: '', description: '' });
    const [deleteConfirm, setDeleteConfirm] = useState(null);

    // --- Data Fetching ---
    useEffect(() => {
        if (novelId) fetchWorld();
        fetchZoomConfig();
    }, [novelId]);

    const fetchZoomConfig = async () => {
        try {
            const res = await systemApi.getConfig('map_zoom_sensitivity');
            if (res.data && res.data.value) {
                setZoomSensitivity(parseFloat(res.data.value) * 0.001);
            }
        } catch (e) { console.error(e); }
    };

    const fetchWorld = async () => {
        try {
            const response = await worldApi.getAllByNovel(novelId);
            if (response.data && response.data.length > 0) {
                const w = response.data[0];
                setWorld(w);
                setRawNodes(w.nodes || []);
            } else {
                setWorld(null);
            }
        } catch (error) { console.error('Failed to fetch world:', error); }
    };

    useEffect(() => {
        setTreeData(buildTree(rawNodes));
    }, [rawNodes]);

    const nodesToRender = useMemo(() => {
        if (!currentViewNodeId) return treeData.tree;
        const node = treeData.nodeMap[currentViewNodeId];
        return node ? node.children : [];
    }, [currentViewNodeId, treeData]);
    
    // --- Collision Detection ---
    useEffect(() => {
        const visible = calculateVisibleLabels(nodesToRender, transform);
        setVisibleLabelIds(visible);
    }, [nodesToRender, transform]);

    // --- Transition Logic ---
    useEffect(() => {
        // Drill Down
        if (focusedNodeId) {
             const target = treeData.nodeMap[focusedNodeId];
             if (target) {
                 const widthPct = target.width || 25;
                 // Calculate projected width of the node
                 // Parent (Root) is 1000px base.
                 const projectedWidth = 1000 * transform.k * (widthPct / 100);
                 const viewportWidth = containerRef.current?.clientWidth || 800;
                 
                 // If node takes up significant portion of screen (e.g. > 70%), drill down
                 // Also ensure we have zoomed in somewhat (k > 1.5) to avoid instant drill on large nodes
                 if (projectedWidth > viewportWidth * 0.7 && transform.k > 1.5) {
                     if (focusedNodeId !== currentViewNodeId) {
                         setCurrentViewNodeId(focusedNodeId);
                         setTransform({ x: 0, y: 0, k: 1 });
                         setFocusedNodeId(null);
                     }
                 }
             }
        }
        
        // Pop Up
        if (transform.k < POP_THRESHOLD && currentViewNodeId) {
            const currentNode = treeData.nodeMap[currentViewNodeId];
            if (currentNode) {
                const parentId = currentNode.parent_id;
                setCurrentViewNodeId(parentId);
                
                const targetScale = 2.5; 
                const nodeWorldX = 1000 * (currentNode.x / 100);
                const nodeWorldY = 1000 * (currentNode.y / 100);
                
                const viewportW = containerRef.current?.clientWidth || 800;
                const viewportH = containerRef.current?.clientHeight || 600;
                
                const newX = (viewportW / 2) - (nodeWorldX * targetScale);
                const newY = (viewportH / 2) - (nodeWorldY * targetScale);
                
                setTransform({ x: newX, y: newY, k: targetScale });
                setFocusedNodeId(currentNode.id); 
            }
        }
    }, [transform.k, focusedNodeId, currentViewNodeId, treeData]);

    // --- Zoom Engine ---

    useEffect(() => {
        const handleWheel = (e) => {
            e.preventDefault();
            e.stopPropagation();
            if (!containerRef.current) return;
            const rect = containerRef.current.getBoundingClientRect();
            const mouseX = e.clientX - rect.left;
            const mouseY = e.clientY - rect.top;

            const worldX = (mouseX - transform.x) / transform.k;
            const worldY = (mouseY - transform.y) / transform.k;

            const delta = -e.deltaY * zoomSensitivity;
            const newScale = Math.min(MAX_SCALE, Math.max(MIN_SCALE, transform.k * (1 + delta)));

            const newX = mouseX - worldX * newScale;
            const newY = mouseY - worldY * newScale;

            setTransform({ x: newX, y: newY, k: newScale });
        };

        const el = containerRef.current;
        if (el) el.addEventListener('wheel', handleWheel, { passive: false });
        return () => { if (el) el.removeEventListener('wheel', handleWheel); };
    }, [transform, zoomSensitivity]);

    const handleMouseDown = (e) => {
        if (e.button === 0) {
            setIsDragging(true);
            setLastMouse({ x: e.clientX, y: e.clientY });
        }
    };

    const handleMouseMove = (e) => {
        if (isDragging) {
            const dx = e.clientX - lastMouse.x;
            const dy = e.clientY - lastMouse.y;
            setTransform(prev => ({ ...prev, x: prev.x + dx, y: prev.y + dy }));
            setLastMouse({ x: e.clientX, y: e.clientY });
        }
    };

    const handleMouseUp = () => {
        setIsDragging(false);
    };
    
    const handleDoubleClick = (e) => {
        const rect = containerRef.current.getBoundingClientRect();
        const mouseX = e.clientX - rect.left;
        const mouseY = e.clientY - rect.top;
        
        const worldX = (mouseX - transform.x) / transform.k;
        const worldY = (mouseY - transform.y) / transform.k;
        const newScale = Math.min(MAX_SCALE, transform.k * 2);
        const newX = mouseX - worldX * newScale;
        const newY = mouseY - worldY * newScale;
        
        setTransform({ x: newX, y: newY, k: newScale });
    };

    // --- Node Logic ---

    const zoomToNode = (node) => {
        if (!containerRef.current) return;
        
        // 1. Build Path
        const path = [];
        let curr = node;
        
        while (curr) {
            path.unshift(curr);
            if (curr.parent_id && curr.parent_id !== currentViewNodeId) {
                curr = treeData.nodeMap[curr.parent_id];
            } else {
                curr = null;
            }
        }

        // 2. Calculate Absolute Position & Size
        // Root context (relative to current view)
        let absX = 500; // Center of world (1000px)
        let absY = 500;
        let absSize = 1000;

        for (const n of path) {
            // AbsX = ParentCenter + ParentSize * (NodePct - 0.5)
            // Note: n.x/n.y are the coordinates of 'n' inside its parent.
            absX = absX + absSize * (n.x / 100 - 0.5);
            absY = absY + absSize * (n.y / 100 - 0.5);
            
            // The container size for the NEXT level
            const nodeWidth = n.width || 25;
            absSize = absSize * (nodeWidth / 100);
        }

        // 3. Calculate Transform
        const rect = containerRef.current.getBoundingClientRect();
        const viewportMin = Math.min(rect.width, rect.height);
        
        // Target visual size on screen (e.g. 80% of viewport for better visibility/drill probability)
        const targetScreenSize = Math.max(200, viewportMin * 0.85); 
        
        // Scale = TargetScreen / AbsSize (the size of the node's container)
        let newScale = targetScreenSize / absSize;
        
        // Ensure we zoom enough to trigger drill-down if the user wants to enter, 
        // but don't force it if it makes the node ridiculously huge.
        // However, user asked to "ensure it zooms enough". 
        // Let's cap the minimum zoom we apply to be at least a bit closer.
        // But respecting MAX_SCALE.
        newScale = Math.min(MAX_SCALE, Math.max(MIN_SCALE, newScale));

        // Center on screen
        // ScreenCenter = TransformX + AbsX * Scale
        const newX = (rect.width / 2) - (absX * newScale);
        const newY = (rect.height / 2) - (absY * newScale);

        setTransform({ x: newX, y: newY, k: newScale });
        setFocusedNodeId(node.id);
    };

    const handleNodeDragEnd = async (nodeId, newX, newY, isFinal) => {
        setRawNodes(prev => prev.map(n => n.id === nodeId ? { ...n, x: newX, y: newY } : n));
        if (isFinal) {
            try {
                const original = rawNodes.find(n => n.id === nodeId);
                if (original) {
                    await worldApi.updateNode(nodeId, {
                        ...original,
                        x: newX,
                        y: newY
                    });
                }
            } catch (error) { console.error('Update failed', error); }
        }
    };

    // --- Context Menu ---

    const handleBackgroundContextMenu = (e) => {
        e.preventDefault();
        setContextMenu({
            x: e.clientX,
            y: e.clientY,
            parentId: currentViewNodeId
        });
    };
    
    const handleNodeContextMenu = (e, node) => {
        e.preventDefault();
        setContextMenu({
            x: e.clientX,
            y: e.clientY,
            parentId: node.parent_id,
            node: node
        });
        // Also select it on right click
        setSelectedNodeId(node.id);
    };

    const handleAddNode = (parentId) => {
        setFormData({ name: '', description: '', width: 25 });
        setEditingNode(null);
        setFocusedNodeId(parentId);
        setIsNodeModalOpen(true);
    };

    const handleDeleteNode = async (node) => {
        try {
            await worldApi.deleteNode(node.id);
            setRawNodes(prev => prev.filter(n => n.id !== node.id));
        } catch (e) { console.error(e); }
    };

    // --- HUD ---

    const getBreadcrumbs = () => {
        const path = [];
        let curr = treeData.nodeMap[currentViewNodeId];
        while (curr) {
            path.unshift(curr);
            curr = treeData.nodeMap[curr.parent_id];
        }
        
        return [{ id: null, name: world?.name || 'World' }, ...path];
    };

    // --- Render ---

    if (!world) {
        return (
             <div className={`w-full relative border rounded-lg bg-slate-900 flex flex-col items-center justify-center ${className || 'h-[600px]'}`}>
                <div className="text-center p-8">
                    <MapIcon className="w-12 h-12 text-slate-600 mx-auto mb-4" />
                    <h3 className="text-xl font-bold text-slate-300 mb-2">暂无世界地图</h3>
                    <button
                        onClick={() => setIsCreateWorldModalOpen(true)}
                        className="px-6 py-3 bg-indigo-600 text-white font-medium rounded-lg hover:bg-indigo-700 transition-colors flex items-center gap-2 mx-auto"
                    >
                        <Plus className="w-5 h-5" /> 创建地图
                    </button>
                </div>
                 <Modal isOpen={isCreateWorldModalOpen} onClose={() => setIsCreateWorldModalOpen(false)} title="创建世界地图">
                    <form onSubmit={async (e) => {
                        e.preventDefault();
                        const res = await worldApi.create({ novel_id: novelId, ...worldFormData });
                        setWorld(res.data);
                        setRawNodes([]);
                        setIsCreateWorldModalOpen(false);
                    }} className="space-y-4">
                        <div>
                            <label className="block text-sm font-medium text-gray-700">名称</label>
                            <input className="w-full border p-2 rounded" value={worldFormData.name} onChange={e => setWorldFormData({...worldFormData, name: e.target.value})} required />
                        </div>
                        <button type="submit" className="bg-indigo-600 text-white px-4 py-2 rounded w-full">创建</button>
                    </form>
                </Modal>
            </div>
        );
    }

    const contextMenuItems = contextMenu ? [
        ...(contextMenu.node ? [
            {
                label: '进入层级',
                icon: LogIn,
                onClick: () => {
                    setCurrentViewNodeId(contextMenu.node.id);
                    setTransform({ x: 0, y: 0, k: 1 });
                    setFocusedNodeId(null);
                }
            },
            { 
                label: '编辑', 
                icon: Edit2, 
                onClick: () => {
                    setEditingNode(contextMenu.node);
                    setFormData({ 
                        name: contextMenu.node.name, 
                        description: contextMenu.node.description,
                        width: contextMenu.node.width || 25
                    });
                    setIsNodeModalOpen(true);
                }
            },
            {
                label: '添加子地点',
                icon: Plus,
                onClick: () => handleAddNode(contextMenu.node.id)
            },
            {
                label: '删除',
                icon: Trash2,
                className: 'text-red-400 hover:bg-red-900/20',
                onClick: () => setDeleteConfirm(contextMenu.node)
            }
        ] : [
            {
                label: currentViewNodeId ? '添加地点' : '添加地点 (根节点)',
                icon: Plus,
                onClick: () => handleAddNode(currentViewNodeId)
            }
        ])
    ] : [];

    return (
        <div className={`w-full h-[600px] relative border border-slate-700 rounded-lg bg-slate-900 overflow-hidden select-none ${className}`} >
            
            <div 
                ref={containerRef}
                className={`w-full h-full relative overflow-hidden ${isDragging ? 'cursor-grabbing' : 'cursor-grab'}`}
                onMouseDown={handleMouseDown}
                onMouseMove={handleMouseMove}
                onMouseUp={handleMouseUp}
                onMouseLeave={handleMouseUp}
                onDoubleClick={handleDoubleClick}
                onContextMenu={handleBackgroundContextMenu}
            >
                <div 
                    style={{ 
                        transform: `translate(${transform.x}px, ${transform.y}px) scale(${transform.k})`,
                        transformOrigin: '0 0',
                        width: '1000px',
                        height: '1000px',
                        position: 'absolute',
                    }}
                >
                    <svg width="100%" height="100%" viewBox="0 0 1000 1000" className="absolute inset-0 pointer-events-none">
                        <defs>
                            <pattern id="grid" width="100" height="100" patternUnits="userSpaceOnUse">
                                <path d="M 100 0 L 0 0 0 100" fill="none" stroke="#334155" strokeWidth="1" opacity="0.5"/>
                            </pattern>
                        </defs>
                        <rect width="100%" height="100%" fill="url(#grid)" />
                        <StarBackground />
                        <circle cx="500" cy="500" r="450" fill="none" stroke="#6366f1" strokeWidth="2" opacity="0.1" />
                    </svg>

                    {nodesToRender.map(node => (
                        <MapNode 
                            key={node.id} 
                            node={node} 
                            parentProjectedSize={1000 * transform.k}
                            onNodeClick={(n) => {
                                setSelectedNodeId(n.id);
                            }}
                            onNodeDoubleClick={(n) => {
                                zoomToNode(n);
                                setSelectedNodeId(n.id);
                            }}
                            onNodeContextMenu={handleNodeContextMenu}
                            onNodeDragEnd={handleNodeDragEnd}
                            globalScale={transform.k}
                            visibleLabelIds={visibleLabelIds}
                            isSelected={(id) => id === selectedNodeId}
                        />
                    ))}
                </div>
            </div>
            
            {/* Tooltip for Selected Node */}
            {selectedNodeId && (() => {
                const node = treeData.nodeMap[selectedNodeId];
                if (!node) return null;
                return (
                    <div className="absolute top-4 right-4 z-30 max-w-xs">
                         <div className="bg-slate-800/90 backdrop-blur-md border border-slate-600 rounded-xl p-4 shadow-2xl">
                            <div className="flex justify-between items-start mb-2">
                                <h4 className="text-lg font-bold text-slate-100">{node.name}</h4>
                                <button 
                                    onClick={() => setSelectedNodeId(null)}
                                    className="text-slate-500 hover:text-slate-300"
                                >
                                    <X className="w-4 h-4" />
                                </button>
                            </div>
                            {node.description && (
                                <p className="text-sm text-slate-300 leading-relaxed mb-3">
                                    {node.description}
                                </p>
                            )}
                            <div className="flex gap-2">
                                <button 
                                    onClick={() => zoomToNode(node)}
                                    className="flex-1 bg-sky-600 hover:bg-sky-500 text-white text-xs py-1.5 rounded transition-colors flex items-center justify-center gap-1"
                                >
                                    <ZoomIn className="w-3 h-3" /> 聚焦
                                </button>
                                <button 
                                    onClick={() => {
                                        setCurrentViewNodeId(node.id);
                                        setTransform({x:0, y:0, k:1});
                                    }}
                                    className="flex-1 bg-slate-700 hover:bg-slate-600 text-slate-200 text-xs py-1.5 rounded transition-colors flex items-center justify-center gap-1"
                                >
                                    <LogIn className="w-3 h-3" /> 进入
                                </button>
                            </div>
                         </div>
                    </div>
                );
            })()}

            <div className="absolute top-4 left-4 z-20 flex flex-col gap-2">
                 <div className="flex items-center flex-wrap gap-1 bg-slate-800/90 backdrop-blur-sm px-3 py-2 rounded-lg shadow-lg border border-slate-700">
                    {getBreadcrumbs().map((crumb, idx, arr) => (
                        <React.Fragment key={crumb.id || 'root'}>
                            <button 
                                onClick={() => {
                                    setCurrentViewNodeId(crumb.id);
                                    setTransform({x:0, y:0, k:1});
                                    setFocusedNodeId(null);
                                }}
                                className={`text-sm font-medium hover:text-sky-400 ${idx === arr.length-1 ? 'text-slate-200' : 'text-slate-400'}`}
                            >
                                {crumb.name}
                            </button>
                            {idx < arr.length - 1 && <ChevronRight className="w-4 h-4 text-slate-600" />}
                        </React.Fragment>
                    ))}
                 </div>
                 <div className="text-xs text-slate-500 bg-slate-800/50 px-2 py-1 rounded w-fit">
                    左键选择 • 双击聚焦 • 右键菜单 • 滚轮缩放
                 </div>
            </div>

            <div className="absolute bottom-4 left-4 z-20">
                <div className="bg-slate-800/90 backdrop-blur-sm px-3 py-2 rounded-lg shadow-lg border border-slate-700 text-xs text-slate-400">
                    Zoom: {transform.k.toFixed(2)}x
                </div>
            </div>
            
            <div className="absolute bottom-4 right-4 z-20">
                <div className="w-32 h-32 bg-slate-800/80 border border-slate-600 rounded-lg relative overflow-hidden opacity-80 hover:opacity-100 transition-opacity">
                    <div className="absolute inset-0 flex items-center justify-center text-slate-600 text-[10px]">
                        MINI MAP
                    </div>
                    {rawNodes.map(n => (
                         n.parent_id === null && (
                             <div 
                                key={n.id} 
                                className="absolute w-1 h-1 bg-sky-400 rounded-full"
                                style={{ left: `${n.x}%`, top: `${n.y}%` }}
                             />
                         )
                    ))}
                </div>
            </div>

            {contextMenu && (
                <ContextMenu 
                    x={contextMenu.x} 
                    y={contextMenu.y} 
                    onClose={() => setContextMenu(null)}
                    items={contextMenuItems}
                />
            )}

            <Modal
                isOpen={isNodeModalOpen}
                onClose={() => setIsNodeModalOpen(false)}
                title={editingNode ? "编辑地点" : "添加地点"}
            >
                <form onSubmit={async (e) => {
                    e.preventDefault();
                    try {
                        if (editingNode) {
                            const res = await worldApi.updateNode(editingNode.id, {
                                ...formData,
                                height: formData.width, // Sync height with width for 1:1 ratio
                                x: editingNode.x,
                                y: editingNode.y
                            });
                            setRawNodes(rawNodes.map(n => n.id === editingNode.id ? res.data : n));
                        } else {
                            const parentId = focusedNodeId; 
                            const res = await worldApi.createNode({
                                map_id: world.id,
                                ...formData,
                                height: formData.width, // Sync height with width
                                x: 50,
                                y: 50,
                                parent_id: parentId
                            });
                            setRawNodes([...rawNodes, res.data]);
                        }
                        setIsNodeModalOpen(false);
                    } catch(e) { console.error(e); }
                }} className="space-y-4">
                    <div>
                        <label className="block text-sm font-medium text-gray-700">名称</label>
                        <input className="w-full border p-2 rounded" value={formData.name} onChange={e => setFormData({...formData, name: e.target.value})} required autoFocus />
                    </div>
                    
                    <div>
                        <label className="block text-sm font-medium text-gray-700">大小 ({formData.width}%)</label>
                        <input 
                            type="range" 
                            min="10" 
                            max="100" 
                            step="5"
                            className="w-full"
                            value={formData.width} 
                            onChange={e => setFormData({...formData, width: Number(e.target.value)})} 
                        />
                        <p className="text-xs text-gray-500">相对于父级容器的大小比例</p>
                    </div>

                    <div>
                        <label className="block text-sm font-medium text-gray-700">描述</label>
                        <textarea className="w-full border p-2 rounded" value={formData.description} onChange={e => setFormData({...formData, description: e.target.value})} rows={3} />
                    </div>
                    <div className="flex justify-end gap-2">
                        <button type="button" onClick={() => setIsNodeModalOpen(false)} className="px-4 py-2 text-gray-600">取消</button>
                        <button type="submit" className="px-4 py-2 bg-indigo-600 text-white rounded">保存</button>
                    </div>
                </form>
            </Modal>

            <ConfirmModal
                isOpen={!!deleteConfirm}
                onClose={() => setDeleteConfirm(null)}
                onConfirm={() => {
                    handleDeleteNode(deleteConfirm);
                    setDeleteConfirm(null);
                }}
                title="删除地点"
                message={`确定要删除 "${deleteConfirm?.name}" 及其所有子地点吗？此操作不可撤销。`}
            />
        </div>
    );
};
