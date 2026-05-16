import React, { useState, useEffect } from 'react';
import { X, AlertTriangle } from 'lucide-react';

export const SafetyDeleteModal = ({ isOpen, onClose, onConfirm, title, itemName, itemType }) => {
  const [inputValue, setInputValue] = useState('');
  const [error, setError] = useState(false);

  useEffect(() => {
    if (isOpen) {
      document.body.style.overflow = 'hidden';
      setInputValue('');
      setError(false);
    } else {
      document.body.style.overflow = 'unset';
    }
    return () => {
      document.body.style.overflow = 'unset';
    };
  }, [isOpen]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (inputValue === itemName) {
      onConfirm();
    } else {
      setError(true);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div 
        className="absolute inset-0 bg-black bg-opacity-50 transition-opacity"
        onClick={onClose}
      ></div>
      
      {/* Modal Content */}
      <div className="relative bg-white rounded-lg shadow-xl w-full max-w-md mx-4 overflow-hidden transform transition-all">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 bg-red-50">
          <div className="flex items-center gap-2 text-red-700">
            <AlertTriangle className="w-5 h-5" />
            <h3 className="text-lg font-semibold">{title}</h3>
          </div>
          <button 
            onClick={onClose}
            className="text-gray-400 hover:text-gray-500 transition-colors focus:outline-none"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        
        {/* Body */}
        <div className="p-6">
          <p className="text-gray-600 mb-4">
            此操作将<span className="font-bold text-red-600">永久删除</span>该{itemType}及其所有内容，且无法恢复。
          </p>
          <p className="text-sm text-gray-500 mb-2">
            请输入 <span className="font-mono font-bold text-gray-800 bg-gray-100 px-1 rounded select-all">{itemName}</span> 以确认删除：
          </p>
          <form onSubmit={handleSubmit}>
            <input
              type="text"
              value={inputValue}
              onChange={(e) => {
                setInputValue(e.target.value);
                setError(false);
              }}
              className={`w-full p-2 border rounded focus:outline-none focus:ring-2 ${
                error 
                  ? 'border-red-300 focus:ring-red-200 bg-red-50' 
                  : 'border-gray-300 focus:ring-red-200'
              }`}
              placeholder={`输入${itemType}名称`}
              autoFocus
            />
            {error && (
              <p className="text-xs text-red-500 mt-1">输入名称不匹配，请重试</p>
            )}
            
            <div className="flex justify-end gap-3 mt-6">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50"
              >
                取消
              </button>
              <button
                type="submit"
                disabled={inputValue !== itemName}
                className="px-4 py-2 text-sm font-medium text-white bg-red-600 rounded-md hover:bg-red-700 disabled:opacity-50 disabled:cursor-not-allowed shadow-sm"
              >
                确认删除
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};
