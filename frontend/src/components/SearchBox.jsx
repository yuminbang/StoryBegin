import React, { useState, useEffect, useRef } from 'react';
import { Search, FileText, User, BookOpen } from 'lucide-react';
import api from '../lib/api';

export const SearchBox = ({ setCurrentView, onNavigate }) => {
    const [query, setQuery] = useState('');
    const [results, setResults] = useState([]);
    const [showDropdown, setShowDropdown] = useState(false);
    const [isLoading, setIsLoading] = useState(false);
    const wrapperRef = useRef(null);

    useEffect(() => {
        const handleClickOutside = (event) => {
            if (wrapperRef.current && !wrapperRef.current.contains(event.target)) {
                setShowDropdown(false);
            }
        };
        document.addEventListener('mousedown', handleClickOutside);
        return () => {
            document.removeEventListener('mousedown', handleClickOutside);
        };
    }, []);

    useEffect(() => {
        const delayDebounceFn = setTimeout(async () => {
            if (query.trim().length > 0) {
                setIsLoading(true);
                try {
                    const response = await api.get(`/search/?q=${query}`);
                    setResults(response.data);
                    setShowDropdown(true);
                } catch (error) {
                    console.error("Search failed", error);
                } finally {
                    setIsLoading(false);
                }
            } else {
                setResults([]);
                setShowDropdown(false);
            }
        }, 500);

        return () => clearTimeout(delayDebounceFn);
    }, [query]);

    const handleSelect = (item) => {
        setShowDropdown(false);
        setQuery(''); 

        // Save context to localStorage for Views to pick up
        const context = {
            novelId: item.novel_id, 
        };

        if (item.type === 'chapter') {
            context.chapterId = item.id;
        }

        localStorage.setItem('last_visited_context', JSON.stringify(context));

        if (onNavigate) {
            onNavigate(item);
        } else {
            // Fallback if onNavigate is not provided
            if (item.type === 'novel') {
                setCurrentView('editor'); 
            } else if (item.type === 'chapter') {
                setCurrentView('editor');
            } else if (item.type === 'character') {
                setCurrentView('characters');
            }
        }
    };

    const getIcon = (type) => {
        switch (type) {
            case 'novel': return <BookOpen className="w-4 h-4 text-brand-500" />;
            case 'chapter': return <FileText className="w-4 h-4 text-emerald-500" />;
            case 'character': return <User className="w-4 h-4 text-violet-500" />;
            default: return <Search className="w-4 h-4 text-slate-400" />;
        }
    };

    return (
        <div className="relative" ref={wrapperRef}>
            <Search className="w-5 h-5 absolute left-3 top-2.5 text-slate-400" />
            <input
                type="text"
                placeholder="搜索小说、章节、角色..."
                className="pl-10 pr-4 py-2 border border-literary-200 rounded-lg w-96 focus:outline-none focus:ring-2 focus:ring-brand-500 bg-literary-50 focus:bg-white transition-colors text-slate-700"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onFocus={() => query.length > 0 && setShowDropdown(true)}
            />
            
            {showDropdown && (
                <div className="absolute top-full left-0 w-full mt-2 bg-white rounded-xl shadow-xl border border-literary-100 max-h-96 overflow-y-auto z-50">
                    {isLoading ? (
                        <div className="p-4 text-center text-slate-500 text-sm">搜索中...</div>
                    ) : (
                        results.length > 0 ? (
                            <ul className="py-2">
                                {results.map((item) => (
                                    <li 
                                        key={`${item.type}-${item.id}`}
                                        className="px-4 py-3 hover:bg-literary-50 cursor-pointer border-b border-literary-100 last:border-none group"
                                        onClick={() => handleSelect(item)}
                                    >
                                        <div className="flex items-start gap-3">
                                            <div className="mt-1">{getIcon(item.type)}</div>
                                            <div className="flex-1">
                                                <div className="flex justify-between items-center">
                                                    <span className="font-serif font-medium text-slate-800 text-sm group-hover:text-brand-700 transition-colors">{item.title}</span>
                                                    <span className="text-[10px] text-slate-400 uppercase border border-literary-200 rounded px-1.5 py-0.5 tracking-wider">{item.type === 'novel' ? '小说' : item.type === 'chapter' ? '章节' : '角色'}</span>
                                                </div>
                                                {item.extra_info && (
                                                    <div className="text-xs text-slate-500 mt-1">{item.extra_info}</div>
                                                )}
                                                {item.snippet && (
                                                    <div className="text-xs text-slate-400 mt-1 line-clamp-2">{item.snippet}</div>
                                                )}
                                            </div>
                                        </div>
                                    </li>
                                ))}
                            </ul>
                        ) : (
                            <div className="p-4 text-center text-slate-500 text-sm">无匹配结果</div>
                        )
                    )}
                </div>
            )}
        </div>
    );
};
