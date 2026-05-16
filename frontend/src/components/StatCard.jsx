import React from 'react';

export const StatCard = ({ title, value, icon, color }) => (
  <div className="bg-white rounded-xl border border-literary-200 p-6 shadow-sm hover:shadow-md transition-shadow">
    <div className="flex items-center justify-between mb-3">
      <span className="text-slate-500 font-medium text-sm tracking-wide">{title}</span>
      <div className={`${color.replace('bg-', 'bg-opacity-10 text-').replace('500', '600')} p-2 rounded-lg`}>
        {React.cloneElement(icon, { className: 'w-5 h-5' })}
      </div>
    </div>
    <div className="text-3xl font-serif font-bold text-slate-800">{value}</div>
  </div>
);
