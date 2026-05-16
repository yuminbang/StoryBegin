import React, { useState, useEffect, useCallback } from 'react';
import {
  Zap, ChevronDown, ChevronRight, RefreshCw, Plus, Trash2,
  TrendingUp, Target, Award, AlertTriangle, CheckCircle,
  Loader2, BarChart3, Activity
} from 'lucide-react';
import { coolPointApi } from '../lib/api';
import { useToast } from '../components/Toast';

// 爽点类型颜色
const POINT_TYPE_COLORS = {
  '打脸': 'bg-red-100 text-red-700 border-red-200',
  '逆袭': 'bg-orange-100 text-orange-700 border-orange-200',
  '装逼': 'bg-purple-100 text-purple-700 border-purple-200',
  '升级': 'bg-green-100 text-green-700 border-green-200',
  '反转': 'bg-blue-100 text-blue-700 border-blue-200',
  '复仇': 'bg-rose-100 text-rose-700 border-rose-200',
  '奖励': 'bg-yellow-100 text-yellow-700 border-yellow-200',
  '感情': 'bg-pink-100 text-pink-700 border-pink-200',
  '解谜': 'bg-cyan-100 text-cyan-700 border-cyan-200',
  '史诗': 'bg-indigo-100 text-indigo-700 border-indigo-200'
};

// 节奏模式描述
const RHYTHM_MODES = {
  '升级流': '主角不断升级打怪，实力逐步提升',
  '复仇流': '以复仇为主线，仇恨驱动剧情',
  '打脸流': '反复打脸，装逼打脸循环',
  '后宫流': '多角恋爱，感情线丰富',
  '悬疑流': '以解谜为主线，悬念层层推进',
  '商战流': '商业竞争，智谋博弈'
};

// 强度颜色
const INTENSITY_COLORS = {
  1: 'bg-gray-200',
  2: 'bg-gray-300',
  3: 'bg-green-200',
  4: 'bg-green-300',
  5: 'bg-yellow-200',
  6: 'bg-yellow-300',
  7: 'bg-orange-300',
  8: 'bg-orange-400',
  9: 'bg-red-400',
  10: 'bg-red-500'
};

