import React, { useState, useRef, useEffect } from 'react';
import { Edit2, Check, X } from 'lucide-react';

export const ChapterItem = ({ title, isVolume, indent, active, icon, actions, onEdit }) => {
  const [isEditing, setIsEditing] = useState(false);
  const [editTitle, setEditTitle] = useState(title);
  const inputRef = useRef(null);

  useEffect(() => {
    if (isEditing && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [isEditing]);

  const handleStartEdit = (e) => {
    e.stopPropagation();
    setEditTitle(title);
    setIsEditing(true);
  };

  const handleCancelEdit = (e) => {
    e?.stopPropagation();
    setIsEditing(false);
    setEditTitle(title);
  };

  const handleSaveEdit = (e) => {
    e?.stopPropagation();
    if (editTitle.trim() && onEdit) {
      onEdit(editTitle.trim());
    }
    setIsEditing(false);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') {
      handleSaveEdit(e);
    } else if (e.key === 'Escape') {
      handleCancelEdit(e);
    }
  };

  if (isEditing) {
    return (
      <div className={`px-3 py-2 rounded-lg flex items-center gap-2 ${indent ? 'pl-8' : ''} ${isVolume ? 'mt-2 mb-1' : ''}`}>
        <input
          ref={inputRef}
          type="text"
          value={editTitle}
          onChange={(e) => setEditTitle(e.target.value)}
          onKeyDown={handleKeyDown}
          className="flex-1 px-2 py-1 text-sm border border-brand-300 rounded focus:outline-none focus:ring-2 focus:ring-brand-500"
          onClick={(e) => e.stopPropagation()}
        />
        <button
          onClick={handleSaveEdit}
          className="p-1 text-green-600 hover:bg-green-50 rounded"
        >
          <Check className="w-4 h-4" />
        </button>
        <button
          onClick={handleCancelEdit}
          className="p-1 text-red-500 hover:bg-red-50 rounded"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
    );
  }

  return (
    <div className={`px-3 py-2 rounded-lg cursor-pointer flex items-center justify-between group transition-colors duration-200 ${
      active ? 'bg-brand-50 text-brand-700 font-medium' : 'hover:bg-literary-50 text-slate-700'
    } ${indent ? 'pl-8' : ''} ${isVolume ? 'font-serif font-bold text-slate-800 mt-2 mb-1' : 'text-sm'}`}>
      <div className="flex items-center gap-2 overflow-hidden">
        {icon && <span className={`${active ? 'text-brand-500' : 'text-slate-400 group-hover:text-slate-500'} flex-shrink-0 transition-colors`}>{icon}</span>}
        <span className="truncate">{title}</span>
      </div>
      <div className="flex items-center gap-1 ml-2 opacity-0 group-hover:opacity-100 transition-opacity" onClick={(e) => e.stopPropagation()}>
        {onEdit && (
          <button
            onClick={handleStartEdit}
            className="p-1 text-slate-400 hover:text-brand-600 hover:bg-brand-50 rounded"
            title="编辑名称"
          >
            <Edit2 className="w-3.5 h-3.5" />
          </button>
        )}
        {actions}
      </div>
    </div>
  );
};