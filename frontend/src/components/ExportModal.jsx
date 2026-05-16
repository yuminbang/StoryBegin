import React, { useState } from 'react';
import { Download, FileText, Book, Layers } from 'lucide-react';
import { Modal } from './Modal';
import api from '../lib/api';
import { useToast } from './Toast';

export const ExportModal = ({ isOpen, onClose, novel, volumes }) => {
  const [exportType, setExportType] = useState('novel'); // novel, volume, chapter
  const [selectedVolumeIds, setSelectedVolumeIds] = useState([]);
  const [selectedChapterIds, setSelectedChapterIds] = useState([]);
  const [volumeFilterId, setVolumeFilterId] = useState(''); // For filtering chapters
  const { addToast } = useToast();

  const handleExport = async () => {
    try {
      let url = '';
      let filename = '';
      let params = {};
      let responseType = 'blob';

      if (exportType === 'novel') {
        if (!novel) return;
        url = `/novels/${novel.id}/export`;
        filename = `${novel.title}.zip`;
      } else if (exportType === 'volume') {
        if (selectedVolumeIds.length === 0) return;
        
        url = `/novels/volumes/export`;
        params = { ids: selectedVolumeIds };
        filename = 'selected_volumes.zip';
      } else if (exportType === 'chapter') {
        if (selectedChapterIds.length === 0) return;
        
        url = `/novels/chapters/export`;
        params = { ids: selectedChapterIds };
        
        if (selectedChapterIds.length === 1) {
            // Find chapter title
            let chapterTitle = 'chapter';
            volumes.forEach(v => {
                const ch = v.chapters?.find(c => c.id === selectedChapterIds[0]);
                if (ch) chapterTitle = ch.title;
            });
            filename = `${chapterTitle}.txt`;
        } else {
            filename = 'selected_chapters.txt';
        }
      }

      const response = await api.get(url, { 
          params: params,
          responseType: responseType,
          paramsSerializer: params => {
              // Custom serializer for array params if needed, but axios usually handles ids[]=value
              // Let's manually construct query string if standard one fails, but standard usually works with 'ids[]' or repeated 'ids'
              // FastAPI expects 'ids' to be repeated in query string for List[str]
              // Axios default might be ids[]=1&ids[]=2. FastAPI can handle this with alias="ids[]" or if configured.
              // Let's use URLSearchParams to be safe if simple object doesn't work.
              const searchParams = new URLSearchParams();
              if (params.ids) {
                  params.ids.forEach(id => searchParams.append('ids[]', id));
              }
              return searchParams.toString();
          }
      });
      
      // Create download link
      const blob = new Blob([response.data], { type: 'text/plain' });
      const downloadUrl = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = downloadUrl;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      
      addToast('导出成功', 'success');
      onClose();
    } catch (error) {
      console.error('Export failed:', error);
      addToast('导出失败', 'error');
    }
  };

  // Helper to toggle selection
  const toggleVolumeSelection = (id) => {
      setSelectedVolumeIds(prev => 
          prev.includes(id) ? prev.filter(i => i !== id) : [...prev, id]
      );
  };

  const toggleChapterSelection = (id) => {
      setSelectedChapterIds(prev => 
          prev.includes(id) ? prev.filter(i => i !== id) : [...prev, id]
      );
  };

  // Select all helpers
  const selectAllVolumes = () => {
      if (selectedVolumeIds.length === volumes.length) {
          setSelectedVolumeIds([]);
      } else {
          setSelectedVolumeIds(volumes.map(v => v.id));
      }
  };

  const getChapters = () => {
      if (volumeFilterId) {
          const vol = volumes.find(v => v.id === volumeFilterId);
          return vol ? vol.chapters : [];
      }
      return volumes.flatMap(v => v.chapters || []);
  };
  
  const currentChapters = getChapters();
  
  const selectAllChapters = () => {
      const currentIds = currentChapters.map(c => c.id);
      const allSelected = currentIds.every(id => selectedChapterIds.includes(id));
      
      if (allSelected) {
          // Deselect current visible chapters
          setSelectedChapterIds(prev => prev.filter(id => !currentIds.includes(id)));
      } else {
          // Select all current visible chapters
          // Merge unique
          const newIds = new Set([...selectedChapterIds, ...currentIds]);
          setSelectedChapterIds(Array.from(newIds));
      }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="导出小说">
      <div className="space-y-6">
        {/* Export Type Selection */}
        <div className="grid grid-cols-3 gap-4">
          <button
            onClick={() => setExportType('novel')}
            className={`flex flex-col items-center justify-center p-4 border rounded-lg transition-colors ${
              exportType === 'novel' ? 'border-indigo-600 bg-indigo-50 text-indigo-700' : 'border-gray-200 hover:bg-gray-50'
            }`}
          >
            <Book className="w-6 h-6 mb-2" />
            <span className="text-sm font-medium">整本导出</span>
          </button>
          <button
            onClick={() => setExportType('volume')}
            className={`flex flex-col items-center justify-center p-4 border rounded-lg transition-colors ${
              exportType === 'volume' ? 'border-indigo-600 bg-indigo-50 text-indigo-700' : 'border-gray-200 hover:bg-gray-50'
            }`}
          >
            <Layers className="w-6 h-6 mb-2" />
            <span className="text-sm font-medium">分卷导出</span>
          </button>
          <button
            onClick={() => setExportType('chapter')}
            className={`flex flex-col items-center justify-center p-4 border rounded-lg transition-colors ${
              exportType === 'chapter' ? 'border-indigo-600 bg-indigo-50 text-indigo-700' : 'border-gray-200 hover:bg-gray-50'
            }`}
          >
            <FileText className="w-6 h-6 mb-2" />
            <span className="text-sm font-medium">章节导出</span>
          </button>
        </div>

        {/* Dynamic Options based on Type */}
        {exportType === 'volume' && (
          <div>
            <div className="flex justify-between items-center mb-2">
                <label className="block text-sm font-medium text-gray-700">选择分卷 (可多选)</label>
                <button onClick={selectAllVolumes} className="text-xs text-indigo-600 hover:underline">
                    {selectedVolumeIds.length === volumes.length ? '取消全选' : '全选'}
                </button>
            </div>
            <div className="border border-gray-200 rounded-md max-h-60 overflow-y-auto p-2 space-y-2">
                {volumes.map(vol => (
                    <label key={vol.id} className="flex items-center gap-2 p-2 hover:bg-gray-50 rounded cursor-pointer">
                        <input 
                            type="checkbox"
                            checked={selectedVolumeIds.includes(vol.id)}
                            onChange={() => toggleVolumeSelection(vol.id)}
                            className="rounded text-indigo-600 focus:ring-indigo-500"
                        />
                        <span className="text-sm text-gray-700">{vol.title}</span>
                    </label>
                ))}
                {volumes.length === 0 && <div className="text-sm text-gray-500 p-2">暂无分卷</div>}
            </div>
          </div>
        )}

        {exportType === 'chapter' && (
          <div className="space-y-4">
             {/* Optional: Filter by volume first */}
             <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">筛选分卷 (可选)</label>
                <select
                  className="w-full p-2 border border-gray-300 rounded focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                  value={volumeFilterId}
                  onChange={(e) => setVolumeFilterId(e.target.value)}
                >
                  <option value="">所有分卷</option>
                  {volumes.map(vol => (
                    <option key={vol.id} value={vol.id}>{vol.title}</option>
                  ))}
                </select>
             </div>
             
             <div>
                <div className="flex justify-between items-center mb-2">
                    <label className="block text-sm font-medium text-gray-700">选择章节 (可多选)</label>
                    <button onClick={selectAllChapters} className="text-xs text-indigo-600 hover:underline">
                        全选当前
                    </button>
                </div>
                <div className="border border-gray-200 rounded-md max-h-60 overflow-y-auto p-2 space-y-2">
                    {currentChapters.map(ch => (
                        <label key={ch.id} className="flex items-center gap-2 p-2 hover:bg-gray-50 rounded cursor-pointer">
                            <input 
                                type="checkbox"
                                checked={selectedChapterIds.includes(ch.id)}
                                onChange={() => toggleChapterSelection(ch.id)}
                                className="rounded text-indigo-600 focus:ring-indigo-500"
                            />
                            <span className="text-sm text-gray-700">{ch.title}</span>
                        </label>
                    ))}
                    {currentChapters.length === 0 && <div className="text-sm text-gray-500 p-2">暂无章节</div>}
                </div>
                <div className="mt-2 text-xs text-gray-500">
                    已选: {selectedChapterIds.length} 章
                </div>
             </div>
          </div>
        )}

        {/* Action Buttons */}
        <div className="flex justify-end gap-3 pt-4 border-t border-gray-100">
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 rounded-md hover:bg-gray-200"
          >
            取消
          </button>
          <button
            onClick={handleExport}
            disabled={
                (exportType === 'volume' && selectedVolumeIds.length === 0) || 
                (exportType === 'chapter' && selectedChapterIds.length === 0)
            }
            className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-indigo-600 rounded-md hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Download className="w-4 h-4" />
            导出 ({exportType === 'novel' ? '全部' : exportType === 'volume' ? selectedVolumeIds.length : selectedChapterIds.length})
          </button>
        </div>
      </div>
    </Modal>
  );
};
