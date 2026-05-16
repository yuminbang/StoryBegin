import React from 'react';
import { Pencil, Trash2 } from 'lucide-react';

export const CharacterCard = ({ name, role, status, description, avatar, onEdit, onDelete, onClick }) => (
  <div 
    onClick={onClick}
    className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-lg transition-shadow relative group cursor-pointer"
  >
    <div className="absolute top-2 right-2 flex gap-2 opacity-0 group-hover:opacity-100 transition-opacity bg-white/80 p-1 rounded backdrop-blur-sm z-10">
      <button 
        onClick={(e) => { e.stopPropagation(); onEdit(); }}
        className="p-1 text-blue-600 hover:bg-blue-50 rounded"
        title="编辑"
      >
        <Pencil className="w-4 h-4" />
      </button>
      <button 
        onClick={(e) => { e.stopPropagation(); onDelete(); }}
        className="p-1 text-red-600 hover:bg-red-50 rounded"
        title="删除"
      >
        <Trash2 className="w-4 h-4" />
      </button>
    </div>
    <div className="w-full h-32 bg-gray-100 rounded mb-3 overflow-hidden relative">
        {avatar ? (
            <img src={avatar} alt={name} className="w-full h-full object-cover" />
        ) : (
            <div className="w-full h-full bg-gradient-to-br from-blue-400 to-indigo-600"></div>
        )}
    </div>
    <h4 className="font-bold text-gray-800 mb-1">{name}</h4>
    <div className="flex items-center gap-2 mb-2">
      <span className="text-xs bg-indigo-100 text-indigo-700 px-2 py-1 rounded">{role}</span>
      <span className="text-xs bg-green-100 text-green-700 px-2 py-1 rounded">{status}</span>
    </div>
    <p className="text-sm text-gray-600 line-clamp-2">{description}</p>
  </div>
);
