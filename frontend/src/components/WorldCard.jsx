import React from 'react';

export const WorldCard = ({ title, items }) => (
  <div className="bg-white rounded-lg border border-gray-200 p-4">
    <h4 className="font-bold text-gray-800 mb-3">{title}</h4>
    <ul className="space-y-2">
      {items.map((item, index) => (
        <li key={index} className="text-sm text-gray-700 hover:text-indigo-600 cursor-pointer">
          • {item}
        </li>
      ))}
    </ul>
    <button className="mt-3 text-sm text-indigo-600 hover:text-indigo-700">+ 添加新项</button>
  </div>
);
