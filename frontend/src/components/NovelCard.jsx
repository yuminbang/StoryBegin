import React from 'react';
import { Edit2, Trash2 } from 'lucide-react';

const getStatusStyle = (status) => {
  switch (status) {
    case '连载中':
      return 'bg-emerald-50 text-emerald-700 border border-emerald-100';
    case '已完结':
      return 'bg-brand-50 text-brand-700 border border-brand-100';
    case '暂停中':
      return 'bg-amber-50 text-amber-700 border border-amber-100';
    default:
      return 'bg-slate-50 text-slate-700 border border-slate-100';
  }
};

export const NovelCard = ({ title, chapters, words, status, updated, coverImage, genres, onEdit, onDelete }) => (
  <div className="bg-white rounded-xl border border-literary-200 p-5 hover:shadow-soft transition-all duration-300 relative group cursor-pointer">
    <div className="absolute top-4 right-4 opacity-0 group-hover:opacity-100 transition-opacity z-10 flex gap-2">
      <button 
        onClick={(e) => {
          e.stopPropagation();
          onEdit();
        }}
        className="p-2 bg-white/90 backdrop-blur rounded-full shadow-sm hover:bg-brand-50 text-slate-500 hover:text-brand-600 transition-colors border border-literary-100"
        title="编辑小说"
      >
        <Edit2 className="w-4 h-4" />
      </button>
      <button 
        onClick={(e) => {
          e.stopPropagation();
          onDelete();
        }}
        className="p-2 bg-white/90 backdrop-blur rounded-full shadow-sm hover:bg-red-50 text-slate-500 hover:text-red-600 transition-colors border border-literary-100"
        title="删除小说"
      >
        <Trash2 className="w-4 h-4" />
      </button>
    </div>
    <div className="aspect-[3/4] w-full bg-literary-100 rounded-lg mb-4 overflow-hidden relative shadow-inner">
      {coverImage ? (
        <img 
          src={coverImage.startsWith('http') ? coverImage : `/static/uploads/${coverImage.split('/').pop()}`}
          alt={title} 
          className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
        />
      ) : (
        <div className="w-full h-full bg-gradient-to-br from-slate-800 to-brand-900 flex items-center justify-center p-6">
           <span className="text-white/20 font-serif text-4xl font-bold select-none">{title.charAt(0)}</span>
        </div>
      )}
    </div>
    <h4 className="font-serif font-bold text-lg text-slate-900 mb-2 line-clamp-1">{title}</h4>
    
    {/* Genres Tag List */}
    {genres && genres.length > 0 && (
      <div className="flex flex-wrap gap-1.5 mb-3">
        {genres.map(genre => (
          <span key={genre} className="text-[10px] uppercase tracking-wider bg-literary-100 text-slate-600 px-2 py-0.5 rounded-full border border-literary-200">
            {genre}
          </span>
        ))}
      </div>
    )}

    <div className="flex items-center gap-4 text-xs text-slate-500 mb-3 font-medium">
      <span>{chapters}章</span>
      <span className="w-1 h-1 bg-slate-300 rounded-full"></span>
      <span>{words}字</span>
    </div>
    <div className="flex items-center justify-between">
      <span className={`text-xs px-2.5 py-0.5 rounded-full font-medium ${getStatusStyle(status)}`}>{status}</span>
      <span className="text-xs text-slate-400">{updated}</span>
    </div>
  </div>
);
