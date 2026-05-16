import React, { memo, useCallback, useRef, useEffect } from 'react';
import { Handle, Position, useUpdateNodeInternals } from 'reactflow';
import useMindMapStore from '../../../stores/mindMapStore';
import { Book, FileText, StickyNote, Flag, Hash, User, Zap } from 'lucide-react';

const NodeContent = ({ type, label, onChange, textareaRef, onResize }) => {
    // Auto-resize textarea logic
    const handleInput = (e) => {
        e.target.style.height = 'auto';
        e.target.style.height = e.target.scrollHeight + 'px';
        // 触发节点尺寸更新
        if (onResize) {
            onResize();
        }
    };

    const commonInputClass = "nodrag w-full bg-transparent border-none resize-none focus:outline-none font-medium leading-tight text-left min-w-0";

    switch (type) {
        case 'root':
            return (
                <div className="flex flex-col items-center justify-center p-3">
                    <Book className="w-6 h-6 mb-2 text-indigo-700" />
                    <textarea
                        ref={textareaRef}
                        value={label}
                        onChange={onChange}
                        onInput={handleInput}
                        className={`${commonInputClass} text-lg font-bold text-gray-900 text-center`}
                        placeholder="小说标题"
                    />
                </div>
            );
        case 'chapter':
            return (
                <div className="flex items-start p-2">
                    <div className="mr-2 bg-indigo-100 p-1 rounded flex-shrink-0 mt-0.5">
                        <Hash className="w-4 h-4 text-indigo-600" />
                    </div>
                    <textarea
                        ref={textareaRef}
                        value={label}
                        onChange={onChange}
                        onInput={handleInput}
                        className={`${commonInputClass} text-base text-gray-800`}
                        placeholder="章节名称"
                    />
                </div>
            );
        case 'scene':
            return (
                <div className="flex items-start p-2">
                     <div className="mr-2 bg-green-100 p-1 rounded flex-shrink-0 mt-0.5">
                        <Flag className="w-4 h-4 text-green-600" />
                    </div>
                    <textarea
                        ref={textareaRef}
                        value={label}
                        onChange={onChange}
                        onInput={handleInput}
                        className={`${commonInputClass} text-sm text-gray-700`}
                        placeholder="场景描述"
                    />
                </div>
            );
        case 'character':
            return (
                <div className="flex flex-col items-center p-2">
                     <div className="mb-1 bg-blue-100 p-1.5 rounded-full flex-shrink-0">
                        <User className="w-4 h-4 text-blue-600" />
                    </div>
                    <textarea
                        ref={textareaRef}
                        value={label}
                        onChange={onChange}
                        onInput={handleInput}
                        className={`${commonInputClass} text-sm text-gray-800 font-bold text-center`}
                        placeholder="角色名"
                    />
                </div>
            );
        case 'event':
            return (
                <div className="flex items-start p-2">
                     <div className="mr-2 bg-red-100 p-1 rounded-full flex-shrink-0 mt-0.5">
                        <Zap className="w-4 h-4 text-red-600" />
                    </div>
                    <textarea
                        ref={textareaRef}
                        value={label}
                        onChange={onChange}
                        onInput={handleInput}
                        className={`${commonInputClass} text-sm text-gray-800`}
                        placeholder="关键事件"
                    />
                </div>
            );
        case 'note':
            return (
                 <div className="flex flex-col p-2">
                    <div className="flex items-center mb-1 flex-shrink-0">
                         <StickyNote className="w-3 h-3 text-yellow-600 mr-1" />
                         <span className="text-xs text-yellow-600 font-bold">笔记</span>
                    </div>
                    <textarea
                        ref={textareaRef}
                        value={label}
                        onChange={onChange}
                        onInput={handleInput}
                        className={`${commonInputClass} text-sm text-gray-600 italic`}
                        placeholder="添加备注..."
                    />
                </div>
            );
        default: // section or custom
             return (
                <div className="flex items-start p-2">
                     <div className="mr-2 bg-gray-100 p-1 rounded flex-shrink-0 mt-0.5">
                        <FileText className="w-4 h-4 text-gray-600" />
                    </div>
                    <textarea
                        ref={textareaRef}
                        value={label}
                        onChange={onChange}
                        onInput={handleInput}
                        className={`${commonInputClass} text-sm text-gray-800`}
                        placeholder="内容..."
                    />
                </div>
            );
    }
}

