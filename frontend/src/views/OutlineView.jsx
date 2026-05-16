import React, { useState, useEffect, useRef, useCallback } from 'react';
import MindMapEditor from '../components/MindMap/MindMapEditor';
import useMindMapStore from '../stores/mindMapStore';
import { novelApi } from '../lib/api';
import { useToast } from '../components/Toast';
import { ChevronDown, Trash2 } from 'lucide-react';
import { ConfirmModal } from '../components/ConfirmModal';

export const OutlineView = ({ novels, selectedNovel, setSelectedNovel, fetchNovels }) => {
    const [showDeleteModal, setShowDeleteModal] = useState(false);
    const [isDeleting, setIsDeleting] = useState(false);
    const [isSaving, setIsSaving] = useState(false);
    const { addToast } = useToast();
    
    const { 
        nodes, edges, structure, text,
        setNodes, setEdges, setStructure, setText 
    } = useMindMapStore();
    
    const loadedNovelIdRef = useRef(null);

    // Fetch data when selectedNovel changes
    useEffect(() => {
        const fetchNovelData = async (novelId) => {
            try {
                const response = await novelApi.get(novelId);
                const fetchedNovel = response.data;
                const outline = fetchedNovel.outline || {};

                // Load Nodes & Edges
                if (outline.nodes && outline.nodes.length > 0) {
                     const loadedNodes = outline.nodes.map(n => ({
                         ...n,
                         type: n.type || (n.id === 'root' ? 'root' : 'section'),
                         position: n.position || { x: 0, y: 0 }
                     }));
                     const loadedEdges = (outline.edges || []).map(e => ({
                         ...e,
                         type: e.type || 'default',
                         animated: true
                     }));
                     setNodes(loadedNodes);
                     setEdges(loadedEdges);
                } else {
                    // Default root node if empty
                    setNodes([{
                        id: 'root',
                        type: 'root',
                        data: { label: fetchedNovel.title, type: 'root' },
                        position: { x: 0, y: 0 }
                    }]);
                    setEdges([]);
                }
                
                // Load Structure & Text
                setStructure(outline.structure || {});
                setText(outline.text || '');

            } catch (error) {
                console.error("Failed to fetch novel details:", error);
                addToast('加载大纲失败', 'error');
            }
        };

        if (selectedNovel && selectedNovel.id !== loadedNovelIdRef.current) {
            loadedNovelIdRef.current = selectedNovel.id;
            fetchNovelData(selectedNovel.id);
        }
    }, [selectedNovel, setNodes, setEdges, setStructure, setText, addToast]);

    // Save Logic
    const handleSave = useCallback(async (isManual = false) => {
        if (!selectedNovel) return;
        setIsSaving(true);
        try {
            const outlineData = { 
                nodes, 
                edges, 
                structure: structure || {}, 
                text: text || '' 
            };
            
            await novelApi.updateOutline(selectedNovel.id, outlineData);

            // Update parent state to reflect changes immediately
            if (setSelectedNovel) {
                setSelectedNovel({ ...selectedNovel, outline: outlineData });
            }

            if (isManual) {
                addToast('大纲保存成功', 'success');
            }
        } catch (error) {
            console.error(error);
            if (isManual) {
                addToast('大纲保存失败', 'error');
            }
        } finally {
            setIsSaving(false);
        }
    }, [selectedNovel, nodes, edges, structure, text, setSelectedNovel, addToast]);

    // Auto-save logic (Debounced)
    useEffect(() => {
        if (!selectedNovel) return;
        
        // Check if data is loaded to avoid overwriting with empty state initially
        // Ideally we check against loadedNovelIdRef but that's a ref.
        // We can check if nodes are empty but user might delete all nodes.
        // The safe guard is that we fetched data first.
        
        const timeoutId = setTimeout(() => {
            // Only save if we have some data or at least loaded properly
            if (loadedNovelIdRef.current === selectedNovel.id) {
                 handleSave(false);
            }
        }, 1000);

        return () => clearTimeout(timeoutId);
    }, [nodes, edges, structure, text, handleSave, selectedNovel]);

    const handleDeleteOutline = async () => {
        if (!selectedNovel) return;
        setIsDeleting(true);
        try {
            await novelApi.updateOutline(selectedNovel.id, { nodes: [], edges: [], text: '', structure: {} });
            
            // Clear store
            setNodes([]);
            setEdges([]);
            setStructure({});
            setText('');
            
            // Update local state
            if (setSelectedNovel) {
                setSelectedNovel({ ...selectedNovel, outline: null });
            }
            // Refresh list
            if (fetchNovels) {
                fetchNovels();
            }
            addToast('大纲删除成功', 'success');
        } catch (error) {
            console.error('Failed to delete outline:', error);
            addToast('大纲删除失败', 'error');
        } finally {
            setIsDeleting(false);
            setShowDeleteModal(false);
        }
    };

    const hasOutline = selectedNovel?.outline && (
        (selectedNovel.outline.nodes && selectedNovel.outline.nodes.length > 1) ||
        selectedNovel.outline.text || 
        (selectedNovel.outline.structure && Object.keys(selectedNovel.outline.structure).length > 0)
    );

    return (
        <div className="h-full flex flex-col">
            <div className="bg-white border-b border-gray-200 px-6 py-3 flex items-center justify-between">
                <div className="flex items-center gap-4">
                     <div className="relative">
                        <select
                            className="p-2 border border-gray-300 rounded appearance-none bg-white pr-8 focus:outline-none focus:ring-2 focus:ring-indigo-500 min-w-[200px]"
                            value={selectedNovel?.id || ''}
                            onChange={(e) => setSelectedNovel(novels.find(n => n.id === e.target.value))}
                        >
                            {novels.map(novel => (
                                <option key={novel.id} value={novel.id}>{novel.title}</option>
                            ))}
                            {novels.length === 0 && <option>无小说</option>}
                        </select>
                        <ChevronDown className="absolute right-2 top-3 w-4 h-4 text-gray-500 pointer-events-none" />
                    </div>
                    <h2 className="text-lg font-bold text-gray-800">小说大纲</h2>

                    {/* Saving Indicator */}
                    {isSaving && (
                        <span className="text-xs text-gray-400 ml-2 animate-pulse">保存中...</span>
                    )}
                </div>

                {/* Delete Button */}
                {hasOutline && (
                    <button
                        onClick={() => setShowDeleteModal(true)}
                        className="flex items-center gap-2 px-3 py-1.5 text-red-600 hover:bg-red-50 rounded-lg transition-colors text-sm"
                    >
                        <Trash2 className="w-4 h-4" />
                        删除大纲
                    </button>
                )}
            </div>
            <div className="flex-1 bg-gray-50">
                {selectedNovel ? (
                    <MindMapEditor onSave={() => handleSave(true)} isSaving={isSaving} />
                ) : (
                    <div className="flex items-center justify-center h-full text-gray-400">
                        请选择一部小说以编辑大纲
                    </div>
                )}
            </div>

            {/* Delete Confirmation Modal */}
            <ConfirmModal
                isOpen={showDeleteModal}
                onClose={() => setShowDeleteModal(false)}
                onConfirm={handleDeleteOutline}
                title="删除大纲"
                message="确定要删除当前小说的大纲吗？此操作无法撤销，所有大纲节点和内容将被清除。"
                isDangerous={true}
                confirmText={isDeleting ? "删除中..." : "删除"}
            />
        </div>
    );
};
