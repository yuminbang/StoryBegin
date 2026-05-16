import React, { useState, useEffect, useMemo } from 'react';
import { novelApi } from '../lib/api';
import { Maximize2, X, Search, Filter, Calendar } from 'lucide-react';

export const StatisticsView = ({ novels, selectedNovel, setSelectedNovel }) => {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(false);
  const [expandedChart, setExpandedChart] = useState(null); // 'calendar' | 'trend' | 'chapter' | 'cloud' | null

  // Filters
  const [dateRange, setDateRange] = useState('7'); // '7', '30', 'custom'
  const [customStartDate, setCustomStartDate] = useState('');
  const [customEndDate, setCustomEndDate] = useState('');
  
  const [selectedVolumeId, setSelectedVolumeId] = useState('all');
  const [chapterSearchQuery, setChapterSearchQuery] = useState('');

  useEffect(() => {
    if (selectedNovel) {
      loadStats(selectedNovel.id);
    } else {
        setStats(null);
    }
  }, [selectedNovel]);

  const loadStats = async (id) => {
    setLoading(true);
    try {
      const response = await novelApi.getStatistics(id);
      setStats(response.data);
    } catch (error) {
      console.error('Failed to load statistics:', error);
    } finally {
      setLoading(false);
    }
  };

  // --- Data Processing Helpers ---

  const getDatesArray = (start, end) => {
    const arr = [];
    let dt = new Date(start);
    const endDate = new Date(end);
    // Normalize time to avoid infinite loops or off-by-one due to DST
    dt.setHours(0, 0, 0, 0);
    endDate.setHours(0, 0, 0, 0);

    while (dt <= endDate) {
      // Use local date string components to match backend's date.today()
      const year = dt.getFullYear();
      const month = String(dt.getMonth() + 1).padStart(2, '0');
      const day = String(dt.getDate()).padStart(2, '0');
      arr.push(`${year}-${month}-${day}`);
      
      dt.setDate(dt.getDate() + 1);
    }
    return arr;
  };

  // Generic data filler for dates
  const fillDateData = (data, startDate, endDate) => {
      if (!data) return [];
      const dateMap = new Map(data.map(item => [item.date, item.count]));
      const dates = getDatesArray(startDate, endDate);
      return dates.map(date => ({
          date,
          count: dateMap.get(date) || 0
      }));
  };

  const getFilteredDateData = (data) => {
    if (!data) return [];
    
    let start = new Date();
    let end = new Date();

    if (dateRange === '7') {
      start.setDate(end.getDate() - 6);
    } else if (dateRange === '30') {
      start.setDate(end.getDate() - 29);
    } else if (dateRange === 'custom') {
      if (!customStartDate || !customEndDate) return data; // Fallback if incomplete
      start = new Date(customStartDate);
      end = new Date(customEndDate);
    }

    return fillDateData(data, start, end);
  };

  const getFilteredChapterData = (data) => {
    if (!data) return [];
    return data.filter(item => {
      const matchesVolume = selectedVolumeId === 'all' || item.volume_id === selectedVolumeId;
      const matchesSearch = item.chapter_title.toLowerCase().includes(chapterSearchQuery.toLowerCase());
      return matchesVolume && matchesSearch;
    });
  };

  // --- Processed Data for Expanded View ---

  const processedTrendData = useMemo(() => {
    if (!stats) return [];
    return getFilteredDateData(stats.daily_trend);
  }, [stats, dateRange, customStartDate, customEndDate]);

  const processedCalendarData = useMemo(() => {
     if (!stats) return [];
     return getFilteredDateData(stats.writing_calendar);
  }, [stats, dateRange, customStartDate, customEndDate]);

  const processedChapterData = useMemo(() => {
    if (!stats) return [];
    return getFilteredChapterData(stats.chapter_distribution);
  }, [stats, selectedVolumeId, chapterSearchQuery]);

  const volumes = useMemo(() => {
    if (!stats) return [];
    const volMap = new Map();
    stats.chapter_distribution.forEach(c => {
        if (c.volume_id && c.volume_name) {
            volMap.set(c.volume_id, c.volume_name);
        }
    });
    return Array.from(volMap.entries()).map(([id, name]) => ({ id, name }));
  }, [stats]);

  // --- Processed Data for Default View (Main Cards) ---
  // Default: Recent 1 Month (30 days) relative to today
  const defaultCardData = useMemo(() => {
      if (!stats) return { calendar: [], trend: [] };
      
      const end = new Date();
      const start = new Date();
      start.setDate(end.getDate() - 29); // Last 30 days

      return {
          calendar: fillDateData(stats.writing_calendar, start, end),
          trend: fillDateData(stats.daily_trend, start, end)
      };
  }, [stats]);


  // --- Renderers ---

  const renderChartCard = (title, type, children) => (
    <div className="bg-white rounded-lg border border-gray-200 p-6 relative group h-full flex flex-col">
      <div className="flex justify-between items-center mb-4">
        <h3 className="font-bold text-gray-800">{title}</h3>
        <button 
          onClick={() => setExpandedChart(type)}
          className="p-1 hover:bg-gray-100 rounded-full text-gray-400 hover:text-gray-600 transition-colors"
          title="放大查看"
        >
          <Maximize2 size={18} />
        </button>
      </div>
      <div className="flex-1 min-h-0 overflow-hidden">
        {children}
      </div>
    </div>
  );

  const renderDateFilter = () => (
    <div className="flex items-center space-x-2 mb-4 bg-gray-50 p-2 rounded-lg">
      <span className="text-sm font-medium text-gray-600 flex items-center"><Calendar size={16} className="mr-1"/> 时间范围:</span>
      <select 
        className="border border-gray-300 rounded px-2 py-1 text-sm bg-white"
        value={dateRange}
        onChange={(e) => setDateRange(e.target.value)}
      >
        <option value="7">近7天</option>
        <option value="30">近30天</option>
        <option value="custom">自定义</option>
      </select>
      
      {dateRange === 'custom' && (
        <div className="flex items-center space-x-2">
          <input 
            type="date" 
            className="border border-gray-300 rounded px-2 py-1 text-sm"
            value={customStartDate}
            onChange={(e) => setCustomStartDate(e.target.value)}
          />
          <span className="text-gray-400">-</span>
          <input 
            type="date" 
            className="border border-gray-300 rounded px-2 py-1 text-sm"
            value={customEndDate}
            onChange={(e) => setCustomEndDate(e.target.value)}
          />
        </div>
      )}
    </div>
  );

  const renderChapterFilter = () => (
    <div className="flex items-center space-x-4 mb-4 bg-gray-50 p-2 rounded-lg flex-wrap gap-2">
      <div className="flex items-center space-x-2">
        <span className="text-sm font-medium text-gray-600 flex items-center"><Filter size={16} className="mr-1"/> 分卷:</span>
        <select 
            className="border border-gray-300 rounded px-2 py-1 text-sm bg-white min-w-[120px]"
            value={selectedVolumeId}
            onChange={(e) => setSelectedVolumeId(e.target.value)}
        >
            <option value="all">全部</option>
            {volumes.map(v => (
                <option key={v.id} value={v.id}>{v.name}</option>
            ))}
        </select>
      </div>
      <div className="flex items-center space-x-2">
        <span className="text-sm font-medium text-gray-600 flex items-center"><Search size={16} className="mr-1"/> 搜索:</span>
        <input 
            type="text"
            placeholder="章节名称..."
            className="border border-gray-300 rounded px-2 py-1 text-sm w-40"
            value={chapterSearchQuery}
            onChange={(e) => setChapterSearchQuery(e.target.value)}
        />
      </div>
    </div>
  );

  const renderExpandedModal = () => {
    if (!expandedChart) return null;

    let content = null;
    let title = "";
    let filter = null;

    switch (expandedChart) {
      case 'calendar':
        title = "写作日历";
        filter = renderDateFilter();
        content = (
             <div className="flex flex-wrap gap-2 overflow-y-auto max-h-[60vh]">
                {processedCalendarData.map((item, index) => (
                    <div key={index} className="flex flex-col items-center group relative cursor-default p-2 border border-gray-100 rounded hover:border-blue-200 hover:shadow-sm transition-all bg-white">
                            <span className="text-xs text-gray-500 mb-1">{item.date}</span>
                            <div className={`w-12 h-12 rounded flex items-center justify-center text-sm font-bold ${
                                item.count > 5000 ? 'bg-green-600 text-white' :
                                item.count > 2000 ? 'bg-green-400 text-white' :
                                item.count > 0 ? 'bg-green-200 text-green-800' : 'bg-gray-100 text-gray-400'
                            }`}>
                            {item.count > 0 ? (item.count / 1000).toFixed(1) + 'k' : '0'}
                            </div>
                            <span className="text-xs text-gray-400 mt-1">{item.count}字</span>
                    </div>
                ))}
                {processedCalendarData.length === 0 && <p className="w-full text-center text-gray-400 mt-10">无数据</p>}
            </div>
        );
        break;
      case 'trend':
        title = "每日字数趋势";
        filter = renderDateFilter();
        const maxTrend = Math.max(...processedTrendData.map(d => d.count)) || 1;
        content = (
             <div className="flex flex-col h-[60vh]">
                 <div className="flex-1 flex items-end space-x-3 overflow-x-auto pb-4 px-4 pt-10">
                    {processedTrendData.map((item, index) => {
                        const height = (item.count / maxTrend) * 100;
                        return (
                            <div key={index} className="flex flex-col items-center flex-shrink-0 w-12 group relative h-full justify-end">
                                 {/* Label on top */}
                                 {item.count > 0 && (
                                    <div className="absolute bottom-full mb-1 text-xs text-blue-600 font-medium opacity-0 group-hover:opacity-100 transition-opacity duration-200">
                                        {item.count}
                                    </div>
                                 )}
                                 
                                 {/* Bar */}
                                 <div 
                                    className={`w-full rounded-t transition-all duration-300 relative ${item.count > 0 ? 'bg-blue-500 hover:bg-blue-600 shadow-sm' : 'bg-gray-100'}`}
                                    style={{ height: `${item.count > 0 ? Math.max(height, 1) : 1}%` }}
                                 >
                                 </div>
                                 
                                 {/* Date Label */}
                                 <span className="absolute -bottom-10 left-1/2 transform -translate-x-1/2 -rotate-45 text-[10px] text-gray-500 w-20 text-right origin-top-right">
                                    {item.date}
                                 </span>
                            </div>
                        );
                    })}
                     {processedTrendData.length === 0 && <p className="w-full text-center text-gray-400 my-auto">无数据</p>}
                </div>
            </div>
        );
        break;
      case 'chapter':
        title = "章节字数分布";
        filter = renderChapterFilter();
        content = (
            <div className="overflow-y-auto max-h-[60vh] pr-4 grid grid-cols-1 md:grid-cols-2 gap-4">
                {processedChapterData.map((item, index) => (
                    <div key={index} className="p-4 border border-gray-100 rounded-lg hover:shadow-md transition-shadow bg-white">
                        <div className="flex justify-between items-start mb-2">
                            <div>
                                <h4 className="font-bold text-gray-800 text-lg">{item.chapter_title}</h4>
                                <span className="text-xs text-gray-500 bg-gray-100 px-2 py-0.5 rounded-full">{item.volume_name}</span>
                            </div>
                            <span className="text-blue-600 font-bold">{item.word_count} 字</span>
                        </div>
                        <div className="w-full bg-gray-100 rounded-full h-3 mt-2">
                            <div 
                                className="bg-purple-500 h-3 rounded-full transition-all duration-500" 
                                style={{ width: `${Math.min((item.word_count / 3000) * 100, 100)}%` }}
                            ></div>
                        </div>
                    </div>
                ))}
                {processedChapterData.length === 0 && <p className="col-span-2 text-center text-gray-400 py-10">无匹配章节</p>}
            </div>
        );
        break;
      case 'cloud':
        title = "高频词云";
        // Word cloud might not need filters for now, or maybe top N?
        content = (
            <div className="overflow-y-auto max-h-[60vh] flex flex-wrap gap-4 content-start p-8 justify-center">
                 {stats.word_cloud.map((item, index) => {
                     const max = stats.word_cloud[0]?.value || 1;
                     const size = 16 + (item.value / max) * 48; // Larger range for full screen
                     const opacity = 0.4 + (item.value / max) * 0.6;
                     return (
                         <span 
                            key={index} 
                            className="inline-block px-3 py-1 rounded text-gray-700 hover:text-blue-600 transition-colors cursor-default select-none"
                            style={{ fontSize: `${size}px`, opacity }}
                            title={`${item.text}: ${item.value}`}
                         >
                             {item.text}
                         </span>
                     );
                 })}
            </div>
        );
        break;
      case 'mentions':
        title = "角色出场统计";
        // Filter could be added here if needed
        content = (
             <div className="overflow-y-auto max-h-[60vh] pr-4 grid grid-cols-1 md:grid-cols-2 gap-4">
                {stats.character_mentions.map((item, index) => (
                    <div key={index} className="p-4 border border-gray-100 rounded-lg hover:shadow-md transition-shadow bg-white">
                        <div className="flex justify-between items-start mb-2">
                            <h4 className="font-bold text-gray-800 text-lg">{item.name}</h4>
                            <span className="text-orange-600 font-bold">{item.count} 次</span>
                        </div>
                        <div className="w-full bg-gray-100 rounded-full h-3 mt-2">
                            <div 
                                className="bg-orange-500 h-3 rounded-full transition-all duration-500" 
                                style={{ width: `${Math.min((item.count / (stats.character_mentions[0]?.count || 1)) * 100, 100)}%` }}
                            ></div>
                        </div>
                    </div>
                ))}
                {stats.character_mentions.length === 0 && <p className="col-span-2 text-center text-gray-400 py-10">无角色数据</p>}
            </div>
        );
        break;
      default:
        return null;
    }

    return (
      <div className="fixed inset-0 bg-black bg-opacity-50 z-50 flex items-center justify-center p-4">
        <div className="bg-white rounded-xl shadow-2xl w-full max-w-6xl max-h-[90vh] flex flex-col">
          <div className="flex justify-between items-center p-6 border-b border-gray-100">
            <h2 className="text-2xl font-bold text-gray-800">{title}</h2>
            <button 
              onClick={() => setExpandedChart(null)}
              className="p-2 hover:bg-gray-100 rounded-full text-gray-500 hover:text-gray-700"
            >
              <X size={24} />
            </button>
          </div>
          <div className="p-6 bg-gray-50 flex-1 overflow-hidden flex flex-col">
            {filter}
            <div className="flex-1 min-h-0 bg-white rounded-lg border border-gray-200 p-6 overflow-hidden">
                {content}
            </div>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="p-6 h-full flex flex-col">
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold text-gray-800">数据统计</h2>
        <select 
          className="border border-gray-300 rounded px-3 py-2 bg-white min-w-[200px]"
          value={selectedNovel ? selectedNovel.id : ''}
          onChange={(e) => {
              const novel = novels.find(n => n.id === e.target.value);
              setSelectedNovel(novel);
          }}
        >
          {novels.length === 0 && <option value="">无小说</option>}
          {novels.map(novel => (
            <option key={novel.id} value={novel.id}>{novel.title}</option>
          ))}
        </select>
      </div>
      
      {loading ? (
        <div className="flex justify-center items-center h-64">
          <div className="text-gray-500">加载中...</div>
        </div>
      ) : stats ? (
        <div className="flex flex-col space-y-6 flex-1 min-h-0 overflow-y-auto">
          {/* Summary Cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-white rounded-lg border border-gray-200 p-4 shadow-sm">
                <div className="text-xs text-gray-500 mb-1">总字数</div>
                <div className="text-2xl font-bold text-gray-800">
                    {(stats.summary.total_words / 10000).toFixed(2)}
                    <span className="text-sm font-normal text-gray-400 ml-1">万字</span>
                </div>
            </div>
            <div className="bg-white rounded-lg border border-gray-200 p-4 shadow-sm">
                <div className="text-xs text-gray-500 mb-1">总章节</div>
                <div className="text-2xl font-bold text-gray-800">{stats.summary.total_chapters}</div>
            </div>
            <div className="bg-white rounded-lg border border-gray-200 p-4 shadow-sm">
                <div className="text-xs text-gray-500 mb-1">平均每章字数</div>
                <div className="text-2xl font-bold text-gray-800">{stats.summary.avg_chapter_length}</div>
            </div>
            <div className="bg-white rounded-lg border border-gray-200 p-4 shadow-sm">
                <div className="text-xs text-gray-500 mb-1">完结进度</div>
                <div className="text-2xl font-bold text-gray-800">
                    {stats.summary.completion_rate}%
                </div>
                <div className="w-full bg-gray-100 rounded-full h-1 mt-2">
                    <div 
                        className="bg-green-500 h-1 rounded-full" 
                        style={{ width: `${Math.min(stats.summary.completion_rate, 100)}%` }}
                    ></div>
                </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pb-6">
          {/* Writing Calendar */}
          {renderChartCard("写作日历", "calendar", (
            <div className="h-full overflow-y-auto">
                <div className="flex flex-wrap gap-2">
                    {/* Show limited data or simplified view in card */}
                    {defaultCardData.calendar.map((item, index) => (
                        <div key={index} className="flex flex-col items-center group relative cursor-default">
                             <div className="w-8 h-8 rounded bg-gray-50 border border-gray-100 flex items-center justify-center text-[10px] text-gray-400"
                                  style={{
                                      backgroundColor: item.count > 0 ? `rgba(22, 163, 74, ${Math.min(0.2 + (item.count/5000)*0.8, 1)})` : '',
                                      color: item.count > 2000 ? 'white' : ''
                                  }}
                             >
                                {item.date.split('-')[2]}
                             </div>
                        </div>
                    ))}
                    {defaultCardData.calendar.length === 0 && <div className="text-xs text-gray-400 flex items-center">暂无数据</div>}
                </div>
            </div>
          ))}
          
          {/* Daily Trend */}
          {renderChartCard("每日字数趋势", "trend", (
            <div className="h-full flex flex-col">
                <div className="flex-1 flex items-end space-x-1 overflow-visible pt-6 px-2">
                    {defaultCardData.trend.map((item, index) => {
                        const max = Math.max(...defaultCardData.trend.map(d => d.count)) || 1;
                        const height = (item.count / max) * 100;
                        const barHeight = item.count > 0 ? Math.max(height, 2) : 2;
                        
                        return (
                            <div key={index} className="flex flex-col items-center flex-1 group relative h-full justify-end min-w-[4px]">
                                 {/* Simple Count Label on Hover */}
                                 {item.count > 0 && (
                                     <div 
                                        className="absolute mb-1 hidden group-hover:block text-xs text-blue-600 font-medium z-10 whitespace-nowrap"
                                        style={{ bottom: `${barHeight}%` }}
                                     >
                                         {item.count}
                                     </div>
                                 )}
                                 
                                 {/* Bar - Simple and clean */}
                                 <div 
                                    className={`w-full rounded-t-sm transition-all duration-300 ${item.count > 0 ? 'bg-blue-500 hover:bg-blue-600' : 'bg-gray-100'}`}
                                    style={{ height: `${barHeight}%` }}
                                 ></div>
                            </div>
                        );
                    })}
                </div>
                {/* X-Axis Labels */}
                <div className="flex justify-between text-[10px] text-gray-400 mt-2 border-t border-gray-100 pt-2">
                    <span>{defaultCardData.trend[0]?.date}</span>
                    <span>{defaultCardData.trend[Math.floor(defaultCardData.trend.length / 2)]?.date}</span>
                    <span>{defaultCardData.trend[defaultCardData.trend.length - 1]?.date}</span>
                </div>
            </div>
          ))}
          
          {/* Chapter Word Count */}
          {renderChartCard("章节字数分布", "chapter", (
             <div className="h-full overflow-y-auto pr-2">
                {stats.chapter_distribution.slice(-15).map((item, index) => ( // Show last 15
                    <div key={index} className="mb-3">
                        <div className="flex justify-between text-xs mb-1">
                            <span className="truncate w-2/3 text-gray-700">{item.chapter_title}</span>
                            <span className="text-gray-500">{item.word_count}</span>
                        </div>
                        <div className="w-full bg-gray-100 rounded-full h-1.5">
                            <div 
                                className="bg-purple-500 h-1.5 rounded-full" 
                                style={{ width: `${Math.min((item.word_count / 3000) * 100, 100)}%` }}
                            ></div>
                        </div>
                    </div>
                ))}
            </div>
          ))}
          
          {/* Word Cloud */}
          {renderChartCard("高频词云", "cloud", (
            <div className="h-full overflow-hidden flex flex-wrap gap-1 content-start">
                 {stats.word_cloud.slice(0, 30).map((item, index) => { // Show top 30
                     const max = stats.word_cloud[0]?.value || 1;
                     const size = 10 + (item.value / max) * 10; 
                     return (
                         <span 
                            key={index} 
                            className="inline-block px-1 text-gray-600"
                            style={{ fontSize: `${size}px` }}
                         >
                             {item.text}
                         </span>
                     );
                 })}
            </div>
          ))}

          {/* Character Mentions */}
          {renderChartCard("角色出场统计", "mentions", (
             <div className="h-full overflow-y-auto pr-2">
                {stats.character_mentions.slice(0, 20).map((item, index) => ( // Show top 20
                    <div key={index} className="mb-3">
                        <div className="flex justify-between text-xs mb-1">
                            <span className="truncate w-2/3 text-gray-700">{item.name}</span>
                            <span className="text-gray-500">{item.count}次</span>
                        </div>
                        <div className="w-full bg-gray-100 rounded-full h-1.5">
                            <div 
                                className="bg-orange-500 h-1.5 rounded-full" 
                                style={{ width: `${Math.min((item.count / (stats.character_mentions[0]?.count || 1)) * 100, 100)}%` }}
                            ></div>
                        </div>
                    </div>
                ))}
                {stats.character_mentions.length === 0 && <div className="text-center text-gray-400 py-10">暂无角色数据</div>}
            </div>
          ))}
          </div>
        </div>
      ) : (
        <div className="text-center py-12 text-gray-500 bg-gray-50 rounded-lg">
            <p>暂无数据，请先创建小说</p>
        </div>
      )}

      {renderExpandedModal()}
    </div>
  );
};