const GenericNode = ({ id, data, isConnectable, type }) => {
  const updateNodeData = useMindMapStore((state) => state.updateNodeData);
  const updateNodeInternals = useUpdateNodeInternals();
  const textareaRef = useRef(null);

  // 创建一个 ref，在内容变化时触发节点内部更新
  const triggerUpdate = useCallback(() => {
    updateNodeInternals();
  }, [updateNodeInternals]);

  const onChange = useCallback((evt) => {
    updateNodeData(id, { label: evt.target.value });
  }, [id, updateNodeData]);

  // 初始化时更新节点尺寸
  useEffect(() => {
    // 等待 DOM 渲染完成后调整 textarea 高度
    const timer = setTimeout(() => {
      if (textareaRef.current) {
        textareaRef.current.style.height = 'auto';
        textareaRef.current.style.height = textareaRef.current.scrollHeight + 'px';
      }
      updateNodeInternals();
    }, 0);
    return () => clearTimeout(timer);
  }, [data.label, updateNodeInternals]); // 添加 label 依赖，当内容变化时也触发

  // Determine base styles based on type
  let baseStyle = "relative group transition-all duration-200 shadow-sm hover:shadow-md inline-block";
  let contentStyle = "bg-white border border-gray-200 rounded-md overflow-hidden inline-block";

  if (type === 'root') {
      contentStyle = "bg-indigo-50 border-2 border-indigo-200 rounded-lg min-w-[200px] max-w-[600px] p-3";
  } else if (type === 'chapter') {
      contentStyle = "bg-white border-l-4 border-indigo-500 rounded min-w-[180px] max-w-[500px] p-2";
  } else if (type === 'scene') {
      contentStyle = "bg-white border border-gray-200 rounded-full px-2 min-w-[160px] max-w-[450px] p-2";
  } else if (type === 'character') {
      contentStyle = "bg-blue-50 border border-blue-200 rounded-xl min-w-[120px] max-w-[400px] p-2";
  } else if (type === 'event') {
      contentStyle = "bg-red-50 border border-red-200 rounded-lg min-w-[160px] max-w-[450px] p-2 transform rotate-1 hover:rotate-0 transition-transform";
  } else if (type === 'note') {
      contentStyle = "bg-yellow-50 border border-yellow-200 rounded-br-xl min-w-[150px] max-w-[500px] p-2";
  } else {
      contentStyle = "bg-white border border-gray-200 rounded-md min-w-[180px] max-w-[500px] p-2";
  }

  // Allow style overrides from props
  const finalStyle = {
      ...data.style,
  };

  return (
    <div className={baseStyle}>
      <Handle type="source" position={Position.Top} id="top" isConnectable={isConnectable} className="w-2 h-2 !bg-indigo-400 opacity-0 group-hover:opacity-100 transition-opacity" />
      <Handle type="source" position={Position.Right} id="right" isConnectable={isConnectable} className="w-2 h-2 !bg-indigo-400 opacity-0 group-hover:opacity-100 transition-opacity" />
      <Handle type="source" position={Position.Bottom} id="bottom" isConnectable={isConnectable} className="w-2 h-2 !bg-indigo-400 opacity-0 group-hover:opacity-100 transition-opacity" />
      <Handle type="source" position={Position.Left} id="left" isConnectable={isConnectable} className="w-2 h-2 !bg-indigo-400 opacity-0 group-hover:opacity-100 transition-opacity" />

      <div className={contentStyle} style={finalStyle}>
        <NodeContent
          type={type}
          label={data.label}
          onChange={onChange}
          textareaRef={textareaRef}
          onResize={triggerUpdate}
        />
      </div>
    </div>
  );
};

export default memo(GenericNode);
