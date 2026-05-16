import React from 'react';
import { Modal } from './Modal';

export const CharacterDetailModal = ({ isOpen, onClose, character }) => {
  if (!character) return null;

  const InfoRow = ({ label, value }) => (
    <div className="mb-3">
      <span className="text-sm font-medium text-gray-500 block mb-1">{label}</span>
      <div className="text-gray-800 text-sm">{value || '-'}</div>
    </div>
  );

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="角色详情" maxWidth="max-w-2xl">
        <div className="flex flex-col md:flex-row gap-6">
            <div className="w-full md:w-1/3 shrink-0">
                <div className="aspect-[3/4] bg-gray-100 rounded-lg overflow-hidden border border-gray-200 shadow-sm">
                     {character.avatar ? (
                        <img src={character.avatar} alt={character.name} className="w-full h-full object-cover" />
                     ) : (
                        <div className="w-full h-full flex items-center justify-center bg-gray-50 text-gray-400">
                            暂无图片
                        </div>
                     )}
                </div>
                <div className="mt-4 text-center">
                    <h2 className="text-xl font-bold text-gray-900">{character.name}</h2>
                    {character.role && (
                        <span className="inline-block mt-1 px-2 py-1 bg-indigo-100 text-indigo-700 text-xs rounded-full">
                            {character.role}
                        </span>
                    )}
                </div>
            </div>
            <div className="flex-1 space-y-4">
                <div className="grid grid-cols-2 gap-4">
                    <InfoRow label="别名" value={character.aliases && character.aliases.length ? character.aliases.join(', ') : '-'} />
                    <InfoRow label="性别" value={character.gender} />
                    <InfoRow label="阵营" value={character.faction} />
                    <InfoRow label="初始年龄" value={character.initial_age} />
                    <InfoRow label="当前年龄" value={character.current_age} />
                </div>
                
                <div>
                    <span className="text-sm font-medium text-gray-500 block mb-1">角色简介</span>
                    <div className="bg-gray-50 p-3 rounded-lg text-gray-700 whitespace-pre-wrap leading-relaxed min-h-[150px] text-sm border border-gray-100">
                        {character.description || '暂无简介'}
                    </div>
                </div>
            </div>
        </div>
    </Modal>
  );
};