export const CoolPointView = ({ novels, selectedNovel, setSelectedNovel }) => {
  const [types, setTypes] = useState([]);
  const [rhythms, setRhythms] = useState([]);
  const [novelPlan, setNovelPlan] = useState(null);
  const [chapterPlan, setChapterPlan] = useState(null);
  const [scenePoints, setScenePoints] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [activeTab, setActiveTab] = useState('plan');
  const [selectedChapter, setSelectedChapter] = useState(1);
  const [totalChapters, setTotalChapters] = useState(50);
  const [selectedRhythm, setSelectedRhythm] = useState('升级流');
  const { addToast } = useToast();

  // 加载基础数据
  useEffect(() => {
    const loadBasicData = async () => {
      try {
        const [typesRes, rhythmsRes] = await Promise.all([
          coolPointApi.getTypes(),
          coolPointApi.getRhythms()
        ]);
        setTypes(typesRes.data?.types || []);
        setRhythms(rhythmsRes.data?.rhythms || []);
      } catch (error) {
        console.error('加载基础数据失败:', error);
      }
    };
    loadBasicData();
  }, []);

  // 加载小说爽点数据
  const loadNovelData = useCallback(async () => {
    if (!selectedNovel) return;
    setLoading(true);
    try {
      const [planRes, statsRes] = await Promise.all([
        coolPointApi.getNovelPlan(selectedNovel.id).catch(() => ({ data: null })),
        coolPointApi.getStats(selectedNovel.id).catch(() => ({ data: null }))
      ]);
      setNovelPlan(planRes.data?.plan || null);
      setStats(statsRes.data || null);
    } catch (error) {
      console.error('加载小说数据失败:', error);
    } finally {
      setLoading(false);
    }
  }, [selectedNovel]);

  useEffect(() => {
    loadNovelData();
  }, [loadNovelData]);

  // 加载章节爽点数据
  const loadChapterData = useCallback(async () => {
    if (!selectedNovel) return;
    try {
      const [planRes, pointsRes] = await Promise.all([
        coolPointApi.getChapterPlan(selectedNovel.id, selectedChapter).catch(() => ({ data: null })),
        coolPointApi.getScenePoints(selectedNovel.id, selectedChapter).catch(() => ({ data: [] }))
      ]);
      setChapterPlan(planRes.data?.plan || null);
      setScenePoints(pointsRes.data?.points || []);
    } catch (error) {
      console.error('加载章节数据失败:', error);
    }
  }, [selectedNovel, selectedChapter]);

  useEffect(() => {
    if (activeTab === 'chapter') {
      loadChapterData();
    }
  }, [activeTab, loadChapterData]);

  // 生成书级爽点规划
  const generateNovelPlan = async () => {
    if (!selectedNovel) return;
    setGenerating(true);
    try {
      const response = await coolPointApi.generateNovelPlan(selectedNovel.id, totalChapters, selectedRhythm);
      setNovelPlan(response.data);
      addToast('书级爽点规划生成成功', 'success');
    } catch (error) {
      console.error('生成规划失败:', error);
      addToast('生成规划失败', 'error');
    } finally {
      setGenerating(false);
    }
  };

  // 生成章节爽点曲线
  const generateChapterCurve = async () => {
    if (!selectedNovel) return;
    setGenerating(true);
    try {
      const response = await coolPointApi.generateChapterCurve(selectedNovel.id, selectedChapter, 5);
      setChapterPlan(response.data);
      addToast('章节爽点曲线生成成功', 'success');
    } catch (error) {
      console.error('生成曲线失败:', error);
      addToast('生成曲线失败', 'error');
    } finally {
      setGenerating(false);
    }
  };

  // 渲染书级规划
  const renderNovelPlan = () => (
    <div className="space-y-6">
      {/* 规划配置 */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
        <h3 className="text-lg font-semibold text-gray-800 mb-4">书级爽点规划</h3>
        <div className="grid grid-cols-3 gap-4 mb-4">
          <div>
            <label className="block text-sm text-gray-500 mb-1">总章节数</label>
            <input
              type="number"
              value={totalChapters}
              onChange={(e) => setTotalChapters(Number(e.target.value))}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg"
              min={10}
              max={500}
            />
          </div>
          <div>
            <label className="block text-sm text-gray-500 mb-1">节奏模式</label>
            <select
              value={selectedRhythm}
              onChange={(e) => setSelectedRhythm(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg"
            >
              {rhythms.map(r => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
          </div>
          <div className="flex items-end">
            <button
              onClick={generateNovelPlan}
              disabled={generating}
              className="w-full flex items-center justify-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
            >
              {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4" />}
              生成规划
            </button>
          </div>
        </div>
        {RHYTHM_MODES[selectedRhythm] && (
          <p className="text-sm text-gray-500">{RHYTHM_MODES[selectedRhythm]}</p>
        )}
      </div>

      {/* 规划结果 */}
      {novelPlan ? (
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
          <div className="flex items-center justify-between mb-6">
            <h3 className="text-lg font-semibold text-gray-800">规划结果</h3>
            <span className="px-3 py-1 bg-indigo-100 text-indigo-700 rounded-full text-sm">
              {novelPlan.rhythm_mode}
            </span>
          </div>

          {/* 统计卡片 */}
          <div className="grid grid-cols-4 gap-4 mb-6">
            <div className="bg-gradient-to-br from-indigo-50 to-indigo-100 p-4 rounded-xl">
              <span className="text-2xl font-bold text-indigo-600">{novelPlan.overall_plan?.total_cool_points || 0}</span>
              <p className="text-xs text-gray-500 mt-1">主要爽点数</p>
            </div>
            <div className="bg-gradient-to-br from-green-50 to-green-100 p-4 rounded-xl">
              <span className="text-2xl font-bold text-green-600">{novelPlan.overall_plan?.avg_interval || 0}</span>
              <p className="text-xs text-gray-500 mt-1">平均间隔(章)</p>
            </div>
            <div className="bg-gradient-to-br from-purple-50 to-purple-100 p-4 rounded-xl">
              <span className="text-2xl font-bold text-purple-600">{novelPlan.cool_point_density?.toFixed(2) || '0.30'}</span>
              <p className="text-xs text-gray-500 mt-1">爽点密度</p>
            </div>
            <div className="bg-gradient-to-br from-orange-50 to-orange-100 p-4 rounded-xl">
              <span className="text-2xl font-bold text-orange-600">{novelPlan.climax_chapters?.length || 0}</span>
              <p className="text-xs text-gray-500 mt-1">高潮章节数</p>
            </div>
          </div>

          {/* 主要爽点分布 */}
          {novelPlan.overall_plan?.main_cool_points && (
            <div className="mb-6">
              <h4 className="text-sm font-medium text-gray-500 mb-3">主要爽点分布</h4>
              <div className="overflow-x-auto">
                <div className="flex gap-2 pb-2">
                  {novelPlan.overall_plan.main_cool_points.map((point, idx) => (
                    <div
                      key={idx}
                      className="flex-shrink-0 w-20 p-2 rounded-lg text-center border"
                      style={{ borderColor: POINT_TYPE_COLORS[point.type]?.split(' ')[2] || '#e5e7eb' }}
                    >
                      <div className="text-xs text-gray-500">第{point.chapter_range}章</div>
                      <div className={`text-xs font-medium mt-1 px-2 py-0.5 rounded ${POINT_TYPE_COLORS[point.type] || 'bg-gray-100'}`}>
                        {point.type}
                      </div>
                      <div className="flex items-center justify-center mt-1">
                        {Array.from({ length: Math.min(point.intensity, 10) }, (_, i) => (
                          <div
                            key={i}
                            className={`w-1.5 h-1.5 rounded-full mx-0.5 ${INTENSITY_COLORS[i + 1] || 'bg-gray-300'}`}
                          />
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* 高潮章节 */}
          {novelPlan.climax_chapters && novelPlan.climax_chapters.length > 0 && (
            <div>
              <h4 className="text-sm font-medium text-gray-500 mb-3">高潮章节规划</h4>
              <div className="grid grid-cols-3 gap-4">
                {novelPlan.climax_chapters.map((climax, idx) => (
                  <div key={idx} className="bg-red-50 border border-red-200 p-4 rounded-xl">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-sm font-medium text-red-700">第{climax.chapter}章</span>
                      <span className="text-lg font-bold text-red-600">{climax.intensity}</span>
                    </div>
                    <p className="text-xs text-gray-600">{climax.description}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-12 text-center">
          <TrendingUp className="w-12 h-12 mx-auto mb-3 text-gray-300" />
          <p className="text-gray-400">暂无规划数据</p>
          <p className="text-sm text-gray-400 mt-1">配置参数后点击"生成规划"</p>
        </div>
      )}

      {/* 统计信息 */}
      {stats && (
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
          <h3 className="text-lg font-semibold text-gray-800 mb-4">爽点统计</h3>
          <div className="grid grid-cols-4 gap-4">
            <div className="text-center p-4 bg-gray-50 rounded-lg">
              <BarChart3 className="w-6 h-6 mx-auto text-indigo-500 mb-2" />
              <span className="text-2xl font-bold text-gray-800">{stats.total_scene_points || 0}</span>
              <p className="text-xs text-gray-500 mt-1">场景爽点</p>
            </div>
            <div className="text-center p-4 bg-gray-50 rounded-lg">
              <Target className="w-6 h-6 mx-auto text-green-500 mb-2" />
              <span className="text-2xl font-bold text-gray-800">{stats.avg_intensity?.toFixed(1) || 0}</span>
              <p className="text-xs text-gray-500 mt-1">平均强度</p>
            </div>
            <div className="text-center p-4 bg-gray-50 rounded-lg">
              <Award className="w-6 h-6 mx-auto text-orange-500 mb-2" />
              <span className="text-2xl font-bold text-gray-800">{stats.high_intensity_count || 0}</span>
              <p className="text-xs text-gray-500 mt-1">高强度爽点</p>
            </div>
            <div className="p-4 bg-gray-50 rounded-lg">
              <h4 className="text-xs text-gray-500 mb-2">类型分布</h4>
              <div className="space-y-1">
                {Object.entries(stats.by_type || {}).slice(0, 4).map(([type, count]) => (
                  <div key={type} className="flex items-center justify-between text-xs">
                    <span className={`px-1.5 py-0.5 rounded ${POINT_TYPE_COLORS[type] || 'bg-gray-100'}`}>{type}</span>
                    <span className="text-gray-600">{count}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );

  // 渲染章节爽点
  const renderChapterPlan = () => (
    <div className="space-y-6">
      {/* 章节选择 */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <h3 className="text-lg font-semibold text-gray-800">章节爽点曲线</h3>
            <select
              value={selectedChapter}
              onChange={(e) => setSelectedChapter(Number(e.target.value))}
              className="px-4 py-2 border border-gray-300 rounded-lg"
            >
              {Array.from({ length: 20 }, (_, i) => i + 1).map(n => (
                <option key={n} value={n}>第{n}章</option>
              ))}
            </select>
          </div>
          <button
            onClick={generateChapterCurve}
            disabled={generating}
            className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
          >
            {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Activity className="w-4 h-4" />}
            生成曲线
          </button>
        </div>
      </div>

      {/* 章节曲线 */}
      {chapterPlan ? (
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
          <div className="flex items-center justify-between mb-4">
            <h4 className="text-sm font-medium text-gray-500">情绪曲线: {chapterPlan.curve_pattern}</h4>
          </div>

          {/* 情绪曲线可视化 */}
          {chapterPlan.emotion_curve && chapterPlan.emotion_curve.length > 0 && (
            <div className="mb-6">
              <div className="flex items-end justify-between h-40 gap-4 px-4">
                {chapterPlan.emotion_curve.map((beat, idx) => {
                  const height = (beat.cool_potential || 0) / 10 * 100;
                  return (
                    <div key={idx} className="flex-1 flex flex-col items-center">
                      <div
                        className={`w-full rounded-t-lg transition-all ${INTENSITY_COLORS[beat.cool_potential] || 'bg-gray-200'}`}
                        style={{ height: `${Math.max(height, 10)}%` }}
                      />
                      <div className="text-center mt-2">
                        <span className="text-xs text-gray-500">Beat {beat.beat}</span>
                        <p className="text-xs font-medium text-gray-700">{beat.mood}</p>
                        <p className="text-xs text-gray-400">潜力: {beat.cool_potential}</p>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* 爽点分布 */}
          {chapterPlan.cool_points && chapterPlan.cool_points.length > 0 && (
            <div>
              <h4 className="text-sm font-medium text-gray-500 mb-3">爽点分布</h4>
              <div className="grid grid-cols-3 gap-4">
                {chapterPlan.cool_points.map((point, idx) => (
                  <div key={idx} className={`p-4 rounded-lg border ${POINT_TYPE_COLORS[point.type] || 'bg-gray-100'}`}>
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-medium">Beat {point.beat_number}</span>
                      <span className="text-sm">强度: {point.intensity}</span>
                    </div>
                    <p className="text-xs">{point.description}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-12 text-center">
          <Activity className="w-12 h-12 mx-auto mb-3 text-gray-300" />
          <p className="text-gray-400">暂无章节曲线</p>
          <p className="text-sm text-gray-400 mt-1">选择章节后点击"生成曲线"</p>
        </div>
      )}

      {/* 场景爽点列表 */}
      {scenePoints.length > 0 && (
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
          <h3 className="text-lg font-semibold text-gray-800 mb-4">场景爽点</h3>
          <div className="space-y-3">
            {scenePoints.map((point, idx) => (
              <div key={point.id || idx} className="flex items-center gap-4 p-4 bg-gray-50 rounded-lg">
                <div className={`w-12 h-12 rounded-lg flex items-center justify-center ${POINT_TYPE_COLORS[point.point_type] || 'bg-gray-200'}`}>
                  <Zap className="w-6 h-6" />
                </div>
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="font-medium">Beat {point.beat_number}</span>
                    <span className={`text-xs px-2 py-0.5 rounded ${POINT_TYPE_COLORS[point.point_type] || 'bg-gray-100'}`}>
                      {point.point_type}
                    </span>
                  </div>
                  <p className="text-sm text-gray-600">{point.description}</p>
                </div>
                <div className="text-right">
                  <span className="text-2xl font-bold text-indigo-600">{point.intensity}</span>
                  <p className="text-xs text-gray-400">强度</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );

  return (
    <div className="h-full flex flex-col">
      {/* 头部 */}
      <div className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <select
              value={selectedNovel?.id || ''}
              onChange={(e) => setSelectedNovel(novels.find(n => n.id === e.target.value))}
              className="px-4 py-2 border border-gray-300 rounded-lg min-w-[200px]"
            >
              {novels.map(novel => (
                <option key={novel.id} value={novel.id}>{novel.title}</option>
              ))}
            </select>
            <h2 className="text-xl font-bold text-gray-800">爽点节奏规划</h2>
          </div>

          {/* Tab 切换 */}
          <div className="flex items-center bg-gray-100 rounded-lg p-1">
            <button
              onClick={() => setActiveTab('plan')}
              className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors ${
                activeTab === 'plan' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-600 hover:text-gray-800'
              }`}
            >
              书级规划
            </button>
            <button
              onClick={() => setActiveTab('chapter')}
              className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors ${
                activeTab === 'chapter' ? 'bg-white text-indigo-600 shadow-sm' : 'text-gray-600 hover:text-gray-800'
              }`}
            >
              章节曲线
            </button>
          </div>
        </div>
      </div>

      {/* 内容区 */}
      <div className="flex-1 overflow-auto p-6 bg-gray-50">
        {loading ? (
          <div className="flex items-center justify-center h-64">
            <Loader2 className="w-8 h-8 animate-spin text-indigo-600" />
          </div>
        ) : !selectedNovel ? (
          <div className="flex items-center justify-center h-64 text-gray-400">
            请选择一部小说
          </div>
        ) : (
          <div className="max-w-4xl mx-auto">
            {activeTab === 'plan' && renderNovelPlan()}
            {activeTab === 'chapter' && renderChapterPlan()}
          </div>
        )}
      </div>
    </div>
  );
};

export default CoolPointView;