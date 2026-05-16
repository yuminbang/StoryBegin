import React from 'react';

export const RecentItem = ({ title, novel, time }) => (
  <div className="flex items-center justify-between p-4 hover:bg-literary-50 cursor-pointer border-b border-literary-100 last:border-b-0 transition-colors">
    <div>
      <h4 className="font-serif font-medium text-slate-800 mb-0.5">{title}</h4>
      <p className="text-xs text-slate-500 uppercase tracking-wider">{novel}</p>
    </div>
    <span className="text-xs font-medium text-slate-400 bg-literary-100 px-2 py-1 rounded-full">{time}</span>
  </div>
);
