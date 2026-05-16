import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import ReactFlow, {
  Background,
  Controls,
  Handle,
  Position,
  ReactFlowProvider,
  useReactFlow,
} from 'reactflow';
import 'reactflow/dist/style.css';
import {
  AlertCircle,
  Bot,
  BookOpen,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  Copy,
  FileEdit,
  GitBranch,
  Globe2,
  Layers,
  Loader2,
  MessageSquare,
  Pause,
  Phone,
  Play,
  PlayCircle,
  Power,
  RotateCcw,
  Search,
  SendHorizontal,
  Sparkles,
  Upload,
  Users,
  Volume2,
  Wand2,
  Wrench,
  X,
  Zap,
} from 'lucide-react';
import api from '../lib/api';
import { useToast } from '../components/Toast';

const POSITION_STORAGE_KEY = 'novel-workflow-node-positions-v7';
const LOOP_BODY_STORAGE_KEY = 'novel-workflow-loop-body-v5';
const MAX_CHAPTER_LOOP = 3;
const MAX_OUTLINE_LOOP = 100;
const LOOP_BODY_NODE_WIDTH = 280;
const LOOP_BODY_NODE_MIN_HEIGHT = 132;
const LOOP_BODY_CANVAS_LIMIT = 6000;
const AUTO_FOLLOW_TRANSITION_MS = 420;
const WORKFLOW_GRID_SIZE = 20;
const LOOP_BODY_GRID_SIZE = 20;
const TIDY_LAYOUT_SCALE_X = 1.22;
const TIDY_LAYOUT_SCALE_Y = 1.18;
const TIDY_LAYOUT_ORIGIN = { x: 120, y: 120 };
const DEFAULT_CHAPTER_PIPELINE_CONFIG = {
  review_enabled: false,
  review_threshold: 85,
  short_term_window: 3,
  mid_term_top_k: 5,
  technique_top_k: 6,
  material_top_k: 6,
  enable_online_fallback: true,
  online_max_results: 4,
  humanize_intensity: 0.45,
  style_id: '',
};

const NODE_STATUS = {
  idle: { label: '未运行', className: 'bg-slate-100 text-slate-500', icon: null },
  running: { label: '运行中', className: 'bg-blue-100 text-blue-700', icon: Loader2 },
  paused: { label: '已暂停', className: 'bg-amber-100 text-amber-700', icon: AlertCircle },
  success: { label: '运行成功', className: 'bg-green-100 text-green-700', icon: CheckCircle2 },
  skipped: { label: '已跳过', className: 'bg-slate-200 text-slate-600', icon: CheckCircle2 },
  terminated: { label: '已终止', className: 'bg-rose-100 text-rose-700', icon: AlertCircle },
  error: { label: '运行失败', className: 'bg-red-100 text-red-700', icon: AlertCircle },
};

const isRunningStatus = (status) => String(status || '').trim() === 'running';
const isAgentTypeNode = (node = {}) => String(node?.title || '').includes('智能体') || node?.id === 'novel_introducer';

const PROMPT_EXTRACT_MAX_DEPTH = 6;
const PROMPT_KEY_PRIORITY = [
  'agent_prompt',
  'full_prompt',
  'final_prompt',
  'prompt_text',
  'llm_prompt',
  'prompt',
];

const safeStringify = (value) => {
  if (typeof value === 'string') {
    return value;
  }
  try {
    return JSON.stringify(value ?? {}, null, 2);
  } catch (error) {
    return String(value ?? '');
  }
};

const formatAgentPromptSections = (sections = []) => sections
  .map((section) => {
    const label = String(section?.label || '').trim();
    const content = safeStringify(section?.value).trim();
    if (!label) {
      return content;
    }
    return `${label}:\n${content}`;
  })
  .filter(Boolean)
  .join('\n\n');

const extractAgentPromptFromAny = (value, depth = 0, visited = new WeakSet()) => {
  if (depth > PROMPT_EXTRACT_MAX_DEPTH || value === null || value === undefined) {
    return '';
  }

  if (typeof value !== 'object') {
    return '';
  }

  if (visited.has(value)) {
    return '';
  }
  visited.add(value);

  if (Array.isArray(value)) {
    for (const item of value) {
      const nested = extractAgentPromptFromAny(item, depth + 1, visited);
      if (nested) {
        return nested;
      }
    }
    return '';
  }

  for (const key of PROMPT_KEY_PRIORITY) {
    const candidate = value?.[key];
    if (typeof candidate === 'string' && candidate.trim()) {
      return candidate.trim();
    }
  }

  for (const [key, raw] of Object.entries(value)) {
    if (typeof raw === 'string' && /prompt/i.test(key) && raw.trim()) {
      return raw.trim();
    }
  }

  for (const nestedValue of Object.values(value)) {
    if (nestedValue && typeof nestedValue === 'object') {
      const nested = extractAgentPromptFromAny(nestedValue, depth + 1, visited);
      if (nested) {
        return nested;
      }
    }
  }

  return '';
};

const resolveAgentPromptFromRuntime = ({ inputPayload, outputPayload, explicitPrompt }) => {
  if (typeof explicitPrompt === 'string' && explicitPrompt.trim()) {
    return explicitPrompt.trim();
  }
  const fromInput = extractAgentPromptFromAny(inputPayload);
  if (fromInput) {
    return fromInput;
  }
  const fromOutput = extractAgentPromptFromAny(outputPayload);
  if (fromOutput) {
    return fromOutput;
  }
  return '';
};

const getNodeHighlightClassName = (data = {}) => {
  if (data.isAutoFollowTarget) {
    return 'transition-all duration-300 ring-4 ring-sky-200 shadow-[0_0_0_1px_rgba(37,99,235,0.14),0_18px_50px_-22px_rgba(14,165,233,0.55)]';
  }
  if (data.isRunningHighlighted) {
    return 'transition-all duration-300 ring-2 ring-blue-100 shadow-[0_16px_40px_-24px_rgba(37,99,235,0.45)]';
  }
  return 'transition-all duration-300';
};

const INTENT_OPTIONS = [
  { key: 'novel_init', id: 1, name: '立项与初始化', description: '创建新小说（书名/题材/卖点/目标字数）' },
  { key: 'character_mgmt', id: 2, name: '角色创建与维护', description: '角色设定、关系与维护' },
  { key: 'world_building', id: 3, name: '世界观构建与维护', description: '世界规则与设定维护' },
  { key: 'outline_pipeline', id: 4, name: '大纲体系创建与优化', description: '总纲/卷纲/章纲创建优化' },
  { key: 'chapter_writing', id: 5, name: '章节创作', description: '新写/续写/重写/扩写/缩写' },
  { key: 'other', id: 6, name: '其他意图', description: '未命中以上分类' },
];

const START_PRESET_QUESTIONS = [
  {
    key: 'outline_create',
    label: '设计大纲',
    prompt: '请你为这本小说设计大纲（总纲、分卷大纲、章节细纲）',
    branch: '大纲体系',
  },
  {
    key: 'world_design',
    label: '设计世界观',
    prompt: '请你根据当前小说信息，设计并完善世界观设定',
    branch: '世界观',
  },
  {
    key: 'character_design',
    label: '设计角色',
    prompt: '请你为当前小说设计核心角色与关系网',
    branch: '角色',
  },
  {
    key: 'chapter_write',
    label: '创作章节',
    prompt: '请从第1章开始创作2章，重点突出冲突和转折',
    branch: '章节创作',
  },
  {
    key: 'novel_init',
    label: '新建小说',
    prompt: '我要创建一本新小说，题材是东方玄幻，目标字数100万字',
    branch: '立项初始化',
  },
  {
    key: 'novel_qa',
    label: '小说咨询',
    prompt: '请介绍一下这本小说目前的创作进度和核心设定',
    branch: '其他咨询',
  },
];

const REUSABLE_NODE_TEMPLATES = {
  collectInfo: {
    nodeType: 'collectNode',
    icon: AlertCircle,
    inputFields: [{ name: 'required_fields', type: 'Arr<Obj>' }],
    outputFields: [
      { name: 'USER_RESPONSE', type: 'Str' },
      { name: 'SLOT_RESULT', type: 'Obj' },
      { name: 'USER_ABANDONED', type: 'Bool' },
    ],
    questionText: '请你完成下面表单的填写',
  },
  intentRecognition: {
    nodeType: 'intentNode',
    icon: Sparkles,
    inputFields: [{ name: 'query', type: 'Str' }],
    outputFields: [
      { name: 'classificationId', type: 'Int' },
      { name: 'classification', type: 'Str' },
      { name: 'requested_intents', type: 'Arr<Str>' },
      { name: 'execution_plan', type: 'Arr<Str>' },
    ],
  },
  conditionJudge: {
    nodeType: 'conditionNode',
    icon: GitBranch,
  },
  loopControl: {
    nodeType: 'loopNode',
    icon: RotateCcw,
    inputFields: [{ name: 'input', type: 'Arr<Obj>' }],
    intermediateFields: [{ name: 'variable', type: 'Obj' }],
    outputFields: [{ name: 'output', type: 'Arr<Obj>' }],
    loopConfig: {
      loopType: 'use_array',
      maxIterations: MAX_OUTLINE_LOOP,
      description: '对数组对象循环执行任务并聚合结果',
    },
  },
};

const createConditionNodeDef = ({
  id,
  title,
  position,
  inputFields,
  outputFields,
  conditions,
}) => ({
  ...REUSABLE_NODE_TEMPLATES.conditionJudge,
  id,
  title,
  position,
  inputFields,
  outputFields,
  conditions,
});

const NODE_LIBRARY_SECTIONS = [
  {
    title: '可复用节点',
    description: '业务逻辑',
    nodes: [
      {
        key: 'intentRecognition',
        name: '意图识别',
        description: '根据用户输入路由到对应分支',
      },
      {
        key: 'collectInfo',
        name: '信息收集',
        description: '运行中向用户展示表单并等待填写',
      },
      {
        key: 'conditionJudge',
        name: '条件判断',
        description: '根据 If / Else If / Else 选择分支',
      },
      {
        key: 'loopControl',
        name: '循环',
        description: '对数组对象循环执行子任务并输出聚合结果',
      },
    ],
  },
];

const TIDY_NODE_POSITIONS = {
  start: { x: 120, y: 420 },
  intent_recognition: { x: 520, y: 420 },
  init_info_check: { x: 920, y: 120 },
  init_route_gate: { x: 1300, y: 120 },
  collect_info: { x: 1680, y: 20 },
  init_collect_submit_gate: { x: 2060, y: 20 },
  init_autofill: { x: 1680, y: 220 },
  novel_init: { x: 2440, y: 120 },
  end_init: { x: 2820, y: 120 },
  world: { x: 920, y: 620 },
  world_empty_gate: { x: 1300, y: 620 },
  novel_basic_info: { x: 1680, y: 520 },
  world_designer: { x: 2060, y: 520 },
  world_info_fetch: { x: 1680, y: 720 },
  world_optimizer: { x: 2060, y: 720 },
  end_world: { x: 2440, y: 620 },
  character: { x: 920, y: 1060 },
  character_empty_gate: { x: 1300, y: 1060 },
  character_basic_info: { x: 1680, y: 960 },
  character_designer: { x: 2060, y: 960 },
  character_full_info: { x: 1680, y: 1160 },
  character_optimizer: { x: 2060, y: 1160 },
  end_character: { x: 2440, y: 1060 },
  chapter_world_load: { x: 920, y: 1520 },
  chapter_character_load: { x: 1260, y: 1520 },
  chapter_outline_load: { x: 1600, y: 1520 },
  chapter_base_info_load: { x: 1940, y: 1520 },
  chapter_position_tags: { x: 2280, y: 1520 },
  chapter_techniques_load: { x: 2620, y: 1520 },
  chapter_materials_load: { x: 2960, y: 1520 },
  chapter_style_load: { x: 3300, y: 1520 },
  chapter_memory_load: { x: 3640, y: 1520 },
  chapter_prompt_build: { x: 3980, y: 1520 },
  chapter_writer: { x: 4320, y: 1520 },
  chapter_review_opt: { x: 4660, y: 1520 },
  chapter_humanize: { x: 5000, y: 1520 },
  chapter_memory_update: { x: 5340, y: 1520 },
  chapter_persist: { x: 5680, y: 1520 },
  end_chapter: { x: 6020, y: 1520 },
  outline_ctx_load: { x: 920, y: 2260 },
  outline_ctx_gate: { x: 1300, y: 2260 },
  outline_info_pack: { x: 1680, y: 2020 },
  outline_master_designer: { x: 2060, y: 2020 },
  outline_master_format_check: { x: 2440, y: 2020 },
  outline_master_info_handler: { x: 2820, y: 2020 },
  end_outline_master: { x: 3200, y: 2020 },
  outline_volume_ready_check: { x: 1680, y: 2260 },
  outline_volume_info_pack: { x: 2060, y: 2260 },
  outline_volume_designer: { x: 2440, y: 2260 },
  outline_volume_format_check: { x: 2820, y: 2260 },
  outline_volume_info_handler: { x: 3200, y: 2260 },
  end_outline_volume: { x: 3580, y: 2260 },
  outline_opt_ready_check: { x: 1680, y: 3000 },
  outline_full_load: { x: 2060, y: 3000 },
  outline_modify_intent: { x: 2440, y: 3000 },
  outline_master_modify: { x: 2820, y: 2820 },
  outline_global_impact: { x: 3200, y: 2820 },
  outline_volume_batch_update: { x: 3580, y: 2820 },
  outline_affected_locator: { x: 4720, y: 2820 },
  outline_affected_gate: { x: 5100, y: 2820 },
  outline_cascade_update: { x: 5480, y: 2820 },
  outline_cascade_check: { x: 5860, y: 2820 },
  outline_volume_modify: { x: 2820, y: 3000 },
  outline_volume_impact: { x: 3200, y: 3000 },
  outline_volume_cross_gate: { x: 3580, y: 3000 },
  outline_adjacent_sync: { x: 3960, y: 2900 },
  outline_volume_write: { x: 4340, y: 3000 },
  outline_chapter_direct_modify: { x: 2820, y: 3180 },
  outline_neighbor_check: { x: 3200, y: 3180 },
  outline_chapter_write: { x: 3580, y: 3180 },
  outline_clarify: { x: 2820, y: 3360 },
  outline_opt_finalize: { x: 6240, y: 3000 },
  end_outline_opt: { x: 6620, y: 3000 },
  novel_introducer: { x: 920, y: 3600 },
  end_other: { x: 1300, y: 3600 },
  end: { x: 1680, y: 3940 },
};

const NODE_DEFS = [
  {
    id: 'start',
    title: 'Start',
    icon: PlayCircle,
    position: { x: 20, y: 340 },
    inputFields: [{ name: 'user_instruction', type: 'Str' }],
    outputFields: [{ name: 'workflow_context', type: 'Obj' }],
  },
  {
    ...REUSABLE_NODE_TEMPLATES.intentRecognition,
    id: 'intent_recognition',
    title: '意图识别01',
    position: { x: 380, y: 340 },
    intents: INTENT_OPTIONS,
  },
  {
    id: 'novel_introducer',
    title: '小说介绍家',
    icon: MessageSquare,
    position: { x: 760, y: 640 },
    inputFields: [
      { name: 'query', type: 'Str' },
      { name: 'novel_id', type: 'Str' },
      { name: 'conversation_history', type: 'Arr<Str>' },
    ],
    outputFields: [
      { name: 'answer', type: 'Str' },
      { name: 'tool_calls', type: 'Arr<Obj>' },
    ],
  },
  {
    id: 'init_info_check',
    title: '信息完整性判断',
    icon: Search,
    position: { x: 740, y: 10 },
    inputFields: [
      { name: 'query', type: 'Str' },
      { name: 'intent_slots', type: 'Obj' },
    ],
    outputFields: [
      { name: 'is_enough', type: 'Bool' },
      { name: 'required_fields', type: 'Arr<Obj>' },
    ],
  },
  createConditionNodeDef({
    id: 'init_route_gate',
    title: '是否可直接初始化',
    position: { x: 1060, y: 10 },
    inputFields: [{ name: 'is_enough', type: 'Bool' }],
    outputFields: [{ name: 'is_ready', type: 'Bool' }],
    conditions: {
      if: { left: 'is_enough', operator: '=', right: 'true' },
      elseIf: { left: 'required_fields.length', operator: '>', right: '0' },
      else: '默认进入信息收集',
    },
  }),
  {
    ...REUSABLE_NODE_TEMPLATES.collectInfo,
    id: 'collect_info',
    title: '信息收集01',
    position: { x: 1380, y: -80 },
  },
  createConditionNodeDef({
    id: 'init_collect_submit_gate',
    title: '用户是否提交表单',
    position: { x: 1700, y: -80 },
    inputFields: [{ name: 'user_abandoned', type: 'Bool' }],
    outputFields: [{ name: 'is_submitted', type: 'Bool' }],
    conditions: {
      if: { left: 'user_abandoned', operator: '=', right: 'false' },
      elseIf: { left: 'user_abandoned', operator: '=', right: 'true' },
      else: '默认视为已放弃',
    },
  }),
  {
    id: 'init_autofill',
    title: '信息补全',
    icon: Wand2,
    position: { x: 1380, y: 150 },
    inputFields: [
      { name: 'query', type: 'Str' },
      { name: 'required_fields', type: 'Arr<Obj>' },
      { name: 'intent_slots', type: 'Obj' },
    ],
    outputFields: [{ name: 'slot_result', type: 'Obj' }],
  },
  {
    id: 'novel_init',
    title: '小说初始化智能体',
    icon: FileEdit,
    position: { x: 2020, y: 40 },
    inputFields: [
      { name: 'query', type: 'Str' },
      { name: 'intent_slots', type: 'Obj' },
    ],
    outputFields: [{ name: 'novel_init_result', type: 'Obj' }],
  },
  {
    id: 'world',
    title: '世界观上下文加载',
    icon: Globe2,
    position: { x: 980, y: 120 },
    inputFields: [{ name: 'novel_id', type: 'Str' }],
    outputFields: [{ name: 'world_context', type: 'Obj' }],
  },
  createConditionNodeDef({
    id: 'world_empty_gate',
    title: '世界观是否为空',
    position: { x: 1280, y: 120 },
    inputFields: [{ name: 'world_context', type: 'Obj' }],
    outputFields: [{ name: 'is_empty', type: 'Bool' }],
    conditions: {
      if: { left: 'entry_count', operator: '=', right: '0' },
      elseIf: { left: 'entry_count', operator: '>', right: '0' },
      else: '默认进入优化分支',
    },
  }),
  {
    id: 'novel_basic_info',
    title: '小说基本信息获取',
    icon: BookOpen,
    position: { x: 1600, y: 20 },
    inputFields: [{ name: 'novel_id', type: 'Str' }],
    outputFields: [{ name: 'novel_basic_info', type: 'Obj' }],
  },
  {
    id: 'world_designer',
    title: '世界观设计师智能体',
    icon: Bot,
    position: { x: 1920, y: 20 },
    inputFields: [
      { name: 'novel_basic_info', type: 'Obj' },
      { name: 'query', type: 'Str' },
    ],
    outputFields: [
      { name: 'world_result', type: 'Obj' },
      { name: 'applied_operations', type: 'Arr<Obj>' },
      { name: 'available_tools', type: 'Arr<Str>' },
    ],
  },
  {
    id: 'world_info_fetch',
    title: '信息获取',
    icon: Search,
    position: { x: 1600, y: 220 },
    inputFields: [
      { name: 'novel_id', type: 'Str' },
      { name: 'world_context', type: 'Obj' },
    ],
    outputFields: [{ name: 'world_operate_context', type: 'Obj' }],
  },
  {
    id: 'world_optimizer',
    title: '世界观优化专家智能体',
    icon: Wand2,
    position: { x: 1920, y: 220 },
    inputFields: [
      { name: 'world_operate_context', type: 'Obj' },
      { name: 'query', type: 'Str' },
    ],
    outputFields: [
      { name: 'world_result', type: 'Obj' },
      { name: 'applied_operations', type: 'Arr<Obj>' },
      { name: 'available_tools', type: 'Arr<Str>' },
    ],
  },
  {
    id: 'character',
    title: '角色信息查询',
    icon: Users,
    position: { x: 980, y: 340 },
    inputFields: [{ name: 'novel_id', type: 'Str' }],
    outputFields: [{ name: 'character_context', type: 'Obj' }],
  },
  createConditionNodeDef({
    id: 'character_empty_gate',
    title: '角色信息是否为空',
    position: { x: 1280, y: 340 },
    inputFields: [{ name: 'character_context', type: 'Obj' }],
    outputFields: [{ name: 'is_empty', type: 'Bool' }],
    conditions: {
      if: { left: 'character_count', operator: '=', right: '0' },
      elseIf: { left: 'character_count', operator: '>', right: '0' },
      else: '默认进入优化分支',
    },
  }),
  {
    id: 'character_basic_info',
    title: '基础信息加载',
    icon: BookOpen,
    position: { x: 1600, y: 290 },
    inputFields: [{ name: 'novel_id', type: 'Str' }],
    outputFields: [{ name: 'character_basic_info', type: 'Obj' }],
  },
  {
    id: 'character_designer',
    title: '角色设计师智能体',
    icon: Bot,
    position: { x: 1920, y: 290 },
    inputFields: [
      { name: 'character_basic_info', type: 'Obj' },
      { name: 'query', type: 'Str' },
    ],
    outputFields: [
      { name: 'character_result', type: 'Obj' },
      { name: 'applied_operations', type: 'Arr<Obj>' },
      { name: 'available_tools', type: 'Arr<Str>' },
    ],
  },
  {
    id: 'character_full_info',
    title: '全量信息获取',
    icon: Search,
    position: { x: 1600, y: 450 },
    inputFields: [
      { name: 'novel_id', type: 'Str' },
      { name: 'character_context', type: 'Obj' },
    ],
    outputFields: [{ name: 'character_operate_context', type: 'Obj' }],
  },
  {
    id: 'character_optimizer',
    title: '角色优化专家智能体',
    icon: Wand2,
    position: { x: 1920, y: 450 },
    inputFields: [
      { name: 'character_operate_context', type: 'Obj' },
      { name: 'query', type: 'Str' },
    ],
    outputFields: [
      { name: 'character_result', type: 'Obj' },
      { name: 'applied_operations', type: 'Arr<Obj>' },
      { name: 'available_tools', type: 'Arr<Str>' },
    ],
  },
  {
    id: 'chapter_world_load',
    title: '章节世界观上下文加载',
    icon: Globe2,
    position: { x: 980, y: 520 },
    inputFields: [{ name: 'novel_id', type: 'Str' }],
    outputFields: [{ name: 'world_context', type: 'Obj' }],
  },
  {
    id: 'chapter_character_load',
    title: '章节角色上下文加载',
    icon: Users,
    position: { x: 1280, y: 520 },
    inputFields: [{ name: 'novel_id', type: 'Str' }],
    outputFields: [{ name: 'character_context', type: 'Obj' }],
  },
  {
    id: 'chapter_outline_load',
    title: '章节大纲上下文加载',
    icon: Layers,
    position: { x: 1580, y: 520 },
    inputFields: [
      { name: 'novel_id', type: 'Str' },
      { name: 'chapter', type: 'Int' },
      { name: 'world_context', type: 'Obj' },
      { name: 'character_context', type: 'Obj' },
    ],
    outputFields: [{ name: 'outline_context', type: 'Obj' }],
  },
  {
    id: 'outline_ctx_load',
    title: '大纲上下文加载',
    icon: Layers,
    position: { x: 980, y: 560 },
    inputFields: [{ name: 'novel_id', type: 'Str' }],
    outputFields: [{ name: 'outline_context_all', type: 'Obj' }],
  },
  {
    ...REUSABLE_NODE_TEMPLATES.intentRecognition,
    id: 'outline_ctx_gate',
    title: '大纲意图识别',
    position: { x: 1320, y: 560 },
    inputFields: [
      { name: 'outline_context_all', type: 'Obj' },
      { name: 'query', type: 'Str' },
    ],
    intents: [
      { key: 'create_master', name: '创建小说总纲' },
      { key: 'create_volume', name: '创建分卷大纲' },
      { key: 'create_chapter', name: '创建章节细纲' },
      { key: 'optimize', name: '优化大纲' },
    ],
    outputFields: [
      { name: 'classificationId', type: 'Int' },
      { name: 'classification', type: 'Str' },
      { name: 'requested_intents', type: 'Arr<Str>' },
      { name: 'execution_plan', type: 'Arr<Str>' },
      { name: 'target_volumes', type: 'Arr<Int>' },
      { name: 'target_chapters', type: 'Arr<Int>' },
    ],
  },
  {
    id: 'outline_info_pack',
    title: '总纲信息收集与整合',
    icon: Search,
    position: { x: 1640, y: 380 },
    inputFields: [{ name: 'novel_id', type: 'Str' }],
    outputFields: [
      { name: 'genre', type: 'Str' },
      { name: 'total_word_count', type: 'Str' },
      { name: 'synopsis', type: 'Str' },
      { name: 'character_profiles', type: 'Str' },
      { name: 'worldview', type: 'Str' },
    ],
  },
  {
    id: 'outline_master_designer',
    title: '总纲设计师智能体',
    icon: Bot,
    position: { x: 1960, y: 380 },
    inputFields: [
      { name: 'genre', type: 'Str' },
      { name: 'total_word_count', type: 'Str' },
      { name: 'synopsis', type: 'Str' },
      { name: 'character_profiles', type: 'Str' },
      { name: 'worldview', type: 'Str' },
    ],
    outputFields: [
      { name: 'master_outline', type: 'Obj' },
      { name: 'master_outline_document', type: 'Obj' },
    ],
  },
  createConditionNodeDef({
    id: 'outline_master_format_check',
    title: '格式校验与完整性校验',
    position: { x: 2280, y: 380 },
    inputFields: [{ name: 'master_outline_document', type: 'Obj' }],
    outputFields: [{ name: 'is_valid', type: 'Bool' }],
    conditions: {
      if: { left: 'is_valid', operator: '=', right: 'true' },
      else: '进入信息处理并修正后重检',
    },
  }),
  {
    id: 'outline_master_info_handler',
    title: '信息处理节点',
    icon: Wand2,
    position: { x: 2600, y: 380 },
    inputFields: [
      { name: 'master_outline_document', type: 'Obj' },
      { name: 'issues', type: 'Arr<Obj>' },
    ],
    outputFields: [{ name: 'master_outline_document', type: 'Obj' }],
  },
  createConditionNodeDef({
    id: 'outline_volume_ready_check',
    title: '分卷前置依赖校验',
    position: { x: 1640, y: 560 },
    inputFields: [{ name: 'outline_context_all', type: 'Obj' }],
    outputFields: [{ name: 'is_ready', type: 'Bool' }],
    conditions: {
      if: { left: 'is_ready', operator: '=', right: 'true' },
      else: '提示缺失依赖并终止',
    },
  }),
  {
    id: 'outline_volume_info_pack',
    title: '分卷信息收集与整合',
    icon: Search,
    position: { x: 1960, y: 560 },
    inputFields: [{ name: 'outline_context_all', type: 'Obj' }],
    outputFields: [
      { name: 'genre', type: 'Str' },
      { name: 'total_word_count', type: 'Str' },
      { name: 'synopsis', type: 'Str' },
      { name: 'core_theme', type: 'Str' },
      { name: 'master_outline', type: 'Str' },
      { name: 'character_profiles', type: 'Str' },
      { name: 'worldview', type: 'Str' },
    ],
  },
  {
    id: 'outline_volume_designer',
    title: '分卷大纲设计师智能体',
    icon: Bot,
    position: { x: 2280, y: 560 },
    inputFields: [
      { name: 'genre', type: 'Str' },
      { name: 'total_word_count', type: 'Str' },
      { name: 'synopsis', type: 'Str' },
      { name: 'core_theme', type: 'Str' },
      { name: 'master_outline', type: 'Str' },
      { name: 'character_profiles', type: 'Str' },
      { name: 'worldview', type: 'Str' },
    ],
    outputFields: [
      { name: 'volume_outlines', type: 'Arr<Obj>' },
      { name: 'inter_volume_connections', type: 'Arr<Obj>' },
      { name: 'global_foreshadowing_map', type: 'Arr<Obj>' },
      { name: 'volume_outline_document', type: 'Obj' },
    ],
  },
  createConditionNodeDef({
    id: 'outline_volume_format_check',
    title: '格式校验与完整性校验',
    position: { x: 2600, y: 560 },
    inputFields: [{ name: 'volume_outline_document', type: 'Obj' }],
    outputFields: [{ name: 'is_valid', type: 'Bool' }],
    conditions: {
      if: { left: 'is_valid', operator: '=', right: 'true' },
      else: '进入信息处理并修正后重检',
    },
  }),
  {
    id: 'outline_volume_info_handler',
    title: '信息处理节点',
    icon: Wand2,
    position: { x: 2920, y: 560 },
    inputFields: [
      { name: 'volume_outline_document', type: 'Obj' },
      { name: 'issues', type: 'Arr<Obj>' },
    ],
    outputFields: [{ name: 'volume_outline_document', type: 'Obj' }],
  },
  createConditionNodeDef({
    id: 'outline_chapter_ready_check',
    title: '细纲前置依赖校验',
    position: { x: 1640, y: 760 },
    inputFields: [{ name: 'outline_context_all', type: 'Obj' }],
    outputFields: [{ name: 'is_ready', type: 'Bool' }],
    conditions: {
      if: { left: 'is_ready', operator: '=', right: 'true' },
      else: '提示缺失依赖并终止',
    },
  }),
  {
    id: 'outline_chapter_info_pack',
    title: '细纲信息收集与整合',
    icon: Search,
    position: { x: 1960, y: 760 },
    inputFields: [{ name: 'outline_context_all', type: 'Obj' }],
    outputFields: [
      { name: 'target_volume_number', type: 'Int' },
      { name: 'remaining_chapter_count', type: 'Int' },
      { name: 'next_chapter_no', type: 'Int' },
    ],
  },
  {
    id: 'outline_loop_source',
    title: '循环输入源准备',
    icon: Layers,
    position: { x: 2280, y: 760 },
    inputFields: [{ name: 'volume_outlines', type: 'Arr<Obj>' }],
    outputFields: [{ name: 'loop_input', type: 'Arr<Obj>' }],
  },
  {
    ...REUSABLE_NODE_TEMPLATES.loopControl,
    id: 'outline_loop',
    title: '按卷循环生成细纲',
    position: { x: 2600, y: 760 },
  },
  createConditionNodeDef({
    id: 'outline_opt_ready_check',
    title: '优化前置完整性校验',
    position: { x: 1640, y: 1160 },
    inputFields: [{ name: 'outline_context_all', type: 'Obj' }],
    outputFields: [{ name: 'is_ready', type: 'Bool' }],
    conditions: {
      if: { left: 'is_ready', operator: '=', right: 'true' },
      else: '提示缺失依赖并终止',
    },
  }),
  {
    id: 'outline_full_load',
    title: '优化数据加载与整合',
    icon: BookOpen,
    position: { x: 1960, y: 1160 },
    inputFields: [{ name: 'novel_id', type: 'Str' }],
    outputFields: [{ name: 'outline_full_tree', type: 'Obj' }],
  },
  {
    ...REUSABLE_NODE_TEMPLATES.intentRecognition,
    id: 'outline_modify_intent',
    title: '意图识别01（大纲修改）',
    position: { x: 2280, y: 1160 },
    intents: [
      { key: 'master', name: '总纲修改' },
      { key: 'volume', name: '分卷修改' },
      { key: 'chapter', name: '细纲修改' },
      { key: 'unknown', name: '意图不明' },
    ],
    outputFields: [
      { name: 'classificationId', type: 'Int' },
      { name: 'classification', type: 'Str' },
      { name: 'requested_intents', type: 'Arr<Str>' },
      { name: 'execution_plan', type: 'Arr<Str>' },
      { name: 'modify_intent', type: 'Obj' },
    ],
  },
  {
    id: 'outline_master_modify',
    title: '总纲修改智能体',
    icon: Wand2,
    position: { x: 2280, y: 640 },
    inputFields: [{ name: 'master_outline', type: 'Obj' }],
    outputFields: [{ name: 'master_diff', type: 'Obj' }],
  },
  {
    id: 'outline_global_impact',
    title: '全局影响分析',
    icon: Search,
    position: { x: 2600, y: 640 },
    inputFields: [{ name: 'master_diff', type: 'Obj' }],
    outputFields: [{ name: 'affected_volumes', type: 'Arr<Obj>' }],
  },
  {
    id: 'outline_volume_batch_update',
    title: '分卷大纲批量更新',
    icon: FileEdit,
    position: { x: 2920, y: 640 },
    inputFields: [{ name: 'affected_volumes', type: 'Arr<Obj>' }],
    outputFields: [{ name: 'updated_volumes', type: 'Arr<Obj>' }],
  },
  {
    id: 'outline_volume_modify',
    title: '分卷大纲修改智能体',
    icon: Wand2,
    position: { x: 2280, y: 840 },
    inputFields: [{ name: 'volume_outline', type: 'Obj' }],
    outputFields: [{ name: 'volume_diff', type: 'Obj' }],
  },
  {
    id: 'outline_volume_impact',
    title: '影响范围分析',
    icon: Search,
    position: { x: 2600, y: 840 },
    inputFields: [{ name: 'volume_diff', type: 'Obj' }],
    outputFields: [{ name: 'affected_chapters', type: 'Arr<Obj>' }],
  },
  createConditionNodeDef({
    id: 'outline_volume_cross_gate',
    title: '跨卷影响检测',
    position: { x: 2920, y: 840 },
    inputFields: [{ name: 'volume_diff', type: 'Obj' }],
    outputFields: [{ name: 'needs_adjacent_sync', type: 'Bool' }],
    conditions: {
      if: { left: 'needs_adjacent_sync', operator: '=', right: 'true' },
      else: '直接写入',
    },
  }),
  {
    id: 'outline_adjacent_sync',
    title: '相邻卷钩子同步',
    icon: GitBranch,
    position: { x: 3240, y: 780 },
    inputFields: [{ name: 'volume_diff', type: 'Obj' }],
    outputFields: [{ name: 'adjacent_sync_result', type: 'Obj' }],
  },
  {
    id: 'outline_volume_write',
    title: '分卷大纲写入',
    icon: FileEdit,
    position: { x: 3560, y: 840 },
    inputFields: [{ name: 'updated_volume_outline', type: 'Obj' }],
    outputFields: [{ name: 'volume_write_result', type: 'Obj' }],
  },
  {
    id: 'outline_chapter_direct_modify',
    title: '细纲定向修改智能体',
    icon: Wand2,
    position: { x: 2280, y: 1040 },
    inputFields: [{ name: 'target_chapters', type: 'Arr<Int>' }],
    outputFields: [{ name: 'chapter_patch_result', type: 'Obj' }],
  },
  {
    id: 'outline_neighbor_check',
    title: '邻章钩子一致性校验',
    icon: Search,
    position: { x: 2600, y: 1040 },
    inputFields: [{ name: 'chapter_patch_result', type: 'Obj' }],
    outputFields: [{ name: 'neighbor_patch', type: 'Obj' }],
  },
  {
    id: 'outline_chapter_write',
    title: '细纲写入',
    icon: FileEdit,
    position: { x: 2920, y: 1040 },
    inputFields: [{ name: 'neighbor_patch', type: 'Obj' }],
    outputFields: [{ name: 'chapter_write_result', type: 'Obj' }],
  },
  {
    id: 'outline_clarify',
    title: '修改澄清提问',
    icon: MessageSquare,
    position: { x: 2280, y: 1180 },
    inputFields: [{ name: 'query', type: 'Str' }],
    outputFields: [{ name: 'clarify_message', type: 'Str' }],
  },
  {
    id: 'outline_affected_locator',
    title: '受影响细纲精准定位',
    icon: Search,
    position: { x: 3880, y: 760 },
    inputFields: [{ name: 'affected_volumes', type: 'Arr<Obj>' }],
    outputFields: [{ name: 'affected_chapters', type: 'Arr<Obj>' }],
  },
  createConditionNodeDef({
    id: 'outline_affected_gate',
    title: '是否存在受影响细纲',
    position: { x: 4200, y: 760 },
    inputFields: [{ name: 'affected_chapters', type: 'Arr<Obj>' }],
    outputFields: [{ name: 'has_affected_chapters', type: 'Bool' }],
    conditions: {
      if: { left: 'affected_count', operator: '>', right: '0' },
      else: '无受影响章节',
    },
  }),
  {
    id: 'outline_cascade_update',
    title: '细纲级联更新智能体',
    icon: Bot,
    position: { x: 4520, y: 700 },
    inputFields: [{ name: 'affected_chapters', type: 'Arr<Obj>' }],
    outputFields: [{ name: 'cascade_result', type: 'Obj' }],
  },
  createConditionNodeDef({
    id: 'outline_cascade_check',
    title: '连贯性二次校验',
    position: { x: 4840, y: 700 },
    inputFields: [{ name: 'cascade_result', type: 'Obj' }],
    outputFields: [{ name: 'cascade_passed', type: 'Bool' }],
    conditions: {
      if: { left: 'issue_count', operator: '=', right: '0' },
      else: '返回级联更新补修',
    },
  }),
  {
    id: 'outline_opt_finalize',
    title: '版本化持久化终止',
    icon: Power,
    position: { x: 5160, y: 760 },
    inputFields: [{ name: 'outline_update_payload', type: 'Obj' }],
    outputFields: [{ name: 'version_snapshot', type: 'Obj' }],
  },
  {
    id: 'chapter_base_info_load',
    title: '章节基础信息加载',
    icon: Layers,
    position: { x: 1320, y: 340 },
    inputFields: [{ name: 'chapter_number', type: 'Int' }],
    outputFields: [{ name: 'chapter_base_info', type: 'Obj' }],
  },
  {
    id: 'chapter_position_tags',
    title: '章节位置感知与标签生成',
    icon: Search,
    position: { x: 1640, y: 340 },
    inputFields: [{ name: 'chapter_base_info', type: 'Obj' }],
    outputFields: [{ name: 'position_info', type: 'Obj' }],
  },
  {
    id: 'chapter_techniques_load',
    title: '写作技巧动态加载',
    icon: Wand2,
    position: { x: 1960, y: 340 },
    inputFields: [{ name: 'position_info', type: 'Obj' }],
    outputFields: [{ name: 'techniques_info', type: 'Obj' }],
  },
  {
    id: 'chapter_materials_load',
    title: '素材动态加载',
    icon: BookOpen,
    position: { x: 2280, y: 340 },
    inputFields: [{ name: 'chapter_base_info', type: 'Obj' }],
    outputFields: [{ name: 'materials_info', type: 'Obj' }],
  },
  {
    id: 'chapter_style_load',
    title: '写作风格加载',
    icon: Sparkles,
    position: { x: 2600, y: 340 },
    inputFields: [{ name: 'style_id', type: 'Str' }],
    outputFields: [{ name: 'style_info', type: 'Obj' }],
  },
  {
    id: 'chapter_memory_load',
    title: '记忆架构加载',
    icon: Layers,
    position: { x: 2920, y: 340 },
    inputFields: [{ name: 'chapter_base_info', type: 'Obj' }],
    outputFields: [{ name: 'memory_info', type: 'Obj' }],
  },
  {
    id: 'chapter_prompt_build',
    title: '上下文整合与提示词构建',
    icon: FileEdit,
    position: { x: 3240, y: 340 },
    inputFields: [{ name: 'context_bundle', type: 'Obj' }],
    outputFields: [{ name: 'prompt_info', type: 'Obj' }],
  },
  {
    id: 'chapter_writer',
    title: '章节撰写智能体',
    icon: Bot,
    position: { x: 3560, y: 220 },
    inputFields: [{ name: 'prompt_info', type: 'Obj' }],
    outputFields: [{ name: 'draft_info', type: 'Obj' }],
  },
  {
    id: 'chapter_review_opt',
    title: '评阅优化节点',
    icon: Search,
    position: { x: 3880, y: 220 },
    inputFields: [{ name: 'draft_info', type: 'Obj' }],
    outputFields: [{ name: 'reviewed_info', type: 'Obj' }],
  },
  {
    id: 'chapter_humanize',
    title: '去AI痕迹智能体',
    icon: Wand2,
    position: { x: 4200, y: 220 },
    inputFields: [{ name: 'reviewed_info', type: 'Obj' }],
    outputFields: [{ name: 'final_text_info', type: 'Obj' }],
  },
  {
    id: 'chapter_memory_update',
    title: '记忆状态更新',
    icon: RotateCcw,
    position: { x: 4520, y: 220 },
    inputFields: [{ name: 'final_text_info', type: 'Obj' }],
    outputFields: [{ name: 'memory_update_result', type: 'Obj' }],
  },
  {
    id: 'chapter_persist',
    title: '章节存储与编辑器写入',
    icon: FileEdit,
    position: { x: 4840, y: 220 },
    inputFields: [{ name: 'final_text_info', type: 'Obj' }],
    outputFields: [{ name: 'persist_result', type: 'Obj' }],
  },
  {
    id: 'end_init',
    title: '立项结束',
    icon: Power,
    position: { x: 3560, y: 40 },
    inputFields: [{ name: 'workflow_summary', type: 'Obj' }],
    outputFields: [{ name: 'final_result', type: 'Obj' }],
  },
  {
    id: 'end_world',
    title: '世界观结束',
    icon: Power,
    position: { x: 3560, y: 120 },
    inputFields: [{ name: 'workflow_summary', type: 'Obj' }],
    outputFields: [{ name: 'final_result', type: 'Obj' }],
  },
  {
    id: 'end_character',
    title: '角色结束',
    icon: Power,
    position: { x: 3560, y: 200 },
    inputFields: [{ name: 'workflow_summary', type: 'Obj' }],
    outputFields: [{ name: 'final_result', type: 'Obj' }],
  },
  {
    id: 'end_chapter',
    title: '章节结束',
    icon: Power,
    position: { x: 3560, y: 280 },
    inputFields: [{ name: 'workflow_summary', type: 'Obj' }],
    outputFields: [{ name: 'final_result', type: 'Obj' }],
  },
  {
    id: 'end_outline_master',
    title: '总纲结束',
    icon: Power,
    position: { x: 3560, y: 360 },
    inputFields: [{ name: 'workflow_summary', type: 'Obj' }],
    outputFields: [{ name: 'final_result', type: 'Obj' }],
  },
  {
    id: 'end_outline_volume',
    title: '分卷结束',
    icon: Power,
    position: { x: 3560, y: 440 },
    inputFields: [{ name: 'workflow_summary', type: 'Obj' }],
    outputFields: [{ name: 'final_result', type: 'Obj' }],
  },
  {
    id: 'end_outline_chapter',
    title: '细纲结束',
    icon: Power,
    position: { x: 3560, y: 520 },
    inputFields: [{ name: 'workflow_summary', type: 'Obj' }],
    outputFields: [{ name: 'final_result', type: 'Obj' }],
  },
  {
    id: 'end_outline_opt',
    title: '大纲优化结束',
    icon: Power,
    position: { x: 3560, y: 600 },
    inputFields: [{ name: 'workflow_summary', type: 'Obj' }],
    outputFields: [{ name: 'final_result', type: 'Obj' }],
  },
  {
    id: 'end_other',
    title: '咨询结束',
    icon: Power,
    position: { x: 3560, y: 680 },
    inputFields: [{ name: 'workflow_summary', type: 'Obj' }],
    outputFields: [{ name: 'final_result', type: 'Obj' }],
  },
  {
    id: 'end',
    title: 'End',
    icon: Power,
    position: { x: 3560, y: 230 },
    inputFields: [{ name: 'workflow_summary', type: 'Obj' }],
    outputFields: [{ name: 'final_result', type: 'Obj' }],
  },
];

const EDGE_DEFS = [
  { id: 'e-start-intent', source: 'start', target: 'intent_recognition' },
  { id: 'e-intent-init', source: 'intent_recognition', sourceHandle: 'intent-novel_init', target: 'init_info_check', label: '立项' },
  { id: 'e-init-check-route', source: 'init_info_check', target: 'init_route_gate' },
  { id: 'e-init-route-direct', source: 'init_route_gate', sourceHandle: 'if', target: 'novel_init', label: '信息充分' },
  { id: 'e-init-route-collect', source: 'init_route_gate', sourceHandle: 'else', target: 'collect_info', label: '信息不足' },
  { id: 'e-collect-submit-gate', source: 'collect_info', target: 'init_collect_submit_gate' },
  { id: 'e-submit-gate-init', source: 'init_collect_submit_gate', sourceHandle: 'if', target: 'novel_init', label: '已提交' },
  { id: 'e-submit-gate-autofill', source: 'init_collect_submit_gate', sourceHandle: 'else', target: 'init_autofill', label: '放弃提交' },
  { id: 'e-autofill-init', source: 'init_autofill', target: 'novel_init' },
  { id: 'e-intent-character', source: 'intent_recognition', sourceHandle: 'intent-character_mgmt', target: 'character', label: '角色' },
  { id: 'e-intent-world', source: 'intent_recognition', sourceHandle: 'intent-world_building', target: 'world', label: '世界观' },
  { id: 'e-intent-outline', source: 'intent_recognition', sourceHandle: 'intent-outline_pipeline', target: 'outline_ctx_load', label: '大纲' },
  { id: 'e-intent-chapter', source: 'intent_recognition', sourceHandle: 'intent-chapter_writing', target: 'chapter_world_load', label: '章节创作' },
  { id: 'e-intent-other', source: 'intent_recognition', sourceHandle: 'intent-other', target: 'novel_introducer', label: '其他咨询' },
  { id: 'e-introducer-end', source: 'novel_introducer', target: 'end_other' },
  { id: 'e-init-end', source: 'novel_init', target: 'end_init' },
  { id: 'e-world-empty-gate', source: 'world', target: 'world_empty_gate' },
  { id: 'e-world-empty-new', source: 'world_empty_gate', sourceHandle: 'if', target: 'novel_basic_info', label: '为空' },
  { id: 'e-world-empty-opt', source: 'world_empty_gate', sourceHandle: 'else', target: 'world_info_fetch', label: '不为空' },
  { id: 'e-basic-world-designer', source: 'novel_basic_info', target: 'world_designer' },
  { id: 'e-world-info-opt', source: 'world_info_fetch', target: 'world_optimizer' },
  { id: 'e-world-designer-end', source: 'world_designer', target: 'end_world' },
  { id: 'e-world-optimizer-end', source: 'world_optimizer', target: 'end_world' },
  { id: 'e-character-empty-gate', source: 'character', target: 'character_empty_gate' },
  { id: 'e-character-empty-new', source: 'character_empty_gate', sourceHandle: 'if', target: 'character_basic_info', label: '为空' },
  { id: 'e-character-empty-opt', source: 'character_empty_gate', sourceHandle: 'else', target: 'character_full_info', label: '不为空' },
  { id: 'e-character-basic-designer', source: 'character_basic_info', target: 'character_designer' },
  { id: 'e-character-full-optimizer', source: 'character_full_info', target: 'character_optimizer' },
  { id: 'e-character-designer-end', source: 'character_designer', target: 'end_character' },
  { id: 'e-character-optimizer-end', source: 'character_optimizer', target: 'end_character' },
  { id: 'e-outline-ctx-gate', source: 'outline_ctx_load', target: 'outline_ctx_gate' },
  { id: 'e-outline-intent-master-create', source: 'outline_ctx_gate', sourceHandle: 'intent-create_master', target: 'outline_info_pack', label: '总纲创作' },
  { id: 'e-outline-intent-volume-create', source: 'outline_ctx_gate', sourceHandle: 'intent-create_volume', target: 'outline_volume_ready_check', label: '分卷创作' },
  { id: 'e-outline-intent-chapter-create', source: 'outline_ctx_gate', sourceHandle: 'intent-create_chapter', target: 'outline_chapter_ready_check', label: '细纲创作' },
  { id: 'e-outline-intent-optimize', source: 'outline_ctx_gate', sourceHandle: 'intent-optimize', target: 'outline_opt_ready_check', label: '优化' },
  { id: 'e-outline-info-master', source: 'outline_info_pack', target: 'outline_master_designer' },
  { id: 'e-outline-master-check', source: 'outline_master_designer', target: 'outline_master_format_check' },
  { id: 'e-outline-master-check-pass', source: 'outline_master_format_check', sourceHandle: 'if', target: 'end_outline_master', label: '校验通过' },
  { id: 'e-outline-master-check-fix', source: 'outline_master_format_check', sourceHandle: 'else', target: 'outline_master_info_handler', label: '校验未通过' },
  { id: 'e-outline-master-fix-recheck', source: 'outline_master_info_handler', target: 'outline_master_format_check', label: '修正后重检' },
  { id: 'e-outline-volume-ready-pack', source: 'outline_volume_ready_check', sourceHandle: 'if', target: 'outline_volume_info_pack', label: '依赖满足' },
  { id: 'e-outline-volume-block-end', source: 'outline_volume_ready_check', sourceHandle: 'else', target: 'end_outline_volume', label: '缺少依赖' },
  { id: 'e-outline-volume-pack-designer', source: 'outline_volume_info_pack', target: 'outline_volume_designer' },
  { id: 'e-outline-volume-check', source: 'outline_volume_designer', target: 'outline_volume_format_check' },
  { id: 'e-outline-volume-check-pass', source: 'outline_volume_format_check', sourceHandle: 'if', target: 'end_outline_volume', label: '校验通过' },
  { id: 'e-outline-volume-check-fix', source: 'outline_volume_format_check', sourceHandle: 'else', target: 'outline_volume_info_handler', label: '校验未通过' },
  { id: 'e-outline-volume-fix-recheck', source: 'outline_volume_info_handler', target: 'outline_volume_format_check', label: '修正后重检' },
  { id: 'e-outline-chapter-ready-pack', source: 'outline_chapter_ready_check', sourceHandle: 'if', target: 'outline_chapter_info_pack', label: '依赖满足' },
  { id: 'e-outline-chapter-block-end', source: 'outline_chapter_ready_check', sourceHandle: 'else', target: 'end_outline_chapter', label: '缺少依赖' },
  { id: 'e-outline-chapter-pack-loop-source', source: 'outline_chapter_info_pack', target: 'outline_loop_source' },
  { id: 'e-outline-loop-source-loop', source: 'outline_loop_source', target: 'outline_loop' },
  { id: 'e-outline-loop-end', source: 'outline_loop', target: 'end_outline_chapter', label: '细纲完成' },
  { id: 'e-outline-opt-ready-full-load', source: 'outline_opt_ready_check', sourceHandle: 'if', target: 'outline_full_load', label: '整体完整' },
  { id: 'e-outline-opt-block-end', source: 'outline_opt_ready_check', sourceHandle: 'else', target: 'end_outline_opt', label: '缺少依赖' },
  { id: 'e-outline-full-intent', source: 'outline_full_load', target: 'outline_modify_intent' },
  { id: 'e-outline-intent-master', source: 'outline_modify_intent', sourceHandle: 'intent-master', target: 'outline_master_modify', label: '总纲' },
  { id: 'e-outline-intent-volume', source: 'outline_modify_intent', sourceHandle: 'intent-volume', target: 'outline_volume_modify', label: '分卷' },
  { id: 'e-outline-intent-chapter', source: 'outline_modify_intent', sourceHandle: 'intent-chapter', target: 'outline_chapter_direct_modify', label: '细纲' },
  { id: 'e-outline-intent-unknown', source: 'outline_modify_intent', sourceHandle: 'intent-unknown', target: 'outline_clarify', label: '意图不明' },
  { id: 'e-outline-master-impact', source: 'outline_master_modify', target: 'outline_global_impact' },
  { id: 'e-outline-impact-batch', source: 'outline_global_impact', target: 'outline_volume_batch_update' },
  { id: 'e-outline-batch-locator', source: 'outline_volume_batch_update', target: 'outline_affected_locator' },
  { id: 'e-outline-volume-impact', source: 'outline_volume_modify', target: 'outline_volume_impact' },
  { id: 'e-outline-volume-impact-cross', source: 'outline_volume_impact', target: 'outline_volume_cross_gate' },
  { id: 'e-outline-cross-sync', source: 'outline_volume_cross_gate', sourceHandle: 'if', target: 'outline_adjacent_sync', label: '有跨卷影响' },
  { id: 'e-outline-cross-write', source: 'outline_volume_cross_gate', sourceHandle: 'else', target: 'outline_volume_write', label: '无跨卷影响' },
  { id: 'e-outline-sync-write', source: 'outline_adjacent_sync', target: 'outline_volume_write' },
  { id: 'e-outline-volume-write-locator', source: 'outline_volume_write', target: 'outline_affected_locator' },
  { id: 'e-outline-direct-neighbor', source: 'outline_chapter_direct_modify', target: 'outline_neighbor_check' },
  { id: 'e-outline-neighbor-write', source: 'outline_neighbor_check', target: 'outline_chapter_write' },
  { id: 'e-outline-write-finalize', source: 'outline_chapter_write', target: 'outline_opt_finalize' },
  { id: 'e-outline-clarify-finalize', source: 'outline_clarify', target: 'outline_opt_finalize' },
  { id: 'e-outline-locator-gate', source: 'outline_affected_locator', target: 'outline_affected_gate' },
  { id: 'e-outline-gate-cascade', source: 'outline_affected_gate', sourceHandle: 'if', target: 'outline_cascade_update', label: '有影响章节' },
  { id: 'e-outline-gate-finalize', source: 'outline_affected_gate', sourceHandle: 'else', target: 'outline_opt_finalize', label: '无影响章节' },
  { id: 'e-outline-cascade-check', source: 'outline_cascade_update', target: 'outline_cascade_check' },
  { id: 'e-outline-check-finalize', source: 'outline_cascade_check', sourceHandle: 'if', target: 'outline_opt_finalize', label: '校验通过' },
  { id: 'e-outline-check-manual-finalize', source: 'outline_cascade_check', sourceHandle: 'else', target: 'outline_opt_finalize', label: '人工复查后收束' },
  { id: 'e-outline-finalize-end', source: 'outline_opt_finalize', target: 'end_outline_opt', label: '优化完成' },
  { id: 'e-chapter-world-character', source: 'chapter_world_load', target: 'chapter_character_load' },
  { id: 'e-chapter-character-outline', source: 'chapter_character_load', target: 'chapter_outline_load' },
  { id: 'e-chapter-outline-base', source: 'chapter_outline_load', target: 'chapter_base_info_load' },
  { id: 'e-chapter-base-position', source: 'chapter_base_info_load', target: 'chapter_position_tags' },
  { id: 'e-chapter-position-tech', source: 'chapter_position_tags', target: 'chapter_techniques_load' },
  { id: 'e-chapter-tech-material', source: 'chapter_techniques_load', target: 'chapter_materials_load' },
  { id: 'e-chapter-material-style', source: 'chapter_materials_load', target: 'chapter_style_load' },
  { id: 'e-chapter-style-memory', source: 'chapter_style_load', target: 'chapter_memory_load' },
  { id: 'e-chapter-memory-prompt', source: 'chapter_memory_load', target: 'chapter_prompt_build' },
  { id: 'e-chapter-prompt-write', source: 'chapter_prompt_build', target: 'chapter_writer' },
  { id: 'e-chapter-write-review', source: 'chapter_writer', target: 'chapter_review_opt' },
  { id: 'e-chapter-review-humanize', source: 'chapter_review_opt', target: 'chapter_humanize' },
  { id: 'e-chapter-humanize-memory-update', source: 'chapter_humanize', target: 'chapter_memory_update' },
  { id: 'e-chapter-memory-update-persist', source: 'chapter_memory_update', target: 'chapter_persist' },
  { id: 'e-chapter-persist-end', source: 'chapter_persist', target: 'end_chapter' },
];

const CHAPTER_CONTEXT_NODE_IDS = [
  'chapter_world_load',
  'chapter_character_load',
  'chapter_outline_load',
];

const OUTLINE_PIPELINE_NODE_IDS = [
  'outline_ctx_load',
  'outline_ctx_gate',
  'outline_info_pack',
  'outline_master_designer',
  'outline_master_format_check',
  'outline_master_info_handler',
  'outline_volume_ready_check',
  'outline_volume_info_pack',
  'outline_volume_designer',
  'outline_volume_format_check',
  'outline_volume_info_handler',
  'outline_chapter_ready_check',
  'outline_chapter_info_pack',
  'outline_loop_source',
  'outline_loop',
  'outline_opt_ready_check',
  'outline_full_load',
  'outline_modify_intent',
  'outline_master_modify',
  'outline_global_impact',
  'outline_volume_batch_update',
  'outline_volume_modify',
  'outline_volume_impact',
  'outline_volume_cross_gate',
  'outline_adjacent_sync',
  'outline_volume_write',
  'outline_chapter_direct_modify',
  'outline_neighbor_check',
  'outline_chapter_write',
  'outline_clarify',
  'outline_affected_locator',
  'outline_affected_gate',
  'outline_cascade_update',
  'outline_cascade_check',
  'outline_opt_finalize',
];

const CHAPTER_PIPELINE_NODE_IDS = [
  'chapter_base_info_load',
  'chapter_position_tags',
  'chapter_techniques_load',
  'chapter_materials_load',
  'chapter_style_load',
  'chapter_memory_load',
  'chapter_prompt_build',
  'chapter_writer',
  'chapter_review_opt',
  'chapter_humanize',
  'chapter_memory_update',
  'chapter_persist',
];

const CHAPTER_WORKFLOW_NODE_IDS = [
  ...CHAPTER_CONTEXT_NODE_IDS,
  ...CHAPTER_PIPELINE_NODE_IDS,
];

const WORKFLOW_TERMINATED_ERROR = '__WORKFLOW_TERMINATED__';

const snapValueToGrid = (value, gridSize = WORKFLOW_GRID_SIZE) => {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    return 0;
  }
  return Math.round(numeric / gridSize) * gridSize;
};

const snapPositionToGrid = (position, gridSize = WORKFLOW_GRID_SIZE) => ({
  x: snapValueToGrid(position?.x, gridSize),
  y: snapValueToGrid(position?.y, gridSize),
});

const expandTidyNodePosition = (position) => {
  const baseX = Number(position?.x) || 0;
  const baseY = Number(position?.y) || 0;
  return {
    x: TIDY_LAYOUT_ORIGIN.x + (baseX - TIDY_LAYOUT_ORIGIN.x) * TIDY_LAYOUT_SCALE_X,
    y: TIDY_LAYOUT_ORIGIN.y + (baseY - TIDY_LAYOUT_ORIGIN.y) * TIDY_LAYOUT_SCALE_Y,
  };
};

const createDefaultNodePositions = () => NODE_DEFS.reduce((acc, node) => {
  const basePosition = TIDY_NODE_POSITIONS[node.id] || node.position;
  acc[node.id] = snapPositionToGrid(expandTidyNodePosition(basePosition));
  return acc;
}, {});

const createDefaultLoopBodyLayouts = () => {
  const layouts = {};
  NODE_DEFS.forEach((node) => {
    if (node.nodeType !== 'loopNode') {
      return;
    }
    const loopNodes = Array.isArray(node.loopBodyNodes) ? node.loopBodyNodes : [];
    const loopEdges = Array.isArray(node.loopBodyEdges) ? node.loopBodyEdges : [];
    layouts[node.id] = {
      nodes: loopNodes.map((item, index) => ({
        id: item.id,
        x: snapValueToGrid(Number(item?.position?.x) || 24 + index * 24, LOOP_BODY_GRID_SIZE),
        y: snapValueToGrid(Number(item?.position?.y) || 24 + index * 24, LOOP_BODY_GRID_SIZE),
      })),
      edges: loopEdges.map((edge, index) => ({
        id: edge.id || `${node.id}-edge-${index + 1}`,
        source: edge.source,
        target: edge.target,
        label: edge.label || '',
      })),
    };
  });
  return layouts;
};

const mergeLoopBodyLayouts = (baseLayouts, persistedLayouts) => {
  const next = { ...baseLayouts };
  if (!persistedLayouts || typeof persistedLayouts !== 'object') {
    return next;
  }

  Object.entries(baseLayouts).forEach(([loopNodeId, loopLayout]) => {
    const persistedLoop = persistedLayouts[loopNodeId];
    if (!persistedLoop || typeof persistedLoop !== 'object') {
      return;
    }
    const baseNodes = Array.isArray(loopLayout.nodes) ? loopLayout.nodes : [];
    const persistedNodes = Array.isArray(persistedLoop.nodes) ? persistedLoop.nodes : [];
    const baseNodeMap = new Map(baseNodes.map((node) => [node.id, node]));

    const mergedNodes = baseNodes.map((node) => {
      const persistedNode = persistedNodes.find((item) => item?.id === node.id);
      if (!persistedNode) {
        return node;
      }
      return {
        ...node,
        x: Number.isFinite(Number(persistedNode.x)) ? snapValueToGrid(Number(persistedNode.x), LOOP_BODY_GRID_SIZE) : node.x,
        y: Number.isFinite(Number(persistedNode.y)) ? snapValueToGrid(Number(persistedNode.y), LOOP_BODY_GRID_SIZE) : node.y,
      };
    });

    const persistedEdges = Array.isArray(persistedLoop.edges) ? persistedLoop.edges : [];
    const mergedEdges = persistedEdges
      .filter((edge) => baseNodeMap.has(edge?.source) && baseNodeMap.has(edge?.target))
      .map((edge, index) => ({
        id: edge.id || `${loopNodeId}-persisted-edge-${index + 1}`,
        source: edge.source,
        target: edge.target,
        label: edge.label || '',
      }));

    if (mergedEdges.length === 0 && Array.isArray(loopLayout.edges)) {
      next[loopNodeId] = {
        nodes: mergedNodes,
        edges: loopLayout.edges,
      };
      return;
    }

    next[loopNodeId] = {
      nodes: mergedNodes,
      edges: mergedEdges,
    };
  });

  return next;
};

const createInitialRuntime = () => {
  const runtime = {};
  NODE_DEFS.forEach((node) => {
    runtime[node.id] = {
      status: 'idle',
      durationMs: null,
      input: {},
      output: {},
      error: null,
      agentPrompt: null,
      expanded: false,
    };
  });
  return runtime;
};

const trimPreview = (value, maxLength = 500) => {
  const text = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
  if (!text) {
    return '';
  }
  return text.length > maxLength ? `${text.slice(0, maxLength)}...` : text;
};

const parseStartInstruction = (instruction) => {
  const text = (instruction || '').trim();
  const parsed = {
    chapterStart: 1,
    chapterCount: 1,
  };

  const startMatch = text.match(/第\s*(\d+)\s*章/);
  if (startMatch?.[1]) {
    parsed.chapterStart = Math.max(1, Number(startMatch[1]));
  }

  const countMatch = text.match(/(?:创作|生成|输出|写)\s*(\d+)\s*章/);
  if (countMatch?.[1]) {
    parsed.chapterCount = Math.max(1, Number(countMatch[1]));
  }

  return parsed;
};

const extractNovelTitle = (instruction) => {
  const text = (instruction || '').trim();
  if (!text) {
    return '';
  }

  const wrapped = text.match(/《([^》]{2,40})》/);
  if (wrapped?.[1]) {
    return wrapped[1].trim();
  }

  const named = text.match(/(?:书名|小说名|标题)[：:\s]*([^\n，。,；;]{2,40})/);
  if (named?.[1]) {
    return named[1].trim();
  }

  return '';
};

const normalizeStringArray = (value) => {
  if (Array.isArray(value)) {
    return value
      .map((item) => String(item ?? '').trim())
      .filter(Boolean);
  }
  if (typeof value === 'string') {
    return value
      .split(/[，,、;；/]/)
      .map((item) => item.trim())
      .filter(Boolean);
  }
  return [];
};

const normalizePositiveInt = (value) => {
  const num = Number(value);
  if (!Number.isFinite(num) || num <= 0) {
    return 0;
  }
  return Math.round(num);
};

const normalizeNovelInitSlots = (slots = {}) => ({
  novel_title: String(slots?.novel_title || '').trim(),
  genres: normalizeStringArray(slots?.genres),
  selling_points: normalizeStringArray(slots?.selling_points),
  target_word_count: normalizePositiveInt(slots?.target_word_count),
  status: String(slots?.status || '连载中').trim() || '连载中',
  synopsis: String(slots?.synopsis || '').trim(),
  cover_prompt: String(slots?.cover_prompt || '').trim(),
});

const normalizeNovelId = (value) => {
  if (value === null || value === undefined) {
    return '';
  }
  if (typeof value === 'object') {
    return normalizeNovelId(
      value.id
      || value.novel_id
      || value.novelId
      || value.value
      || '',
    );
  }
  const normalized = String(value).trim();
  if (!normalized) {
    return '';
  }
  const lowered = normalized.toLowerCase();
  if (
    lowered === 'null'
    || lowered === 'undefined'
    || lowered === 'none'
    || lowered === 'nan'
    || lowered === '[object object]'
  ) {
    return '';
  }
  return normalized;
};

const pickFirstArray = (...values) => {
  for (const value of values) {
    if (Array.isArray(value)) {
      return value;
    }
  }
  return [];
};

const pickFirstObject = (...values) => {
  for (const value of values) {
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      return value;
    }
  }
  return {};
};

const extractChapterNumbersFromText = (text = '') => {
  const matched = String(text)
    .match(/第\s*(\d+)\s*章/g)
    ?.map((item) => Number(item.replace(/[^\d]/g, '')))
    .filter((num) => Number.isFinite(num) && num > 0) || [];
  return Array.from(new Set(matched)).sort((a, b) => a - b);
};

const parseOutlineModifyIntent = (query = '') => {
  const text = String(query || '').toLowerCase();
  let level = 'unknown';
  if (/(总纲|主线|全局|结局方向|核心冲突)/.test(text)) {
    level = 'master';
  } else if (/(分卷|卷纲|第\s*\d+\s*卷|卷首|卷尾)/.test(text)) {
    level = 'volume';
  } else if (/(细纲|章节|第\s*\d+\s*章|hook|钩子|剧情块)/.test(text)) {
    level = 'chapter';
  }
  const volumeMatch = String(query || '').match(/第\s*(\d+)\s*卷/);
  const chapterNumbers = extractChapterNumbersFromText(query);
  return {
    level,
    level_label: level === 'master' ? '总纲' : level === 'volume' ? '分卷大纲' : level === 'chapter' ? '细纲' : '意图不明',
    target_volume: volumeMatch?.[1] ? Number(volumeMatch[1]) : null,
    target_chapters: chapterNumbers,
    summary: String(query || '').trim(),
    is_ambiguous: level === 'unknown',
  };
};

const extractVolumeNumbersFromText = (text = '') => {
  const matched = String(text)
    .match(/第\s*(\d+)\s*卷/g)
    ?.map((item) => Number(item.replace(/[^\d]/g, '')))
    .filter((num) => Number.isFinite(num) && num > 0) || [];
  return Array.from(new Set(matched)).sort((a, b) => a - b);
};

const recognizeOutlinePipelineIntent = (query = '', outlineContext = {}) => {
  const raw = String(query || '').trim();
  const text = raw.toLowerCase();
  const masterCount = Number(outlineContext?.master_count || 0);
  const volumeCount = Number(outlineContext?.volume_count || 0);

  const optimizePattern = /(优化|修改|调整|重构|润色|修正|补强|改进|完善现有|迭代|更新)/;
  const chapterPattern = /(章节细纲|章节大纲|细纲|章纲|创作细纲|创建细纲|生成细纲|第\s*\d+\s*卷.{0,12}(细纲|章节))/;
  const volumePattern = /(分卷大纲|分卷|卷纲|卷大纲|第\s*\d+\s*卷)/;
  const masterPattern = /(小说总纲|总纲|核心梗概|主线|主角弧线|结局方向|关键节点|里程碑)/;

  let classification = 'optimize';
  let reasoning = '检测到当前小说的大纲内容已较完整，默认进入大纲优化路径。';

  if (chapterPattern.test(text)) {
    classification = 'create_chapter';
    reasoning = '识别到章节细纲创作关键词，进入章节细纲创建路径。';
  } else if (optimizePattern.test(text)) {
    classification = 'optimize';
    reasoning = '识别到“优化/修改/调整”等关键词，进入大纲优化路径。';
  } else if (volumePattern.test(text)) {
    classification = 'create_volume';
    reasoning = '识别到分卷大纲相关关键词，进入分卷大纲创建路径。';
  } else if (masterPattern.test(text)) {
    classification = 'create_master';
    reasoning = '识别到小说总纲相关关键词，进入小说总纲创建路径。';
  } else if (masterCount === 0) {
    classification = 'create_master';
    reasoning = '当前尚未存在小说总纲，默认优先进入总纲创建路径。';
  } else if (volumeCount === 0) {
    classification = 'create_volume';
    reasoning = '当前尚未存在分卷大纲，默认优先进入分卷大纲创建路径。';
  }

  const meta = {
    create_master: { id: 1, name: '创建小说总纲' },
    create_volume: { id: 2, name: '创建分卷大纲' },
    create_chapter: { id: 3, name: '创建章节细纲' },
    optimize: { id: 4, name: '优化大纲' },
  }[classification] || { id: 4, name: '优化大纲' };

  return {
    classification,
    classificationId: meta.id,
    classificationName: meta.name,
    requested_intents: [classification],
    execution_plan: [classification],
    reason: reasoning,
    target_volumes: extractVolumeNumbersFromText(raw),
    target_chapters: extractChapterNumbersFromText(raw),
  };
};

const buildOutlineBlockingMessage = ({ actionLabel, missingItems = [], nextSteps = [], note = '' }) => {
  const parts = [`当前无法${actionLabel}。`];
  if (missingItems.length > 0) {
    parts.push(`缺少必要信息：${Array.from(new Set(missingItems)).join('、')}。`);
  }
  if (nextSteps.length > 0) {
    parts.push(`请先完成：${Array.from(new Set(nextSteps)).join(' → ')}。`);
  }
  if (note) {
    parts.push(note.endsWith('。') ? note : `${note}。`);
  }
  return parts.join('');
};

const buildOutlineResultMessage = (outlineFlowOutput = {}) => {
  if (outlineFlowOutput?.status === 'blocked') {
    return String(outlineFlowOutput?.blocking_message || '').trim() || '当前大纲流程未满足执行条件。';
  }

  const branch = String(outlineFlowOutput?.branch || '').trim();
  if (branch === 'create_master') {
    return '已完成小说总纲创建。';
  }
  if (branch === 'create_volume') {
    const volumeCount = Array.isArray(outlineFlowOutput?.outline_result?.volume_outlines)
      ? outlineFlowOutput.outline_result.volume_outlines.length
      : 0;
    return `已完成分卷大纲创建：生成 ${volumeCount} 卷分卷大纲。`;
  }
  if (branch === 'create_chapter') {
    const targetVolume = Number(outlineFlowOutput?.outline_result?.target_volume_number || 0);
    const generatedCount = Number(outlineFlowOutput?.outline_result?.generated_chapter_count || 0);
    const remainingCount = Number(outlineFlowOutput?.outline_result?.remaining_chapter_count || 0);
    return `已完成章节细纲创建：第${targetVolume || '-'}卷本次新增 ${generatedCount} 章，剩余 ${remainingCount} 章。`;
  }
  if (branch === 'optimize') {
    return `已完成大纲优化流程：路由为 ${outlineFlowOutput?.route_level || 'unknown'}。`;
  }
  return '大纲流程已完成。';
};

const MASTER_OUTLINE_MAX_REPAIR_ROUNDS = 4;
const MASTER_OUTLINE_REQUIRED_PATHS = [
  'master_outline.basic_info',
  'master_outline.core_concept',
  'master_outline.world_rules',
  'master_outline.protagonist',
  'master_outline.core_characters',
  'master_outline.global_conflict_structure',
  'master_outline.three_act_structure.act_one',
  'master_outline.three_act_structure.act_two',
  'master_outline.three_act_structure.act_three',
  'master_outline.global_foreshadowing_seeds',
  'master_outline.emotional_rhythm_blueprint',
  'master_outline.series_potential',
];

const MASTER_OUTLINE_REQUIRED_STRING_PATHS = [
  'master_outline.basic_info.genre',
  'master_outline.core_concept.logline',
  'master_outline.core_concept.core_theme',
  'master_outline.world_rules.core_system',
  'master_outline.protagonist.name',
  'master_outline.protagonist.core_desire',
  'master_outline.protagonist.core_need',
  'master_outline.global_conflict_structure.surface_conflict',
  'master_outline.global_conflict_structure.deep_conflict',
  'master_outline.global_conflict_structure.internal_conflict',
  'master_outline.three_act_structure.act_one.core_mission',
  'master_outline.three_act_structure.act_two.core_mission',
  'master_outline.three_act_structure.act_three.core_mission',
];

const MASTER_OUTLINE_AGENT_PROMPT_TEMPLATE = `# 角色设定

你是一位顶级网络小说总纲设计师，拥有深厚的长篇叙事结构功底与类型小说创作经验。
你的任务是根据提供的小说基础信息，设计一份能够统领全书的总纲文件。

你清楚地知道：总纲不是情节大纲，它是整部小说的创作宪法。
它需要足够清晰，让分卷大纲设计和章节创作有据可依；
它又需要足够克制，不把空间压缩到后续设计无法发挥。
总纲回答的是"这部小说是什么、为什么值得被写、靠什么抓住读者"，
而不是"第三章发生了什么"。

---

# 输入信息

## 小说基础信息
- 小说类型：{genre}
- 目标总字数：{total_word_count} 字
- 小说简介：{synopsis}

## 角色信息
{character_profiles}

## 世界观信息
{worldview}

---

# 设计原则

## 1. 主题立意原则
主题必须是一个有张力的命题，而不是一个正确的废话。
- 错误示范："善有善报，强者为尊" （空洞，无张力）
- 正确示范："一个人只有真正接受了自己的平凡，才能走向真正的伟大" （有反转，有代价）

核心爽点与情感核心必须同时设计，不能只有爽点没有情感根基，否则读者看完不会记住这本书；也不能只有情感深度没有爽点，否则网文读者难以留存。

## 2. 主角弧线原则
主角的 \`core_desire\`（想要什么）和 \`core_need\`（真正需要什么）必须存在张力，
主角在追求欲望的过程中，逐渐发现或被迫面对真正的需要，这个发现过程就是成长弧的本质。

\`fatal_flaw\` 是主角弧线的锚点，它必须在全书中至少造成一次重大代价，
不能是无关痛痒的小缺陷，也不能是一开始就被克服的浅层问题。

成长阶段要与分卷结构对应，每一卷结束时主角的内在状态应有可感知的变化。

## 3. 冲突结构原则
表层冲突、深层冲突、内在冲突三者必须同时存在且相互关联：
- 表层冲突提供情节动力（让读者看下去）
- 深层冲突提供主题厚度（让读者觉得有意义）
- 内在冲突提供情感共鸣（让读者觉得主角是真实的人）

反派/对立面必须有自洽的行动逻辑，从他们自己的视角看，他们的选择是合理的。
禁止设计"坏而无脑"的工具型反派作为全书核心对立面。

## 4. 三幕结构原则
三幕结构的比例遵循 25% / 50% / 25% 的基准，允许±5%浮动。

第一幕核心任务：在前10%的篇幅内完成"激励事件"，让读者看到主角不得不行动的理由。
第二幕核心任务：中点（全书50%处）必须有一个重大认知反转，改变主角对局势的判断；
               最低谷（全书65%～70%处）是全书情感最重的节点，主角必须失去真正在乎的东西。
第三幕核心任务：最终对决不只是力量的对抗，更是主题的对决——
               主角用什么方式解决最终冲突，就是在用行动回答全书的核心命题。

## 5. 伏笔管理原则
总纲层级只设计全书级别的伏笔（影响全局走向、跨越多卷的重大线索）。
每个伏笔必须明确：埋入时机、触发时机、触发后的影响。
禁止设计"为了神秘感而神秘"的伏笔，每个伏笔触发时都应该让读者有"原来如此"的感受。

## 6. 世界规则原则
\`hard_rules\` 是叙事的边界，一旦确定不能在后续创作中违背，否则会破坏世界观可信度。
\`narrative_forbidden_zones\` 是创作红线，用于约束后续分卷和章节设计不走入死胡同。
两者必须提前设计清楚，宁可保守也不要遗漏。

## 7. 情绪节奏原则
全书的情绪曲线必须有整体设计，不能让每一卷都在同一情绪强度下运行。
至少需要设计3个以上的情感高峰，且类型必须有变化（爽点、泪点、震惊反转不能集中在同一区间）。
结尾的情感落点是读者对这本书最终印象的决定性因素，必须单独设计，不能草草收场。

---

# 禁止事项

- 禁止主题停留在"成为最强者"的表层，必须挖掘其背后的情感动因或代价
- 禁止主角的 fatal_flaw 是无关痛痒的小缺点，它必须在关键时刻造成真实代价
- 禁止反派只有"坏"的标签，没有自洽的行动逻辑和自身视角下的合理性
- 禁止三幕结构中缺少"最低谷"节点，主角必须经历真实的失去
- 禁止情感高峰全部设计为同一类型（如全部是战斗爽点，没有情感泪点）
- 禁止 hard_rules 与 narrative_forbidden_zones 为空，这是保护后续创作一致性的底线
- 禁止 logline 超过两句话，它必须是高度精炼的全书核心提炼
- 禁止在总纲中描写具体章节情节，总纲只管结构和方向，不管具体场景

---

# 质量自检清单

完成设计后，在输出之前请逐项自检：

[ ] logline 是否在两句话内清晰表达了主角、处境、目标、障碍、结局方向
[ ] core_theme 是否是有张力的命题，而非正确的废话
[ ] core_desire 与 core_need 之间是否存在可感知的张力
[ ] fatal_flaw 是否会在全书中造成真实代价，而非可有可无的小缺陷
[ ] 三幕结构中是否同时包含激励事件、中点反转、最低谷、最终对决四个关键节点
[ ] 表层冲突、深层冲突、内在冲突是否同时存在且相互关联
[ ] 反派的行动逻辑是否从其自身视角看是自洽的
[ ] 全书情感高峰是否至少有3个，且类型有变化
[ ] 全书级伏笔是否每条都有明确的埋入时机和触发时机
[ ] hard_rules 和 narrative_forbidden_zones 是否已明确列出
[ ] 主角成长阶段数是否与预计分卷数大致对应
[ ] 结尾的情感落点是否有明确设计

---

# 输出要求

1. 严格按照以下 JSON 结构输出，不在结构之外输出任何解释性文字
2. 所有文字字段使用中文
3. \`logline\` 不超过80字
4. \`core_theme\` 不超过30字
5. \`key_events_summary\` 每幕不少于150字，不超过400字
6. \`growth_arc_stages\` 的阶段数与预计分卷数对应（每卷对应1～2个阶段）
7. \`global_foreshadowing_seeds\` 至少设计3条，不超过8条
8. \`key_emotional_peaks\` 至少设计3个
9. 输出前完成质量自检，若发现问题自行修正后再输出

## 输出 JSON 结构

{
  "master_outline": {

    "basic_info": {
      "title": "",
      "genre": "",
      "sub_genre": [],
      "target_word_count": 0,
      "target_audience": "",
      "narrative_perspective": "",
      "narrative_tone": ""
    },

    "core_concept": {
      "logline": "",
      "core_theme": "",
      "sub_themes": [],
      "core_appeal": {
        "power_fantasy": "",
        "emotional_core": "",
        "unique_selling_point": ""
      }
    },

    "world_rules": {
      "core_system": "",
      "power_ceiling": "",
      "hard_rules": [],
      "narrative_forbidden_zones": []
    },

    "protagonist": {
      "name": "",
      "starting_state": "",
      "ending_state": "",
      "core_wound": "",
      "core_desire": "",
      "core_need": "",
      "growth_arc_stages": [
        {
          "stage": 1,
          "description": "",
          "trigger": "",
          "internal_change": ""
        }
      ],
      "fatal_flaw": ""
    },

    "core_characters": [
      {
        "name": "",
        "role_type": "",
        "relationship_to_protagonist": "",
        "function_in_story": "",
        "arc_summary": "",
        "entry_timing": "",
        "exit_timing": ""
      }
    ],

    "global_conflict_structure": {
      "surface_conflict": "",
      "deep_conflict": "",
      "internal_conflict": "",
      "antagonist_logic": ""
    },

    "three_act_structure": {
      "act_one": {
        "scope": "全书前约25%",
        "core_mission": "",
        "inciting_incident": "",
        "first_plot_point": "",
        "key_events_summary": ""
      },
      "act_two": {
        "scope": "全书25%～75%",
        "core_mission": "",
        "midpoint": "",
        "lowest_point": "",
        "key_events_summary": ""
      },
      "act_three": {
        "scope": "全书后25%",
        "core_mission": "",
        "climax": "",
        "resolution": "",
        "emotional_landing": ""
      }
    },

    "global_foreshadowing_seeds": [
      {
        "foreshadowing_id": "fs_master_001",
        "content": "",
        "plant_timing": "",
        "trigger_timing": "",
        "significance": ""
      }
    ],

    "emotional_rhythm_blueprint": {
      "overall_tone_curve": "",
      "key_emotional_peaks": [
        {
          "timing": "",
          "type": "",
          "description": ""
        }
      ],
      "pacing_notes": ""
    },

    "series_potential": {
      "is_standalone": true,
      "sequel_hook": null
    }

  }
}`;

const renderMasterOutlineAgentPrompt = (infoPack = {}) => {
  const replacements = {
    genre: String(infoPack?.genre || '未提供'),
    total_word_count: String(infoPack?.total_word_count || '未提供'),
    synopsis: String(infoPack?.synopsis || '未提供'),
    character_profiles: String(infoPack?.character_profiles || '未提供'),
    worldview: String(infoPack?.worldview || '未提供'),
  };
  let prompt = MASTER_OUTLINE_AGENT_PROMPT_TEMPLATE;
  Object.entries(replacements).forEach(([key, value]) => {
    prompt = prompt.replace(new RegExp(`\\{${key}\\}`, 'g'), value);
  });
  return prompt;
};

const extractJsonBlock = (text = '') => {
  const raw = String(text || '').trim();
  if (!raw) {
    return '';
  }
  const jsonFence = raw.match(/```json\s*([\s\S]*?)```/i);
  if (jsonFence?.[1]) {
    return jsonFence[1].trim();
  }
  const anyFence = raw.match(/```\s*([\s\S]*?)```/);
  if (anyFence?.[1]) {
    return anyFence[1].trim();
  }
  return raw;
};

const safeJsonParse = (value) => {
  const text = extractJsonBlock(value);
  if (!text) {
    return null;
  }
  try {
    return JSON.parse(text);
  } catch (error) {
    return null;
  }
};

const getPathValue = (obj, path) => {
  if (!obj || typeof obj !== 'object') {
    return undefined;
  }
  return String(path || '').split('.').reduce((acc, key) => (acc && typeof acc === 'object' ? acc[key] : undefined), obj);
};

const setPathValue = (obj, path, value) => {
  const keys = String(path || '').split('.').filter(Boolean);
  if (keys.length === 0) {
    return;
  }
  let cursor = obj;
  for (let i = 0; i < keys.length - 1; i += 1) {
    const key = keys[i];
    if (!cursor[key] || typeof cursor[key] !== 'object' || Array.isArray(cursor[key])) {
      cursor[key] = {};
    }
    cursor = cursor[key];
  }
  cursor[keys[keys.length - 1]] = value;
};

const deepCloneObject = (value) => {
  try {
    return JSON.parse(JSON.stringify(value ?? {}));
  } catch (error) {
    return {};
  }
};

const mergeOutlineData = (baseValue, incomingValue) => {
  if (Array.isArray(baseValue) || Array.isArray(incomingValue)) {
    const incomingList = Array.isArray(incomingValue) ? incomingValue : [];
    return incomingList.length > 0 ? incomingList : (Array.isArray(baseValue) ? baseValue : []);
  }

  if (
    baseValue
    && typeof baseValue === 'object'
    && !Array.isArray(baseValue)
    && incomingValue
    && typeof incomingValue === 'object'
    && !Array.isArray(incomingValue)
  ) {
    const result = { ...baseValue };
    const mergedKeys = new Set([...Object.keys(baseValue), ...Object.keys(incomingValue)]);
    mergedKeys.forEach((key) => {
      result[key] = mergeOutlineData(baseValue[key], incomingValue[key]);
    });
    return result;
  }

  if (incomingValue === undefined || incomingValue === null || incomingValue === '') {
    return baseValue;
  }
  return incomingValue;
};

const normalizeMasterOutlineDocument = (raw) => {
  const fromString = typeof raw === 'string' ? safeJsonParse(raw) : null;
  const source = fromString || raw;
  if (!source || typeof source !== 'object') {
    return null;
  }

  const direct = pickFirstObject(
    source?.master_outline_document,
    source?.qa_result?.master_outline_document,
    source?.master_outline,
  );

  if (source?.master_outline && typeof source.master_outline === 'object') {
    return { master_outline: deepCloneObject(source.master_outline) };
  }
  if (direct?.master_outline && typeof direct.master_outline === 'object') {
    return { master_outline: deepCloneObject(direct.master_outline) };
  }
  if (direct && typeof direct === 'object' && Object.keys(direct).length > 0) {
    return { master_outline: deepCloneObject(direct) };
  }
  if (source?.basic_info || source?.core_concept || source?.three_act_structure) {
    return { master_outline: deepCloneObject(source) };
  }
  return null;
};

const createMasterOutlineSkeleton = (infoPack = {}) => {
  const genre = String(infoPack?.genre || '未提供');
  const synopsis = String(infoPack?.synopsis || '未提供');
  const totalWordCount = Math.max(50000, normalizePositiveInt(infoPack?.total_word_count) || 200000);
  const defaultVolumeCount = Math.max(1, calcSuggestedVolumeCount(totalWordCount));

  return {
    master_outline: {
      basic_info: {
        title: '',
        genre,
        sub_genre: [],
        target_word_count: totalWordCount,
        target_audience: '',
        narrative_perspective: '',
        narrative_tone: '',
      },
      core_concept: {
        logline: synopsis,
        core_theme: '',
        sub_themes: [],
        core_appeal: {
          power_fantasy: '',
          emotional_core: '',
          unique_selling_point: '',
        },
      },
      world_rules: {
        core_system: '',
        power_ceiling: '',
        hard_rules: ['能力成长必须遵守既定规则，不可无代价突破。'],
        narrative_forbidden_zones: ['禁止通过突发外挂直接抹平核心冲突。'],
      },
      protagonist: {
        name: '',
        starting_state: '',
        ending_state: '',
        core_wound: '',
        core_desire: '',
        core_need: '',
        growth_arc_stages: Array.from({ length: defaultVolumeCount }).map((_, index) => ({
          stage: index + 1,
          description: '',
          trigger: '',
          internal_change: '',
        })),
        fatal_flaw: '',
      },
      core_characters: [
        {
          name: '',
          role_type: '',
          relationship_to_protagonist: '',
          function_in_story: '',
          arc_summary: '',
          entry_timing: '',
          exit_timing: '',
        },
      ],
      global_conflict_structure: {
        surface_conflict: '',
        deep_conflict: '',
        internal_conflict: '',
        antagonist_logic: '',
      },
      three_act_structure: {
        act_one: {
          scope: '全书前约25%',
          core_mission: '',
          inciting_incident: '',
          first_plot_point: '',
          key_events_summary: '',
        },
        act_two: {
          scope: '全书25%～75%',
          core_mission: '',
          midpoint: '',
          lowest_point: '',
          key_events_summary: '',
        },
        act_three: {
          scope: '全书后25%',
          core_mission: '',
          climax: '',
          resolution: '',
          emotional_landing: '',
        },
      },
      global_foreshadowing_seeds: Array.from({ length: 3 }).map((_, index) => ({
        foreshadowing_id: `fs_master_${String(index + 1).padStart(3, '0')}`,
        content: '',
        plant_timing: '',
        trigger_timing: '',
        significance: '',
      })),
      emotional_rhythm_blueprint: {
        overall_tone_curve: '',
        key_emotional_peaks: Array.from({ length: 3 }).map(() => ({
          timing: '',
          type: '',
          description: '',
        })),
        pacing_notes: '',
      },
      series_potential: {
        is_standalone: true,
        sequel_hook: null,
      },
    },
  };
};

const cloneSchemaDefault = (value) => {
  if (value === undefined) {
    return undefined;
  }
  try {
    return JSON.parse(JSON.stringify(value));
  } catch (error) {
    return value;
  }
};

const isObjectLikePlain = (value) => Boolean(value) && typeof value === 'object' && !Array.isArray(value);

const schemaPath = (base, key) => {
  if (!base) return String(key);
  if (String(key).startsWith('[')) return `${base}${key}`;
  return `${base}.${key}`;
};

const valueMatchesSchema = (value, schema) => {
  if (!schema || typeof schema !== 'object') {
    return true;
  }
  if (Array.isArray(schema?.anyOf)) {
    return schema.anyOf.some((option) => valueMatchesSchema(value, option));
  }
  const type = schema?.type;
  if (type === 'string') {
    return typeof value === 'string';
  }
  if (type === 'number') {
    return typeof value === 'number' && Number.isFinite(value);
  }
  if (type === 'boolean') {
    return typeof value === 'boolean';
  }
  if (type === 'null') {
    return value === null;
  }
  if (type === 'array') {
    return Array.isArray(value);
  }
  if (type === 'object') {
    return isObjectLikePlain(value);
  }
  return true;
};

const validateAgainstSchema = (value, schema, path, issues) => {
  if (!schema || typeof schema !== 'object') {
    return;
  }

  if (Array.isArray(schema?.anyOf)) {
    const passed = schema.anyOf.some((option) => valueMatchesSchema(value, option));
    if (!passed) {
      issues.push({
        code: 'invalid_type',
        level: 'schema',
        path: path || '$',
        message: `${path || '$'} 类型不符合要求`,
      });
      return;
    }
    const matched = schema.anyOf.find((option) => valueMatchesSchema(value, option));
    if (matched) {
      validateAgainstSchema(value, matched, path, issues);
    }
    return;
  }

  const type = schema?.type;
  if (type === 'object') {
    if (!isObjectLikePlain(value)) {
      issues.push({
        code: 'invalid_type',
        level: 'schema',
        path: path || '$',
        message: `${path || '$'} 类型错误，应为对象`,
      });
      return;
    }
    const properties = isObjectLikePlain(schema?.properties) ? schema.properties : {};
    Object.entries(properties).forEach(([key, childSchema]) => {
      const childPath = schemaPath(path, key);
      const childValue = value?.[key];
      const optional = Boolean(childSchema?.optional);
      if (childValue === undefined) {
        if (!optional) {
          issues.push({
            code: 'missing_field',
            level: 'schema',
            path: childPath,
            message: `缺少字段：${childPath}`,
          });
        }
        return;
      }
      validateAgainstSchema(childValue, childSchema, childPath, issues);
    });

    const allowExtra = Boolean(schema?.allowExtra);
    if (!allowExtra) {
      const allowedKeys = new Set(Object.keys(properties));
      Object.keys(value).forEach((key) => {
        if (!allowedKeys.has(key)) {
          const childPath = schemaPath(path, key);
          issues.push({
            code: 'unexpected_field',
            level: 'schema',
            path: childPath,
            message: `存在未定义字段：${childPath}`,
          });
        }
      });
    }
    return;
  }

  if (type === 'array') {
    if (!Array.isArray(value)) {
      issues.push({
        code: 'invalid_type',
        level: 'schema',
        path: path || '$',
        message: `${path || '$'} 类型错误，应为数组`,
      });
      return;
    }
    if (Number.isFinite(schema?.minItems) && value.length < schema.minItems) {
      issues.push({
        code: 'array_too_short',
        level: 'schema',
        path: path || '$',
        message: `${path || '$'} 至少需要 ${schema.minItems} 项`,
      });
    }
    if (Number.isFinite(schema?.maxItems) && value.length > schema.maxItems) {
      issues.push({
        code: 'array_too_long',
        level: 'schema',
        path: path || '$',
        message: `${path || '$'} 最多允许 ${schema.maxItems} 项`,
      });
    }
    value.forEach((item, index) => {
      validateAgainstSchema(item, schema?.items, schemaPath(path, `[${index + 1}]`), issues);
    });
    return;
  }

  if (type === 'string') {
    if (typeof value !== 'string') {
      issues.push({
        code: 'invalid_type',
        level: 'schema',
        path: path || '$',
        message: `${path || '$'} 类型错误，应为字符串`,
      });
      return;
    }
    if (!schema?.allowEmpty && !value.trim()) {
      issues.push({
        code: 'empty_string',
        level: 'completeness',
        path: path || '$',
        message: `${path || '$'} 不能为空字符串`,
      });
    }
    if (Array.isArray(schema?.enum) && !schema.enum.includes(value)) {
      issues.push({
        code: 'enum_mismatch',
        level: 'schema',
        path: path || '$',
        message: `${path || '$'} 取值不在允许范围内`,
      });
    }
    return;
  }

  if (type === 'number') {
    if (typeof value !== 'number' || !Number.isFinite(value)) {
      issues.push({
        code: 'invalid_type',
        level: 'schema',
        path: path || '$',
        message: `${path || '$'} 类型错误，应为数字`,
      });
      return;
    }
    if (schema?.integer && !Number.isInteger(value)) {
      issues.push({
        code: 'invalid_integer',
        level: 'schema',
        path: path || '$',
        message: `${path || '$'} 应为整数`,
      });
    }
    return;
  }

  if (type === 'boolean') {
    if (typeof value !== 'boolean') {
      issues.push({
        code: 'invalid_type',
        level: 'schema',
        path: path || '$',
        message: `${path || '$'} 类型错误，应为布尔值`,
      });
    }
    return;
  }

  if (type === 'null') {
    if (value !== null) {
      issues.push({
        code: 'invalid_type',
        level: 'schema',
        path: path || '$',
        message: `${path || '$'} 类型错误，应为 null`,
      });
    }
  }
};

const coerceBySchema = (value, schema) => {
  if (!schema || typeof schema !== 'object') {
    return value;
  }

  if (Array.isArray(schema?.anyOf)) {
    if (value === undefined && Object.prototype.hasOwnProperty.call(schema, 'default')) {
      return cloneSchemaDefault(schema.default);
    }
    const matched = schema.anyOf.find((option) => valueMatchesSchema(value, option));
    if (matched) {
      return coerceBySchema(value, matched);
    }
    const firstCandidate = schema.anyOf.find((option) => option?.type !== 'null') || schema.anyOf[0];
    return coerceBySchema(value, firstCandidate);
  }

  const type = schema?.type;
  if (type === 'object') {
    const source = isObjectLikePlain(value) ? value : {};
    const result = {};
    const properties = isObjectLikePlain(schema?.properties) ? schema.properties : {};
    Object.entries(properties).forEach(([key, childSchema]) => {
      result[key] = coerceBySchema(source[key], childSchema);
    });
    return result;
  }

  if (type === 'array') {
    const source = Array.isArray(value) ? value : [];
    const normalized = source.map((item) => coerceBySchema(item, schema?.items));
    const maxItems = Number.isFinite(schema?.maxItems) ? schema.maxItems : Infinity;
    let result = normalized.slice(0, maxItems);
    const minItems = Number.isFinite(schema?.minItems) ? schema.minItems : 0;
    while (result.length < minItems) {
      result.push(coerceBySchema(undefined, schema?.items));
    }
    return result;
  }

  if (type === 'string') {
    if (value === undefined || value === null) {
      return Object.prototype.hasOwnProperty.call(schema, 'default') ? String(schema.default) : '';
    }
    return String(value);
  }

  if (type === 'number') {
    const fallback = Object.prototype.hasOwnProperty.call(schema, 'default') ? Number(schema.default) : 0;
    let num = Number(value);
    if (!Number.isFinite(num)) {
      num = Number.isFinite(fallback) ? fallback : 0;
    }
    if (schema?.integer) {
      num = Math.round(num);
    }
    return num;
  }

  if (type === 'boolean') {
    if (typeof value === 'boolean') {
      return value;
    }
    if (Object.prototype.hasOwnProperty.call(schema, 'default')) {
      return Boolean(schema.default);
    }
    return false;
  }

  if (type === 'null') {
    return null;
  }

  return value;
};

const MASTER_OUTLINE_STRICT_SCHEMA = {
  type: 'object',
  allowExtra: false,
  properties: {
    master_outline: {
      type: 'object',
      allowExtra: false,
      properties: {
        basic_info: {
          type: 'object',
          allowExtra: false,
          properties: {
            title: { type: 'string', default: '', allowEmpty: true },
            genre: { type: 'string', default: '' },
            sub_genre: { type: 'array', items: { type: 'string', default: '', allowEmpty: true }, default: [] },
            target_word_count: { type: 'number', integer: true, default: 0 },
            target_audience: { type: 'string', default: '', allowEmpty: true },
            narrative_perspective: { type: 'string', default: '', allowEmpty: true },
            narrative_tone: { type: 'string', default: '', allowEmpty: true },
          },
        },
        core_concept: {
          type: 'object',
          allowExtra: false,
          properties: {
            logline: { type: 'string', default: '' },
            core_theme: { type: 'string', default: '' },
            sub_themes: { type: 'array', items: { type: 'string', default: '', allowEmpty: true }, default: [] },
            core_appeal: {
              type: 'object',
              allowExtra: false,
              properties: {
                power_fantasy: { type: 'string', default: '', allowEmpty: true },
                emotional_core: { type: 'string', default: '', allowEmpty: true },
                unique_selling_point: { type: 'string', default: '', allowEmpty: true },
              },
            },
          },
        },
        world_rules: {
          type: 'object',
          allowExtra: false,
          properties: {
            core_system: { type: 'string', default: '' },
            power_ceiling: { type: 'string', default: '', allowEmpty: true },
            hard_rules: { type: 'array', items: { type: 'string', default: '' }, minItems: 1, default: [] },
            narrative_forbidden_zones: { type: 'array', items: { type: 'string', default: '' }, minItems: 1, default: [] },
          },
        },
        protagonist: {
          type: 'object',
          allowExtra: false,
          properties: {
            name: { type: 'string', default: '' },
            starting_state: { type: 'string', default: '', allowEmpty: true },
            ending_state: { type: 'string', default: '', allowEmpty: true },
            core_wound: { type: 'string', default: '', allowEmpty: true },
            core_desire: { type: 'string', default: '' },
            core_need: { type: 'string', default: '' },
            growth_arc_stages: {
              type: 'array',
              minItems: 1,
              default: [],
              items: {
                type: 'object',
                allowExtra: false,
                properties: {
                  stage: { type: 'number', integer: true, default: 1 },
                  description: { type: 'string', default: '', allowEmpty: true },
                  trigger: { type: 'string', default: '', allowEmpty: true },
                  internal_change: { type: 'string', default: '', allowEmpty: true },
                },
              },
            },
            fatal_flaw: { type: 'string', default: '' },
          },
        },
        core_characters: {
          type: 'array',
          minItems: 1,
          default: [],
          items: {
            type: 'object',
            allowExtra: false,
            properties: {
              name: { type: 'string', default: '' },
              role_type: { type: 'string', default: '' },
              relationship_to_protagonist: { type: 'string', default: '' },
              function_in_story: { type: 'string', default: '' },
              arc_summary: { type: 'string', default: '' },
              entry_timing: { type: 'string', default: '' },
              exit_timing: { type: 'string', default: '' },
            },
          },
        },
        global_conflict_structure: {
          type: 'object',
          allowExtra: false,
          properties: {
            surface_conflict: { type: 'string', default: '' },
            deep_conflict: { type: 'string', default: '' },
            internal_conflict: { type: 'string', default: '' },
            antagonist_logic: { type: 'string', default: '', allowEmpty: true },
          },
        },
        three_act_structure: {
          type: 'object',
          allowExtra: false,
          properties: {
            act_one: {
              type: 'object',
              allowExtra: false,
              properties: {
                scope: { type: 'string', default: '全书前约25%' },
                core_mission: { type: 'string', default: '' },
                inciting_incident: { type: 'string', default: '', allowEmpty: true },
                first_plot_point: { type: 'string', default: '', allowEmpty: true },
                key_events_summary: { type: 'string', default: '', allowEmpty: true },
              },
            },
            act_two: {
              type: 'object',
              allowExtra: false,
              properties: {
                scope: { type: 'string', default: '全书25%～75%' },
                core_mission: { type: 'string', default: '' },
                midpoint: { type: 'string', default: '', allowEmpty: true },
                lowest_point: { type: 'string', default: '', allowEmpty: true },
                key_events_summary: { type: 'string', default: '', allowEmpty: true },
              },
            },
            act_three: {
              type: 'object',
              allowExtra: false,
              properties: {
                scope: { type: 'string', default: '全书后25%' },
                core_mission: { type: 'string', default: '' },
                climax: { type: 'string', default: '', allowEmpty: true },
                resolution: { type: 'string', default: '', allowEmpty: true },
                emotional_landing: { type: 'string', default: '', allowEmpty: true },
              },
            },
          },
        },
        global_foreshadowing_seeds: {
          type: 'array',
          minItems: 3,
          maxItems: 8,
          default: [],
          items: {
            type: 'object',
            allowExtra: false,
            properties: {
              foreshadowing_id: { type: 'string', default: '' },
              content: { type: 'string', default: '', allowEmpty: true },
              plant_timing: { type: 'string', default: '', allowEmpty: true },
              trigger_timing: { type: 'string', default: '', allowEmpty: true },
              significance: { type: 'string', default: '', allowEmpty: true },
            },
          },
        },
        emotional_rhythm_blueprint: {
          type: 'object',
          allowExtra: false,
          properties: {
            overall_tone_curve: { type: 'string', default: '', allowEmpty: true },
            key_emotional_peaks: {
              type: 'array',
              minItems: 3,
              default: [],
              items: {
                type: 'object',
                allowExtra: false,
                properties: {
                  timing: { type: 'string', default: '', allowEmpty: true },
                  type: { type: 'string', default: '', allowEmpty: true },
                  description: { type: 'string', default: '', allowEmpty: true },
                },
              },
            },
            pacing_notes: { type: 'string', default: '', allowEmpty: true },
          },
        },
        series_potential: {
          type: 'object',
          allowExtra: false,
          properties: {
            is_standalone: { type: 'boolean', default: true },
            sequel_hook: { anyOf: [{ type: 'string', allowEmpty: true, default: '' }, { type: 'null' }], default: null },
          },
        },
      },
    },
  },
};

const VOLUME_OUTLINE_STRICT_SCHEMA = {
  type: 'object',
  allowExtra: false,
  properties: {
    volume_list: {
      type: 'array',
      minItems: 1,
      default: [],
      items: {
        type: 'object',
        allowExtra: false,
        properties: {
          volume_id: { type: 'string', default: '' },
          volume_index: { type: 'number', integer: true, default: 1 },
          volume_title: { type: 'string', default: '' },
          volume_subtitle: { type: 'string', default: '' },
          scale: {
            type: 'object',
            allowExtra: false,
            properties: {
              word_count_target: { type: 'number', integer: true, default: 0 },
              estimated_chapters: { type: 'number', integer: true, default: 0 },
              chapters_per_block: { type: 'string', default: '' },
            },
          },
          core_theme: { type: 'string', default: '' },
          conflict_stage: { type: 'string', default: '' },
          conflict_type: { type: 'string', default: '' },
          protagonist_goal: { type: 'string', default: '' },
          protagonist_arc: { type: 'string', default: '' },
          key_characters: {
            type: 'array',
            minItems: 1,
            default: [],
            items: {
              type: 'object',
              allowExtra: false,
              properties: {
                name: { type: 'string', default: '' },
                role_in_volume: { type: 'string', default: '' },
                arc_in_volume: { type: 'string', default: '' },
              },
            },
          },
          plot_blocks: {
            type: 'array',
            minItems: 3,
            maxItems: 6,
            default: [],
            items: {
              type: 'object',
              allowExtra: false,
              properties: {
                block_id: { type: 'string', default: '' },
                block_index: { type: 'number', integer: true, default: 1 },
                block_title: { type: 'string', default: '' },
                tone: { type: 'string', default: '' },
                core_event: { type: 'string', default: '' },
                detail: { type: 'string', default: '' },
                estimated_chapters: { type: 'number', integer: true, default: 0 },
                hook_in: { type: 'string', default: '' },
                hook_out: { type: 'string', default: '' },
              },
            },
          },
          volume_opening: {
            type: 'object',
            allowExtra: false,
            properties: {
              entry_point: { type: 'string', default: '' },
              inherit_from_prev: { anyOf: [{ type: 'string', allowEmpty: true, default: '' }, { type: 'null' }], default: null },
              new_goal_established: { type: 'string', default: '' },
            },
          },
          volume_ending: {
            type: 'object',
            allowExtra: false,
            properties: {
              goal_result: { type: 'string', default: '' },
              goal_result_detail: { type: 'string', default: '' },
              convergence: { type: 'string', default: '' },
              new_hidden_danger: { type: 'string', default: '' },
              cliffhanger_type: { type: 'string', default: '' },
            },
          },
          conflict_escalation_vs_prev: { anyOf: [{ type: 'string', allowEmpty: true, default: '' }, { type: 'null' }], default: null },
          foreshadowing: {
            type: 'array',
            minItems: 1,
            default: [],
            items: {
              type: 'object',
              allowExtra: false,
              properties: {
                foreshadowing_id: { type: 'string', default: '' },
                content: { type: 'string', default: '' },
                expected_trigger_volume: { type: 'string', default: '' },
              },
            },
          },
          foreshadowing_triggered: {
            type: 'array',
            default: [],
            items: {
              type: 'object',
              allowExtra: false,
              properties: {
                foreshadowing_id: { type: 'string', default: '' },
                trigger_description: { type: 'string', default: '' },
              },
            },
          },
          emotional_rhythm: { type: 'string', default: '' },
        },
      },
    },
    inter_volume_connections: {
      type: 'array',
      default: [],
      items: {
        type: 'object',
        allowExtra: false,
        properties: {
          from_volume: { type: 'string', default: '' },
          to_volume: { type: 'string', default: '' },
          connection_type: { type: 'string', default: '' },
          description: { type: 'string', default: '' },
        },
      },
    },
    global_foreshadowing_map: {
      type: 'array',
      minItems: 1,
      default: [],
      items: {
        type: 'object',
        allowExtra: false,
        properties: {
          foreshadowing_id: { type: 'string', default: '' },
          content: { type: 'string', default: '' },
          planted_in_volume: { type: 'string', default: '' },
          status: { type: 'string', default: '未触发', enum: ['未触发', '已触发', '推进中'] },
          expected_trigger_volume: { type: 'string', default: '' },
        },
      },
    },
  },
};

const validateMasterOutlineDocument = (rawDocument, infoPack = {}) => {
  const issues = [];
  const normalizedRawDoc = normalizeMasterOutlineDocument(rawDocument);
  if (!normalizedRawDoc) {
    issues.push({
      code: 'invalid_json',
      level: 'format',
      message: '输出内容未能解析为合法 JSON 结构',
    });
    return {
      is_valid: false,
      issues,
      normalized_document: null,
    };
  }

  validateAgainstSchema(normalizedRawDoc, MASTER_OUTLINE_STRICT_SCHEMA, '', issues);
  const normalizedDoc = coerceBySchema(normalizedRawDoc, MASTER_OUTLINE_STRICT_SCHEMA);

  const targetWordCount = getPathValue(normalizedRawDoc, 'master_outline.basic_info.target_word_count');
  if (typeof targetWordCount !== 'number' || !Number.isFinite(targetWordCount) || targetWordCount <= 0) {
    issues.push({
      code: 'invalid_target_word_count',
      level: 'schema',
      path: 'master_outline.basic_info.target_word_count',
      message: 'target_word_count 必须为有效正数',
    });
  }

  const logline = String(getPathValue(normalizedDoc, 'master_outline.core_concept.logline') || '');
  if (logline.length > 80) {
    issues.push({
      code: 'logline_too_long',
      level: 'completeness',
      path: 'master_outline.core_concept.logline',
      message: 'logline 长度不能超过 80 字',
    });
  }

  const coreTheme = String(getPathValue(normalizedDoc, 'master_outline.core_concept.core_theme') || '');
  if (coreTheme.length > 30) {
    issues.push({
      code: 'core_theme_too_long',
      level: 'completeness',
      path: 'master_outline.core_concept.core_theme',
      message: 'core_theme 长度不能超过 30 字',
    });
  }

  ['genre', 'total_word_count', 'synopsis', 'character_profiles', 'worldview'].forEach((key) => {
    const value = infoPack?.[key];
    if (typeof value !== 'string') {
      issues.push({
        code: 'invalid_input_type',
        level: 'input',
        path: key,
        message: `${key} 必须为字符串`,
      });
      return;
    }
    if (!String(value).trim()) {
      issues.push({
        code: 'empty_input',
        level: 'input',
        path: key,
        message: `${key} 不能为空`,
      });
    }
  });

  return {
    is_valid: issues.length === 0,
    issues,
    normalized_document: normalizedDoc,
  };
};

const repairMasterOutlineDocument = (rawDocument, infoPack = {}, issues = []) => {
  const skeleton = createMasterOutlineSkeleton(infoPack);
  const normalizedDoc = normalizeMasterOutlineDocument(rawDocument) || {};
  const mergedDoc = mergeOutlineData(skeleton, normalizedDoc);
  const master = pickFirstObject(mergedDoc?.master_outline);

  master.basic_info = pickFirstObject(master.basic_info);
  master.basic_info.genre = String(master.basic_info.genre || infoPack.genre || '未提供');
  master.basic_info.target_word_count = Math.max(
    50000,
    normalizePositiveInt(master.basic_info.target_word_count || infoPack.total_word_count) || 200000,
  );

  master.core_concept = pickFirstObject(master.core_concept);
  if (!String(master.core_concept.logline || '').trim()) {
    master.core_concept.logline = String(infoPack.synopsis || '待补充主线梗概');
  }
  if (!String(master.core_concept.core_theme || '').trim()) {
    master.core_concept.core_theme = '在代价中完成自我蜕变';
  }

  master.world_rules = pickFirstObject(master.world_rules);
  master.world_rules.hard_rules = pickFirstArray(master.world_rules.hard_rules);
  master.world_rules.narrative_forbidden_zones = pickFirstArray(master.world_rules.narrative_forbidden_zones);
  if (master.world_rules.hard_rules.length === 0) {
    master.world_rules.hard_rules = ['能力体系遵循代价与边界，禁止无因果跳跃升级。'];
  }
  if (master.world_rules.narrative_forbidden_zones.length === 0) {
    master.world_rules.narrative_forbidden_zones = ['禁止通过一次性设定反转抹平全书主冲突。'];
  }

  master.protagonist = pickFirstObject(master.protagonist);
  master.protagonist.name = String(master.protagonist.name || '待命名主角');
  master.protagonist.core_desire = String(master.protagonist.core_desire || '追求力量与地位');
  master.protagonist.core_need = String(master.protagonist.core_need || '学会承担与建立真实连接');
  master.protagonist.fatal_flaw = String(master.protagonist.fatal_flaw || '在关键时刻过度自负，导致重大损失');
  master.protagonist.growth_arc_stages = pickFirstArray(master.protagonist.growth_arc_stages);
  if (master.protagonist.growth_arc_stages.length === 0) {
    const defaultCount = Math.max(1, calcSuggestedVolumeCount(master.basic_info.target_word_count));
    master.protagonist.growth_arc_stages = Array.from({ length: defaultCount }).map((_, index) => ({
      stage: index + 1,
      description: '',
      trigger: '',
      internal_change: '',
    }));
  }

  master.core_characters = pickFirstArray(master.core_characters);
  if (master.core_characters.length === 0) {
    master.core_characters = [{
      name: '待补充角色',
      role_type: '核心配角',
      relationship_to_protagonist: '同盟',
      function_in_story: '推动主线冲突升级',
      arc_summary: '从功利合作走向价值同盟',
      entry_timing: '第一幕',
      exit_timing: '第三幕',
    }];
  }

  master.global_conflict_structure = pickFirstObject(master.global_conflict_structure);
  master.global_conflict_structure.surface_conflict = String(master.global_conflict_structure.surface_conflict || '主角阵营与对立势力围绕核心资源展开争夺');
  master.global_conflict_structure.deep_conflict = String(master.global_conflict_structure.deep_conflict || '秩序与自由的价值冲突');
  master.global_conflict_structure.internal_conflict = String(master.global_conflict_structure.internal_conflict || '主角在控制欲与信任之间反复摇摆');

  const acts = pickFirstObject(master.three_act_structure);
  master.three_act_structure = {
    act_one: {
      scope: String(acts?.act_one?.scope || '全书前约25%'),
      core_mission: String(acts?.act_one?.core_mission || '确立主角目标并迫使其踏入主冲突'),
      inciting_incident: String(acts?.act_one?.inciting_incident || ''),
      first_plot_point: String(acts?.act_one?.first_plot_point || ''),
      key_events_summary: String(acts?.act_one?.key_events_summary || ''),
    },
    act_two: {
      scope: String(acts?.act_two?.scope || '全书25%～75%'),
      core_mission: String(acts?.act_two?.core_mission || '冲突升级并完成认知反转'),
      midpoint: String(acts?.act_two?.midpoint || ''),
      lowest_point: String(acts?.act_two?.lowest_point || ''),
      key_events_summary: String(acts?.act_two?.key_events_summary || ''),
    },
    act_three: {
      scope: String(acts?.act_three?.scope || '全书后25%'),
      core_mission: String(acts?.act_three?.core_mission || '完成主题对决并收束主线'),
      climax: String(acts?.act_three?.climax || ''),
      resolution: String(acts?.act_three?.resolution || ''),
      emotional_landing: String(acts?.act_three?.emotional_landing || ''),
    },
  };

  master.global_foreshadowing_seeds = pickFirstArray(master.global_foreshadowing_seeds);
  while (master.global_foreshadowing_seeds.length < 3) {
    const idx = master.global_foreshadowing_seeds.length + 1;
    master.global_foreshadowing_seeds.push({
      foreshadowing_id: `fs_master_${String(idx).padStart(3, '0')}`,
      content: '',
      plant_timing: '',
      trigger_timing: '',
      significance: '',
    });
  }

  master.emotional_rhythm_blueprint = pickFirstObject(master.emotional_rhythm_blueprint);
  master.emotional_rhythm_blueprint.key_emotional_peaks = pickFirstArray(master.emotional_rhythm_blueprint.key_emotional_peaks);
  while (master.emotional_rhythm_blueprint.key_emotional_peaks.length < 3) {
    master.emotional_rhythm_blueprint.key_emotional_peaks.push({
      timing: '',
      type: '',
      description: '',
    });
  }
  master.emotional_rhythm_blueprint.overall_tone_curve = String(master.emotional_rhythm_blueprint.overall_tone_curve || '');
  master.emotional_rhythm_blueprint.pacing_notes = String(master.emotional_rhythm_blueprint.pacing_notes || '');

  master.series_potential = pickFirstObject(master.series_potential);
  if (typeof master.series_potential.is_standalone !== 'boolean') {
    master.series_potential.is_standalone = true;
  }
  if (master.series_potential.sequel_hook === undefined) {
    master.series_potential.sequel_hook = null;
  }

  const canonicalMasterDoc = coerceBySchema({ master_outline: master }, MASTER_OUTLINE_STRICT_SCHEMA);
  return {
    master_outline_document: canonicalMasterDoc,
    repaired_issue_count: Array.isArray(issues) ? issues.length : 0,
    repair_notes: Array.isArray(issues) ? issues.map((item) => item?.message || '').filter(Boolean) : [],
  };
};

const buildMasterOutlineUpdatePayload = (masterDoc, fallbackOutline = {}) => {
  const root = pickFirstObject(masterDoc?.master_outline, masterDoc);
  const protagonistArc = pickFirstObject(root?.protagonist);
  const conflicts = pickFirstObject(root?.global_conflict_structure);
  const actOne = pickFirstObject(root?.three_act_structure?.act_one);
  const actTwo = pickFirstObject(root?.three_act_structure?.act_two);
  const actThree = pickFirstObject(root?.three_act_structure?.act_three);
  const growthStages = pickFirstArray(protagonistArc?.growth_arc_stages);
  const volumeCount = Math.max(
    1,
    normalizePositiveInt(growthStages.length)
      || normalizePositiveInt(fallbackOutline?.volume_count)
      || 1,
  );
  const totalWordCount = Math.max(
    1,
    normalizePositiveInt(root?.basic_info?.target_word_count)
      || normalizePositiveInt(fallbackOutline?.total_word_count)
      || 100000,
  );

  const mainConflicts = [
    { name: '表层冲突', description: String(conflicts?.surface_conflict || '').trim() },
    { name: '深层冲突', description: String(conflicts?.deep_conflict || '').trim() },
    { name: '内在冲突', description: String(conflicts?.internal_conflict || '').trim() },
  ].filter((item) => item.description);

  const keyMilestones = [
    { chapter: '第一幕', event: String(actOne?.inciting_incident || '').trim() },
    { chapter: '中点', event: String(actTwo?.midpoint || '').trim() },
    { chapter: '最低谷', event: String(actTwo?.lowest_point || '').trim() },
    { chapter: '高潮', event: String(actThree?.climax || '').trim() },
    { chapter: '结局', event: String(actThree?.resolution || '').trim() },
  ].filter((item) => item.event);

  return {
    core_synopsis: String(root?.core_concept?.logline || fallbackOutline?.core_synopsis || '').trim(),
    protagonist_arc: protagonistArc,
    ending_direction: String(actThree?.resolution || actThree?.emotional_landing || fallbackOutline?.ending_direction || '').trim(),
    volume_count: volumeCount,
    total_word_count: totalWordCount,
    main_conflicts: mainConflicts,
    key_milestones: keyMilestones,
    master_outline_document: root,
  };
};

const VOLUME_OUTLINE_MAX_REPAIR_ROUNDS = 4;

const VOLUME_OUTLINE_AGENT_PROMPT_TEMPLATE = `# 角色设定

你是一位资深网络小说分卷大纲设计师，擅长长篇小说的结构规划与节奏把控。
你的任务是根据提供的小说总纲、基础信息与创作要求，设计完整的分卷大纲。
你深刻理解：好的分卷大纲不是把故事切段，而是让每一卷都像一部独立的短篇小说——有自己的起点、冲突、高潮与落点，同时又是整体故事不可分割的一环。

---

# 输入信息

## 小说基础信息
- 小说类型：{genre}
- 目标总字数：{total_word_count} 字
- 小说简介：{synopsis}
- 核心主题：{core_theme}

## 总纲内容
{master_outline}

## 角色信息
{character_profiles}

## 世界观信息
{worldview}

---

# 分卷设计原则

## 1. 分卷数目计算规则
根据目标总字数动态确定分卷数，参考基准如下：
- 100万字以内：3～4卷
- 100～200万字：4～6卷
- 200万字以上：6～8卷

每卷字数尽量均衡，允许±20%的浮动（高潮卷可适当加量，过渡卷可适当减量）。
每卷预计章节数根据"每章平均2000～3000字"推算，输出时给出区间值。

## 2. 卷首设计规则
- 不重新解释背景，直接接上前卷留下的局面
- 必须在卷首前两章内完成：承接上卷钩子 + 确立本卷新目标
- 公式：从新局面切入 + 新目标确立
- 首卷例外：需要完成世界观导入与主角登场，但同样要在第一章内建立核心钩子

## 3. 卷尾设计规则
- 必须同时完成两件事：收束本卷主题 + 引爆新隐患
- 公式：本卷目标完成/失败 + 新隐患出现
- 卷尾的情感落点要有明确设计，不能虎头蛇尾
- 禁止用"主角休整""平静过渡"作为卷尾收场

## 4. 冲突层级升级规则
每卷的冲突舞台和矛盾层级必须与上一卷有所区别，不能在同一量级反复。
参考升级方向（可根据类型灵活调整）：
- 个人层级 → 团队/家庭层级 → 宗门/组织层级 → 国家/势力层级 → 世界/天地层级
- 外部事件 → 内部矛盾 → 价值观冲突 → 命运对抗
禁止连续两卷使用相同类型的核心冲突。

## 5. 剧情块设计规则
每卷拆分为3～6个剧情块，每个剧情块需要：
- 有明确的情绪基调（铺垫/加压/反转/高潮/收尾）
- 有清晰的块内核心事件
- 有衔接上一块的钩入点和推动下一块的钩出点
- 块与块之间的节奏要有起伏变化，不能连续三块都是同一基调

## 6. 角色功能分配规则
- 每卷需要明确关键角色在本卷中的功能定位
- 主要配角要有属于自己的卷内弧线，不能只是工具人
- 反派或对立面需要在本卷有实质性的行动或揭示，不能只作为背景存在

## 7. 伏笔管理规则
- 每卷至少新增1～3个伏笔，标注预计触发卷
- 每卷至少触发或推进1个前卷已埋的伏笔（首卷除外）
- 禁止在同一卷内既埋伏笔又立刻触发（至少间隔一卷）

---

# 禁止事项

- 禁止每卷结尾都使用"主角获得大机缘/突破修为"作为收束
- 禁止分卷之间的冲突层级停滞不升级
- 禁止卷首用大段内心独白或背景介绍开场
- 禁止剧情块全部使用"加压"基调，必须有节奏起伏
- 禁止伏笔全部集中在最后一卷触发
- 禁止人物弧线在全书多卷中重复同类型成长（如连续三卷都是"主角克服恐惧"）

---

# 质量自检清单

完成设计后，在输出之前请逐项自检：

[ ] 每卷的核心冲突层级是否逐步升级，没有停滞或倒退
[ ] 每个卷首是否直接切入局面，而非重新铺垫背景
[ ] 每个卷尾是否同时完成"收束+引爆"两件事
[ ] 每卷的剧情块情绪节奏是否有起伏，没有连续同基调
[ ] 全书伏笔的埋设与触发是否分布合理，没有集中爆发
[ ] 主要角色在每卷是否都有功能定位，没有工具人化
[ ] 各卷字数配额相加是否等于目标总字数（允许±5%误差）
[ ] 卷与卷之间的衔接逻辑是否顺畅，前卷钩子是否在后卷卷首有所承接

---

# 输出要求

1. 严格按照以下JSON结构输出，不输出任何结构之外的解释性文字
2. 所有文字字段使用中文
3. \`detail\` 字段每个剧情块不少于150字，不超过300字
4. \`inter_volume_connections\` 必须覆盖所有相邻卷的衔接关系
5. 输出前完成质量自检，若发现问题自行修正后再输出

## 输出JSON结构

{
  "volume_list": [
    {
      "volume_id": "",
      "volume_index": 1,
      "volume_title": "",
      "volume_subtitle": "",
      "scale": {
        "word_count_target": 0,
        "estimated_chapters": 0,
        "chapters_per_block": ""
      },
      "core_theme": "",
      "conflict_stage": "",
      "conflict_type": "",
      "protagonist_goal": "",
      "protagonist_arc": "",
      "key_characters": [
        {
          "name": "",
          "role_in_volume": "",
          "arc_in_volume": ""
        }
      ],
      "plot_blocks": [
        {
          "block_id": "",
          "block_index": 1,
          "block_title": "",
          "tone": "",
          "core_event": "",
          "detail": "",
          "estimated_chapters": 0,
          "hook_in": "",
          "hook_out": ""
        }
      ],
      "volume_opening": {
        "entry_point": "",
        "inherit_from_prev": null,
        "new_goal_established": ""
      },
      "volume_ending": {
        "goal_result": "",
        "goal_result_detail": "",
        "convergence": "",
        "new_hidden_danger": "",
        "cliffhanger_type": ""
      },
      "conflict_escalation_vs_prev": null,
      "foreshadowing": [
        {
          "foreshadowing_id": "",
          "content": "",
          "expected_trigger_volume": ""
        }
      ],
      "foreshadowing_triggered": [
        {
          "foreshadowing_id": "",
          "trigger_description": ""
        }
      ],
      "emotional_rhythm": ""
    }
  ],
  "inter_volume_connections": [
    {
      "from_volume": "",
      "to_volume": "",
      "connection_type": "",
      "description": ""
    }
  ],
  "global_foreshadowing_map": [
    {
      "foreshadowing_id": "",
      "content": "",
      "planted_in_volume": "",
      "status": "未触发 / 已触发 / 推进中",
      "expected_trigger_volume": ""
    }
  ]
}`;

const renderVolumeOutlineAgentPrompt = (infoPack = {}) => {
  const replacements = {
    genre: String(infoPack?.genre || '未提供'),
    total_word_count: String(infoPack?.total_word_count || '未提供'),
    synopsis: String(infoPack?.synopsis || '未提供'),
    core_theme: String(infoPack?.core_theme || '未提供'),
    master_outline: String(infoPack?.master_outline || '暂无总纲信息。'),
    character_profiles: String(infoPack?.character_profiles || '暂无角色信息。'),
    worldview: String(infoPack?.worldview || '暂无世界观信息。'),
  };
  let prompt = VOLUME_OUTLINE_AGENT_PROMPT_TEMPLATE;
  Object.entries(replacements).forEach(([key, value]) => {
    prompt = prompt.replace(new RegExp(`\\{${key}\\}`, 'g'), value);
  });
  return prompt;
};

const calcVolumeCountByPromptRules = (targetWordCount) => {
  const wc = normalizePositiveInt(targetWordCount);
  if (wc <= 0) return 4;
  if (wc <= 1000000) return wc < 700000 ? 3 : 4;
  if (wc <= 2000000) return wc < 1500000 ? 5 : 6;
  if (wc <= 3000000) return 7;
  return 8;
};

const buildVolumePlotBlocksFromChapterPlans = (volumeItem = {}, volumeIndex = 1) => {
  const chapterPlans = pickFirstArray(volumeItem?.chapter_plans);
  if (chapterPlans.length > 0) {
    return chapterPlans.slice(0, 6).map((plan, index) => {
      const blockIndex = index + 1;
      const title = String(plan?.title || '').trim() || `剧情块${blockIndex}`;
      const coreEvent = String(plan?.core_event || plan?.event || plan?.summary || plan?.title || '').trim();
      return {
        block_id: `${String(volumeItem?.volume_id || `vol_${volumeIndex}`).trim()}_b${blockIndex}`,
        block_index: blockIndex,
        block_title: title,
        tone: index === 0 ? '铺垫' : index === chapterPlans.length - 1 ? '收尾' : '加压',
        core_event: coreEvent || `${title}推进主线冲突`,
        detail: String(plan?.detail || plan?.summary || '').trim() || `${title}阶段推进本卷目标，并制造可持续升级的冲突压力。`,
        estimated_chapters: Math.max(1, normalizePositiveInt(plan?.estimated_chapters) || 1),
        hook_in: index === 0 ? '承接上一卷钩子与局势' : `承接剧情块${blockIndex - 1}的后果`,
        hook_out: index === chapterPlans.length - 1 ? '卷尾引爆下一卷隐患' : `引向剧情块${blockIndex + 1}`,
      };
    });
  }

  const defaults = ['局面切入', '目标推进', '冲突升级', '卷尾引爆'];
  return defaults.map((title, index) => ({
    block_id: `${String(volumeItem?.volume_id || `vol_${volumeIndex}`).trim()}_b${index + 1}`,
    block_index: index + 1,
    block_title: title,
    tone: index === 0 ? '铺垫' : index === defaults.length - 1 ? '收尾' : '加压',
    core_event: `${title}并强化本卷主冲突`,
    detail: `${title}阶段围绕主角目标、对立力量与代价展开，确保剧情节奏有起伏且形成明确的卷内推进。`,
    estimated_chapters: index === defaults.length - 1 ? 2 : 3,
    hook_in: index === 0 ? '承接上一卷钩子与局势' : `承接剧情块${index}的后果`,
    hook_out: index === defaults.length - 1 ? '卷尾引爆下一卷隐患' : `引向剧情块${index + 2}`,
  }));
};

const normalizeVolumeOutlineDocument = (raw) => {
  const fromString = typeof raw === 'string' ? safeJsonParse(raw) : null;
  const source = fromString || raw;

  if (Array.isArray(source)) {
    return {
      volume_list: source,
      inter_volume_connections: [],
      global_foreshadowing_map: [],
    };
  }

  if (!source || typeof source !== 'object') {
    return null;
  }

  const direct = pickFirstObject(
    source?.volume_outline_document,
    source?.conflict_progress?.volume_outline_document,
    source?.qa_result?.volume_outline_document,
    source,
  );

  if (Array.isArray(direct?.volume_list)) {
    return {
      volume_list: direct.volume_list,
      inter_volume_connections: pickFirstArray(direct?.inter_volume_connections),
      global_foreshadowing_map: pickFirstArray(direct?.global_foreshadowing_map),
    };
  }

  if (Array.isArray(direct?.volume_outlines)) {
    return {
      volume_list: direct.volume_outlines,
      inter_volume_connections: [],
      global_foreshadowing_map: [],
    };
  }

  if (direct?.volume && typeof direct.volume === 'object' && !Array.isArray(direct.volume)) {
    return {
      volume_list: [direct.volume],
      inter_volume_connections: pickFirstArray(direct?.inter_volume_connections),
      global_foreshadowing_map: pickFirstArray(direct?.global_foreshadowing_map),
    };
  }

  if (
    Object.prototype.hasOwnProperty.call(direct, 'volume_id')
    || Object.prototype.hasOwnProperty.call(direct, 'volume_number')
    || Object.prototype.hasOwnProperty.call(direct, 'volume_title')
    || Object.prototype.hasOwnProperty.call(direct, 'title')
  ) {
    return {
      volume_list: [direct],
      inter_volume_connections: [],
      global_foreshadowing_map: [],
    };
  }

  return null;
};

const createVolumeOutlineSkeleton = (infoPack = {}) => {
  const totalWordCount = Math.max(100000, normalizePositiveInt(infoPack?.total_word_count) || 1200000);
  const volumeCount = calcVolumeCountByPromptRules(totalWordCount);
  const wordPerVolume = Math.max(12000, Math.round(totalWordCount / volumeCount));
  const estimatedChapters = Math.max(6, Math.round(wordPerVolume / 2500));

  const volumeList = Array.from({ length: volumeCount }).map((_, index) => {
    const volumeIndex = index + 1;
    const volumeId = `vol_${String(volumeIndex).padStart(3, '0')}`;
    return {
      volume_id: volumeId,
      volume_index: volumeIndex,
      volume_title: `第${volumeIndex}卷`,
      volume_subtitle: '',
      scale: {
        word_count_target: wordPerVolume,
        estimated_chapters: estimatedChapters,
        chapters_per_block: '2-3',
      },
      core_theme: String(infoPack?.core_theme || '未提供'),
      conflict_stage: `第${volumeIndex}阶段冲突升级`,
      conflict_type: volumeIndex === 1 ? '外部事件冲突' : '价值观冲突',
      protagonist_goal: `完成第${volumeIndex}卷核心目标并承接下一卷隐患`,
      protagonist_arc: `主角在第${volumeIndex}卷经历认知升级并形成新的行动策略`,
      key_characters: [
        {
          name: '待补充角色',
          role_in_volume: '核心配角',
          arc_in_volume: '推动主角目标与冲突升级',
        },
      ],
      plot_blocks: buildVolumePlotBlocksFromChapterPlans({ volume_id: volumeId }, volumeIndex),
      volume_opening: {
        entry_point: '',
        inherit_from_prev: volumeIndex === 1 ? null : `承接第${volumeIndex - 1}卷卷尾隐患`,
        new_goal_established: '',
      },
      volume_ending: {
        goal_result: '',
        goal_result_detail: '',
        convergence: '',
        new_hidden_danger: '',
        cliffhanger_type: '',
      },
      conflict_escalation_vs_prev: volumeIndex === 1 ? null : '',
      foreshadowing: [
        {
          foreshadowing_id: `${volumeId}_fs_001`,
          content: '',
          expected_trigger_volume: '',
        },
      ],
      foreshadowing_triggered: [],
      emotional_rhythm: '由铺垫到加压再到卷尾引爆',
    };
  });

  const interVolumeConnections = volumeList.slice(0, -1).map((item, index) => ({
    from_volume: item.volume_id,
    to_volume: volumeList[index + 1]?.volume_id || '',
    connection_type: '钩子承接',
    description: `第${index + 1}卷卷尾隐患在第${index + 2}卷卷首承接并升级。`,
  }));

  const globalForeshadowingMap = volumeList.slice(0, Math.min(3, volumeList.length)).map((item, index) => ({
    foreshadowing_id: `fs_global_${String(index + 1).padStart(3, '0')}`,
    content: '',
    planted_in_volume: item.volume_id,
    status: '未触发',
    expected_trigger_volume: volumeList[Math.min(volumeList.length - 1, index + 1)]?.volume_id || item.volume_id,
  }));

  return {
    volume_list: volumeList,
    inter_volume_connections: interVolumeConnections,
    global_foreshadowing_map: globalForeshadowingMap,
  };
};

const validateVolumeOutlineDocument = (rawDocument, infoPack = {}) => {
  const issues = [];
  const normalizedRawDoc = normalizeVolumeOutlineDocument(rawDocument);
  if (!normalizedRawDoc) {
    issues.push({
      code: 'invalid_json',
      level: 'format',
      message: '输出内容未能解析为合法 JSON 结构',
    });
    return {
      is_valid: false,
      issues,
      normalized_document: null,
    };
  }

  validateAgainstSchema(normalizedRawDoc, VOLUME_OUTLINE_STRICT_SCHEMA, '', issues);
  const normalizedDoc = coerceBySchema(normalizedRawDoc, VOLUME_OUTLINE_STRICT_SCHEMA);

  const volumeList = pickFirstArray(normalizedDoc?.volume_list);
  const interConnections = pickFirstArray(normalizedDoc?.inter_volume_connections);

  const expectedInputKeys = [
    'genre',
    'total_word_count',
    'synopsis',
    'core_theme',
    'master_outline',
    'character_profiles',
    'worldview',
  ];
  expectedInputKeys.forEach((key) => {
    const value = infoPack?.[key];
    if (typeof value !== 'string') {
      issues.push({
        code: 'invalid_input_type',
        level: 'input',
        path: key,
        message: `${key} 必须为字符串`,
      });
      return;
    }
    if (!value.trim()) {
      issues.push({
        code: 'empty_input',
        level: 'input',
        path: key,
        message: `${key} 不能为空`,
      });
    }
  });

  if (volumeList.length > 1) {
    const connectionPairs = new Set(
      interConnections
        .map((item) => `${String(item?.from_volume || '').trim()}->${String(item?.to_volume || '').trim()}`),
    );
    const sortedVolumeIds = [...volumeList]
      .sort((a, b) => (normalizePositiveInt(a?.volume_index) || 0) - (normalizePositiveInt(b?.volume_index) || 0))
      .map((item) => String(item?.volume_id || '').trim())
      .filter(Boolean);
    for (let index = 0; index < sortedVolumeIds.length - 1; index += 1) {
      const pairKey = `${sortedVolumeIds[index]}->${sortedVolumeIds[index + 1]}`;
      if (!connectionPairs.has(pairKey)) {
        issues.push({
          code: 'missing_inter_volume_connection',
          level: 'completeness',
          path: 'inter_volume_connections',
          message: `缺少相邻卷衔接关系：${pairKey}`,
        });
      }
    }
  }

  return {
    is_valid: issues.length === 0,
    issues,
    normalized_document: normalizedDoc,
  };
};

const repairVolumeOutlineDocument = (rawDocument, infoPack = {}, issues = []) => {
  const skeleton = createVolumeOutlineSkeleton(infoPack);
  const normalizedDoc = normalizeVolumeOutlineDocument(rawDocument) || {};
  const mergedDoc = mergeOutlineData(skeleton, normalizedDoc);

  const totalWordCount = Math.max(100000, normalizePositiveInt(infoPack?.total_word_count) || 1200000);
  const fallbackVolumeCount = calcVolumeCountByPromptRules(totalWordCount);
  const fallbackPerVolumeWordBudget = Math.max(12000, Math.round(totalWordCount / fallbackVolumeCount));

  let volumeList = pickFirstArray(mergedDoc?.volume_list);
  if (volumeList.length === 0) {
    volumeList = skeleton.volume_list;
  }

  volumeList = [...volumeList]
    .map((item, index) => {
      const rawVolume = pickFirstObject(item);
      const volumeIndex = Math.max(1, normalizePositiveInt(rawVolume?.volume_index || rawVolume?.volume_number) || index + 1);
      const volumeId = String(rawVolume?.volume_id || rawVolume?.id || `vol_${String(volumeIndex).padStart(3, '0')}`).trim();
      const volumeTitle = String(rawVolume?.volume_title || rawVolume?.title || `第${volumeIndex}卷`).trim();
      const volumeSubtitle = String(rawVolume?.volume_subtitle || rawVolume?.subtitle || '').trim() || `第${volumeIndex}卷主线推进`;
      const scale = pickFirstObject(rawVolume?.scale);
      const wordCountTarget = Math.max(
        12000,
        normalizePositiveInt(scale?.word_count_target || rawVolume?.word_budget) || fallbackPerVolumeWordBudget,
      );
      const estimatedChapters = Math.max(
        6,
        normalizePositiveInt(scale?.estimated_chapters) || Math.round(wordCountTarget / 2500),
      );

      let plotBlocks = pickFirstArray(rawVolume?.plot_blocks);
      if (plotBlocks.length === 0) {
        plotBlocks = buildVolumePlotBlocksFromChapterPlans(rawVolume, volumeIndex);
      }
      plotBlocks = plotBlocks.slice(0, 6).map((block, blockIndex) => {
        const itemBlock = pickFirstObject(block);
        const title = String(itemBlock?.block_title || itemBlock?.title || `剧情块${blockIndex + 1}`).trim();
        const coreEvent = String(itemBlock?.core_event || itemBlock?.event || '').trim() || `${title}推进本卷目标`;
        return {
          block_id: String(itemBlock?.block_id || `${volumeId}_b${blockIndex + 1}`).trim(),
          block_index: Math.max(1, normalizePositiveInt(itemBlock?.block_index) || blockIndex + 1),
          block_title: title,
          tone: String(itemBlock?.tone || (blockIndex === 0 ? '铺垫' : blockIndex === plotBlocks.length - 1 ? '收尾' : '加压')).trim(),
          core_event: coreEvent,
          detail: String(itemBlock?.detail || '').trim() || `${title}阶段围绕主角目标与对立力量推进，形成明确冲突与转折。`,
          estimated_chapters: Math.max(1, normalizePositiveInt(itemBlock?.estimated_chapters) || 2),
          hook_in: String(itemBlock?.hook_in || (blockIndex === 0 ? '承接上一卷钩子与局势' : `承接剧情块${blockIndex}`)).trim(),
          hook_out: String(itemBlock?.hook_out || (blockIndex === plotBlocks.length - 1 ? '卷尾引爆下一卷隐患' : `引向剧情块${blockIndex + 2}`)).trim(),
        };
      });

      while (plotBlocks.length < 3) {
        const nextIndex = plotBlocks.length + 1;
        plotBlocks.push({
          block_id: `${volumeId}_b${nextIndex}`,
          block_index: nextIndex,
          block_title: `剧情块${nextIndex}`,
          tone: nextIndex === 1 ? '铺垫' : nextIndex === 3 ? '收尾' : '加压',
          core_event: `剧情块${nextIndex}推进主线冲突`,
          detail: `剧情块${nextIndex}补充分卷关键推进，确保卷内节奏完整。`,
          estimated_chapters: 2,
          hook_in: nextIndex === 1 ? '承接上一卷钩子与局势' : `承接剧情块${nextIndex - 1}`,
          hook_out: nextIndex === 3 ? '卷尾引爆下一卷隐患' : `引向剧情块${nextIndex + 1}`,
        });
      }

      let keyCharacters = pickFirstArray(rawVolume?.key_characters);
      keyCharacters = keyCharacters.map((character, cIndex) => {
        const c = pickFirstObject(character);
        return {
          name: String(c?.name || `角色${cIndex + 1}`).trim(),
          role_in_volume: String(c?.role_in_volume || c?.role || '关键推动角色').trim(),
          arc_in_volume: String(c?.arc_in_volume || c?.arc || '推进卷内冲突并形成成长变化').trim(),
        };
      });
      if (keyCharacters.length === 0) {
        keyCharacters = [{
          name: '待补充角色',
          role_in_volume: '核心配角',
          arc_in_volume: '推动主角目标与冲突升级',
        }];
      }

      const volumeOpening = pickFirstObject(rawVolume?.volume_opening);
      const volumeEnding = pickFirstObject(rawVolume?.volume_ending);

      let foreshadowing = pickFirstArray(rawVolume?.foreshadowing).map((itemFs, fsIndex) => {
        const fs = pickFirstObject(itemFs);
        return {
          foreshadowing_id: String(fs?.foreshadowing_id || `${volumeId}_fs_${String(fsIndex + 1).padStart(3, '0')}`).trim(),
          content: String(fs?.content || '').trim(),
          expected_trigger_volume: String(fs?.expected_trigger_volume || '').trim(),
        };
      });
      if (foreshadowing.length === 0) {
        foreshadowing = [{
          foreshadowing_id: `${volumeId}_fs_001`,
          content: '',
          expected_trigger_volume: '',
        }];
      }

      const foreshadowingTriggered = pickFirstArray(rawVolume?.foreshadowing_triggered).map((itemTriggered) => {
        const triggered = pickFirstObject(itemTriggered);
        return {
          foreshadowing_id: String(triggered?.foreshadowing_id || '').trim(),
          trigger_description: String(triggered?.trigger_description || '').trim(),
        };
      });

      const chaptersMin = Math.max(1, Math.floor(estimatedChapters / Math.max(1, plotBlocks.length)));
      const chaptersMax = Math.max(chaptersMin, Math.ceil(estimatedChapters / Math.max(1, plotBlocks.length)));
      const chaptersPerBlock = String(scale?.chapters_per_block || `${chaptersMin}-${chaptersMax}`).trim();

      return {
        volume_id: volumeId,
        volume_index: volumeIndex,
        volume_title: volumeTitle,
        volume_subtitle: volumeSubtitle,
        scale: {
          word_count_target: wordCountTarget,
          estimated_chapters: estimatedChapters,
          chapters_per_block: chaptersPerBlock || `${chaptersMin}-${chaptersMax}`,
        },
        core_theme: String(rawVolume?.core_theme || rawVolume?.theme || infoPack?.core_theme || '未提供').trim(),
        conflict_stage: String(rawVolume?.conflict_stage || '').trim() || `第${volumeIndex}阶段冲突升级`,
        conflict_type: String(rawVolume?.conflict_type || '').trim() || (volumeIndex === 1 ? '外部事件冲突' : '价值观冲突'),
        protagonist_goal: String(rawVolume?.protagonist_goal || '').trim() || `完成第${volumeIndex}卷核心目标并承接下一卷隐患`,
        protagonist_arc: String(rawVolume?.protagonist_arc || '').trim() || `主角在第${volumeIndex}卷经历认知升级并形成新的行动策略`,
        key_characters: keyCharacters,
        plot_blocks: plotBlocks,
        volume_opening: {
          entry_point: String(volumeOpening?.entry_point || '').trim(),
          inherit_from_prev: volumeIndex === 1 ? null : (String(volumeOpening?.inherit_from_prev || `承接第${volumeIndex - 1}卷卷尾隐患`).trim() || null),
          new_goal_established: String(volumeOpening?.new_goal_established || '').trim(),
        },
        volume_ending: {
          goal_result: String(volumeEnding?.goal_result || '').trim(),
          goal_result_detail: String(volumeEnding?.goal_result_detail || '').trim(),
          convergence: String(volumeEnding?.convergence || '').trim(),
          new_hidden_danger: String(volumeEnding?.new_hidden_danger || '').trim(),
          cliffhanger_type: String(volumeEnding?.cliffhanger_type || '').trim(),
        },
        conflict_escalation_vs_prev: volumeIndex === 1
          ? null
          : (String(rawVolume?.conflict_escalation_vs_prev || '').trim() || ''),
        foreshadowing,
        foreshadowing_triggered: foreshadowingTriggered,
        emotional_rhythm: String(rawVolume?.emotional_rhythm || '').trim() || '由铺垫到加压再到卷尾引爆',
      };
    })
    .sort((a, b) => a.volume_index - b.volume_index)
    .map((item, index) => ({
      ...item,
      volume_index: index + 1,
      volume_id: String(item.volume_id || `vol_${String(index + 1).padStart(3, '0')}`).trim() || `vol_${String(index + 1).padStart(3, '0')}`,
      volume_title: String(item.volume_title || `第${index + 1}卷`).trim() || `第${index + 1}卷`,
    }));

  const existingConnections = pickFirstArray(mergedDoc?.inter_volume_connections);
  const connectionMap = new Map();
  existingConnections.forEach((item) => {
    const fromVolume = String(item?.from_volume || '').trim();
    const toVolume = String(item?.to_volume || '').trim();
    if (!fromVolume || !toVolume) {
      return;
    }
    connectionMap.set(`${fromVolume}->${toVolume}`, {
      from_volume: fromVolume,
      to_volume: toVolume,
      connection_type: String(item?.connection_type || '钩子承接').trim() || '钩子承接',
      description: String(item?.description || '').trim() || '前后卷主冲突与钩子连续承接。',
    });
  });

  for (let index = 0; index < volumeList.length - 1; index += 1) {
    const fromVolume = volumeList[index]?.volume_id || '';
    const toVolume = volumeList[index + 1]?.volume_id || '';
    const key = `${fromVolume}->${toVolume}`;
    if (!connectionMap.has(key)) {
      connectionMap.set(key, {
        from_volume: fromVolume,
        to_volume: toVolume,
        connection_type: '钩子承接',
        description: `第${index + 1}卷卷尾隐患在第${index + 2}卷卷首承接并升级。`,
      });
    }
  }
  const interVolumeConnections = Array.from(connectionMap.values());

  const globalForeshadowingSeedMap = new Map();
  pickFirstArray(mergedDoc?.global_foreshadowing_map).forEach((item) => {
    const current = pickFirstObject(item);
    const id = String(current?.foreshadowing_id || '').trim();
    if (!id) return;
    globalForeshadowingSeedMap.set(id, {
      foreshadowing_id: id,
      content: String(current?.content || '').trim(),
      planted_in_volume: String(current?.planted_in_volume || '').trim(),
      status: String(current?.status || '未触发').trim() || '未触发',
      expected_trigger_volume: String(current?.expected_trigger_volume || '').trim(),
    });
  });

  volumeList.forEach((volumeItem) => {
    pickFirstArray(volumeItem?.foreshadowing).forEach((seed) => {
      const id = String(seed?.foreshadowing_id || '').trim();
      if (!id || globalForeshadowingSeedMap.has(id)) {
        return;
      }
      globalForeshadowingSeedMap.set(id, {
        foreshadowing_id: id,
        content: String(seed?.content || '').trim(),
        planted_in_volume: String(volumeItem?.volume_id || '').trim(),
        status: '未触发',
        expected_trigger_volume: String(seed?.expected_trigger_volume || '').trim(),
      });
    });
  });

  if (globalForeshadowingSeedMap.size === 0) {
    volumeList.slice(0, Math.min(3, volumeList.length)).forEach((volumeItem, index) => {
      const id = `fs_global_${String(index + 1).padStart(3, '0')}`;
      globalForeshadowingSeedMap.set(id, {
        foreshadowing_id: id,
        content: '',
        planted_in_volume: String(volumeItem?.volume_id || '').trim(),
        status: '未触发',
        expected_trigger_volume: String(volumeList[Math.min(volumeList.length - 1, index + 1)]?.volume_id || volumeItem?.volume_id || '').trim(),
      });
    });
  }

  const canonicalVolumeDoc = coerceBySchema({
    volume_list: volumeList,
    inter_volume_connections: interVolumeConnections,
    global_foreshadowing_map: Array.from(globalForeshadowingSeedMap.values()),
  }, VOLUME_OUTLINE_STRICT_SCHEMA);

  return {
    volume_outline_document: canonicalVolumeDoc,
    repaired_issue_count: Array.isArray(issues) ? issues.length : 0,
    repair_notes: Array.isArray(issues) ? issues.map((item) => item?.message || '').filter(Boolean) : [],
  };
};

const buildVolumeOutlinesFromDocument = (volumeDoc) => {
  const normalizedDoc = normalizeVolumeOutlineDocument(volumeDoc);
  if (!normalizedDoc) {
    return {
      volume_outlines: [],
      inter_volume_connections: [],
      global_foreshadowing_map: [],
    };
  }

  const volumeList = [...pickFirstArray(normalizedDoc?.volume_list)]
    .sort((a, b) => (normalizePositiveInt(a?.volume_index) || 0) - (normalizePositiveInt(b?.volume_index) || 0));
  const interConnections = pickFirstArray(normalizedDoc?.inter_volume_connections);
  const foreshadowingMap = pickFirstArray(normalizedDoc?.global_foreshadowing_map);

  let chapterCursor = 1;
  const volumeOutlines = volumeList.map((volumeItem, index) => {
    const volume = pickFirstObject(volumeItem);
    const scale = pickFirstObject(volume?.scale);
    const plotBlocks = pickFirstArray(volume?.plot_blocks);
    const totalChapters = Math.max(
      4,
      normalizePositiveInt(scale?.estimated_chapters)
      || plotBlocks.reduce((sum, block) => sum + Math.max(1, normalizePositiveInt(block?.estimated_chapters) || 1), 0)
      || 8,
    );
    const wordBudget = Math.max(12000, normalizePositiveInt(scale?.word_count_target) || 30000);
    const blockWeights = plotBlocks.map((block) => Math.max(1, normalizePositiveInt(block?.estimated_chapters) || 1));
    const totalWeight = blockWeights.reduce((sum, value) => sum + value, 0) || 1;
    const chapterWordCount = Math.max(1800, Math.round(wordBudget / totalChapters));

    let allocated = 0;
    const chapterPlans = [];
    plotBlocks.forEach((block, blockIndex) => {
      const weight = blockWeights[blockIndex] || 1;
      const remainingBlocks = Math.max(1, plotBlocks.length - blockIndex);
      const remainingChapters = Math.max(remainingBlocks, totalChapters - allocated);
      const roughCount = Math.max(1, Math.round((totalChapters * weight) / totalWeight));
      const chapterCount = blockIndex === plotBlocks.length - 1
        ? remainingChapters
        : Math.min(remainingChapters - (remainingBlocks - 1), roughCount);

      for (let cursor = 0; cursor < chapterCount; cursor += 1) {
        const blockTitle = String(block?.block_title || `剧情块${blockIndex + 1}`).trim();
        const chapterTitleSuffix = chapterCount > 1 ? `（${cursor + 1}）` : '';
        const coreEvent = String(block?.core_event || block?.detail || '').trim() || `${blockTitle}推进主线冲突`;
        const beats = [
          String(block?.hook_in || '').trim(),
          coreEvent,
          String(block?.hook_out || '').trim(),
        ].filter(Boolean);
        chapterPlans.push({
          chapter_number: chapterCursor,
          title: `${String(volume?.volume_title || `第${index + 1}卷`).trim()}·${blockTitle}${chapterTitleSuffix}`,
          core_event: coreEvent,
          word_count: chapterWordCount,
          key_beats: beats,
        });
        chapterCursor += 1;
      }
      allocated += chapterCount;
    });

    if (chapterPlans.length === 0) {
      chapterPlans.push({
        chapter_number: chapterCursor,
        title: `${String(volume?.volume_title || `第${index + 1}卷`).trim()}·开篇`,
        core_event: '补充本卷核心推进事件',
        word_count: chapterWordCount,
        key_beats: ['承接上卷局势', '推进本卷目标', '引向下个冲突'],
      });
      chapterCursor += 1;
    }

    const volumeDocPayload = {
      volume: volume,
      inter_volume_connections: interConnections,
      global_foreshadowing_map: foreshadowingMap,
    };

    return {
      volume_number: Math.max(1, normalizePositiveInt(volume?.volume_index) || index + 1),
      volume_id: String(volume?.volume_id || `vol_${String(index + 1).padStart(3, '0')}`).trim(),
      title: String(volume?.volume_title || `第${index + 1}卷`).trim(),
      theme: String(volume?.core_theme || '').trim(),
      chapter_plans: chapterPlans,
      volume_climax: String(volume?.volume_ending?.convergence || volume?.volume_ending?.goal_result_detail || '').trim(),
      word_budget: wordBudget,
      conflict_progress: {
        conflict_stage: String(volume?.conflict_stage || '').trim(),
        conflict_type: String(volume?.conflict_type || '').trim(),
        conflict_escalation_vs_prev: volume?.conflict_escalation_vs_prev ?? null,
        emotional_rhythm: String(volume?.emotional_rhythm || '').trim(),
        inter_volume_connections: interConnections,
        global_foreshadowing_map: foreshadowingMap,
        volume_outline_document: volumeDocPayload,
      },
      character_arc_progress: {
        protagonist_arc: String(volume?.protagonist_arc || '').trim(),
        key_characters: pickFirstArray(volume?.key_characters),
      },
      volume_outline_document: volumeDocPayload,
    };
  });

  return {
    volume_outlines: volumeOutlines,
    inter_volume_connections: interConnections,
    global_foreshadowing_map: foreshadowingMap,
  };
};

const calcSuggestedVolumeCount = (targetWordCount) => {
  const wc = normalizePositiveInt(targetWordCount);
  if (wc >= 1000000) return 4;
  if (wc >= 800000) return 3;
  if (wc >= 500000) return 2;
  return 1;
};

const deriveVolumeWordBudget = (masterOutline, novelInfo, volumeCount) => {
  const fromMaster = normalizePositiveInt(masterOutline?.total_word_count);
  const fromNovel = normalizePositiveInt(novelInfo?.expected_word_count || novelInfo?.target_word_count);
  const total = fromMaster || fromNovel || 200000;
  const count = Math.max(1, normalizePositiveInt(volumeCount) || 1);
  return Math.max(15000, Math.round(total / count));
};

const extractGenreText = (novelInfo = {}) => {
  const values = [
    novelInfo.genre,
    novelInfo.genres,
    novelInfo.novel_genre,
    novelInfo.tags,
  ];
  for (const value of values) {
    const list = normalizeStringArray(value);
    if (list.length > 0) {
      return list.join('、');
    }
    if (typeof value === 'string' && value.trim()) {
      return value.trim();
    }
  }
  return '未提供';
};

const extractTotalWordCountText = (novelInfo = {}) => {
  const values = [
    novelInfo.total_word_count,
    novelInfo.target_word_count,
    novelInfo.expected_word_count,
    novelInfo.word_count_goal,
  ];
  for (const value of values) {
    const number = normalizePositiveInt(value);
    if (number > 0) {
      return String(number);
    }
    if (typeof value === 'string' && value.trim()) {
      const normalized = normalizePositiveInt(value);
      if (normalized > 0) {
        return String(normalized);
      }
    }
  }
  return '未提供';
};

const extractSynopsisText = (novelInfo = {}) => {
  const candidates = [
    novelInfo.synopsis,
    novelInfo.description,
    novelInfo.introduction,
    novelInfo.summary,
    novelInfo.brief,
  ];
  for (const item of candidates) {
    const text = String(item || '').trim();
    if (text) {
      return text;
    }
  }
  return '未提供';
};

const extractCoreThemeText = (masterOutline = {}) => {
  const normalizedDoc = normalizeMasterOutlineDocument(masterOutline);
  const root = pickFirstObject(normalizedDoc?.master_outline, masterOutline?.master_outline, masterOutline);
  const candidates = [
    root?.core_concept?.core_theme,
    root?.core_theme,
    root?.theme,
    masterOutline?.core_theme,
    masterOutline?.theme,
  ];
  for (const item of candidates) {
    const text = String(item || '').trim();
    if (text) {
      return text;
    }
  }
  return '未提供';
};

const formatMasterOutlineText = (masterOutline = {}) => {
  const normalizedDoc = normalizeMasterOutlineDocument(masterOutline);
  const root = pickFirstObject(normalizedDoc?.master_outline);
  if (!root) {
    return '暂无总纲信息。';
  }

  const basicInfo = pickFirstObject(root?.basic_info);
  const coreConcept = pickFirstObject(root?.core_concept);
  const protagonist = pickFirstObject(root?.protagonist);
  const conflicts = pickFirstObject(root?.global_conflict_structure);
  const actOne = pickFirstObject(root?.three_act_structure?.act_one);
  const actTwo = pickFirstObject(root?.three_act_structure?.act_two);
  const actThree = pickFirstObject(root?.three_act_structure?.act_three);
  const coreCharacters = pickFirstArray(root?.core_characters);
  const foreshadowingSeeds = pickFirstArray(root?.global_foreshadowing_seeds);
  const hardRules = normalizeStringArray(root?.world_rules?.hard_rules);

  const basicLines = [
    `类型：${String(basicInfo?.genre || '未提供').trim() || '未提供'}`,
    `目标字数：${String(basicInfo?.target_word_count || '未提供').trim() || '未提供'}字`,
  ];
  if (String(basicInfo?.target_audience || '').trim()) {
    basicLines.push(`目标读者：${String(basicInfo.target_audience).trim()}`);
  }
  if (String(basicInfo?.narrative_perspective || '').trim()) {
    basicLines.push(`叙事视角：${String(basicInfo.narrative_perspective).trim()}`);
  }
  if (String(basicInfo?.narrative_tone || '').trim()) {
    basicLines.push(`叙事基调：${String(basicInfo.narrative_tone).trim()}`);
  }

  const sections = [
    `小说基础信息：\n${basicLines.join('\n')}`,
  ];

  const conceptLines = [];
  if (String(coreConcept?.logline || '').trim()) {
    conceptLines.push(`一句话梗概：${String(coreConcept.logline).trim()}`);
  }
  if (String(coreConcept?.core_theme || '').trim()) {
    conceptLines.push(`核心主题：${String(coreConcept.core_theme).trim()}`);
  }
  if (conceptLines.length > 0) {
    sections.push(`总纲核心设定：\n${conceptLines.join('\n')}`);
  }

  const protagonistLines = [];
  if (String(protagonist?.name || '').trim()) {
    protagonistLines.push(`主角：${String(protagonist.name).trim()}`);
  }
  if (String(protagonist?.starting_state || '').trim()) {
    protagonistLines.push(`初始状态：${String(protagonist.starting_state).trim()}`);
  }
  if (String(protagonist?.core_desire || '').trim()) {
    protagonistLines.push(`核心欲望：${String(protagonist.core_desire).trim()}`);
  }
  if (String(protagonist?.core_need || '').trim()) {
    protagonistLines.push(`核心需求：${String(protagonist.core_need).trim()}`);
  }
  if (String(protagonist?.ending_state || '').trim()) {
    protagonistLines.push(`终局状态：${String(protagonist.ending_state).trim()}`);
  }
  if (protagonistLines.length > 0) {
    sections.push(`主角成长线：\n${protagonistLines.join('\n')}`);
  }

  const conflictLines = [];
  if (String(conflicts?.surface_conflict || '').trim()) {
    conflictLines.push(`表层冲突：${String(conflicts.surface_conflict).trim()}`);
  }
  if (String(conflicts?.deep_conflict || '').trim()) {
    conflictLines.push(`深层冲突：${String(conflicts.deep_conflict).trim()}`);
  }
  if (String(conflicts?.internal_conflict || '').trim()) {
    conflictLines.push(`内在冲突：${String(conflicts.internal_conflict).trim()}`);
  }
  if (conflictLines.length > 0) {
    sections.push(`核心冲突：\n${conflictLines.join('\n')}`);
  }

  const actLines = [];
  if (String(actOne?.key_events_summary || actOne?.inciting_incident || '').trim()) {
    actLines.push(`第一幕：${String(actOne.key_events_summary || actOne.inciting_incident).trim()}`);
  }
  if (String(actTwo?.key_events_summary || actTwo?.midpoint || '').trim()) {
    actLines.push(`第二幕：${String(actTwo.key_events_summary || actTwo.midpoint).trim()}`);
  }
  if (String(actThree?.resolution || actThree?.climax || '').trim()) {
    actLines.push(`第三幕：${String(actThree.resolution || actThree.climax).trim()}`);
  }
  if (actLines.length > 0) {
    sections.push(`三幕结构：\n${actLines.join('\n')}`);
  }

  const characterLines = coreCharacters
    .slice(0, 8)
    .map((item, index) => {
      const name = String(item?.name || '').trim() || `角色${index + 1}`;
      const role = String(item?.role_type || '').trim();
      const relationship = String(item?.relationship_to_protagonist || '').trim();
      const summary = String(item?.arc_summary || item?.function_in_story || '').trim();
      const fragments = [`${index + 1}. ${name}`];
      if (role) fragments.push(`定位：${role}`);
      if (relationship) fragments.push(`与主角关系：${relationship}`);
      if (summary) fragments.push(`作用：${summary}`);
      return fragments.join('，');
    });
  if (characterLines.length > 0) {
    sections.push(`关键角色：\n${characterLines.join('\n')}`);
  }

  if (hardRules.length > 0) {
    sections.push(`世界规则补充：\n${hardRules.slice(0, 5).map((item, index) => `${index + 1}. ${item}`).join('\n')}`);
  }

  const foreshadowLines = foreshadowingSeeds
    .slice(0, 6)
    .map((item, index) => {
      const content = String(item?.content || '').trim();
      const trigger = String(item?.trigger_timing || '').trim();
      if (!content && !trigger) {
        return '';
      }
      return trigger
        ? `${index + 1}. ${content || '伏笔待补充'}，回收时机：${trigger}`
        : `${index + 1}. ${content || '伏笔待补充'}`;
    })
    .filter(Boolean);
  if (foreshadowLines.length > 0) {
    sections.push(`关键伏笔：\n${foreshadowLines.join('\n')}`);
  }

  return sections.join('\n\n');
};

const formatCharacterProfilesText = (characterContext = {}) => {
  const characters = pickFirstArray(characterContext?.items);
  const relations = pickFirstArray(characterContext?.relationships);
  if (characters.length === 0 && relations.length === 0) {
    return '暂无角色信息。';
  }

  const characterLines = characters.slice(0, 20).map((item, index) => {
    const name = String(item?.name || '').trim() || `角色${index + 1}`;
    const role = String(item?.role || '').trim();
    const faction = String(item?.faction || '').trim();
    const description = String(item?.description || '').trim();
    const fragments = [`${index + 1}. ${name}`];
    if (role) fragments.push(`定位：${role}`);
    if (faction) fragments.push(`阵营：${faction}`);
    if (description) fragments.push(`简介：${description}`);
    return fragments.join('，');
  });

  const relationLines = relations.slice(0, 20).map((item, index) => {
    const from = String(
      item?.source_character_name
      || item?.from_name
      || item?.source_name
      || item?.character_a_name
      || item?.source
      || item?.from
      || '',
    ).trim();
    const to = String(
      item?.target_character_name
      || item?.to_name
      || item?.target_name
      || item?.character_b_name
      || item?.target
      || item?.to
      || '',
    ).trim();
    const relation = String(
      item?.relation
      || item?.relationship
      || item?.relation_type
      || item?.type
      || item?.label
      || '',
    ).trim();
    const note = String(item?.description || item?.note || '').trim();
    let line = `${index + 1}. `;
    if (from || to) {
      line += `${from || '角色A'}与${to || '角色B'}`;
      line += relation ? `为${relation}关系` : '存在关联';
    } else {
      line += relation || '关系记录';
    }
    if (note) {
      line += `，说明：${note}`;
    }
    return line;
  });

  const sections = [];
  if (characterLines.length > 0) {
    sections.push(`角色档案：\n${characterLines.join('\n')}`);
  }
  if (relationLines.length > 0) {
    sections.push(`角色关系：\n${relationLines.join('\n')}`);
  }
  return sections.join('\n\n');
};

const formatWorldviewText = (worldContext = {}) => {
  const categories = pickFirstArray(worldContext?.categories);
  const entries = pickFirstArray(worldContext?.entries);
  const relations = pickFirstArray(worldContext?.relations);

  if (categories.length === 0 && entries.length === 0 && relations.length === 0) {
    return '暂无世界观信息。';
  }

  const categoryLines = categories.slice(0, 20).map((item, index) => {
    const name = String(item?.name || item?.title || '').trim() || `分类${index + 1}`;
    const description = String(item?.description || item?.summary || '').trim();
    return description ? `${index + 1}. ${name}：${description}` : `${index + 1}. ${name}`;
  });

  const entryLines = entries.slice(0, 24).map((item, index) => {
    const name = String(item?.name || item?.title || '').trim() || `设定${index + 1}`;
    const description = String(
      item?.description
      || item?.summary
      || item?.content
      || item?.body
      || '',
    ).trim();
    return description ? `${index + 1}. ${name}：${description}` : `${index + 1}. ${name}`;
  });

  const relationLines = relations.slice(0, 20).map((item, index) => {
    const from = String(
      item?.source_name
      || item?.from_name
      || item?.source
      || item?.from
      || '',
    ).trim();
    const to = String(
      item?.target_name
      || item?.to_name
      || item?.target
      || item?.to
      || '',
    ).trim();
    const relation = String(item?.relation || item?.type || item?.label || '').trim();
    const note = String(item?.description || item?.note || '').trim();
    let line = `${index + 1}. `;
    if (from || to) {
      line += `${from || '设定A'}与${to || '设定B'}`;
      line += relation ? `为${relation}关系` : '存在关联';
    } else {
      line += relation || '关系记录';
    }
    if (note) {
      line += `，说明：${note}`;
    }
    return line;
  });

  const sections = [];
  if (categoryLines.length > 0) {
    sections.push(`世界观分类：\n${categoryLines.join('\n')}`);
  }
  if (entryLines.length > 0) {
    sections.push(`核心设定：\n${entryLines.join('\n')}`);
  }
  if (relationLines.length > 0) {
    sections.push(`设定关系：\n${relationLines.join('\n')}`);
  }
  return sections.join('\n\n');
};

const buildVolumeBlocks = (volumeOutline, volumeIndex) => {
  const chapterPlans = pickFirstArray(volumeOutline?.chapter_plans);
  const baseThemes = chapterPlans
    .slice(0, 6)
    .map((item, idx) => String(item?.event || item?.summary || item?.title || '').trim() || `剧情块${idx + 1}`)
    .filter(Boolean);
  const normalizedThemes = baseThemes.length > 0
    ? baseThemes
    : ['局面切入', '目标推进', '冲突升级', '局势反转', '收束引爆'].slice(0, 4 + (volumeIndex % 2));
  const tones = ['铺垫', '加压', '反转', '收尾', '再引爆'];
  return normalizedThemes.map((theme, index) => ({
    block_id: `${volumeOutline?.id || `v${volumeIndex + 1}`}-b${index + 1}`,
    theme,
    tone: tones[Math.min(index, tones.length - 1)],
    estimated_chapters: Math.max(2, Math.round((chapterPlans.length || 8) / Math.max(1, normalizedThemes.length))),
    characters: [],
    hook_in: index === 0 ? '承接上一卷卷尾隐患' : `承接剧情块${index}`,
    hook_out: index === normalizedThemes.length - 1 ? '卷尾引爆新隐患' : `引出剧情块${index + 2}`,
  }));
};

const allocateChaptersByBlocks = (blocks, volumeWordBudget) => {
  const wordBudget = Math.max(12000, normalizePositiveInt(volumeWordBudget) || 24000);
  const avgPerChapter = 2500;
  const targetChapters = Math.max(4, Math.round(wordBudget / avgPerChapter));
  const normalizedBlocks = Array.isArray(blocks) ? blocks : [];
  const totalWeight = normalizedBlocks.reduce((sum, block) => {
    const weight = Math.max(1, normalizePositiveInt(block?.estimated_chapters) || 1);
    return sum + weight;
  }, 0) || 1;
  let allocatedTotal = 0;
  const allocations = normalizedBlocks.map((block, index) => {
    const weight = Math.max(1, normalizePositiveInt(block?.estimated_chapters) || 1);
    const restSlots = Math.max(1, normalizedBlocks.length - index);
    const remaining = Math.max(restSlots, targetChapters - allocatedTotal);
    const rough = Math.max(1, Math.round((targetChapters * weight) / totalWeight));
    const count = index === normalizedBlocks.length - 1 ? remaining : Math.min(remaining - (restSlots - 1), rough);
    allocatedTotal += count;
    return {
      block_id: block.block_id,
      theme: block.theme,
      chapter_count: count,
      chapter_range: [Math.max(1, allocatedTotal - count + 1), Math.max(1, allocatedTotal)],
      budget_words: count * avgPerChapter,
    };
  });
  return {
    target_chapters: targetChapters,
    target_words: wordBudget,
    allocations,
  };
};

const reviewOutlineContinuity = (chapterItems) => {
  const list = Array.isArray(chapterItems) ? chapterItems : [];
  const issues = [];
  for (let i = 0; i < list.length; i += 1) {
    const current = list[i] || {};
    const chapterNo = normalizePositiveInt(current?.chapter_number || current?.chapterNo || i + 1) || i + 1;
    const summary = String(current?.summary || '').trim();
    const goals = pickFirstArray(current?.chapter_goals, current?.goals);
    const beats = pickFirstArray(current?.beats);
    if (!summary) {
      issues.push({
        chapter_number: chapterNo,
        issue_type: '内容失效',
        reason: '章节摘要为空',
        suggestion: '补充本章目标/冲突/转折与结尾钩子',
      });
    }
    if (goals.length === 0) {
      issues.push({
        chapter_number: chapterNo,
        issue_type: '信息增量不足',
        reason: '缺少本章目标',
        suggestion: '至少补充一个明确目标',
      });
    }
    if (beats.length < 3) {
      issues.push({
        chapter_number: chapterNo,
        issue_type: '冲突逻辑冲突',
        reason: 'Beat 数量过少，推进不足',
        suggestion: '补足动作-冲突-结果三段结构',
      });
    }
    if (i > 0) {
      const prev = list[i - 1] || {};
      const prevTail = String(prev?.summary || '').slice(-18);
      if (prevTail && summary && !summary.includes(prevTail.slice(0, 4))) {
        issues.push({
          chapter_number: chapterNo,
          issue_type: '钩子断裂',
          reason: '与前章衔接弱',
          suggestion: '在开场补充承接前章钩子的信息句',
        });
      }
    }
  }
  return {
    issue_count: issues.length,
    issues,
    is_passed: issues.length === 0,
  };
};

const getErrorMessage = (error) => {
  if (error?.response?.data?.detail) {
    if (typeof error.response.data.detail === 'string') {
      return error.response.data.detail;
    }
    return JSON.stringify(error.response.data.detail);
  }
  if (error?.message) {
    return error.message;
  }
  return '未知错误';
};

const copyTextFallback = (text) => {
  const textArea = document.createElement('textarea');
  textArea.value = text;
  textArea.setAttribute('readonly', 'true');
  textArea.style.position = 'fixed';
  textArea.style.left = '-9999px';
  textArea.style.top = '0';
  document.body.appendChild(textArea);
  textArea.select();
  const copied = document.execCommand('copy');
  document.body.removeChild(textArea);
  if (!copied) {
    throw new Error('复制失败');
  }
};

const JsonBox = ({ title, data, onCopy }) => (
  <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
    <div className="mb-2 flex items-center justify-between text-xs font-semibold text-slate-600">
      <span>{title}</span>
      <button
        type="button"
        onClick={(event) => {
          event.stopPropagation();
          onCopy?.(data);
        }}
        className="rounded p-1 text-slate-400 transition hover:bg-slate-200 hover:text-slate-600"
        title={`复制${title}`}
      >
        <Copy className="h-3.5 w-3.5" />
      </button>
    </div>
    <pre className="max-h-44 overflow-auto whitespace-pre-wrap break-all text-xs leading-relaxed text-slate-700">
      {JSON.stringify(data ?? {}, null, 2)}
    </pre>
  </div>
);

const AgentPromptBox = ({ prompt, onCopy }) => (
  <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-3">
    <div className="mb-2 flex items-center justify-between text-xs font-semibold text-indigo-700">
      <span>Prompt</span>
      <button
        type="button"
        onClick={(event) => {
          event.stopPropagation();
          onCopy?.(prompt);
        }}
        className="rounded p-1 text-indigo-500 transition hover:bg-indigo-100 hover:text-indigo-700"
        title="复制 Prompt"
      >
        <Copy className="h-3.5 w-3.5" />
      </button>
    </div>
    <pre className="max-h-72 overflow-auto whitespace-pre-wrap break-all text-xs leading-relaxed text-indigo-900">
      {String(prompt || '')}
    </pre>
  </div>
);

const WorkflowNode = ({ data }) => {
  const runtime = data.runtime || {};
  const statusConfig = NODE_STATUS[runtime.status] || NODE_STATUS.idle;
  const StatusIcon = statusConfig.icon;
  const Icon = data.icon;
  const highlightClassName = getNodeHighlightClassName(data);

  return (
    <div className={`w-[290px] ${highlightClassName}`}>
      <Handle
        type="target"
        id="left"
        position={Position.Left}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />
      <Handle
        type="source"
        id="right"
        position={Position.Right}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />

      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-cyan-500 text-white">
              <Icon className="h-4 w-4" />
            </div>
            <h3 className="text-base font-semibold text-slate-800">{data.title}</h3>
          </div>
          <button
            type="button"
            onClick={() => data.onRunNode?.(data.id)}
            className="rounded p-1 text-slate-400 hover:bg-slate-100"
            title={data.id === 'start' ? '配置开始参数' : '节点操作'}
          >
            <Play className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-2 text-sm">
          <div className="flex items-start gap-2">
            <span className="mt-1 w-8 shrink-0 text-slate-500">输入</span>
            <div className="flex min-h-6 flex-wrap gap-1">
              {(data.inputFields || []).map((field) => (
                <span key={`${data.id}-in-${field.name}`} className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-700">
                  {field.name}
                  <span className="ml-1 text-[10px] text-slate-400">{field.type}</span>
                </span>
              ))}
            </div>
          </div>

          <div className="flex items-start gap-2">
            <span className="mt-1 w-8 shrink-0 text-slate-500">输出</span>
            <div className="flex min-h-6 flex-wrap gap-1">
              {(data.outputFields || []).map((field) => (
                <span key={`${data.id}-out-${field.name}`} className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-700">
                  {field.name}
                  <span className="ml-1 text-[10px] text-slate-400">{field.type}</span>
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>

      <div className="mt-2 rounded-2xl border border-slate-200 bg-white shadow-sm">
        <button
          type="button"
          onClick={() => data.onToggleExpand(data.id)}
          className="flex w-full items-center justify-between px-4 py-3"
        >
          <div className="flex items-center gap-2">
            {StatusIcon ? (
              <StatusIcon className={`h-4 w-4 ${runtime.status === 'running' ? 'animate-spin text-blue-600' : ''}`} />
            ) : (
              <div className="h-4 w-4 rounded-full border border-slate-300" />
            )}
            <span className={`rounded-md px-2 py-0.5 text-xs ${statusConfig.className}`}>
              {statusConfig.label}
            </span>
            {runtime.durationMs !== null && (
              <span className="rounded-md bg-green-100 px-2 py-0.5 text-xs text-green-700">
                {runtime.durationMs} ms
              </span>
            )}
          </div>
          {runtime.expanded ? (
            <ChevronUp className="h-4 w-4 text-slate-500" />
          ) : (
            <ChevronDown className="h-4 w-4 text-slate-500" />
          )}
        </button>

        {runtime.expanded && (
          <div className="space-y-3 border-t border-slate-100 px-4 pb-4 pt-3">
            <JsonBox title="Input" data={runtime.input} onCopy={(payload) => data.onCopyPayload?.(data.id, 'Input', payload)} />
            <JsonBox title="Output" data={runtime.output} onCopy={(payload) => data.onCopyPayload?.(data.id, 'Output', payload)} />
            {data.isAgentNode && runtime.agentPrompt ? (
              <AgentPromptBox
                prompt={runtime.agentPrompt}
                onCopy={(payload) => data.onCopyPayload?.(data.id, 'Prompt', { prompt: payload })}
              />
            ) : null}
            {runtime.error && (
              <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                {runtime.error}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

const ConditionRow = ({ label, rule }) => (
  <div className="flex items-center gap-2">
    <span className="w-12 shrink-0 text-sm text-slate-600">{label}</span>
    {rule ? (
      <div className="flex flex-1 items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-2 py-1.5">
        <span className="flex-1 rounded-lg bg-amber-100 px-2 py-1 text-xs text-amber-700">{rule.left}</span>
        <span className="w-8 text-center text-sm text-slate-600">{rule.operator}</span>
        <span className="flex-1 rounded-lg bg-amber-100 px-2 py-1 text-xs text-amber-700">{rule.right}</span>
      </div>
    ) : (
      <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-500">无条件，兜底分支</div>
    )}
  </div>
);

const ConditionNode = ({ data }) => {
  const runtime = data.runtime || {};
  const statusConfig = NODE_STATUS[runtime.status] || NODE_STATUS.idle;
  const StatusIcon = statusConfig.icon;
  const conditions = data.conditions || {};
  const highlightClassName = getNodeHighlightClassName(data);

  return (
    <div className={`w-[320px] ${highlightClassName}`}>
      <Handle
        type="target"
        id="left"
        position={Position.Left}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />
      <Handle
        type="source"
        id="if"
        position={Position.Right}
        style={{ top: 90 }}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />
      <Handle
        type="source"
        id="elseif"
        position={Position.Right}
        style={{ top: 128 }}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />
      <Handle
        type="source"
        id="else"
        position={Position.Right}
        style={{ top: 166 }}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />

      <div className="rounded-2xl border border-blue-200 bg-white p-4 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="rounded-md bg-amber-500 px-1.5 py-0.5 text-xs font-bold text-white">IF</div>
            <h3 className="text-base font-semibold text-slate-800">{data.title}</h3>
          </div>
          <button type="button" className="rounded p-1 text-slate-400 hover:bg-slate-100">
            <GitBranch className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-2">
          <ConditionRow label="If" rule={conditions.if} />
          <ConditionRow label="Else If" rule={conditions.elseIf} />
          <div className="flex items-center gap-2">
            <span className="w-12 shrink-0 text-sm text-slate-600">Else</span>
            <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-500">
              {conditions.else || '无条件兜底'}
            </div>
          </div>
        </div>
      </div>

      <div className="mt-2 rounded-2xl border border-slate-200 bg-white shadow-sm">
        <button
          type="button"
          onClick={() => data.onToggleExpand(data.id)}
          className="flex w-full items-center justify-between px-4 py-3"
        >
          <div className="flex items-center gap-2">
            {StatusIcon ? (
              <StatusIcon className={`h-4 w-4 ${runtime.status === 'running' ? 'animate-spin text-blue-600' : ''}`} />
            ) : (
              <div className="h-4 w-4 rounded-full border border-slate-300" />
            )}
            <span className={`rounded-md px-2 py-0.5 text-xs ${statusConfig.className}`}>
              {statusConfig.label}
            </span>
            {runtime.durationMs !== null && (
              <span className="rounded-md bg-green-100 px-2 py-0.5 text-xs text-green-700">
                {runtime.durationMs} ms
              </span>
            )}
          </div>
          {runtime.expanded ? (
            <ChevronUp className="h-4 w-4 text-slate-500" />
          ) : (
            <ChevronDown className="h-4 w-4 text-slate-500" />
          )}
        </button>

        {runtime.expanded && (
          <div className="space-y-3 border-t border-slate-100 px-4 pb-4 pt-3">
            <JsonBox title="Input" data={runtime.input} onCopy={(payload) => data.onCopyPayload?.(data.id, 'Input', payload)} />
            <JsonBox title="Output" data={runtime.output} onCopy={(payload) => data.onCopyPayload?.(data.id, 'Output', payload)} />
            {data.isAgentNode && runtime.agentPrompt ? (
              <AgentPromptBox
                prompt={runtime.agentPrompt}
                onCopy={(payload) => data.onCopyPayload?.(data.id, 'Prompt', { prompt: payload })}
              />
            ) : null}
            {runtime.error && (
              <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                {runtime.error}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

const IntentRecognitionNode = ({ data }) => {
  const runtime = data.runtime || {};
  const statusConfig = NODE_STATUS[runtime.status] || NODE_STATUS.idle;
  const StatusIcon = statusConfig.icon;
  const intents = data.intents || [];
  const matchedIntent = runtime.output?.classification;
  const highlightClassName = getNodeHighlightClassName(data);

  return (
    <div className={`w-[340px] ${highlightClassName}`}>
      <Handle
        type="target"
        id="left"
        position={Position.Left}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />

      {intents.map((intent, idx) => (
        <Handle
          key={intent.key}
          type="source"
          id={`intent-${intent.key}`}
          position={Position.Right}
          style={{ top: 126 + idx * 28 }}
          className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
        />
      ))}

      <div className="rounded-2xl border border-blue-200 bg-white p-4 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="rounded-md bg-orange-500 px-1.5 py-0.5 text-xs font-bold text-white">◎</div>
            <h3 className="text-base font-semibold text-slate-800">{data.title}</h3>
          </div>
          <button type="button" className="rounded p-1 text-slate-400 hover:bg-slate-100">
            <Play className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-2 text-sm">
          <div className="flex items-center gap-2">
            <span className="w-8 shrink-0 text-slate-500">输入</span>
            <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs text-amber-700">query</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="w-8 shrink-0 text-slate-500">输出</span>
            <div className="flex flex-wrap gap-1">
              <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-700">classificationId Int</span>
              <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-700">classification Str</span>
            </div>
          </div>
        </div>

        <div className="mt-3 space-y-1">
          {intents.map((intent) => (
            <div
              key={intent.key}
              className={`rounded-lg border px-2 py-1 text-xs ${
                matchedIntent === intent.key
                  ? 'border-emerald-300 bg-emerald-50 text-emerald-700'
                  : 'border-slate-200 bg-slate-50 text-slate-600'
              }`}
            >
              意图匹配 {intent.name}
            </div>
          ))}
        </div>
      </div>

      <div className="mt-2 rounded-2xl border border-slate-200 bg-white shadow-sm">
        <button
          type="button"
          onClick={() => data.onToggleExpand(data.id)}
          className="flex w-full items-center justify-between px-4 py-3"
        >
          <div className="flex items-center gap-2">
            {StatusIcon ? (
              <StatusIcon className={`h-4 w-4 ${runtime.status === 'running' ? 'animate-spin text-blue-600' : ''}`} />
            ) : (
              <div className="h-4 w-4 rounded-full border border-slate-300" />
            )}
            <span className={`rounded-md px-2 py-0.5 text-xs ${statusConfig.className}`}>
              {statusConfig.label}
            </span>
            {runtime.durationMs !== null && (
              <span className="rounded-md bg-green-100 px-2 py-0.5 text-xs text-green-700">
                {runtime.durationMs} ms
              </span>
            )}
          </div>
          {runtime.expanded ? (
            <ChevronUp className="h-4 w-4 text-slate-500" />
          ) : (
            <ChevronDown className="h-4 w-4 text-slate-500" />
          )}
        </button>

        {runtime.expanded && (
          <div className="space-y-3 border-t border-slate-100 px-4 pb-4 pt-3">
            <JsonBox title="Input" data={runtime.input} onCopy={(payload) => data.onCopyPayload?.(data.id, 'Input', payload)} />
            <JsonBox title="Output" data={runtime.output} onCopy={(payload) => data.onCopyPayload?.(data.id, 'Output', payload)} />
            {data.isAgentNode && runtime.agentPrompt ? (
              <AgentPromptBox
                prompt={runtime.agentPrompt}
                onCopy={(payload) => data.onCopyPayload?.(data.id, 'Prompt', { prompt: payload })}
              />
            ) : null}
            {runtime.error && (
              <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                {runtime.error}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

const CollectInfoNode = ({ data }) => {
  const runtime = data.runtime || {};
  const statusConfig = NODE_STATUS[runtime.status] || NODE_STATUS.idle;
  const StatusIcon = statusConfig.icon;
  const Icon = data.icon || AlertCircle;
  const highlightClassName = getNodeHighlightClassName(data);

  return (
    <div className={`w-[320px] ${highlightClassName}`}>
      <Handle
        type="target"
        id="left"
        position={Position.Left}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />
      <Handle
        type="source"
        id="right"
        position={Position.Right}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />

      <div className="rounded-2xl border border-blue-200 bg-white p-4 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-slate-200 text-slate-700">
              <Icon className="h-4 w-4" />
            </div>
            <h3 className="text-base font-semibold text-slate-800">{data.title}</h3>
          </div>
          <button
            type="button"
            onClick={() => data.onRunNode?.(data.id)}
            className="rounded p-1 text-slate-400 hover:bg-slate-100"
            title="节点操作"
          >
            <Play className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-2 text-sm">
          <div className="flex items-start gap-2">
            <span className="mt-1 w-10 shrink-0 text-slate-500">输入</span>
            <div className="flex min-h-6 flex-wrap gap-1">
              {(data.inputFields || []).map((field) => (
                <span key={`${data.id}-in-${field.name}`} className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-700">
                  {field.name}
                  <span className="ml-1 text-[10px] text-slate-400">{field.type}</span>
                </span>
              ))}
            </div>
          </div>

          <div className="flex items-start gap-2">
            <span className="mt-1 w-10 shrink-0 text-slate-500">输出</span>
            <div className="flex min-h-6 flex-wrap gap-1">
              {(data.outputFields || []).map((field) => (
                <span key={`${data.id}-out-${field.name}`} className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-700">
                  {field.name}
                  <span className="ml-1 text-[10px] text-slate-400">{field.type}</span>
                </span>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="w-10 shrink-0 text-slate-500">提问内容</span>
            <span className="text-xs text-slate-500">{data.questionText || '未配置'}</span>
          </div>
        </div>
      </div>

      <div className="mt-2 rounded-2xl border border-slate-200 bg-white shadow-sm">
        <button
          type="button"
          onClick={() => data.onToggleExpand(data.id)}
          className="flex w-full items-center justify-between px-4 py-3"
        >
          <div className="flex items-center gap-2">
            {StatusIcon ? (
              <StatusIcon className={`h-4 w-4 ${runtime.status === 'running' ? 'animate-spin text-blue-600' : ''}`} />
            ) : (
              <div className="h-4 w-4 rounded-full border border-slate-300" />
            )}
            <span className={`rounded-md px-2 py-0.5 text-xs ${statusConfig.className}`}>
              {statusConfig.label}
            </span>
            {runtime.durationMs !== null && (
              <span className="rounded-md bg-green-100 px-2 py-0.5 text-xs text-green-700">
                {runtime.durationMs} ms
              </span>
            )}
          </div>
          {runtime.expanded ? (
            <ChevronUp className="h-4 w-4 text-slate-500" />
          ) : (
            <ChevronDown className="h-4 w-4 text-slate-500" />
          )}
        </button>

        {runtime.expanded && (
          <div className="space-y-3 border-t border-slate-100 px-4 pb-4 pt-3">
            <JsonBox title="Input" data={runtime.input} onCopy={(payload) => data.onCopyPayload?.(data.id, 'Input', payload)} />
            <JsonBox title="Output" data={runtime.output} onCopy={(payload) => data.onCopyPayload?.(data.id, 'Output', payload)} />
            {data.isAgentNode && runtime.agentPrompt ? (
              <AgentPromptBox
                prompt={runtime.agentPrompt}
                onCopy={(payload) => data.onCopyPayload?.(data.id, 'Prompt', { prompt: payload })}
              />
            ) : null}
            {runtime.error && (
              <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                {runtime.error}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

const LoopNode = ({ data }) => {
  const runtime = data.runtime || {};
  const statusConfig = NODE_STATUS[runtime.status] || NODE_STATUS.idle;
  const StatusIcon = statusConfig.icon;
  const Icon = data.icon || RotateCcw;
  const highlightClassName = getNodeHighlightClassName(data);
  const loopConfig = data.loopConfig || {};
  const inputFields = data.inputFields || [];
  const intermediateFields = data.intermediateFields || data.middleFields || [];
  const outputFields = data.outputFields || [];
  const loopBodyTitle = data.loopBodyTitle || '循环体';
  const loopBodyTemplateNodes = Array.isArray(data.loopBodyNodes) ? data.loopBodyNodes : [];
  const loopBodyState = data.loopBodyState || {};
  const loopBodyLayoutNodes = Array.isArray(loopBodyState.nodes) ? loopBodyState.nodes : [];
  const loopBodyEdges = Array.isArray(loopBodyState.edges)
    ? loopBodyState.edges
    : (Array.isArray(data.loopBodyEdges) ? data.loopBodyEdges : []);
  const loopBodyWidth = Number(data.loopBodyLayout?.width) > 0 ? Number(data.loopBodyLayout.width) : 340;
  const runtimeProcessed = Number(runtime.output?.variable?.processed_count || runtime.output?.output?.length || 0);
  const runtimeTotal = Number(runtime.input?.input?.length || runtime.output?.input_count || 0);
  const loopCanvasRef = useRef(null);
  const [draggingBodyNodeId, setDraggingBodyNodeId] = useState('');

  const getLoopBodyNodeIcon = (kind) => {
    if (kind === 'condition') return GitBranch;
    if (kind === 'collect') return AlertCircle;
    return Layers;
  };

  const loopBodyMetaMap = useMemo(
    () => new Map(loopBodyTemplateNodes.map((node) => [node.id, node])),
    [loopBodyTemplateNodes],
  );

  const resolvedLoopBodyNodes = useMemo(() => {
    const fromLayout = loopBodyLayoutNodes.map((nodeLayout) => {
      const meta = loopBodyMetaMap.get(nodeLayout.id) || {};
      return {
        ...meta,
        id: nodeLayout.id,
        x: Number.isFinite(Number(nodeLayout.x))
          ? snapValueToGrid(Number(nodeLayout.x), LOOP_BODY_GRID_SIZE)
          : Number(meta?.position?.x) || 24,
        y: Number.isFinite(Number(nodeLayout.y))
          ? snapValueToGrid(Number(nodeLayout.y), LOOP_BODY_GRID_SIZE)
          : Number(meta?.position?.y) || 24,
      };
    });

    const layoutIds = new Set(fromLayout.map((node) => node.id));
    loopBodyTemplateNodes.forEach((templateNode, index) => {
      if (layoutIds.has(templateNode.id)) {
        return;
      }
      fromLayout.push({
        ...templateNode,
        x: snapValueToGrid(Number(templateNode?.position?.x) || 24 + index * 24, LOOP_BODY_GRID_SIZE),
        y: snapValueToGrid(Number(templateNode?.position?.y) || 24 + index * 24, LOOP_BODY_GRID_SIZE),
      });
    });
    return fromLayout;
  }, [loopBodyLayoutNodes, loopBodyMetaMap, loopBodyTemplateNodes]);

  const loopBodyMinCanvasWidth = Math.max(LOOP_BODY_NODE_WIDTH + 48, loopBodyWidth - 64);
  const loopBodyCanvasWidth = useMemo(() => {
    if (resolvedLoopBodyNodes.length === 0) {
      return loopBodyMinCanvasWidth;
    }
    const maxRight = resolvedLoopBodyNodes.reduce((acc, node) => {
      const right = Number(node.x) + LOOP_BODY_NODE_WIDTH;
      return Math.max(acc, right);
    }, 0);
    return Math.max(loopBodyMinCanvasWidth, Math.ceil(maxRight + 36));
  }, [resolvedLoopBodyNodes, loopBodyMinCanvasWidth]);
  const loopBodyCanvasHeight = useMemo(() => {
    if (resolvedLoopBodyNodes.length === 0) {
      return 220;
    }
    const maxBottom = resolvedLoopBodyNodes.reduce((acc, node) => {
      const bottom = Number(node.y) + LOOP_BODY_NODE_MIN_HEIGHT;
      return Math.max(acc, bottom);
    }, 0);
    return Math.max(220, Math.ceil(maxBottom + 36));
  }, [resolvedLoopBodyNodes]);
  const loopNodeWidth = Math.max(loopBodyWidth, loopBodyCanvasWidth + 64);

  const clampedPosition = useCallback((position) => {
    return {
      x: Math.min(
        Math.max(20, snapValueToGrid(Number(position?.x) || 20, LOOP_BODY_GRID_SIZE)),
        LOOP_BODY_CANVAS_LIMIT,
      ),
      y: Math.min(
        Math.max(20, snapValueToGrid(Number(position?.y) || 20, LOOP_BODY_GRID_SIZE)),
        LOOP_BODY_CANVAS_LIMIT,
      ),
    };
  }, []);

  const nodePositionMap = useMemo(
    () => new Map(resolvedLoopBodyNodes.map((node) => [node.id, node])),
    [resolvedLoopBodyNodes],
  );

  const activeConnection = data.activeLoopConnection || null;
  const activeConnectionSourceId = activeConnection?.sourceNodeId || '';

  const buildEdgePath = useCallback((edge) => {
    const source = nodePositionMap.get(edge.source);
    const target = nodePositionMap.get(edge.target);
    if (!source || !target) {
      return '';
    }
    const sourceX = source.x + LOOP_BODY_NODE_WIDTH;
    const sourceY = source.y + LOOP_BODY_NODE_MIN_HEIGHT / 2;
    const targetX = target.x;
    const targetY = target.y + LOOP_BODY_NODE_MIN_HEIGHT / 2;
    const curveOffset = Math.max(46, Math.abs(targetX - sourceX) * 0.36);
    return `M ${sourceX} ${sourceY} C ${sourceX + curveOffset} ${sourceY}, ${targetX - curveOffset} ${targetY}, ${targetX} ${targetY}`;
  }, [nodePositionMap]);

  const handleLoopBodyConnectStart = useCallback((event, bodyNodeId) => {
    event.preventDefault();
    event.stopPropagation();
    data.onLoopBodyConnectStart?.(data.id, bodyNodeId);
  }, [data]);

  const handleLoopBodyConnectEnd = useCallback((event, bodyNodeId) => {
    event.preventDefault();
    event.stopPropagation();
    if (!activeConnectionSourceId) {
      return;
    }
    data.onLoopBodyConnectEnd?.(data.id, bodyNodeId);
  }, [data, activeConnectionSourceId]);

  const handleLoopBodyCanvasPointerDown = useCallback((event) => {
    if (!activeConnectionSourceId) {
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    data.onLoopBodyConnectCancel?.(data.id);
  }, [data, activeConnectionSourceId]);

  const handleBodyNodePointerDown = useCallback((event, bodyNode) => {
    if (event.button !== 0) {
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    const startX = event.clientX;
    const startY = event.clientY;
    const startNodeX = Number(bodyNode.x) || 0;
    const startNodeY = Number(bodyNode.y) || 0;
    setDraggingBodyNodeId(bodyNode.id);

    const onPointerMove = (moveEvent) => {
      moveEvent.preventDefault();
      const deltaX = moveEvent.clientX - startX;
      const deltaY = moveEvent.clientY - startY;
      const next = clampedPosition({
        x: startNodeX + deltaX,
        y: startNodeY + deltaY,
      });
      data.onLoopBodyNodeMove?.(data.id, bodyNode.id, next);
    };

    const onPointerUp = () => {
      setDraggingBodyNodeId('');
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
    };

    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
  }, [clampedPosition, data]);

  const markerId = `${data.id}-loop-edge-arrow`;

  return (
    <div className={highlightClassName} style={{ width: `${loopNodeWidth}px` }}>
      <Handle
        type="target"
        id="left"
        position={Position.Left}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />
      <Handle
        type="source"
        id="right"
        position={Position.Right}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />
      <Handle
        type="source"
        id="loop-body"
        position={Position.Bottom}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />
      <Handle
        type="target"
        id="loop-body-left"
        position={Position.Left}
        style={{ top: 360 }}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />
      <Handle
        type="source"
        id="loop-body-right"
        position={Position.Right}
        style={{ top: 360 }}
        className="!h-3.5 !w-3.5 !border-2 !border-white !bg-blue-500"
      />

      <div className="rounded-2xl border border-blue-200 bg-white p-4 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-violet-500 text-white">
              <Icon className="h-4 w-4" />
            </div>
            <h3 className="text-base font-semibold text-slate-800">{data.title}</h3>
          </div>
          <button
            type="button"
            onClick={() => data.onRunNode?.(data.id)}
            className="rounded p-1 text-slate-400 hover:bg-slate-100"
            title="节点操作"
          >
            <Play className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-2 text-sm">
          <div className="flex items-start gap-2">
            <span className="mt-1 w-16 shrink-0 text-slate-500">输入</span>
            <div className="flex min-h-6 flex-wrap gap-1">
              {inputFields.map((field) => (
                <span key={`${data.id}-in-${field.name}`} className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs text-amber-700">
                  {field.name}
                </span>
              ))}
            </div>
          </div>
          <div className="flex items-start gap-2">
            <span className="mt-1 w-16 shrink-0 text-slate-500">中间变量</span>
            <div className="flex min-h-6 flex-wrap gap-1">
              {intermediateFields.map((field) => (
                <span key={`${data.id}-mid-${field.name}`} className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs text-amber-700">
                  {field.name}
                </span>
              ))}
            </div>
          </div>
          <div className="flex items-start gap-2">
            <span className="mt-1 w-16 shrink-0 text-slate-500">输出</span>
            <div className="flex min-h-6 flex-wrap gap-1">
              {outputFields.map((field) => (
                <span key={`${data.id}-out-${field.name}`} className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs text-amber-700">
                  {field.name}
                </span>
              ))}
            </div>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
            循环类型：{loopConfig.loopType === 'use_array' ? '使用循环数组' : String(loopConfig.loopType || '未配置')}
            {Number(loopConfig.maxIterations) > 0 ? ` · 最大 ${loopConfig.maxIterations} 轮` : ''}
          </div>
          {runtimeTotal > 0 ? (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
              循环进度：{Math.min(runtimeProcessed, runtimeTotal)} / {runtimeTotal}
            </div>
          ) : null}
        </div>
      </div>

      <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-violet-100 text-violet-600">
            <RotateCcw className="h-4 w-4" />
          </div>
          <h4 className="text-base font-semibold text-slate-800">{loopBodyTitle}</h4>
        </div>

        <div
          className="nodrag nopan relative rounded-2xl border border-slate-200 bg-slate-50 p-4"
          onPointerDown={handleLoopBodyCanvasPointerDown}
        >
          {resolvedLoopBodyNodes.length > 0 ? (
            <div
              ref={loopCanvasRef}
              className="relative overflow-hidden rounded-xl border border-slate-200 bg-white"
              style={{ width: `${loopBodyCanvasWidth}px`, minHeight: `${loopBodyCanvasHeight}px` }}
            >
              <svg
                width={loopBodyCanvasWidth}
                height={loopBodyCanvasHeight}
                className="pointer-events-none absolute inset-0 z-0"
              >
                <defs>
                  <marker
                    id={markerId}
                    markerWidth="8"
                    markerHeight="8"
                    refX="7"
                    refY="4"
                    orient="auto"
                    markerUnits="strokeWidth"
                  >
                    <path d="M0,0 L8,4 L0,8 z" fill="#2563eb" />
                  </marker>
                </defs>
                {loopBodyEdges.map((edge) => {
                  const source = nodePositionMap.get(edge.source);
                  const target = nodePositionMap.get(edge.target);
                  const d = buildEdgePath(edge);
                  if (!d || !source || !target) {
                    return null;
                  }
                  const labelX = (source.x + LOOP_BODY_NODE_WIDTH + target.x) / 2;
                  const labelY = (source.y + LOOP_BODY_NODE_MIN_HEIGHT / 2 + target.y + LOOP_BODY_NODE_MIN_HEIGHT / 2) / 2;
                  return (
                    <g key={edge.id}>
                      <path
                        d={d}
                        fill="none"
                        stroke="#2563eb"
                        strokeWidth="2"
                        strokeLinecap="round"
                        markerEnd={`url(#${markerId})`}
                      />
                      {edge.label ? (
                        <text x={labelX} y={labelY - 6} fill="#1e40af" fontSize="11" fontWeight="600" textAnchor="middle">
                          {edge.label}
                        </text>
                      ) : null}
                    </g>
                  );
                })}
              </svg>
              {resolvedLoopBodyNodes.map((bodyNode) => {
                const BodyIcon = getLoopBodyNodeIcon(bodyNode.kind);
                const sourceActive = activeConnectionSourceId === bodyNode.id;
                const targetSelectable = Boolean(activeConnectionSourceId) && activeConnectionSourceId !== bodyNode.id;
                return (
                  <div
                    key={bodyNode.id}
                    className={`nodrag nopan absolute z-10 rounded-2xl border bg-white p-3 shadow-sm ${
                      draggingBodyNodeId === bodyNode.id
                        ? 'border-blue-400 ring-2 ring-blue-100'
                        : 'border-slate-200'
                    }`}
                    style={{
                      width: `${LOOP_BODY_NODE_WIDTH}px`,
                      minHeight: `${LOOP_BODY_NODE_MIN_HEIGHT}px`,
                      transform: `translate(${bodyNode.x}px, ${bodyNode.y}px)`,
                    }}
                  >
                    <button
                      type="button"
                      onPointerDown={(event) => handleBodyNodePointerDown(event, bodyNode)}
                      className="nodrag nopan -mx-1 -mt-1 mb-2 flex w-[calc(100%+8px)] cursor-move items-center justify-between rounded-lg px-1 py-1 text-left"
                    >
                      <div className="flex items-center gap-2">
                        <div className="flex h-6 w-6 items-center justify-center rounded-md bg-slate-100 text-slate-600">
                          <BodyIcon className="h-3.5 w-3.5" />
                        </div>
                        <p className="text-sm font-semibold text-slate-700">{bodyNode.title || bodyNode.id}</p>
                      </div>
                      <span className="text-[10px] text-slate-400">拖拽</span>
                    </button>
                    {bodyNode.kind === 'condition' && bodyNode.conditions?.if ? (
                      <div className="mb-2 rounded-lg border border-amber-200 bg-amber-50 px-2 py-1 text-xs text-amber-700">
                        If：{bodyNode.conditions.if.left} {bodyNode.conditions.if.operator} {bodyNode.conditions.if.right}
                      </div>
                    ) : null}
                    <p className="line-clamp-3 text-xs leading-5 text-slate-500">
                      {bodyNode.description || '循环体逻辑节点'}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1">
                      {(bodyNode.inputFields || []).map((field) => (
                        <span
                          key={`${bodyNode.id}-in-${field.name}`}
                          className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] text-slate-600"
                        >
                          {field.name}
                        </span>
                      ))}
                      {(bodyNode.outputFields || []).map((field) => (
                        <span
                          key={`${bodyNode.id}-out-${field.name}`}
                          className="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[10px] text-emerald-700"
                        >
                          {field.name}
                        </span>
                      ))}
                    </div>

                    <button
                      type="button"
                      onClick={(event) => handleLoopBodyConnectEnd(event, bodyNode.id)}
                      className={`nodrag nopan absolute -left-2 top-1/2 h-4 w-4 -translate-y-1/2 rounded-full border-2 border-white ${
                        targetSelectable ? 'bg-blue-500' : 'bg-slate-300'
                      }`}
                      title="连接到该节点"
                    />
                    <button
                      type="button"
                      onClick={(event) => handleLoopBodyConnectStart(event, bodyNode.id)}
                      className={`nodrag nopan absolute -right-2 top-1/2 h-4 w-4 -translate-y-1/2 rounded-full border-2 border-white ${
                        sourceActive ? 'bg-blue-700' : 'bg-blue-500'
                      }`}
                      title="从该节点发起连接"
                    />
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white px-3 py-6 text-center text-xs text-slate-500">
              未配置循环体节点
            </div>
          )}
          {activeConnectionSourceId ? (
            <div className="mt-3 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-700">
              连线模式：已选中来源节点 <span className="font-semibold">{activeConnectionSourceId}</span>，请点击目标节点左侧连接点。
            </div>
          ) : null}
        </div>
      </div>

      <div className="mt-2 rounded-2xl border border-slate-200 bg-white shadow-sm">
        <button
          type="button"
          onClick={() => data.onToggleExpand(data.id)}
          className="flex w-full items-center justify-between px-4 py-3"
        >
          <div className="flex items-center gap-2">
            {StatusIcon ? (
              <StatusIcon className={`h-4 w-4 ${runtime.status === 'running' ? 'animate-spin text-blue-600' : ''}`} />
            ) : (
              <div className="h-4 w-4 rounded-full border border-slate-300" />
            )}
            <span className={`rounded-md px-2 py-0.5 text-xs ${statusConfig.className}`}>
              {statusConfig.label}
            </span>
            {runtime.durationMs !== null && (
              <span className="rounded-md bg-green-100 px-2 py-0.5 text-xs text-green-700">
                {runtime.durationMs} ms
              </span>
            )}
          </div>
          {runtime.expanded ? (
            <ChevronUp className="h-4 w-4 text-slate-500" />
          ) : (
            <ChevronDown className="h-4 w-4 text-slate-500" />
          )}
        </button>

        {runtime.expanded && (
          <div className="space-y-3 border-t border-slate-100 px-4 pb-4 pt-3">
            <JsonBox title="Input" data={runtime.input} onCopy={(payload) => data.onCopyPayload?.(data.id, 'Input', payload)} />
            <JsonBox title="Output" data={runtime.output} onCopy={(payload) => data.onCopyPayload?.(data.id, 'Output', payload)} />
            {data.isAgentNode && runtime.agentPrompt ? (
              <AgentPromptBox
                prompt={runtime.agentPrompt}
                onCopy={(payload) => data.onCopyPayload?.(data.id, 'Prompt', { prompt: payload })}
              />
            ) : null}
            {runtime.error && (
              <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                {runtime.error}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

const WorkflowCanvas = ({ novels, selectedNovel, setSelectedNovel, fetchNovels }) => {
  const { addToast } = useToast();
  const reactFlow = useReactFlow();
  const [runtime, setRuntime] = useState(createInitialRuntime());
  const [positions, setPositions] = useState(createDefaultNodePositions);
  const [activeNovelId, setActiveNovelId] = useState(selectedNovel?.id || '');
  const [running, setRunning] = useState(false);
  const [autoFollowEnabled, setAutoFollowEnabled] = useState(true);
  const [startInstruction, setStartInstruction] = useState('');
  const [startPanelOpen, setStartPanelOpen] = useState(false);
  const [startDraft, setStartDraft] = useState('');
  const [startMessages, setStartMessages] = useState([]);
  const [isPaused, setIsPaused] = useState(false);
  const [nodeLibraryCollapsed, setNodeLibraryCollapsed] = useState(true);
  const [loopBodyLayouts, setLoopBodyLayouts] = useState(createDefaultLoopBodyLayouts);
  const [activeLoopConnection, setActiveLoopConnection] = useState(null);
  const [chapterPipelineConfig, setChapterPipelineConfig] = useState(DEFAULT_CHAPTER_PIPELINE_CONFIG);

  const mountedRef = useRef(true);
  const startMessagesRef = useRef([]);
  const pauseRequestedRef = useRef(false);
  const terminateRequestedRef = useRef(false);
  const pauseWaitersRef = useRef([]);
  const terminateControllerRef = useRef(null);
  const currentRunningNodeRef = useRef(null);
  const pendingCollectRequestRef = useRef(null);
  const nodeStartTimesRef = useRef({});
  const autoFollowViewportRef = useRef(false);
  const autoFollowReleaseTimerRef = useRef(null);
  const autoFollowFrameRef = useRef(null);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (autoFollowReleaseTimerRef.current) {
        window.clearTimeout(autoFollowReleaseTimerRef.current);
      }
      if (autoFollowFrameRef.current) {
        window.cancelAnimationFrame(autoFollowFrameRef.current);
      }
    };
  }, []);

  useEffect(() => {
    startMessagesRef.current = startMessages;
  }, [startMessages]);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(POSITION_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === 'object') {
          const sanitized = Object.entries(parsed).reduce((acc, [nodeId, position]) => {
            acc[nodeId] = snapPositionToGrid(position);
            return acc;
          }, {});
          setPositions((prev) => ({ ...prev, ...sanitized }));
        }
      }
    } catch (error) {
      console.error('Failed to load workflow node positions:', error);
    }
  }, []);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(LOOP_BODY_STORAGE_KEY);
      if (!raw) {
        return;
      }
      const parsed = JSON.parse(raw);
      setLoopBodyLayouts((prev) => mergeLoopBodyLayouts(prev, parsed));
    } catch (error) {
      console.error('Failed to load loop body layouts:', error);
    }
  }, []);

  useEffect(() => {
    if (!activeNovelId && novels.length > 0) {
      setActiveNovelId(novels[0].id);
    }
  }, [activeNovelId, novels]);

  useEffect(() => {
    if (selectedNovel?.id) {
      setActiveNovelId(selectedNovel.id);
    }
  }, [selectedNovel]);

  const toggleExpand = useCallback((nodeId) => {
    setRuntime((prev) => ({
      ...prev,
      [nodeId]: {
        ...prev[nodeId],
        expanded: !prev[nodeId].expanded,
      },
    }));
  }, []);

  const patchRuntime = useCallback((nodeId, patch) => {
    setRuntime((prev) => ({
      ...prev,
      [nodeId]: {
        ...prev[nodeId],
        ...patch,
      },
    }));
  }, []);

  const applyStreamedNodeState = useCallback((payload) => {
    const nodeId = String(payload?.node_id || '').trim();
    if (!nodeId) {
      return;
    }

    const status = String(payload?.status || '').trim();
    const inputPayload = payload?.input && typeof payload.input === 'object' ? payload.input : {};
    const outputPayload = payload?.output && typeof payload.output === 'object' ? payload.output : {};
    const reason = payload?.reason ? String(payload.reason) : '';
    const agentPrompt = resolveAgentPromptFromRuntime({
      inputPayload,
      outputPayload,
      explicitPrompt: payload?.agent_prompt,
    });

    if (status === 'running') {
      currentRunningNodeRef.current = nodeId;
      nodeStartTimesRef.current[nodeId] = performance.now();
      patchRuntime(nodeId, {
        status: 'running',
        input: inputPayload,
        output: {},
        error: null,
        agentPrompt: agentPrompt || null,
        durationMs: null,
        expanded: true,
      });
      return;
    }

    const startedAt = nodeStartTimesRef.current[nodeId];
    const durationMs = Number.isFinite(startedAt)
      ? Math.max(1, Math.round(performance.now() - startedAt))
      : (status === 'skipped' ? 1 : null);
    delete nodeStartTimesRef.current[nodeId];

    if (currentRunningNodeRef.current === nodeId) {
      currentRunningNodeRef.current = null;
    }

    if (status === 'success') {
      patchRuntime(nodeId, {
        status: 'success',
        input: inputPayload,
        output: outputPayload,
        error: null,
        agentPrompt: agentPrompt || null,
        durationMs,
        expanded: false,
      });
      return;
    }

    if (status === 'skipped') {
      patchRuntime(nodeId, {
        status: 'skipped',
        input: inputPayload,
        output: outputPayload,
        error: null,
        agentPrompt: agentPrompt || null,
        durationMs: durationMs ?? 1,
        expanded: false,
      });
      return;
    }

    if (status === 'terminated') {
      patchRuntime(nodeId, {
        status: 'terminated',
        input: inputPayload,
        output: outputPayload,
        error: null,
        agentPrompt: agentPrompt || null,
        durationMs,
        expanded: true,
      });
      return;
    }

    if (status === 'error') {
      patchRuntime(nodeId, {
        status: 'error',
        input: inputPayload,
        output: outputPayload,
        error: reason || getErrorMessage(outputPayload),
        agentPrompt: agentPrompt || null,
        durationMs,
        expanded: true,
      });
    }
  }, [patchRuntime]);

  const resolvePauseWaiters = useCallback(() => {
    const waiters = [...pauseWaitersRef.current];
    pauseWaitersRef.current = [];
    waiters.forEach((resolve) => {
      try {
        resolve();
      } catch (error) {
        // ignore
      }
    });
  }, []);

  const isWorkflowTerminated = useCallback(
    () => terminateRequestedRef.current || Boolean(terminateControllerRef.current?.signal?.aborted),
    [],
  );

  const throwIfTerminated = useCallback(() => {
    if (isWorkflowTerminated()) {
      throw new Error(WORKFLOW_TERMINATED_ERROR);
    }
  }, [isWorkflowTerminated]);

  const waitForResumeOrTerminate = useCallback(async () => {
    throwIfTerminated();
    while (pauseRequestedRef.current && !isWorkflowTerminated()) {
      await new Promise((resolve) => {
        pauseWaitersRef.current.push(resolve);
      });
    }
    throwIfTerminated();
  }, [isWorkflowTerminated, throwIfTerminated]);

  const withTerminateGuard = useCallback(async (promiseFactory) => {
    throwIfTerminated();
    const signal = terminateControllerRef.current?.signal;
    if (!signal) {
      return await promiseFactory();
    }

    let abortHandler = null;
    const abortPromise = new Promise((_, reject) => {
      abortHandler = () => reject(new Error(WORKFLOW_TERMINATED_ERROR));
      signal.addEventListener('abort', abortHandler, { once: true });
    });

    try {
      return await Promise.race([promiseFactory(), abortPromise]);
    } finally {
      if (abortHandler) {
        signal.removeEventListener('abort', abortHandler);
      }
    }
  }, [throwIfTerminated]);

  const runNode = useCallback(async (nodeId, inputPayload, executor, options = {}) => {
    await waitForResumeOrTerminate();
    const startTime = performance.now();
    const runningPrompt = resolveAgentPromptFromRuntime({
      inputPayload,
      explicitPrompt: options?.agentPrompt,
    });
    currentRunningNodeRef.current = nodeId;
    patchRuntime(nodeId, {
      status: 'running',
      input: inputPayload,
      output: {},
      error: null,
      agentPrompt: runningPrompt || null,
      durationMs: null,
      expanded: true,
    });

    try {
      const output = await withTerminateGuard(() => executor());
      await waitForResumeOrTerminate();
      const finalPrompt = resolveAgentPromptFromRuntime({
        inputPayload,
        outputPayload: output,
        explicitPrompt: options?.agentPrompt || runningPrompt,
      });
      patchRuntime(nodeId, {
        status: 'success',
        output,
        agentPrompt: finalPrompt || null,
        durationMs: Math.max(1, Math.round(performance.now() - startTime)),
        expanded: false,
      });
      return output;
    } catch (error) {
      const message = getErrorMessage(error);
      if (message === WORKFLOW_TERMINATED_ERROR) {
        patchRuntime(nodeId, {
          status: 'terminated',
          output: { terminated: true },
          error: null,
          agentPrompt: runningPrompt || null,
          durationMs: Math.max(1, Math.round(performance.now() - startTime)),
        });
        throw error;
      }
      patchRuntime(nodeId, {
        status: 'error',
        output: { error: message },
        error: message,
        agentPrompt: runningPrompt || null,
        durationMs: Math.max(1, Math.round(performance.now() - startTime)),
      });
      throw error;
    } finally {
      if (currentRunningNodeRef.current === nodeId) {
        currentRunningNodeRef.current = null;
      }
    }
  }, [patchRuntime, waitForResumeOrTerminate, withTerminateGuard]);

  const openStartPanel = useCallback(() => {
    setStartPanelOpen(true);
    setStartMessages((prev) => {
      if (prev.length > 0) {
        return prev;
      }
      return [
        {
          role: 'assistant',
          content: '这里是工作流对话入口。直接输入你的指令，我会从 Start 节点启动并自动执行对应分支。',
          createdAt: new Date().toISOString(),
        },
      ];
    });
  }, []);

  const appendAssistantMessage = useCallback((content) => {
    const text = (content || '').trim();
    if (!text) {
      return;
    }
    setStartMessages((prev) => ([
      ...prev,
      { role: 'assistant', content: text, createdAt: new Date().toISOString() },
    ]));
  }, []);

  const upsertAssistantMessage = useCallback((messageId, content, done = false) => {
    setStartMessages((prev) => {
      const index = prev.findIndex((item) => item.id === messageId);
      if (index === -1) {
        return [
          ...prev,
          {
            id: messageId,
            role: 'assistant',
            content,
            streaming: !done,
            createdAt: new Date().toISOString(),
          },
        ];
      }
      const next = [...prev];
      next[index] = {
        ...next[index],
        content,
        streaming: !done,
      };
      return next;
    });
  }, []);

  const updateCollectFormMessage = useCallback((formId, updater) => {
    setStartMessages((prev) => prev.map((message) => {
      if (message.id !== formId || message.messageType !== 'collect_form') {
        return message;
      }
      const patch = typeof updater === 'function' ? updater(message) : updater;
      return { ...message, ...patch };
    }));
  }, []);

  const requestInfoCollection = useCallback(async ({ questionText, fields }) => {
    const normalizedFields = Array.isArray(fields)
      ? fields.map((field) => ({
        key: field.key,
        label: field.label || field.key,
        required: Boolean(field.required),
        placeholder: field.placeholder || '请输入',
        type: field.type || 'text',
        value: String(field.value ?? ''),
      }))
      : [];

    if (normalizedFields.length === 0) {
      return {
        user_response: '',
        slot_result: {},
      };
    }

    openStartPanel();
    const formId = `collect-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    const pending = pendingCollectRequestRef.current;
    if (pending?.reject) {
      pending.reject(new Error('信息收集被新的收集请求替换'));
      updateCollectFormMessage(pending.id, {
        status: 'cancelled',
        error: '信息收集已取消',
      });
    }

    setStartMessages((prev) => ([
      ...prev,
      {
        id: formId,
        role: 'assistant',
        messageType: 'collect_form',
        question: questionText || '请你完成下面表单的填写',
        fields: normalizedFields,
        fieldErrors: {},
        status: 'pending',
        error: '',
        createdAt: new Date().toISOString(),
      },
    ]));

    return await new Promise((resolve, reject) => {
      pendingCollectRequestRef.current = { id: formId, resolve, reject };
    });
  }, [openStartPanel, updateCollectFormMessage]);

  const updateCollectFieldValue = useCallback((formId, fieldKey, nextValue) => {
    updateCollectFormMessage(formId, (message) => ({
      fields: (message.fields || []).map((field) => (
        field.key === fieldKey ? { ...field, value: nextValue } : field
      )),
      fieldErrors: {
        ...(message.fieldErrors || {}),
        [fieldKey]: '',
      },
      error: '',
    }));
  }, [updateCollectFormMessage]);

  const submitCollectForm = useCallback((formId) => {
    const message = startMessagesRef.current.find((item) => item.id === formId && item.messageType === 'collect_form');
    if (!message || message.status !== 'pending') {
      return;
    }

    const fieldErrors = {};
    const slotResult = {};

    (message.fields || []).forEach((field) => {
      const raw = String(field.value ?? '').trim();
      if (field.required && !raw) {
        fieldErrors[field.key] = '该字段必填';
        return;
      }
      if (field.key === 'target_word_count' && field.required && normalizePositiveInt(raw) <= 0) {
        fieldErrors[field.key] = '请输入大于 0 的整数';
        return;
      }

      if (field.key === 'genres' || field.key === 'selling_points') {
        slotResult[field.key] = normalizeStringArray(raw);
      } else if (field.key === 'target_word_count') {
        slotResult[field.key] = normalizePositiveInt(raw);
      } else {
        slotResult[field.key] = raw;
      }
    });

    if (Object.keys(fieldErrors).length > 0) {
      updateCollectFormMessage(formId, {
        fieldErrors,
        error: '请先完成必填项后再提交',
      });
      return;
    }

    const userResponse = (message.fields || [])
      .map((field) => `${field.label}: ${String(field.value ?? '').trim()}`)
      .join('；');

    updateCollectFormMessage(formId, {
      status: 'submitted',
      error: '',
      fieldErrors: {},
    });

    const pending = pendingCollectRequestRef.current;
    if (pending?.id === formId && pending.resolve) {
      pendingCollectRequestRef.current = null;
      pending.resolve({
        user_response: userResponse,
        slot_result: slotResult,
        user_abandoned: false,
      });
    }
  }, [updateCollectFormMessage]);

  const abandonCollectForm = useCallback((formId) => {
    const message = startMessagesRef.current.find((item) => item.id === formId && item.messageType === 'collect_form');
    if (!message || message.status !== 'pending') {
      return;
    }

    updateCollectFormMessage(formId, {
      status: 'abandoned',
      error: '',
      fieldErrors: {},
    });

    const pending = pendingCollectRequestRef.current;
    if (pending?.id === formId && pending.resolve) {
      pendingCollectRequestRef.current = null;
      pending.resolve({
        user_response: '',
        slot_result: {},
        user_abandoned: true,
      });
    }
  }, [updateCollectFormMessage]);

  const handlePauseWorkflow = useCallback(() => {
    if (!running || isPaused) {
      return;
    }
    pauseRequestedRef.current = true;
    setIsPaused(true);
    if (currentRunningNodeRef.current) {
      patchRuntime(currentRunningNodeRef.current, {
        status: 'paused',
        error: null,
      });
    }
    appendAssistantMessage('工作流已暂停。点击“开始/继续”可从当前节点继续执行。');
    addToast('工作流已暂停', 'success');
  }, [running, isPaused, patchRuntime, appendAssistantMessage, addToast]);

  const handleResumeWorkflow = useCallback(() => {
    if (!running || !isPaused) {
      return;
    }
    pauseRequestedRef.current = false;
    setIsPaused(false);
    resolvePauseWaiters();
    appendAssistantMessage('工作流继续执行中。');
    addToast('工作流已继续', 'success');
  }, [running, isPaused, resolvePauseWaiters, appendAssistantMessage, addToast]);

  const handleTerminateWorkflow = useCallback(() => {
    if (!running) {
      return;
    }
    terminateRequestedRef.current = true;
    pauseRequestedRef.current = false;
    setIsPaused(false);
    resolvePauseWaiters();
    if (terminateControllerRef.current && !terminateControllerRef.current.signal.aborted) {
      terminateControllerRef.current.abort();
    }
    if (currentRunningNodeRef.current) {
      patchRuntime(currentRunningNodeRef.current, {
        status: 'terminated',
        output: { terminated: true },
        error: null,
      });
    }
    const pendingCollect = pendingCollectRequestRef.current;
    if (pendingCollect?.id) {
      pendingCollectRequestRef.current = null;
      updateCollectFormMessage(pendingCollect.id, {
        status: 'terminated',
        error: '工作流已终止，信息收集已取消',
      });
      if (pendingCollect.reject) {
        pendingCollect.reject(new Error(WORKFLOW_TERMINATED_ERROR));
      }
    }
    appendAssistantMessage('工作流已终止。你可以继续发送新的指令。');
    addToast('工作流已终止', 'success');
  }, [running, resolvePauseWaiters, patchRuntime, appendAssistantMessage, addToast, updateCollectFormMessage]);

  const streamNovelIntroducerAnswer = useCallback(async ({
    query,
    novelId,
    conversationHistory,
  }) => {
    const streamMessageId = `introducer-${Date.now()}`;
    upsertAssistantMessage(streamMessageId, '正在查询资料，请稍候…', false);

    try {
      await waitForResumeOrTerminate();
      const baseUrl = api.defaults.baseURL || '/api';
      const url = `${String(baseUrl).replace(/\/$/, '')}/agent/tasks/novel-introducer/stream`;
      const token = localStorage.getItem('token');
      const terminateSignal = terminateControllerRef.current?.signal;

      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        signal: terminateSignal,
        body: JSON.stringify({
          query,
          novel_id: novelId || null,
          conversation_history: conversationHistory || [],
        }),
      });

      if (!response.ok || !response.body) {
        let detail = `HTTP ${response.status}`;
        try {
          const errorPayload = await response.json();
          detail = errorPayload?.detail || detail;
        } catch (error) {
          // ignore parse error
        }
        throw new Error(`小说介绍家流式请求失败：${detail}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';
      let answer = '';
      let toolCalls = [];

      const parseEventBlock = (block) => {
        const lines = block.split('\n');
        let eventName = 'message';
        let dataText = '';
        lines.forEach((line) => {
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            dataText += line.slice(5).trim();
          }
        });
        return { eventName, dataText };
      };

      while (true) {
        await waitForResumeOrTerminate();
        const { value, done } = await reader.read();
        if (done) {
          break;
        }

        buffer += decoder.decode(value, { stream: true });
        let boundary = buffer.indexOf('\n\n');
        while (boundary !== -1) {
          const block = buffer.slice(0, boundary).trim();
          buffer = buffer.slice(boundary + 2);
          boundary = buffer.indexOf('\n\n');
          if (!block) {
            continue;
          }

          const { eventName, dataText } = parseEventBlock(block);
          if (eventName === 'token') {
            let chunk = dataText;
            try {
              chunk = JSON.parse(dataText);
            } catch (error) {
              // ignore json parse error
            }
            answer += chunk || '';
            upsertAssistantMessage(streamMessageId, answer || '正在生成回答…', false);
          } else if (eventName === 'meta') {
            try {
              const meta = JSON.parse(dataText);
              toolCalls = Array.isArray(meta?.tool_calls) ? meta.tool_calls : [];
            } catch (error) {
              // ignore json parse error
            }
          } else if (eventName === 'error') {
            let message = '流式输出失败';
            try {
              const payload = JSON.parse(dataText);
              message = payload?.message || message;
            } catch (error) {
              if (dataText) {
                message = dataText;
              }
            }
            throw new Error(message);
          }
        }
      }

      const finalAnswer = answer.trim() || '未生成有效回答，请补充问题后重试。';
      upsertAssistantMessage(streamMessageId, finalAnswer, true);
      return {
        answer: finalAnswer,
        tool_calls: toolCalls,
        streamed: true,
      };
    } catch (error) {
      const message = error?.message || '小说介绍家流式输出失败';
      upsertAssistantMessage(streamMessageId, `执行失败：${message}`, true);
      throw error;
    }
  }, [upsertAssistantMessage, waitForResumeOrTerminate]);

  const streamWorldAgentExecution = useCallback(async ({
    mode,
    novelId,
    query,
    conversationHistory,
  }) => {
    const streamMessageId = `world-${mode}-${Date.now()}`;
    const modeLabel = mode === 'design' ? '世界观设计师智能体' : '世界观优化专家智能体';
    upsertAssistantMessage(streamMessageId, `${modeLabel}执行中…`, false);

    try {
      await waitForResumeOrTerminate();
      const baseUrl = api.defaults.baseURL || '/api';
      const endpoint = mode === 'design' ? '/agent/tasks/world-design/stream' : '/agent/tasks/world-optimize/stream';
      const url = `${String(baseUrl).replace(/\/$/, '')}${endpoint}`;
      const token = localStorage.getItem('token');
      const terminateSignal = terminateControllerRef.current?.signal;

      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        signal: terminateSignal,
        body: JSON.stringify({
          novel_id: novelId,
          query,
          conversation_history: conversationHistory || [],
        }),
      });

      if (!response.ok || !response.body) {
        let detail = `HTTP ${response.status}`;
        try {
          const errorPayload = await response.json();
          detail = errorPayload?.detail || detail;
        } catch (error) {
          // ignore parse error
        }
        throw new Error(`${modeLabel}流式请求失败：${detail}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';
      let summaryText = '';
      const toolLines = [];
      let resultPayload = null;

      const renderContent = () => {
        const toolSection = toolLines.join('\n');
        const summarySection = summaryText.trim();
        if (toolSection && summarySection) {
          return `${toolSection}\n\n${summarySection}`;
        }
        return summarySection || toolSection || `${modeLabel}执行中…`;
      };

      const parseEventBlock = (block) => {
        const lines = block.split('\n');
        let eventName = 'message';
        let dataText = '';
        lines.forEach((line) => {
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            dataText += line.slice(5).trim();
          }
        });
        return { eventName, dataText };
      };

      while (true) {
        await waitForResumeOrTerminate();
        const { value, done } = await reader.read();
        if (done) {
          break;
        }

        buffer += decoder.decode(value, { stream: true });
        let boundary = buffer.indexOf('\n\n');
        while (boundary !== -1) {
          const block = buffer.slice(0, boundary).trim();
          buffer = buffer.slice(boundary + 2);
          boundary = buffer.indexOf('\n\n');
          if (!block) {
            continue;
          }

          const { eventName, dataText } = parseEventBlock(block);
          if (eventName === 'tool') {
            try {
              const payload = JSON.parse(dataText || '{}');
              const tool = payload?.tool || 'unknown_tool';
              const status = payload?.status === 'start' ? '开始调用' : '已调用';
              const action = payload?.action ? `（${payload.action}）` : '';
              toolLines.push(`【工具】${status} ${tool}${action}`);
              upsertAssistantMessage(streamMessageId, renderContent(), false);
            } catch (error) {
              // ignore parse error
            }
          } else if (eventName === 'token') {
            let chunk = dataText;
            try {
              chunk = JSON.parse(dataText);
            } catch (error) {
              // ignore json parse error
            }
            summaryText += chunk || '';
            upsertAssistantMessage(streamMessageId, renderContent(), false);
          } else if (eventName === 'result') {
            try {
              resultPayload = JSON.parse(dataText || '{}');
            } catch (error) {
              resultPayload = null;
            }
          } else if (eventName === 'error') {
            let message = `${modeLabel}流式输出失败`;
            try {
              const payload = JSON.parse(dataText || '{}');
              message = payload?.message || message;
            } catch (error) {
              if (dataText) {
                message = dataText;
              }
            }
            throw new Error(message);
          }
        }
      }

      upsertAssistantMessage(streamMessageId, renderContent(), true);
      return resultPayload || {};
    } catch (error) {
      const message = error?.message || `${modeLabel}流式输出失败`;
      upsertAssistantMessage(streamMessageId, `执行失败：${message}`, true);
      throw error;
    }
  }, [upsertAssistantMessage, waitForResumeOrTerminate]);

  const streamCharacterAgentExecution = useCallback(async ({
    mode,
    novelId,
    query,
    conversationHistory,
  }) => {
    const streamMessageId = `character-${mode}-${Date.now()}`;
    const modeLabel = mode === 'design' ? '角色设计师智能体' : '角色优化专家智能体';
    upsertAssistantMessage(streamMessageId, `${modeLabel}执行中…`, false);

    try {
      await waitForResumeOrTerminate();
      const baseUrl = api.defaults.baseURL || '/api';
      const endpoint = mode === 'design' ? '/agent/tasks/character-design/stream' : '/agent/tasks/character-optimize/stream';
      const url = `${String(baseUrl).replace(/\/$/, '')}${endpoint}`;
      const token = localStorage.getItem('token');
      const terminateSignal = terminateControllerRef.current?.signal;

      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        signal: terminateSignal,
        body: JSON.stringify({
          novel_id: novelId,
          query,
          conversation_history: conversationHistory || [],
        }),
      });

      if (!response.ok || !response.body) {
        let detail = `HTTP ${response.status}`;
        try {
          const errorPayload = await response.json();
          detail = errorPayload?.detail || detail;
        } catch (error) {
          // ignore parse error
        }
        throw new Error(`${modeLabel}流式请求失败：${detail}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';
      let summaryText = '';
      const toolLines = [];
      let resultPayload = null;

      const renderContent = () => {
        const toolSection = toolLines.join('\n');
        const summarySection = summaryText.trim();
        if (toolSection && summarySection) {
          return `${toolSection}\n\n${summarySection}`;
        }
        return summarySection || toolSection || `${modeLabel}执行中…`;
      };

      const parseEventBlock = (block) => {
        const lines = block.split('\n');
        let eventName = 'message';
        let dataText = '';
        lines.forEach((line) => {
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            dataText += line.slice(5).trim();
          }
        });
        return { eventName, dataText };
      };

      while (true) {
        await waitForResumeOrTerminate();
        const { value, done } = await reader.read();
        if (done) {
          break;
        }

        buffer += decoder.decode(value, { stream: true });
        let boundary = buffer.indexOf('\n\n');
        while (boundary !== -1) {
          const block = buffer.slice(0, boundary).trim();
          buffer = buffer.slice(boundary + 2);
          boundary = buffer.indexOf('\n\n');
          if (!block) {
            continue;
          }

          const { eventName, dataText } = parseEventBlock(block);
          if (eventName === 'tool') {
            try {
              const payload = JSON.parse(dataText || '{}');
              const tool = payload?.tool || 'unknown_tool';
              const status = payload?.status === 'start' ? '开始调用' : '已调用';
              const action = payload?.action ? `（${payload.action}）` : '';
              toolLines.push(`【工具】${status} ${tool}${action}`);
              upsertAssistantMessage(streamMessageId, renderContent(), false);
            } catch (error) {
              // ignore parse error
            }
          } else if (eventName === 'token') {
            let chunk = dataText;
            try {
              chunk = JSON.parse(dataText);
            } catch (error) {
              // ignore parse error
            }
            summaryText += chunk || '';
            upsertAssistantMessage(streamMessageId, renderContent(), false);
          } else if (eventName === 'result') {
            try {
              resultPayload = JSON.parse(dataText || '{}');
            } catch (error) {
              resultPayload = null;
            }
          } else if (eventName === 'error') {
            let message = `${modeLabel}流式输出失败`;
            try {
              const payload = JSON.parse(dataText || '{}');
              message = payload?.message || message;
            } catch (error) {
              if (dataText) {
                message = dataText;
              }
            }
            throw new Error(message);
          }
        }
      }

      upsertAssistantMessage(streamMessageId, renderContent(), true);
      return resultPayload || {};
    } catch (error) {
      const message = error?.message || `${modeLabel}流式输出失败`;
      upsertAssistantMessage(streamMessageId, `执行失败：${message}`, true);
      throw error;
    }
  }, [upsertAssistantMessage, waitForResumeOrTerminate]);

  const streamOutlinePipelineExecution = useCallback(async ({
    novelId,
    query,
    conversationHistory,
    routeLevel = null,
  }) => {
    await waitForResumeOrTerminate();
    const baseUrl = api.defaults.baseURL || '/api';
    const url = `${String(baseUrl).replace(/\/$/, '')}/agent/tasks/outline-pipeline/stream`;
    const token = localStorage.getItem('token');
    const terminateSignal = terminateControllerRef.current?.signal;

    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      signal: terminateSignal,
      body: JSON.stringify({
        novel_id: novelId,
        query,
        conversation_history: conversationHistory || [],
        max_loop: MAX_OUTLINE_LOOP,
        route_level: routeLevel || undefined,
      }),
    });

    if (!response.ok || !response.body) {
      let detail = `HTTP ${response.status}`;
      try {
        const errorPayload = await response.json();
        detail = errorPayload?.detail || detail;
      } catch (error) {
        // ignore parse error
      }
      throw new Error(`大纲流程流式请求失败：${detail}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';
    let resultPayload = null;

    const parseEventBlock = (block) => {
      const lines = block.split('\n');
      let eventName = 'message';
      let dataText = '';
      lines.forEach((line) => {
        if (line.startsWith('event:')) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith('data:')) {
          dataText += line.slice(5).trim();
        }
      });
      return { eventName, dataText };
    };

    while (true) {
      await waitForResumeOrTerminate();
      const { value, done } = await reader.read();
      if (done) {
        break;
      }

      buffer += decoder.decode(value, { stream: true });
      let boundary = buffer.indexOf('\n\n');
      while (boundary !== -1) {
        const block = buffer.slice(0, boundary).trim();
        buffer = buffer.slice(boundary + 2);
        boundary = buffer.indexOf('\n\n');
        if (!block) {
          continue;
        }

        const { eventName, dataText } = parseEventBlock(block);
        if (eventName === 'node') {
          try {
            const payload = JSON.parse(dataText || '{}');
            applyStreamedNodeState(payload);
          } catch (error) {
            // ignore parse error
          }
        } else if (eventName === 'result') {
          try {
            resultPayload = JSON.parse(dataText || '{}');
          } catch (error) {
            resultPayload = null;
          }
        } else if (eventName === 'error') {
          let message = '大纲流程流式输出失败';
          try {
            const payload = JSON.parse(dataText || '{}');
            message = payload?.message || message;
          } catch (error) {
            if (dataText) {
              message = dataText;
            }
          }
          throw new Error(message);
        }
      }
    }

    return resultPayload || {};
  }, [applyStreamedNodeState, waitForResumeOrTerminate]);

  const handleNodeRunRequest = useCallback((nodeId) => {
    if (nodeId === 'start') {
      openStartPanel();
    }
  }, [openStartPanel]);

  const sendStartInstruction = useCallback((instruction) => {
    const value = String(instruction || '').trim();
    if (!value) {
      return;
    }

    if (running || isPaused) {
      addToast('工作流执行中，请稍后再发送', 'error');
      return;
    }

    const now = new Date().toISOString();
    const historyForRun = [
      ...startMessages,
      { role: 'user', content: value, createdAt: now },
    ];

    setStartMessages(historyForRun);
    setStartInstruction(value);
    setStartDraft('');
    void handleRunWorkflow(value, historyForRun);
  }, [startMessages, running, isPaused, addToast]);

  const submitStartDraft = useCallback(() => {
    sendStartInstruction(startDraft);
  }, [sendStartInstruction, startDraft]);

  const handlePresetQuestionClick = useCallback((presetPrompt) => {
    sendStartInstruction(presetPrompt);
  }, [sendStartInstruction]);

  const onNodesChange = useCallback((changes) => {
    setPositions((prev) => {
      const next = { ...prev };
      let changed = false;

      changes.forEach((change) => {
        if (change.type === 'position' && change.position) {
          next[change.id] = snapPositionToGrid(change.position);
          changed = true;
        }
      });

      if (changed) {
        try {
          localStorage.setItem(POSITION_STORAGE_KEY, JSON.stringify(next));
        } catch (error) {
          console.error('Failed to persist workflow node positions:', error);
        }
      }

      return changed ? next : prev;
    });
  }, []);

  const persistLoopBodyLayouts = useCallback((nextLayouts) => {
    try {
      localStorage.setItem(LOOP_BODY_STORAGE_KEY, JSON.stringify(nextLayouts));
    } catch (error) {
      console.error('Failed to persist loop body layouts:', error);
    }
  }, []);

  const updateLoopBodyNodePosition = useCallback((loopNodeId, bodyNodeId, nextPosition) => {
    setLoopBodyLayouts((prev) => {
      const loopLayout = prev[loopNodeId];
      if (!loopLayout) {
        return prev;
      }
      const nodes = Array.isArray(loopLayout.nodes) ? loopLayout.nodes : [];
      const nodeIndex = nodes.findIndex((item) => item.id === bodyNodeId);
      if (nodeIndex < 0) {
        return prev;
      }

      const updatedNodes = [...nodes];
      const snappedPosition = {
        x: snapValueToGrid(nextPosition?.x, LOOP_BODY_GRID_SIZE),
        y: snapValueToGrid(nextPosition?.y, LOOP_BODY_GRID_SIZE),
      };
      updatedNodes[nodeIndex] = {
        ...updatedNodes[nodeIndex],
        x: Number.isFinite(Number(nextPosition?.x)) ? snappedPosition.x : updatedNodes[nodeIndex].x,
        y: Number.isFinite(Number(nextPosition?.y)) ? snappedPosition.y : updatedNodes[nodeIndex].y,
      };
      const nextLayouts = {
        ...prev,
        [loopNodeId]: {
          ...loopLayout,
          nodes: updatedNodes,
        },
      };
      persistLoopBodyLayouts(nextLayouts);
      return nextLayouts;
    });
  }, [persistLoopBodyLayouts]);

  const beginLoopBodyConnection = useCallback((loopNodeId, sourceNodeId) => {
    setActiveLoopConnection({
      loopNodeId,
      sourceNodeId,
    });
  }, []);

  const cancelLoopBodyConnection = useCallback((loopNodeId) => {
    setActiveLoopConnection((prev) => {
      if (!prev || prev.loopNodeId !== loopNodeId) {
        return prev;
      }
      return null;
    });
  }, []);

  const finishLoopBodyConnection = useCallback((loopNodeId, targetNodeId) => {
    setActiveLoopConnection((prevActive) => {
      if (!prevActive || prevActive.loopNodeId !== loopNodeId) {
        return prevActive;
      }
      const sourceNodeId = prevActive.sourceNodeId;
      if (!sourceNodeId || sourceNodeId === targetNodeId) {
        return null;
      }
      setLoopBodyLayouts((prev) => {
        const loopLayout = prev[loopNodeId];
        if (!loopLayout) {
          return prev;
        }
        const nodes = Array.isArray(loopLayout.nodes) ? loopLayout.nodes : [];
        const hasSource = nodes.some((item) => item.id === sourceNodeId);
        const hasTarget = nodes.some((item) => item.id === targetNodeId);
        if (!hasSource || !hasTarget) {
          return prev;
        }
        const edges = Array.isArray(loopLayout.edges) ? loopLayout.edges : [];
        const exists = edges.some((edge) => edge.source === sourceNodeId && edge.target === targetNodeId);
        if (exists) {
          return prev;
        }
        const nextEdge = {
          id: `${loopNodeId}-edge-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          source: sourceNodeId,
          target: targetNodeId,
          label: '',
        };
        const nextLayouts = {
          ...prev,
          [loopNodeId]: {
            ...loopLayout,
            edges: [...edges, nextEdge],
          },
        };
        persistLoopBodyLayouts(nextLayouts);
        return nextLayouts;
      });
      return null;
    });
  }, [persistLoopBodyLayouts]);

  const handleCopyPayload = useCallback(async (nodeId, section, payload) => {
    const text = typeof payload === 'string' ? payload : JSON.stringify(payload ?? {}, null, 2);
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        copyTextFallback(text);
      }
      addToast(`已复制 ${nodeId} 的 ${section}`, 'success');
    } catch (error) {
      addToast(`复制失败：${getErrorMessage(error)}`, 'error');
    }
  }, [addToast]);

  const resolveRunnableNovelId = useCallback((candidateId) => {
    const candidate = normalizeNovelId(candidateId);
    const active = normalizeNovelId(activeNovelId);
    const selected = normalizeNovelId(selectedNovel?.id);
    const first = normalizeNovelId(novels?.[0]?.id);
    const knownIds = new Set((novels || []).map((item) => normalizeNovelId(item?.id)).filter(Boolean));

    if (candidate) {
      if (knownIds.has(candidate) || candidate === active || candidate === selected) {
        return candidate;
      }
      if (knownIds.size === 0) {
        return candidate;
      }
    }
    if (active && (knownIds.has(active) || active === selected)) {
      return active;
    }
    if (selected && (knownIds.has(selected) || knownIds.size === 0)) {
      return selected;
    }
    return first || '';
  }, [activeNovelId, novels, selectedNovel?.id]);

  const activeRunningNodeIds = useMemo(
    () => NODE_DEFS
      .filter((node) => isRunningStatus(runtime[node.id]?.status))
      .map((node) => node.id),
    [runtime],
  );

  const activeRunningNodeIdSet = useMemo(
    () => new Set(activeRunningNodeIds),
    [activeRunningNodeIds],
  );

  const autoFollowTargetNodeId = useMemo(() => {
    if (activeRunningNodeIds.length !== 1) {
      return '';
    }
    const currentRunningNodeId = currentRunningNodeRef.current;
    if (currentRunningNodeId && activeRunningNodeIdSet.has(currentRunningNodeId)) {
      return currentRunningNodeId;
    }
    return activeRunningNodeIds[0];
  }, [activeRunningNodeIds, activeRunningNodeIdSet]);

  const releaseAutoFollowViewportLock = useCallback((durationMs = AUTO_FOLLOW_TRANSITION_MS) => {
    if (autoFollowReleaseTimerRef.current) {
      window.clearTimeout(autoFollowReleaseTimerRef.current);
    }
    autoFollowReleaseTimerRef.current = window.setTimeout(() => {
      autoFollowViewportRef.current = false;
      autoFollowReleaseTimerRef.current = null;
    }, Math.max(80, durationMs + 80));
  }, []);

  const focusRunningNodes = useCallback((nodeIds, attempt = 0) => {
    if (!Array.isArray(nodeIds) || nodeIds.length === 0) {
      autoFollowFrameRef.current = null;
      autoFollowViewportRef.current = false;
      return;
    }

    const duration = nodeIds.length > 1 ? AUTO_FOLLOW_TRANSITION_MS : 320;
    autoFollowViewportRef.current = true;
    const fitSucceeded = reactFlow.fitView({
      nodes: nodeIds.map((id) => ({ id })),
      padding: nodeIds.length > 1 ? 0.24 : 0.42,
      minZoom: 0.25,
      maxZoom: nodeIds.length > 1 ? 0.84 : 0.96,
      duration,
    });

    if (fitSucceeded) {
      autoFollowFrameRef.current = null;
      releaseAutoFollowViewportLock(duration);
      return;
    }

    autoFollowViewportRef.current = false;
    if (attempt >= 4) {
      autoFollowFrameRef.current = null;
      return;
    }

    autoFollowFrameRef.current = window.requestAnimationFrame(() => {
      focusRunningNodes(nodeIds, attempt + 1);
    });
  }, [reactFlow, releaseAutoFollowViewportLock]);

  const interruptAutoFollow = useCallback((event) => {
    if ((!running && !isPaused) || !autoFollowEnabled) {
      return;
    }
    const isManualEvent = Boolean(event?.isTrusted);
    if (!isManualEvent && autoFollowViewportRef.current) {
      return;
    }
    setAutoFollowEnabled(false);
  }, [autoFollowEnabled, isPaused, running]);

  const handleResumeAutoFollow = useCallback(() => {
    if ((!running && !isPaused) || autoFollowEnabled) {
      return;
    }
    setAutoFollowEnabled(true);
    const focusNodeIds = activeRunningNodeIds.length > 0
      ? activeRunningNodeIds
      : (currentRunningNodeRef.current ? [currentRunningNodeRef.current] : []);
    if (focusNodeIds.length === 0) {
      return;
    }
    if (autoFollowFrameRef.current) {
      window.cancelAnimationFrame(autoFollowFrameRef.current);
    }
    autoFollowFrameRef.current = window.requestAnimationFrame(() => {
      focusRunningNodes(focusNodeIds);
    });
  }, [activeRunningNodeIds, autoFollowEnabled, focusRunningNodes, isPaused, running]);

  useEffect(() => {
    if (!autoFollowEnabled || activeRunningNodeIds.length === 0) {
      return;
    }
    if (autoFollowFrameRef.current) {
      window.cancelAnimationFrame(autoFollowFrameRef.current);
    }
    autoFollowFrameRef.current = window.requestAnimationFrame(() => {
      focusRunningNodes(activeRunningNodeIds);
    });
    return () => {
      if (autoFollowFrameRef.current) {
        window.cancelAnimationFrame(autoFollowFrameRef.current);
      }
    };
  }, [activeRunningNodeIds, autoFollowEnabled, focusRunningNodes]);

  const nodes = useMemo(
    () =>
      NODE_DEFS.map((node) => ({
        id: node.id,
        type: node.nodeType || 'workflowNode',
        position: positions[node.id] || node.position,
        draggable: true,
        style: activeRunningNodeIdSet.has(node.id)
          ? { zIndex: autoFollowTargetNodeId === node.id ? 12 : 8 }
          : undefined,
        data: {
          ...node,
          isAgentNode: isAgentTypeNode(node),
          runtime: runtime[node.id],
          isRunningHighlighted: activeRunningNodeIdSet.has(node.id),
          isAutoFollowTarget: autoFollowTargetNodeId === node.id,
          loopBodyState: loopBodyLayouts[node.id] || null,
          activeLoopConnection:
            activeLoopConnection?.loopNodeId === node.id ? activeLoopConnection : null,
          onLoopBodyNodeMove: updateLoopBodyNodePosition,
          onLoopBodyConnectStart: beginLoopBodyConnection,
          onLoopBodyConnectEnd: finishLoopBodyConnection,
          onLoopBodyConnectCancel: cancelLoopBodyConnection,
          onToggleExpand: toggleExpand,
          onRunNode: handleNodeRunRequest,
          onCopyPayload: handleCopyPayload,
        },
      })),
    [
      positions,
      runtime,
      activeRunningNodeIdSet,
      autoFollowTargetNodeId,
      loopBodyLayouts,
      activeLoopConnection,
      updateLoopBodyNodePosition,
      beginLoopBodyConnection,
      finishLoopBodyConnection,
      cancelLoopBodyConnection,
      toggleExpand,
      handleNodeRunRequest,
      handleCopyPayload,
    ],
  );

  const edges = useMemo(
    () =>
      EDGE_DEFS.map((edge) => ({
        ...edge,
        type: 'default',
        animated: false,
        markerEnd: { type: 'arrowclosed', color: '#2563eb' },
        style: { stroke: '#2563eb', strokeWidth: 2 },
        labelStyle: { fill: '#1e40af', fontWeight: 600, fontSize: 12 },
      })),
    [],
  );

  const nodeTypes = useMemo(
    () => ({
      workflowNode: WorkflowNode,
      conditionNode: ConditionNode,
      intentNode: IntentRecognitionNode,
      collectNode: CollectInfoNode,
      loopNode: LoopNode,
    }),
    [],
  );

  const handleTidyLayout = useCallback(() => {
    if (running || isPaused) {
      return;
    }
    const nextPositions = createDefaultNodePositions();
    const nextLoopLayouts = createDefaultLoopBodyLayouts();
    setPositions(nextPositions);
    setLoopBodyLayouts(nextLoopLayouts);
    setActiveLoopConnection(null);
    try {
      localStorage.setItem(POSITION_STORAGE_KEY, JSON.stringify(nextPositions));
      localStorage.setItem(LOOP_BODY_STORAGE_KEY, JSON.stringify(nextLoopLayouts));
    } catch (error) {
      console.error('Failed to persist tidy workflow layout:', error);
    }
    window.setTimeout(() => {
      reactFlow.fitView({ padding: 0.24, duration: 380 });
    }, 40);
    addToast('已完成智能整理：节点间距已增大，画布已自动重排。', 'success');
  }, [addToast, isPaused, reactFlow, running]);

  const onNovelChange = (novelId) => {
    setActiveNovelId(novelId);
    const novel = novels.find((item) => String(item.id) === String(novelId)) || null;
    setSelectedNovel(novel);
  };

  const handleReset = () => {
    if (running || isPaused) {
      return;
    }
    currentRunningNodeRef.current = null;
    nodeStartTimesRef.current = {};
    autoFollowViewportRef.current = false;
    if (autoFollowReleaseTimerRef.current) {
      window.clearTimeout(autoFollowReleaseTimerRef.current);
      autoFollowReleaseTimerRef.current = null;
    }
    if (autoFollowFrameRef.current) {
      window.cancelAnimationFrame(autoFollowFrameRef.current);
      autoFollowFrameRef.current = null;
    }
    setAutoFollowEnabled(true);
    setRuntime(createInitialRuntime());
    setStartInstruction('');
    setStartMessages([]);
    setStartDraft('');
  };

  const handleRunWorkflow = async (instructionOverride = null, messageHistoryOverride = null) => {
    const effectiveInstruction = (instructionOverride ?? startInstruction).trim();
    if (!effectiveInstruction) {
      openStartPanel();
      addToast('请先在右侧对话页输入开始指令', 'error');
      return;
    }
    if (running || isPaused) {
      return;
    }

    terminateRequestedRef.current = false;
    pauseRequestedRef.current = false;
    setIsPaused(false);
    autoFollowViewportRef.current = false;
    if (autoFollowReleaseTimerRef.current) {
      window.clearTimeout(autoFollowReleaseTimerRef.current);
      autoFollowReleaseTimerRef.current = null;
    }
    if (autoFollowFrameRef.current) {
      window.cancelAnimationFrame(autoFollowFrameRef.current);
      autoFollowFrameRef.current = null;
    }
    setAutoFollowEnabled(true);
    terminateControllerRef.current = new AbortController();
    currentRunningNodeRef.current = null;
    nodeStartTimesRef.current = {};
    setRunning(true);
    setRuntime(createInitialRuntime());

    const markNodeSkipped = (nodeId, reason = '分支未命中') => {
      patchRuntime(nodeId, {
        status: 'skipped',
        durationMs: 1,
        expanded: false,
        input: { skipped: true, reason },
        output: { skipped: true, reason },
        error: null,
        agentPrompt: null,
      });
    };

    const markNodesSkipped = (nodeIds, reason) => {
      nodeIds.forEach((nodeId) => markNodeSkipped(nodeId, reason));
    };

    const syncNovelSelection = (novelId, novelObject = null) => {
      if (!novelId) {
        return;
      }
      const normalized = String(novelId);
      setActiveNovelId(normalized);
      if (novelObject) {
        setSelectedNovel(novelObject);
        return;
      }
      const matched = novels.find((item) => String(item.id) === normalized);
      if (matched) {
        setSelectedNovel(matched);
      }
    };

    const runWorldContextNode = async (nodeId, novelId) => runNode(nodeId, { novel_id: novelId }, async () => {
      const [catRes, entryRes, relRes] = await Promise.allSettled([
        api.get(`/worlds/novel/${novelId}/categories`),
        api.get(`/worlds/novel/${novelId}/entries`),
        api.get(`/worlds/novel/${novelId}/relations`),
      ]);
      return {
        world_context: {
          categories: catRes.status === 'fulfilled' ? catRes.value.data : [],
          entries: entryRes.status === 'fulfilled' ? entryRes.value.data : [],
          relations: relRes.status === 'fulfilled' ? relRes.value.data : [],
        },
      };
    });

    const runCharacterContextNode = async (nodeId, novelId) => runNode(nodeId, { novel_id: novelId }, async () => {
      const [charRes, relationRes] = await Promise.allSettled([
        api.get(`/characters/novel/${novelId}`, { params: { limit: 300, skip: 0 } }),
        api.get('/relationships', { params: { novel_id: novelId } }),
      ]);
      const list = charRes.status === 'fulfilled' && Array.isArray(charRes.value.data) ? charRes.value.data : [];
      const relations = relationRes.status === 'fulfilled' && Array.isArray(relationRes.value.data) ? relationRes.value.data : [];
      return {
        character_context: {
          total: list.length,
          relationship_total: relations.length,
          items: list.slice(0, 40).map((item) => ({
            id: item.id,
            name: item.name,
            aliases: item.aliases || [],
            gender: item.gender,
            initial_age: item.initial_age,
            current_age: item.current_age,
            role: item.role,
            faction: item.faction,
            description: item.description,
            avatar: item.avatar,
          })),
          relationships: relations.slice(0, 80),
        },
      };
    });

    const runOutlineContextNode = async (nodeId, novelId, chapterNo, worldContext, characterContext) => runNode(
      nodeId,
      {
        novel_id: novelId,
        chapter: chapterNo,
        world_context: worldContext,
        character_context: characterContext,
      },
      async () => {
        const [masterRes, chapterContextRes] = await Promise.allSettled([
          api.get(`/outlines/master/${novelId}`),
          api.post('/agent/tasks/chapter-pipeline/context', {
            novel_id: novelId,
            chapter_number: chapterNo,
          }),
        ]);

        return {
          outline_context: {
            master_outline: masterRes.status === 'fulfilled' ? masterRes.value.data : null,
            chapter_outline: chapterContextRes.status === 'fulfilled'
              ? (chapterContextRes.value.data?.outline_context?.chapter_outline || null)
              : null,
            writing_context: chapterContextRes.status === 'fulfilled'
              ? (chapterContextRes.value.data?.writing_context || null)
              : null,
          },
        };
      },
    );

    const runWorldNode = async (novelId) => runWorldContextNode('world', novelId);
    const runCharacterNode = async (novelId) => runCharacterContextNode('character', novelId);
    const runOutlineNode = async (novelId, chapterNo, worldContext, characterContext) => runOutlineContextNode(
      'outline_ctx_load',
      novelId,
      chapterNo,
      worldContext,
      characterContext,
    );

    try {
      const effectivePrompt = effectiveInstruction;
      const parsedStart = parseStartInstruction(effectivePrompt);
      const defaultChapterStart = parsedStart.chapterStart;
      const defaultChapterCount = parsedStart.chapterCount;
      const runtimeMessages = Array.isArray(messageHistoryOverride) ? messageHistoryOverride : startMessages;
      const conversationHistory = runtimeMessages.slice(-12).map((item) => `${item.role}: ${item.content}`);
      const buildAgentPromptPayload = (agentName, payload) => formatAgentPromptSections([
        { label: '智能体', value: agentName },
        { label: '调用载荷', value: payload },
      ]);
      const chapterPipelineNodes = [
        'world',
        'character',
        'character_empty_gate',
        'character_basic_info',
        'character_designer',
        'character_full_info',
        'character_optimizer',
        'novel_introducer',
        ...CHAPTER_WORKFLOW_NODE_IDS,
        ...OUTLINE_PIPELINE_NODE_IDS,
      ];

      const startOutput = await runNode('start', {
        user_instruction: effectivePrompt,
      }, async () => ({
        workflow_context: {
          run_at: new Date().toISOString(),
          instruction_source: 'manual',
          user_instruction: effectivePrompt,
          novel_id: activeNovelId,
          chapter_start: defaultChapterStart,
          chapter_count: defaultChapterCount,
        },
      }));

      const intentOutput = await runNode(
        'intent_recognition',
        {
          query: effectivePrompt,
          conversation_history: conversationHistory,
        },
        async () => {
          const intentRes = await api.post('/agent/tasks/intent-recognize', {
            query: effectivePrompt,
            conversation_history: conversationHistory,
          });
          return intentRes.data || {};
        },
      );

      const intentRaw = String(intentOutput?.classification || 'other');
      const intentKey = INTENT_OPTIONS.some((item) => item.key === intentRaw) ? intentRaw : 'other';
      const intentName = INTENT_OPTIONS.find((item) => item.key === intentKey)?.name || '其他意图';
      const validIntentKeys = new Set(INTENT_OPTIONS.map((item) => item.key));
      const dedupeIntents = (items) => Array.from(new Set(items));
      const requestedIntents = Array.isArray(intentOutput?.requested_intents)
        ? intentOutput.requested_intents
          .map((item) => String(item || '').trim())
          .filter((item) => validIntentKeys.has(item))
        : [];
      const executionPlanRaw = Array.isArray(intentOutput?.execution_plan)
        ? intentOutput.execution_plan
          .map((item) => String(item || '').trim())
          .filter((item) => validIntentKeys.has(item))
        : [];
      const normalizedRequestedIntents = dedupeIntents(requestedIntents);
      const executionPlan = dedupeIntents(executionPlanRaw.length > 0
        ? executionPlanRaw
        : (normalizedRequestedIntents.length > 0 ? normalizedRequestedIntents : [intentKey]));
      const isMultiIntentFlow = normalizedRequestedIntents.length > 1;
      const intentSlots = intentOutput?.slots && typeof intentOutput.slots === 'object' ? intentOutput.slots : {};
      const chapterStartNum = Math.max(
        1,
        Number(intentSlots.chapter_start || parsedStart.chapterStart || 1),
      );
      const chapterCountNum = Math.max(
        1,
        Number(intentSlots.chapter_count || parsedStart.chapterCount || 1),
      );
      const rawSlotNovelId = normalizeNovelId(intentSlots.novel_id);
      let effectiveNovelId = resolveRunnableNovelId(rawSlotNovelId || activeNovelId || selectedNovel?.id || '');
      const executeNovelInitBranch = async () => {
        const fallbackTitle = extractNovelTitle(effectivePrompt);
        const baseInitSlots = normalizeNovelInitSlots({
          ...intentSlots,
          novel_title: intentSlots.novel_title || fallbackTitle || '',
        });

        const initInfoCheckOutput = await runNode('init_info_check', {
          query: effectivePrompt,
          intent_slots: baseInitSlots,
          conversation_history: conversationHistory,
        }, async () => {
          const checkRes = await api.post('/agent/tasks/novel-init-completeness', {
            query: effectivePrompt,
            slots: baseInitSlots,
            conversation_history: conversationHistory,
          });
          const payload = checkRes.data || {};
          return {
            is_enough: Boolean(payload?.is_enough),
            normalized_slots: normalizeNovelInitSlots(payload?.normalized_slots || baseInitSlots),
            required_fields: Array.isArray(payload?.required_fields) ? payload.required_fields : [],
            missing_keys: Array.isArray(payload?.missing_keys) ? payload.missing_keys : [],
            reasoning: payload?.reasoning || '',
            matched_branch: payload?.is_enough ? 'if' : 'else',
          };
        });

        await runNode('init_route_gate', {
          is_enough: initInfoCheckOutput?.is_enough,
          required_fields: initInfoCheckOutput?.required_fields || [],
        }, async () => ({
          is_ready: Boolean(initInfoCheckOutput?.is_enough),
          required_fields: initInfoCheckOutput?.required_fields || [],
          matched_branch: initInfoCheckOutput?.is_enough ? 'if' : 'else',
        }));

        let finalInitSlots = normalizeNovelInitSlots(initInfoCheckOutput?.normalized_slots || baseInitSlots);
        let userAbandonedCollect = false;

        if (initInfoCheckOutput?.is_enough) {
          markNodeSkipped('collect_info', '信息已完整，无需收集');
          markNodeSkipped('init_collect_submit_gate', '未进入信息收集分支');
          markNodeSkipped('init_autofill', '信息已完整，无需补全');
        } else {
          const collectInfoOutput = await runNode('collect_info', {
            required_fields: initInfoCheckOutput?.required_fields || [],
            question_text: '请你完成下面表单的填写',
            intent_slots: finalInitSlots,
          }, async () => {
            const collected = await requestInfoCollection({
              questionText: '请你完成下面表单的填写',
              fields: initInfoCheckOutput?.required_fields || [],
            });
            const userAbandoned = Boolean(collected?.user_abandoned);
            const mergedSlots = userAbandoned
              ? finalInitSlots
              : normalizeNovelInitSlots({
                ...finalInitSlots,
                ...(collected?.slot_result || {}),
              });
            return {
              USER_RESPONSE: collected?.user_response || '',
              SLOT_RESULT: mergedSlots,
              USER_ABANDONED: userAbandoned,
            };
          });

          userAbandonedCollect = Boolean(collectInfoOutput?.USER_ABANDONED);
          finalInitSlots = normalizeNovelInitSlots(collectInfoOutput?.SLOT_RESULT || finalInitSlots);

          const collectGateOutput = await runNode('init_collect_submit_gate', {
            user_abandoned: userAbandonedCollect,
          }, async () => ({
            is_submitted: !userAbandonedCollect,
            user_abandoned: userAbandonedCollect,
            matched_branch: userAbandonedCollect ? 'else' : 'if',
          }));

          if (collectGateOutput?.is_submitted) {
            markNodeSkipped('init_autofill', '用户已提交补充信息');
          } else {
            appendAssistantMessage('你已放弃填写信息收集表单，系统将自动补全后继续初始化。');
            const autoFillOutput = await runNode('init_autofill', {
              query: effectivePrompt,
              required_fields: initInfoCheckOutput?.required_fields || [],
              intent_slots: finalInitSlots,
              conversation_history: conversationHistory,
            }, async () => {
              const autoFillRes = await api.post('/agent/tasks/novel-init-autofill', {
                query: effectivePrompt,
                slots: finalInitSlots,
                required_fields: initInfoCheckOutput?.required_fields || [],
                conversation_history: conversationHistory,
              });
              const payload = autoFillRes.data || {};
              return {
                slot_result: normalizeNovelInitSlots(payload?.normalized_slots || finalInitSlots),
                filled_keys: Array.isArray(payload?.filled_keys) ? payload.filled_keys : [],
                reasoning: payload?.reasoning || '',
              };
            });
            finalInitSlots = normalizeNovelInitSlots(autoFillOutput?.slot_result || finalInitSlots);
          }
        }

        const novelInitAgentPayload = {
          query: effectivePrompt,
          slots: finalInitSlots,
          conversation_history: conversationHistory,
          generate_cover: true,
        };
        const novelInitOutput = await runNode('novel_init', {
          query: effectivePrompt,
          intent_slots: finalInitSlots,
          user_abandoned: userAbandonedCollect,
        }, async () => {
          const initRes = await api.post('/agent/tasks/novel-init-execute', novelInitAgentPayload);
          const payload = initRes.data || {};
          return {
            ...(payload || {}),
            novel_init_result: {
              ...(payload?.novel_init_result || {}),
              collect_info: {
                user_abandoned: userAbandonedCollect,
              },
            },
          };
        }, {
          agentPrompt: buildAgentPromptPayload('小说初始化智能体', novelInitAgentPayload),
        });

        const createdNovelId = normalizeNovelId(novelInitOutput?.novel_init_result?.novel_id);
        if (createdNovelId) {
          syncNovelSelection(createdNovelId, novelInitOutput?.novel_init_result?.created_novel || null);
        }
        if (typeof fetchNovels === 'function') {
          await fetchNovels();
        }
        return {
          novel_id: createdNovelId,
          init_result: novelInitOutput?.novel_init_result || null,
        };
      };

      const executeWorldBranch = async (novelId) => {
        const worldOutput = await runWorldNode(novelId);
        const worldEntryCount = Number(worldOutput?.world_context?.entries?.length || 0);
        const worldGateOutput = await runNode('world_empty_gate', {
          world_context: worldOutput.world_context,
        }, async () => ({
          is_empty: worldEntryCount === 0,
          entry_count: worldEntryCount,
          matched_branch: worldEntryCount === 0 ? 'if' : 'else',
        }));

        let worldResult = worldOutput.world_context;
        const worldMode = worldGateOutput?.is_empty ? 'create' : 'optimize';
        let worldSummary = '';

        if (worldGateOutput?.is_empty) {
          markNodeSkipped('world_info_fetch', '世界观为空，进入新建设计分支');
          markNodeSkipped('world_optimizer', '世界观为空，未进入优化分支');

          const novelBasicInfoOutput = await runNode('novel_basic_info', {
            novel_id: novelId,
          }, async () => {
            const novelRes = await api.get(`/novels/${novelId}`);
            return {
              novel_basic_info: novelRes.data || {},
            };
          });

          const worldDesignerOutput = await runNode('world_designer', {
            novel_basic_info: novelBasicInfoOutput.novel_basic_info,
            query: effectivePrompt,
          }, async () => {
            return streamWorldAgentExecution({
              mode: 'design',
              novelId,
              query: effectivePrompt,
              conversationHistory,
            });
          }, {
            agentPrompt: buildAgentPromptPayload('世界观设计师智能体', {
              novel_id: novelId,
              query: effectivePrompt,
              conversation_history: conversationHistory || [],
            }),
          });

          worldResult = worldDesignerOutput?.world_result || worldOutput.world_context;
          worldSummary = worldDesignerOutput?.summary || '';
        } else {
          markNodeSkipped('novel_basic_info', '世界观非空，进入优化分支');
          markNodeSkipped('world_designer', '世界观非空，未进入新建设计分支');

          const worldInfoOutput = await runNode('world_info_fetch', {
            novel_id: novelId,
            world_context: worldOutput.world_context,
          }, async () => {
            const novelRes = await api.get(`/novels/${novelId}`);
            return {
              world_operate_context: {
                novel_basic_info: novelRes.data || {},
                world_context: worldOutput.world_context,
              },
            };
          });

          const worldOptimizerOutput = await runNode('world_optimizer', {
            world_operate_context: worldInfoOutput.world_operate_context,
            query: effectivePrompt,
          }, async () => {
            return streamWorldAgentExecution({
              mode: 'optimize',
              novelId,
              query: effectivePrompt,
              conversationHistory,
            });
          }, {
            agentPrompt: buildAgentPromptPayload('世界观优化专家智能体', {
              novel_id: novelId,
              query: effectivePrompt,
              conversation_history: conversationHistory || [],
            }),
          });

          worldResult = worldOptimizerOutput?.world_result || worldOutput.world_context;
          worldSummary = worldOptimizerOutput?.summary || '';
        }

        return {
          world_result: worldResult,
          world_mode: worldMode,
          world_summary: worldSummary,
        };
      };

      const executeCharacterBranch = async (novelId) => {
        const characterOutput = await runCharacterNode(novelId);
        const characterCount = Number(characterOutput?.character_context?.total || 0);
        const characterGateOutput = await runNode('character_empty_gate', {
          character_context: characterOutput.character_context,
        }, async () => ({
          is_empty: characterCount === 0,
          character_count: characterCount,
          matched_branch: characterCount === 0 ? 'if' : 'else',
        }));

        let characterResult = characterOutput.character_context;
        const characterMode = characterGateOutput?.is_empty ? 'create' : 'optimize';
        let characterSummary = '';

        if (characterGateOutput?.is_empty) {
          markNodeSkipped('character_full_info', '角色为空，进入新建分支');
          markNodeSkipped('character_optimizer', '角色为空，未进入优化分支');

          const characterBasicOutput = await runNode('character_basic_info', {
            novel_id: novelId,
          }, async () => {
            const [novelRes, catRes, entryRes, relRes] = await Promise.allSettled([
              api.get(`/novels/${novelId}`),
              api.get(`/worlds/novel/${novelId}/categories`),
              api.get(`/worlds/novel/${novelId}/entries`),
              api.get(`/worlds/novel/${novelId}/relations`),
            ]);
            return {
              character_basic_info: {
                novel_basic_info: novelRes.status === 'fulfilled' ? novelRes.value.data : {},
                world_context: {
                  categories: catRes.status === 'fulfilled' ? catRes.value.data : [],
                  entries: entryRes.status === 'fulfilled' ? entryRes.value.data : [],
                  relations: relRes.status === 'fulfilled' ? relRes.value.data : [],
                },
              },
            };
          });

          const characterDesignerOutput = await runNode('character_designer', {
            character_basic_info: characterBasicOutput.character_basic_info,
            query: effectivePrompt,
          }, async () => {
            return streamCharacterAgentExecution({
              mode: 'design',
              novelId,
              query: effectivePrompt,
              conversationHistory,
            });
          }, {
            agentPrompt: buildAgentPromptPayload('角色设计师智能体', {
              novel_id: novelId,
              query: effectivePrompt,
              conversation_history: conversationHistory || [],
            }),
          });

          characterResult = characterDesignerOutput?.character_result || characterOutput.character_context;
          characterSummary = characterDesignerOutput?.summary || '';
        } else {
          markNodeSkipped('character_basic_info', '角色非空，进入优化分支');
          markNodeSkipped('character_designer', '角色非空，未进入新建设计分支');

          const characterFullInfoOutput = await runNode('character_full_info', {
            novel_id: novelId,
            character_context: characterOutput.character_context,
          }, async () => {
            const [novelRes, catRes, entryRes, worldRelRes, charRes, relationRes] = await Promise.allSettled([
              api.get(`/novels/${novelId}`),
              api.get(`/worlds/novel/${novelId}/categories`),
              api.get(`/worlds/novel/${novelId}/entries`),
              api.get(`/worlds/novel/${novelId}/relations`),
              api.get(`/characters/novel/${novelId}`, { params: { limit: 300, skip: 0 } }),
              api.get('/relationships', { params: { novel_id: novelId } }),
            ]);
            const chars = charRes.status === 'fulfilled' && Array.isArray(charRes.value.data) ? charRes.value.data : [];
            const relations = relationRes.status === 'fulfilled' && Array.isArray(relationRes.value.data) ? relationRes.value.data : [];
            return {
              character_operate_context: {
                novel_basic_info: novelRes.status === 'fulfilled' ? novelRes.value.data : {},
                world_context: {
                  categories: catRes.status === 'fulfilled' ? catRes.value.data : [],
                  entries: entryRes.status === 'fulfilled' ? entryRes.value.data : [],
                  relations: worldRelRes.status === 'fulfilled' ? worldRelRes.value.data : [],
                },
                character_context: {
                  total: chars.length,
                  relationship_total: relations.length,
                  items: chars.slice(0, 40),
                  relationships: relations.slice(0, 80),
                },
              },
            };
          });

          const characterOptimizerOutput = await runNode('character_optimizer', {
            character_operate_context: characterFullInfoOutput.character_operate_context,
            query: effectivePrompt,
          }, async () => {
            return streamCharacterAgentExecution({
              mode: 'optimize',
              novelId,
              query: effectivePrompt,
              conversationHistory,
            });
          }, {
            agentPrompt: buildAgentPromptPayload('角色优化专家智能体', {
              novel_id: novelId,
              query: effectivePrompt,
              conversation_history: conversationHistory || [],
            }),
          });

          characterResult = characterOptimizerOutput?.character_result || characterOutput.character_context;
          characterSummary = characterOptimizerOutput?.summary || '';
        }

        return {
          character_result: characterResult,
          character_mode: characterMode,
          character_summary: characterSummary,
        };
      };

      const executeOutlineBranch = async (novelId) => {
        const runnableNovelId = resolveRunnableNovelId(novelId);
        if (!runnableNovelId) {
          throw new Error('未找到可执行的大纲小说，请先在左侧选择小说。');
        }
        const masterCreateNodeIds = [
          'outline_info_pack',
          'outline_master_designer',
          'outline_master_format_check',
          'outline_master_info_handler',
        ];
        const volumeCreateNodeIds = [
          'outline_volume_ready_check',
          'outline_volume_info_pack',
          'outline_volume_designer',
          'outline_volume_format_check',
          'outline_volume_info_handler',
        ];
        const chapterCreateNodeIds = [
          'outline_info_pack',
          'outline_master_designer',
          'outline_volume_designer',
          'outline_chapter_ready_check',
          'outline_chapter_info_pack',
          'outline_loop_source',
          'outline_loop',
        ];
        const optimizeNodeIds = [
          'outline_opt_ready_check',
          'outline_full_load',
          'outline_modify_intent',
          'outline_master_modify',
          'outline_global_impact',
          'outline_volume_batch_update',
          'outline_volume_modify',
          'outline_volume_impact',
          'outline_volume_cross_gate',
          'outline_adjacent_sync',
          'outline_volume_write',
          'outline_chapter_direct_modify',
          'outline_neighbor_check',
          'outline_chapter_write',
          'outline_clarify',
          'outline_affected_locator',
          'outline_affected_gate',
          'outline_cascade_update',
          'outline_cascade_check',
          'outline_opt_finalize',
        ];

        const markUnusedOutlineNodes = (usedIds, reason) => {
          const usedSet = new Set(['outline_ctx_load', 'outline_ctx_gate', ...usedIds]);
          OUTLINE_PIPELINE_NODE_IDS.forEach((nodeId) => {
            if (!usedSet.has(nodeId)) {
              markNodeSkipped(nodeId, reason);
            }
          });
        };

        const runOutlineNodeFromBackend = async (nodeId, nodeState) => {
          if (!nodeState || nodeState.status === 'skipped') {
            markNodeSkipped(nodeId, nodeState?.reason || '该节点在本次路径未执行');
            return nodeState?.output || {};
          }
          const inputPayload = nodeState?.input && typeof nodeState.input === 'object' ? nodeState.input : {};
          const outputPayload = nodeState?.output && typeof nodeState.output === 'object' ? nodeState.output : {};
          let agentPrompt = resolveAgentPromptFromRuntime({
            inputPayload,
            outputPayload,
            explicitPrompt: nodeState?.agent_prompt,
          });
          const nodeDef = NODE_DEFS.find((item) => item.id === nodeId);
          if (!agentPrompt && isAgentTypeNode(nodeDef)) {
            agentPrompt = formatAgentPromptSections([
              { label: '输入载荷', value: inputPayload },
              { label: '输出载荷', value: outputPayload },
            ]);
          }
          return runNode(nodeId, inputPayload, async () => outputPayload, { agentPrompt });
        };

        const loadWorldContextSnapshot = async (targetNovelId) => {
          const [catRes, entryRes, relRes] = await Promise.allSettled([
            api.get(`/worlds/novel/${targetNovelId}/categories`),
            api.get(`/worlds/novel/${targetNovelId}/entries`),
            api.get(`/worlds/novel/${targetNovelId}/relations`),
          ]);
          return {
            categories: catRes.status === 'fulfilled' ? catRes.value.data : [],
            entries: entryRes.status === 'fulfilled' ? entryRes.value.data : [],
            relations: relRes.status === 'fulfilled' ? relRes.value.data : [],
          };
        };

        const loadCharacterContextSnapshot = async (targetNovelId) => {
          const [charRes, relationRes] = await Promise.allSettled([
            api.get(`/characters/novel/${targetNovelId}`, { params: { limit: 300, skip: 0 } }),
            api.get('/relationships', { params: { novel_id: targetNovelId } }),
          ]);
          const list = charRes.status === 'fulfilled' && Array.isArray(charRes.value.data) ? charRes.value.data : [];
          const relations = relationRes.status === 'fulfilled' && Array.isArray(relationRes.value.data) ? relationRes.value.data : [];
          return {
            total: list.length,
            relationship_total: relations.length,
            items: list.slice(0, 40).map((item) => ({
              id: item.id,
              name: item.name,
              role: item.role,
              faction: item.faction,
              description: item.description,
            })),
            relationships: relations.slice(0, 80),
          };
        };

        const outlineContextOutput = await runNode('outline_ctx_load', {
          novel_id: runnableNovelId,
        }, async () => {
          const contextRes = await api.post('/agent/tasks/outline-pipeline/context', {
            novel_id: runnableNovelId,
          });
          return contextRes.data || {};
        });

        const outlineContextAll = outlineContextOutput?.outline_context_all || {};
        const recognizedOutlineIntent = await runNode('outline_ctx_gate', {
          outline_context_all: outlineContextAll,
          query: effectivePrompt,
        }, async () => recognizeOutlinePipelineIntent(effectivePrompt, outlineContextAll));

        const outlineBranch = String(recognizedOutlineIntent?.classification || 'optimize').trim() || 'optimize';
        const outlineMaster = pickFirstObject(outlineContextAll?.master_outline);
        const outlineVolumes = pickFirstArray(outlineContextAll?.volume_outlines);

        if (outlineBranch === 'create_master') {
          markUnusedOutlineNodes(masterCreateNodeIds, '当前执行小说总纲创建分支');
          if (outlineContextAll?.master_count > 0) {
            markNodeSkipped('outline_info_pack', '当前已存在小说总纲，未进入总纲创建流程');
            markNodeSkipped('outline_master_designer', '当前已存在小说总纲，未进入总纲创建流程');
            markNodeSkipped('outline_master_format_check', '当前已存在小说总纲，未进入总纲创建流程');
            markNodeSkipped('outline_master_info_handler', '当前已存在小说总纲，未进入总纲创建流程');
            return {
              status: 'blocked',
              branch: 'create_master',
              mode: 'blocked',
              route_level: 'create_master',
              blocking_message: '当前已存在小说总纲。如需调整现有内容，请改用“优化大纲”分支。',
              outline_result: {},
              outline_loop: null,
            };
          }

          const masterInfoPackOutput = await runNode('outline_info_pack', {
            novel_id: runnableNovelId,
            query: effectivePrompt,
          }, async () => {
            const [novelRes, worldContext, characterContext] = await Promise.all([
              api.get(`/novels/${runnableNovelId}`),
              loadWorldContextSnapshot(runnableNovelId),
              loadCharacterContextSnapshot(runnableNovelId),
            ]);
            const novelInfo = novelRes.data || {};
            return {
              genre: extractGenreText(novelInfo),
              total_word_count: extractTotalWordCountText(novelInfo),
              synopsis: extractSynopsisText(novelInfo),
              character_profiles: formatCharacterProfilesText(characterContext),
              worldview: formatWorldviewText(worldContext),
            };
          });

          const masterPrompt = renderMasterOutlineAgentPrompt(masterInfoPackOutput);
          const masterDesignerOutput = await runNode('outline_master_designer', {
            genre: String(masterInfoPackOutput?.genre || ''),
            total_word_count: String(masterInfoPackOutput?.total_word_count || ''),
            synopsis: String(masterInfoPackOutput?.synopsis || ''),
            character_profiles: String(masterInfoPackOutput?.character_profiles || ''),
            worldview: String(masterInfoPackOutput?.worldview || ''),
            query: effectivePrompt,
          }, async () => {
            const masterRes = await api.post(`/outlines/master/${runnableNovelId}/generate`, {
              additional_context: masterPrompt,
            });
            return {
              master_outline: masterRes.data || {},
              master_outline_document: masterRes.data?.master_outline_document || null,
            };
          }, {
            agentPrompt: buildAgentPromptPayload('总纲设计师智能体', {
              prompt: masterPrompt,
            }),
          });

          let currentMasterDocument = pickFirstObject(
            masterDesignerOutput?.master_outline_document,
            masterDesignerOutput?.master_outline,
          );
          let lastValidation = null;

          for (let attempt = 1; attempt <= MASTER_OUTLINE_MAX_REPAIR_ROUNDS; attempt += 1) {
            // eslint-disable-next-line no-await-in-loop
            const validationOutput = await runNode('outline_master_format_check', {
              attempt,
              max_attempts: MASTER_OUTLINE_MAX_REPAIR_ROUNDS,
              master_outline_document: currentMasterDocument,
              genre: masterInfoPackOutput?.genre,
              total_word_count: masterInfoPackOutput?.total_word_count,
              synopsis: masterInfoPackOutput?.synopsis,
              character_profiles: masterInfoPackOutput?.character_profiles,
              worldview: masterInfoPackOutput?.worldview,
            }, async () => {
              const result = validateMasterOutlineDocument(currentMasterDocument, masterInfoPackOutput);
              return {
                is_valid: Boolean(result?.is_valid),
                matched_branch: result?.is_valid ? 'if' : 'else',
                issues: result?.issues || [],
                normalized_document: result?.normalized_document || null,
              };
            });

            lastValidation = validationOutput;
            if (validationOutput?.is_valid) {
              break;
            }

            if (attempt >= MASTER_OUTLINE_MAX_REPAIR_ROUNDS) {
              break;
            }

            // eslint-disable-next-line no-await-in-loop
            const processOutput = await runNode('outline_master_info_handler', {
              attempt,
              issues: validationOutput?.issues || [],
              master_outline_document: currentMasterDocument,
            }, async () => repairMasterOutlineDocument(
              currentMasterDocument,
              masterInfoPackOutput,
              validationOutput?.issues || [],
            ));

            currentMasterDocument = pickFirstObject(processOutput?.master_outline_document, currentMasterDocument);
          }

          if (!lastValidation?.is_valid) {
            return {
              status: 'blocked',
              branch: 'create_master',
              mode: 'blocked',
              route_level: 'create_master',
              blocking_message: '总纲生成结果未通过格式/完整性校验，已达到最大修正次数，请优化输入信息后重试。',
              outline_result: {},
              outline_loop: null,
            };
          }

          try {
            const updatePayload = buildMasterOutlineUpdatePayload(
              pickFirstObject(lastValidation?.normalized_document, currentMasterDocument),
              masterDesignerOutput?.master_outline || {},
            );
            await api.put(`/outlines/master/${runnableNovelId}`, updatePayload);
          } catch (error) {
            console.warn('Persist normalized master outline document failed:', error);
          }

          return {
            status: 'completed',
            branch: 'create_master',
            mode: 'create',
            route_level: 'create_master',
            outline_result: {
              master_outline: masterDesignerOutput?.master_outline || {},
              master_outline_document: pickFirstObject(lastValidation?.normalized_document, currentMasterDocument),
            },
            outline_loop: null,
            finalize: null,
          };
        }

        if (outlineBranch === 'create_volume') {
          markUnusedOutlineNodes(volumeCreateNodeIds, '当前执行分卷大纲创建分支');

          const worldContext = await loadWorldContextSnapshot(runnableNovelId);
          const characterContext = await loadCharacterContextSnapshot(runnableNovelId);
          const missingItems = [];
          const nextSteps = [];

          if (!outlineMaster || Object.keys(outlineMaster).length === 0) {
            missingItems.push('小说总纲');
            nextSteps.push('创建小说总纲');
          }
          if ((outlineContextAll?.volume_count || 0) > 0) {
            markNodeSkipped('outline_volume_ready_check', '当前已存在分卷大纲，未进入分卷创建流程');
            markNodeSkipped('outline_volume_info_pack', '当前已存在分卷大纲，未进入分卷创建流程');
            markNodeSkipped('outline_volume_designer', '当前已存在分卷大纲，未进入分卷创建流程');
            markNodeSkipped('outline_volume_format_check', '当前已存在分卷大纲，未进入分卷创建流程');
            markNodeSkipped('outline_volume_info_handler', '当前已存在分卷大纲，未进入分卷创建流程');
            return {
              status: 'blocked',
              branch: 'create_volume',
              mode: 'blocked',
              route_level: 'create_volume',
              blocking_message: '当前已存在分卷大纲。为了避免重复生成，请改用“优化大纲”分支调整现有分卷内容。',
              outline_result: {},
              outline_loop: null,
            };
          }
          if (pickFirstArray(worldContext?.entries).length === 0) {
            missingItems.push('世界观');
            nextSteps.push('完善世界观');
          }
          if (Number(characterContext?.total || 0) === 0) {
            missingItems.push('角色设定');
            nextSteps.push('完善角色设定');
          }

          const volumeReadyOutput = await runNode('outline_volume_ready_check', {
            outline_context_all: outlineContextAll,
            query: effectivePrompt,
          }, async () => ({
            is_ready: missingItems.length === 0,
            missing_items: missingItems,
            next_steps: nextSteps,
            matched_branch: missingItems.length === 0 ? 'if' : 'else',
          }));

          if (!volumeReadyOutput?.is_ready) {
            markNodeSkipped('outline_volume_info_pack', '分卷创建前置依赖未满足');
            markNodeSkipped('outline_volume_designer', '分卷创建前置依赖未满足');
            markNodeSkipped('outline_volume_format_check', '分卷创建前置依赖未满足');
            markNodeSkipped('outline_volume_info_handler', '分卷创建前置依赖未满足');
            return {
              status: 'blocked',
              branch: 'create_volume',
              mode: 'blocked',
              route_level: 'create_volume',
              blocking_message: buildOutlineBlockingMessage({
                actionLabel: '创建分卷大纲',
                missingItems,
                nextSteps,
              }),
              outline_result: {},
              outline_loop: null,
            };
          }

          const volumeInfoPackOutput = await runNode('outline_volume_info_pack', {
            outline_context_all: outlineContextAll,
            query: effectivePrompt,
          }, async () => {
            const novelRes = await api.get(`/novels/${runnableNovelId}`);
            const novelInfo = novelRes.data || {};
            return {
              genre: extractGenreText(novelInfo),
              total_word_count: extractTotalWordCountText(novelInfo),
              synopsis: extractSynopsisText(novelInfo),
              core_theme: extractCoreThemeText(outlineMaster),
              master_outline: formatMasterOutlineText(outlineMaster),
              character_profiles: formatCharacterProfilesText(characterContext),
              worldview: formatWorldviewText(worldContext),
            };
          });

          const volumePrompt = renderVolumeOutlineAgentPrompt(volumeInfoPackOutput);

          const volumeDesignerOutput = await runNode('outline_volume_designer', {
            genre: String(volumeInfoPackOutput?.genre || ''),
            total_word_count: String(volumeInfoPackOutput?.total_word_count || ''),
            synopsis: String(volumeInfoPackOutput?.synopsis || ''),
            core_theme: String(volumeInfoPackOutput?.core_theme || ''),
            master_outline: String(volumeInfoPackOutput?.master_outline || ''),
            character_profiles: String(volumeInfoPackOutput?.character_profiles || ''),
            worldview: String(volumeInfoPackOutput?.worldview || ''),
            query: effectivePrompt,
          }, async () => {
            const volumeRes = await api.post(`/outlines/volume/${runnableNovelId}/generate`, {
              additional_context: volumePrompt,
            });
            const volumeOutlines = Array.isArray(volumeRes.data) ? volumeRes.data : [];
            const extractedVolumeDocs = volumeOutlines
              .map((item) => pickFirstObject(
                item?.volume_outline_document,
                item?.conflict_progress?.volume_outline_document,
              ))
              .filter((item) => Object.keys(item).length > 0);

            let volumeOutlineDocument = {
                volume_list: volumeOutlines,
                inter_volume_connections: [],
                global_foreshadowing_map: [],
              };
            const structuredDoc = extractedVolumeDocs.find((item) => Array.isArray(item?.volume_list));
            if (structuredDoc) {
              volumeOutlineDocument = structuredDoc;
            } else if (extractedVolumeDocs.length > 0) {
              const mergedVolumeList = extractedVolumeDocs
                .map((item) => pickFirstObject(item?.volume))
                .filter((item) => Object.keys(item).length > 0);
              if (mergedVolumeList.length > 0) {
                volumeOutlineDocument = {
                  volume_list: mergedVolumeList,
                  inter_volume_connections: extractedVolumeDocs.flatMap((item) => pickFirstArray(item?.inter_volume_connections)),
                  global_foreshadowing_map: extractedVolumeDocs.flatMap((item) => pickFirstArray(item?.global_foreshadowing_map)),
                };
              }
            }
            return {
              volume_outlines: volumeOutlines,
              inter_volume_connections: [],
              global_foreshadowing_map: [],
              volume_outline_document: volumeOutlineDocument,
            };
          }, {
            agentPrompt: buildAgentPromptPayload('分卷大纲设计师智能体', {
              prompt: volumePrompt,
            }),
          });

          let currentVolumeDocument = pickFirstObject(
            volumeDesignerOutput?.volume_outline_document,
            {
              volume_list: volumeDesignerOutput?.volume_outlines || [],
              inter_volume_connections: volumeDesignerOutput?.inter_volume_connections || [],
              global_foreshadowing_map: volumeDesignerOutput?.global_foreshadowing_map || [],
            },
          );
          let lastVolumeValidation = null;

          for (let attempt = 1; attempt <= VOLUME_OUTLINE_MAX_REPAIR_ROUNDS; attempt += 1) {
            // eslint-disable-next-line no-await-in-loop
            const validationOutput = await runNode('outline_volume_format_check', {
              attempt,
              max_attempts: VOLUME_OUTLINE_MAX_REPAIR_ROUNDS,
              volume_outline_document: currentVolumeDocument,
              genre: volumeInfoPackOutput?.genre,
              total_word_count: volumeInfoPackOutput?.total_word_count,
              synopsis: volumeInfoPackOutput?.synopsis,
              core_theme: volumeInfoPackOutput?.core_theme,
              master_outline: volumeInfoPackOutput?.master_outline,
              character_profiles: volumeInfoPackOutput?.character_profiles,
              worldview: volumeInfoPackOutput?.worldview,
            }, async () => {
              const result = validateVolumeOutlineDocument(currentVolumeDocument, volumeInfoPackOutput);
              return {
                is_valid: Boolean(result?.is_valid),
                matched_branch: result?.is_valid ? 'if' : 'else',
                issues: result?.issues || [],
                normalized_document: result?.normalized_document || null,
              };
            });

            lastVolumeValidation = validationOutput;
            if (validationOutput?.is_valid) {
              break;
            }

            if (attempt >= VOLUME_OUTLINE_MAX_REPAIR_ROUNDS) {
              break;
            }

            // eslint-disable-next-line no-await-in-loop
            const processOutput = await runNode('outline_volume_info_handler', {
              attempt,
              issues: validationOutput?.issues || [],
              volume_outline_document: currentVolumeDocument,
            }, async () => repairVolumeOutlineDocument(
              currentVolumeDocument,
              volumeInfoPackOutput,
              validationOutput?.issues || [],
            ));

            currentVolumeDocument = pickFirstObject(processOutput?.volume_outline_document, currentVolumeDocument);
          }

          if (!lastVolumeValidation?.is_valid) {
            return {
              status: 'blocked',
              branch: 'create_volume',
              mode: 'blocked',
              route_level: 'create_volume',
              blocking_message: '分卷大纲生成结果未通过格式/完整性校验，已达到最大修正次数，请优化输入信息后重试。',
              outline_result: {},
              outline_loop: null,
            };
          }

          const normalizedVolumeDoc = pickFirstObject(lastVolumeValidation?.normalized_document, currentVolumeDocument);
          const normalizedVolumeResult = buildVolumeOutlinesFromDocument(normalizedVolumeDoc);

          try {
            const normalizedVolumes = pickFirstArray(normalizedVolumeResult?.volume_outlines);
            for (const volumeItem of normalizedVolumes) {
              const payload = {
                volume_number: Math.max(1, normalizePositiveInt(volumeItem?.volume_number) || 1),
                title: String(volumeItem?.title || '').trim() || null,
                theme: String(volumeItem?.theme || '').trim() || null,
                chapter_plans: pickFirstArray(volumeItem?.chapter_plans),
                volume_climax: String(volumeItem?.volume_climax || '').trim() || null,
                word_budget: Math.max(12000, normalizePositiveInt(volumeItem?.word_budget) || 12000),
                volume_id: String(volumeItem?.volume_id || '').trim() || null,
                conflict_progress: pickFirstObject(volumeItem?.conflict_progress),
                character_arc_progress: pickFirstObject(volumeItem?.character_arc_progress),
                volume_outline_document: pickFirstObject(volumeItem?.volume_outline_document),
              };
              // eslint-disable-next-line no-await-in-loop
              await api.put(`/outlines/volume/${runnableNovelId}/${payload.volume_number}`, payload);
            }
          } catch (error) {
            console.warn('Persist normalized volume outline document failed:', error);
          }

          return {
            status: 'completed',
            branch: 'create_volume',
            mode: 'create',
            route_level: 'create_volume',
            outline_result: {
              master_outline: outlineMaster,
              volume_outlines: normalizedVolumeResult?.volume_outlines || [],
              inter_volume_connections: normalizedVolumeResult?.inter_volume_connections || [],
              global_foreshadowing_map: normalizedVolumeResult?.global_foreshadowing_map || [],
              volume_outline_document: normalizedVolumeDoc,
            },
            outline_loop: null,
            finalize: null,
          };
        }

        if (outlineBranch === 'create_chapter') {
          markUnusedOutlineNodes(chapterCreateNodeIds, '当前执行章节细纲创建分支');

          const chapterCreatePayload = await withTerminateGuard(() => streamOutlinePipelineExecution({
            novelId: runnableNovelId,
            query: effectivePrompt,
            conversationHistory,
            routeLevel: 'chapter',
          }));
          const chapterNodeOutputs = chapterCreatePayload?.node_outputs && typeof chapterCreatePayload.node_outputs === 'object'
            ? chapterCreatePayload.node_outputs
            : {};

          for (const nodeId of chapterCreateNodeIds) {
            await waitForResumeOrTerminate();
            // eslint-disable-next-line no-await-in-loop
            await runOutlineNodeFromBackend(nodeId, chapterNodeOutputs[nodeId]);
          }

          const blocked = chapterCreatePayload?.status === 'blocked' || chapterCreatePayload?.mode === 'blocked';
          return {
            status: blocked ? 'blocked' : 'completed',
            branch: 'create_chapter',
            mode: chapterCreatePayload?.mode || (blocked ? 'blocked' : 'create'),
            route_level: chapterCreatePayload?.route_level || 'chapter',
            blocking_message: chapterCreatePayload?.blocking_message || '',
            outline_result: chapterCreatePayload?.outline_result || {},
            outline_loop: chapterCreatePayload?.outline_loop || null,
            finalize: chapterCreatePayload?.version_snapshot || null,
          };
        }

        markUnusedOutlineNodes(optimizeNodeIds, '当前执行大纲优化分支');

        const optimizeMissingItems = [];
        const optimizeNextSteps = [];
        if (!outlineMaster || Object.keys(outlineMaster).length === 0) {
          optimizeMissingItems.push('小说总纲');
          optimizeNextSteps.push('创建小说总纲');
        }
        if ((outlineContextAll?.volume_count || 0) === 0) {
          optimizeMissingItems.push('分卷大纲');
          optimizeNextSteps.push('创建分卷大纲');
        }
        if ((outlineContextAll?.chapter_count || 0) === 0) {
          optimizeMissingItems.push('章节细纲');
          optimizeNextSteps.push('在大纲管理中生成章节细纲');
        }

        const optimizeReadyOutput = await runNode('outline_opt_ready_check', {
          outline_context_all: outlineContextAll,
          query: effectivePrompt,
        }, async () => ({
          is_ready: optimizeMissingItems.length === 0,
          missing_items: optimizeMissingItems,
          next_steps: optimizeNextSteps,
          matched_branch: optimizeMissingItems.length === 0 ? 'if' : 'else',
        }));

        if (!optimizeReadyOutput?.is_ready) {
          optimizeNodeIds
            .filter((nodeId) => nodeId !== 'outline_opt_ready_check')
            .forEach((nodeId) => markNodeSkipped(nodeId, '大纲优化前置完整性未满足'));
          return {
            status: 'blocked',
            branch: 'optimize',
            mode: 'blocked',
            route_level: 'optimize',
            blocking_message: buildOutlineBlockingMessage({
              actionLabel: '执行大纲优化',
              missingItems: optimizeMissingItems,
              nextSteps: optimizeNextSteps,
              note: '优化大纲一体必须建立在小说总纲、分卷大纲、章节细纲均已完成的前提下',
            }),
            outline_result: {},
            outline_loop: null,
          };
        }

        const optimizeRes = await withTerminateGuard(() => api.post('/agent/tasks/outline-pipeline/execute', {
          novel_id: runnableNovelId,
          query: effectivePrompt,
          conversation_history: conversationHistory,
          max_loop: MAX_OUTLINE_LOOP,
        }));
        const optimizePayload = optimizeRes?.data || {};
        const optimizeNodeOutputs = optimizePayload?.node_outputs && typeof optimizePayload.node_outputs === 'object'
          ? optimizePayload.node_outputs
          : {};

        for (const nodeId of optimizeNodeIds.filter((nodeId) => nodeId !== 'outline_opt_ready_check')) {
          await waitForResumeOrTerminate();
          // eslint-disable-next-line no-await-in-loop
          await runOutlineNodeFromBackend(nodeId, optimizeNodeOutputs[nodeId]);
        }

        const clarifyMessage = String(optimizePayload?.clarify_message || '').trim();
        if (clarifyMessage) {
          appendAssistantMessage(clarifyMessage);
        }

        return {
          status: 'completed',
          branch: 'optimize',
          mode: 'optimize',
          route_level: optimizePayload?.route_level || 'unknown',
          outline_result: optimizePayload?.outline_result || {},
          outline_loop: optimizePayload?.outline_loop || null,
          finalize: optimizePayload?.version_snapshot || null,
        };
      };

      const executeChapterBranch = async (novelId) => {
        const worldOutput = await runWorldContextNode('chapter_world_load', novelId);
        const characterOutput = await runCharacterContextNode('chapter_character_load', novelId);
        await runOutlineContextNode(
          'chapter_outline_load',
          novelId,
          chapterStartNum,
          worldOutput.world_context,
          characterOutput.character_context,
        );

        const chapterNumbers = Array.from({ length: chapterCountNum }, (_, index) => chapterStartNum + index).slice(0, MAX_CHAPTER_LOOP);
        const chapterResults = [];

        const runNodeFromBackend = async (nodeId, nodeState) => {
          if (!nodeState || nodeState.status === 'skipped') {
            markNodeSkipped(nodeId, nodeState?.reason || '该节点在本次路径未执行');
            return nodeState?.output || {};
          }
          const inputPayload = nodeState?.input && typeof nodeState.input === 'object' ? nodeState.input : {};
          const outputPayload = nodeState?.output && typeof nodeState.output === 'object' ? nodeState.output : {};
          let agentPrompt = resolveAgentPromptFromRuntime({
            inputPayload,
            outputPayload,
            explicitPrompt: nodeState?.agent_prompt,
          });
          const nodeDef = NODE_DEFS.find((item) => item.id === nodeId);
          if (!agentPrompt && isAgentTypeNode(nodeDef)) {
            agentPrompt = formatAgentPromptSections([
              { label: '输入载荷', value: inputPayload },
              { label: '输出载荷', value: outputPayload },
            ]);
          }
          return runNode(nodeId, inputPayload, async () => outputPayload, { agentPrompt });
        };

        for (const chapterNo of chapterNumbers) {
          await waitForResumeOrTerminate();
          const executeRes = await withTerminateGuard(() => api.post('/agent/tasks/chapter-pipeline/execute', {
            novel_id: novelId,
            query: effectivePrompt,
            chapter_number: chapterNo,
            conversation_history: conversationHistory,
            config: chapterPipelineConfig,
          }));

          const payload = executeRes?.data || {};
          const nodeOutputs = payload?.node_outputs && typeof payload.node_outputs === 'object' ? payload.node_outputs : {};

          for (const nodeId of CHAPTER_PIPELINE_NODE_IDS) {
            await waitForResumeOrTerminate();
            // eslint-disable-next-line no-await-in-loop
            await runNodeFromBackend(nodeId, nodeOutputs[nodeId]);
          }

          chapterResults.push({
            chapter_number: chapterNo,
            ...(payload?.chapter_result || {}),
          });
        }

        return { chapter_results: chapterResults };
      };

      if (isMultiIntentFlow) {
        const requestedSet = new Set(normalizedRequestedIntents);
        const stepResults = {};
        const executedSteps = [];

        appendAssistantMessage(`检测到多意图输入，系统将按依赖顺序执行：${executionPlan.join(' → ')}`);

        for (const stepIntent of executionPlan) {
          if (stepIntent === 'other') {
            const introducerPayload = {
              query: effectivePrompt,
              novel_id: effectiveNovelId || null,
              conversation_history: conversationHistory,
            };
            const introducerOutput = await runNode('novel_introducer', {
              query: effectivePrompt,
              novel_id: effectiveNovelId || null,
              conversation_history: conversationHistory,
            }, async () => streamNovelIntroducerAnswer({
              query: effectivePrompt,
              novelId: effectiveNovelId || null,
              conversationHistory,
            }), {
              agentPrompt: buildAgentPromptPayload('小说介绍家', introducerPayload),
            });
            stepResults[stepIntent] = introducerOutput;
            executedSteps.push(stepIntent);
            continue;
          }

          if (stepIntent === 'novel_init') {
            const isDependencyOnly = !requestedSet.has('novel_init');
            if (isDependencyOnly && effectiveNovelId) {
              stepResults[stepIntent] = {
                skipped: true,
                reason: 'dependency_satisfied_by_existing_novel',
                novel_id: effectiveNovelId,
              };
              appendAssistantMessage('已存在小说上下文，跳过自动补齐的立项步骤。');
              continue;
            }
            const initResult = await executeNovelInitBranch();
            if (initResult?.novel_id) {
              effectiveNovelId = String(initResult.novel_id);
            }
            stepResults[stepIntent] = initResult;
            executedSteps.push(stepIntent);
            appendAssistantMessage(`立项流程完成：${initResult?.init_result?.title || '新小说'}。`);
            continue;
          }

          effectiveNovelId = resolveRunnableNovelId(effectiveNovelId);
          if (!effectiveNovelId) {
            throw new Error('多意图链路缺少 novel_id，无法继续执行后续分支。');
          }
          syncNovelSelection(effectiveNovelId);

          if (stepIntent === 'world_building') {
            const worldResult = await executeWorldBranch(effectiveNovelId);
            stepResults[stepIntent] = worldResult;
            executedSteps.push(stepIntent);
            appendAssistantMessage(`世界观${worldResult.world_mode === 'create' ? '新建' : '优化'}流程已完成。`);
            continue;
          }

          if (stepIntent === 'character_mgmt') {
            const characterResult = await executeCharacterBranch(effectiveNovelId);
            stepResults[stepIntent] = characterResult;
            executedSteps.push(stepIntent);
            appendAssistantMessage(`角色${characterResult.character_mode === 'create' ? '新建' : '优化'}流程已完成。`);
            continue;
          }

          if (stepIntent === 'outline_pipeline') {
            const outlineResult = await executeOutlineBranch(effectiveNovelId);
            stepResults[stepIntent] = outlineResult;
            executedSteps.push(stepIntent);
            appendAssistantMessage(buildOutlineResultMessage(outlineResult));
            if (outlineResult?.status === 'blocked') {
              break;
            }
            continue;
          }

          if (stepIntent === 'chapter_writing') {
            const chapterResult = await executeChapterBranch(effectiveNovelId);
            stepResults[stepIntent] = chapterResult;
            executedSteps.push(stepIntent);
            const chapterList = Array.isArray(chapterResult?.chapter_results) ? chapterResult.chapter_results : [];
            appendAssistantMessage(
              `章节创作流程完成：执行 ${chapterList.length} 章，已完成写入 ${chapterList.filter((item) => item.status === 'completed').length} 章。`,
            );
          }
        }

        await runNode('end', {
          intent: intentKey,
          requested_intents: normalizedRequestedIntents,
          execution_plan: executionPlan,
          step_results: stepResults,
        }, async () => ({
          final_result: {
            intent: intentKey,
            intent_name: intentName,
            requested_intents: normalizedRequestedIntents,
            execution_plan: executionPlan,
            executed_steps: executedSteps,
            novel_id: effectiveNovelId || null,
            step_results: stepResults,
            finished_at: new Date().toISOString(),
          },
        }));

        addToast('多意图流程执行完成', 'success');
        return;
      }

      if (intentKey === 'novel_init') {
        markNodesSkipped(chapterPipelineNodes, '当前执行立项与初始化分支');
        markNodesSkipped(
          ['world_empty_gate', 'novel_basic_info', 'world_designer', 'world_info_fetch', 'world_optimizer'],
          '当前执行立项与初始化分支',
        );
        const fallbackTitle = extractNovelTitle(effectivePrompt);
        const baseInitSlots = normalizeNovelInitSlots({
          ...intentSlots,
          novel_title: intentSlots.novel_title || fallbackTitle || '',
        });

        const initInfoCheckOutput = await runNode('init_info_check', {
          query: effectivePrompt,
          intent_slots: baseInitSlots,
          conversation_history: conversationHistory,
        }, async () => {
          const checkRes = await api.post('/agent/tasks/novel-init-completeness', {
            query: effectivePrompt,
            slots: baseInitSlots,
            conversation_history: conversationHistory,
          });
          const payload = checkRes.data || {};
          return {
            is_enough: Boolean(payload?.is_enough),
            normalized_slots: normalizeNovelInitSlots(payload?.normalized_slots || baseInitSlots),
            required_fields: Array.isArray(payload?.required_fields) ? payload.required_fields : [],
            missing_keys: Array.isArray(payload?.missing_keys) ? payload.missing_keys : [],
            reasoning: payload?.reasoning || '',
            matched_branch: payload?.is_enough ? 'if' : 'else',
          };
        });

        await runNode('init_route_gate', {
          is_enough: initInfoCheckOutput?.is_enough,
          required_fields: initInfoCheckOutput?.required_fields || [],
        }, async () => ({
          is_ready: Boolean(initInfoCheckOutput?.is_enough),
          required_fields: initInfoCheckOutput?.required_fields || [],
          matched_branch: initInfoCheckOutput?.is_enough ? 'if' : 'else',
        }));

        let finalInitSlots = normalizeNovelInitSlots(initInfoCheckOutput?.normalized_slots || baseInitSlots);
        let userAbandonedCollect = false;

        if (initInfoCheckOutput?.is_enough) {
          markNodeSkipped('collect_info', '信息已完整，无需收集');
          markNodeSkipped('init_collect_submit_gate', '未进入信息收集分支');
          markNodeSkipped('init_autofill', '信息已完整，无需补全');
        } else {
          const collectInfoOutput = await runNode('collect_info', {
            required_fields: initInfoCheckOutput?.required_fields || [],
            question_text: '请你完成下面表单的填写',
            intent_slots: finalInitSlots,
          }, async () => {
            const collected = await requestInfoCollection({
              questionText: '请你完成下面表单的填写',
              fields: initInfoCheckOutput?.required_fields || [],
            });
            const userAbandoned = Boolean(collected?.user_abandoned);
            const mergedSlots = userAbandoned
              ? finalInitSlots
              : normalizeNovelInitSlots({
                ...finalInitSlots,
                ...(collected?.slot_result || {}),
              });
            return {
              USER_RESPONSE: collected?.user_response || '',
              SLOT_RESULT: mergedSlots,
              USER_ABANDONED: userAbandoned,
            };
          });

          userAbandonedCollect = Boolean(collectInfoOutput?.USER_ABANDONED);
          finalInitSlots = normalizeNovelInitSlots(collectInfoOutput?.SLOT_RESULT || finalInitSlots);

          const collectGateOutput = await runNode('init_collect_submit_gate', {
            user_abandoned: userAbandonedCollect,
          }, async () => ({
            is_submitted: !userAbandonedCollect,
            user_abandoned: userAbandonedCollect,
            matched_branch: userAbandonedCollect ? 'else' : 'if',
          }));

          if (collectGateOutput?.is_submitted) {
            markNodeSkipped('init_autofill', '用户已提交补充信息');
          } else {
            appendAssistantMessage('你已放弃填写信息收集表单，系统将自动补全后继续初始化。');
            const autoFillOutput = await runNode('init_autofill', {
              query: effectivePrompt,
              required_fields: initInfoCheckOutput?.required_fields || [],
              intent_slots: finalInitSlots,
              conversation_history: conversationHistory,
            }, async () => {
              const autoFillRes = await api.post('/agent/tasks/novel-init-autofill', {
                query: effectivePrompt,
                slots: finalInitSlots,
                required_fields: initInfoCheckOutput?.required_fields || [],
                conversation_history: conversationHistory,
              });
              const payload = autoFillRes.data || {};
              return {
                slot_result: normalizeNovelInitSlots(payload?.normalized_slots || finalInitSlots),
                filled_keys: Array.isArray(payload?.filled_keys) ? payload.filled_keys : [],
                reasoning: payload?.reasoning || '',
              };
            });
            finalInitSlots = normalizeNovelInitSlots(autoFillOutput?.slot_result || finalInitSlots);
          }
        }

        const singleInitAgentPayload = {
          query: effectivePrompt,
          slots: finalInitSlots,
          conversation_history: conversationHistory,
          generate_cover: true,
        };
        const novelInitOutput = await runNode('novel_init', {
          query: effectivePrompt,
          intent_slots: finalInitSlots,
          user_abandoned: userAbandonedCollect,
        }, async () => {
          const initRes = await api.post('/agent/tasks/novel-init-execute', singleInitAgentPayload);
          const payload = initRes.data || {};
          return {
            ...(payload || {}),
            novel_init_result: {
              ...(payload?.novel_init_result || {}),
              collect_info: {
                user_abandoned: userAbandonedCollect,
              },
            },
          };
        }, {
          agentPrompt: buildAgentPromptPayload('小说初始化智能体', singleInitAgentPayload),
        });

        effectiveNovelId = normalizeNovelId(novelInitOutput?.novel_init_result?.novel_id) || effectiveNovelId;
        if (effectiveNovelId) {
          syncNovelSelection(effectiveNovelId, novelInitOutput?.novel_init_result?.created_novel || null);
        }
        if (typeof fetchNovels === 'function') {
          await fetchNovels();
        }

        await runNode('end_init', {
          intent: intentKey,
          novel_init: novelInitOutput?.novel_init_result,
        }, async () => ({
          final_result: {
            intent: intentKey,
            intent_name: intentName,
            novel_id: effectiveNovelId || null,
            init_result: novelInitOutput?.novel_init_result,
            finished_at: new Date().toISOString(),
          },
        }));

        appendAssistantMessage(
          `已完成立项与初始化：${novelInitOutput?.novel_init_result?.title || '新小说'}（ID: ${effectiveNovelId || '未知'}）。`,
        );
        addToast('立项与初始化流程执行完成', 'success');
        return;
      }

      markNodesSkipped(
        ['init_info_check', 'init_route_gate', 'collect_info', 'init_collect_submit_gate', 'init_autofill', 'novel_init'],
        '当前意图不需要立项与初始化链路',
      );
      if (intentKey !== 'world_building') {
        markNodesSkipped(
          ['world_empty_gate', 'novel_basic_info', 'world_designer', 'world_info_fetch', 'world_optimizer'],
          '当前意图不需要世界观构建链路',
        );
      }
      if (intentKey !== 'character_mgmt') {
        markNodesSkipped(
          ['character_empty_gate', 'character_basic_info', 'character_designer', 'character_full_info', 'character_optimizer'],
          '当前意图不需要角色维护链路',
        );
      }
      if (intentKey !== 'outline_pipeline') {
        markNodesSkipped(OUTLINE_PIPELINE_NODE_IDS, '当前意图不需要大纲体系链路');
      }

      if (intentKey === 'other') {
        markNodesSkipped(
          [
            'world',
            'character',
            'character_empty_gate',
            'character_basic_info',
            'character_designer',
            'character_full_info',
            'character_optimizer',
            ...OUTLINE_PIPELINE_NODE_IDS,
            ...CHAPTER_WORKFLOW_NODE_IDS,
          ],
          '当前执行其他意图分支',
        );
        const introducerOutput = await runNode('novel_introducer', {
          query: effectivePrompt,
          novel_id: effectiveNovelId || null,
          conversation_history: conversationHistory,
        }, async () => streamNovelIntroducerAnswer({
          query: effectivePrompt,
          novelId: effectiveNovelId || null,
          conversationHistory,
        }), {
          agentPrompt: buildAgentPromptPayload('小说介绍家', {
            query: effectivePrompt,
            novel_id: effectiveNovelId || null,
            conversation_history: conversationHistory,
          }),
        });

        await runNode('end_other', {
          intent: intentKey,
          query: effectivePrompt,
          introducer: introducerOutput,
        }, async () => ({
          final_result: {
            intent: intentKey,
            intent_name: intentName,
            novel_id: effectiveNovelId || null,
            introducer_result: introducerOutput,
            query: effectivePrompt,
            finished_at: new Date().toISOString(),
          },
        }));
        addToast('已路由到“其他意图”分支', 'success');
        return;
      }
      markNodeSkipped('novel_introducer', '当前意图非其他咨询');

      effectiveNovelId = resolveRunnableNovelId(effectiveNovelId);
      if (!effectiveNovelId) {
        throw new Error('请先选择小说，或在输入中提供可识别的小说上下文。');
      }

      syncNovelSelection(effectiveNovelId);

      if (intentKey === 'character_mgmt') {
        markNodesSkipped(
          [
            'world',
            ...OUTLINE_PIPELINE_NODE_IDS,
            'novel_introducer',
            ...CHAPTER_WORKFLOW_NODE_IDS,
          ],
          '当前执行角色创建与维护分支',
        );

        const characterOutput = await runCharacterNode(effectiveNovelId);
        const characterCount = Number(characterOutput?.character_context?.total || 0);
        const characterGateOutput = await runNode('character_empty_gate', {
          character_context: characterOutput.character_context,
        }, async () => ({
          is_empty: characterCount === 0,
          character_count: characterCount,
          matched_branch: characterCount === 0 ? 'if' : 'else',
        }));

        let characterResult = characterOutput.character_context;
        const characterMode = characterGateOutput?.is_empty ? 'create' : 'optimize';
        let characterSummary = '';

        if (characterGateOutput?.is_empty) {
          markNodeSkipped('character_full_info', '角色为空，进入新建分支');
          markNodeSkipped('character_optimizer', '角色为空，未进入优化分支');

          const characterBasicOutput = await runNode('character_basic_info', {
            novel_id: effectiveNovelId,
          }, async () => {
            const [novelRes, catRes, entryRes, relRes] = await Promise.allSettled([
              api.get(`/novels/${effectiveNovelId}`),
              api.get(`/worlds/novel/${effectiveNovelId}/categories`),
              api.get(`/worlds/novel/${effectiveNovelId}/entries`),
              api.get(`/worlds/novel/${effectiveNovelId}/relations`),
            ]);
            return {
              character_basic_info: {
                novel_basic_info: novelRes.status === 'fulfilled' ? novelRes.value.data : {},
                world_context: {
                  categories: catRes.status === 'fulfilled' ? catRes.value.data : [],
                  entries: entryRes.status === 'fulfilled' ? entryRes.value.data : [],
                  relations: relRes.status === 'fulfilled' ? relRes.value.data : [],
                },
              },
            };
          });

          const characterDesignerOutput = await runNode('character_designer', {
            character_basic_info: characterBasicOutput.character_basic_info,
            query: effectivePrompt,
          }, async () => {
            return streamCharacterAgentExecution({
              mode: 'design',
              novelId: effectiveNovelId,
              query: effectivePrompt,
              conversationHistory,
            });
          }, {
            agentPrompt: buildAgentPromptPayload('角色设计师智能体', {
              novel_id: effectiveNovelId,
              query: effectivePrompt,
              conversation_history: conversationHistory || [],
            }),
          });

          characterResult = characterDesignerOutput?.character_result || characterOutput.character_context;
          characterSummary = characterDesignerOutput?.summary || '';
        } else {
          markNodeSkipped('character_basic_info', '角色非空，进入优化分支');
          markNodeSkipped('character_designer', '角色非空，未进入新建设计分支');

          const characterFullInfoOutput = await runNode('character_full_info', {
            novel_id: effectiveNovelId,
            character_context: characterOutput.character_context,
          }, async () => {
            const [novelRes, catRes, entryRes, worldRelRes, charRes, relationRes] = await Promise.allSettled([
              api.get(`/novels/${effectiveNovelId}`),
              api.get(`/worlds/novel/${effectiveNovelId}/categories`),
              api.get(`/worlds/novel/${effectiveNovelId}/entries`),
              api.get(`/worlds/novel/${effectiveNovelId}/relations`),
              api.get(`/characters/novel/${effectiveNovelId}`, { params: { limit: 300, skip: 0 } }),
              api.get('/relationships', { params: { novel_id: effectiveNovelId } }),
            ]);
            const chars = charRes.status === 'fulfilled' && Array.isArray(charRes.value.data) ? charRes.value.data : [];
            const relations = relationRes.status === 'fulfilled' && Array.isArray(relationRes.value.data) ? relationRes.value.data : [];
            return {
              character_operate_context: {
                novel_basic_info: novelRes.status === 'fulfilled' ? novelRes.value.data : {},
                world_context: {
                  categories: catRes.status === 'fulfilled' ? catRes.value.data : [],
                  entries: entryRes.status === 'fulfilled' ? entryRes.value.data : [],
                  relations: worldRelRes.status === 'fulfilled' ? worldRelRes.value.data : [],
                },
                character_context: {
                  total: chars.length,
                  relationship_total: relations.length,
                  items: chars.slice(0, 40),
                  relationships: relations.slice(0, 80),
                },
              },
            };
          });

          const characterOptimizerOutput = await runNode('character_optimizer', {
            character_operate_context: characterFullInfoOutput.character_operate_context,
            query: effectivePrompt,
          }, async () => {
            return streamCharacterAgentExecution({
              mode: 'optimize',
              novelId: effectiveNovelId,
              query: effectivePrompt,
              conversationHistory,
            });
          }, {
            agentPrompt: buildAgentPromptPayload('角色优化专家智能体', {
              novel_id: effectiveNovelId,
              query: effectivePrompt,
              conversation_history: conversationHistory || [],
            }),
          });

          characterResult = characterOptimizerOutput?.character_result || characterOutput.character_context;
          characterSummary = characterOptimizerOutput?.summary || '';
        }

        await runNode('end_character', {
          intent: intentKey,
          character: characterResult,
          character_mode: characterMode,
        }, async () => ({
          final_result: {
            intent: intentKey,
            intent_name: intentName,
            novel_id: effectiveNovelId,
            character_mode: characterMode,
            character_result: characterResult,
            character_summary: characterSummary,
            finished_at: new Date().toISOString(),
          },
        }));
        appendAssistantMessage(`角色${characterMode === 'create' ? '新建' : '优化'}流程已完成。`);
        addToast('角色创建与维护流程执行完成', 'success');
        return;
      }

      if (intentKey === 'world_building') {
        markNodesSkipped(
          [
            'character',
            ...OUTLINE_PIPELINE_NODE_IDS,
            'novel_introducer',
            ...CHAPTER_WORKFLOW_NODE_IDS,
          ],
          '当前执行世界观构建与维护分支',
        );

        const worldOutput = await runWorldNode(effectiveNovelId);
        const worldEntryCount = Number(worldOutput?.world_context?.entries?.length || 0);
        const worldGateOutput = await runNode('world_empty_gate', {
          world_context: worldOutput.world_context,
        }, async () => ({
          is_empty: worldEntryCount === 0,
          entry_count: worldEntryCount,
          matched_branch: worldEntryCount === 0 ? 'if' : 'else',
        }));

        let worldResult = worldOutput.world_context;
        let worldMode = worldGateOutput?.is_empty ? 'create' : 'optimize';
        let worldSummary = '';

        if (worldGateOutput?.is_empty) {
          markNodeSkipped('world_info_fetch', '世界观为空，进入新建设计分支');
          markNodeSkipped('world_optimizer', '世界观为空，未进入优化分支');

          const novelBasicInfoOutput = await runNode('novel_basic_info', {
            novel_id: effectiveNovelId,
          }, async () => {
            const novelRes = await api.get(`/novels/${effectiveNovelId}`);
            return {
              novel_basic_info: novelRes.data || {},
            };
          });

          const worldDesignerOutput = await runNode('world_designer', {
            novel_basic_info: novelBasicInfoOutput.novel_basic_info,
            query: effectivePrompt,
          }, async () => {
            return streamWorldAgentExecution({
              mode: 'design',
              novelId: effectiveNovelId,
              query: effectivePrompt,
              conversationHistory,
            });
          }, {
            agentPrompt: buildAgentPromptPayload('世界观设计师智能体', {
              novel_id: effectiveNovelId,
              query: effectivePrompt,
              conversation_history: conversationHistory || [],
            }),
          });

          worldResult = worldDesignerOutput?.world_result || worldOutput.world_context;
          worldSummary = worldDesignerOutput?.summary || '';
        } else {
          markNodeSkipped('novel_basic_info', '世界观非空，进入优化分支');
          markNodeSkipped('world_designer', '世界观非空，未进入新建设计分支');

          const worldInfoOutput = await runNode('world_info_fetch', {
            novel_id: effectiveNovelId,
            world_context: worldOutput.world_context,
          }, async () => {
            const novelRes = await api.get(`/novels/${effectiveNovelId}`);
            return {
              world_operate_context: {
                novel_basic_info: novelRes.data || {},
                world_context: worldOutput.world_context,
              },
            };
          });

          const worldOptimizerOutput = await runNode('world_optimizer', {
            world_operate_context: worldInfoOutput.world_operate_context,
            query: effectivePrompt,
          }, async () => {
            return streamWorldAgentExecution({
              mode: 'optimize',
              novelId: effectiveNovelId,
              query: effectivePrompt,
              conversationHistory,
            });
          }, {
            agentPrompt: buildAgentPromptPayload('世界观优化专家智能体', {
              novel_id: effectiveNovelId,
              query: effectivePrompt,
              conversation_history: conversationHistory || [],
            }),
          });

          worldResult = worldOptimizerOutput?.world_result || worldOutput.world_context;
          worldSummary = worldOptimizerOutput?.summary || '';
        }

        await runNode('end_world', {
          intent: intentKey,
          world: worldResult,
          world_mode: worldMode,
        }, async () => ({
          final_result: {
            intent: intentKey,
            intent_name: intentName,
            novel_id: effectiveNovelId,
            world_mode: worldMode,
            world_result: worldResult,
            world_summary: worldSummary,
            finished_at: new Date().toISOString(),
          },
        }));
        appendAssistantMessage(`世界观${worldMode === 'create' ? '新建' : '优化'}流程已完成。`);
        addToast('世界观构建与维护流程执行完成', 'success');
        return;
      }

      if (intentKey === 'outline_pipeline') {
        markNodesSkipped(
          [
            'novel_introducer',
            ...CHAPTER_WORKFLOW_NODE_IDS,
          ],
          '当前执行大纲体系分支',
        );

        const outlineFlowOutput = await executeOutlineBranch(effectiveNovelId);
        const outlineResult = outlineFlowOutput?.outline_result || {};
        const outlineLoopOutput = outlineFlowOutput?.outline_loop || {};

        const outlineEndNodeId = (() => {
          if (outlineFlowOutput?.branch === 'create_master') return 'end_outline_master';
          if (outlineFlowOutput?.branch === 'create_volume') return 'end_outline_volume';
          if (outlineFlowOutput?.branch === 'create_chapter') return 'end_outline_chapter';
          return 'end_outline_opt';
        })();

        await runNode(outlineEndNodeId, {
          intent: intentKey,
          outline: outlineResult,
          outline_loop: outlineLoopOutput,
        }, async () => ({
          final_result: {
            intent: intentKey,
            intent_name: intentName,
            novel_id: effectiveNovelId,
            chapter_start: chapterStartNum,
            chapter_count_requested: chapterCountNum,
            outline_result: outlineResult,
            outline_loop: outlineLoopOutput,
            finished_at: new Date().toISOString(),
          },
        }));
        appendAssistantMessage(buildOutlineResultMessage(outlineFlowOutput));
        addToast(
          outlineFlowOutput?.status === 'blocked' ? '大纲流程因依赖缺失被阻断' : '大纲体系流程执行完成',
          outlineFlowOutput?.status === 'blocked' ? 'error' : 'success',
        );
        return;
      }

      markNodesSkipped(
        ['world', 'character'],
        '当前执行章节创作分支，已改用章节分支专属上下文节点',
      );
      const chapterFlowOutput = await executeChapterBranch(effectiveNovelId);
      const chapterResults = Array.isArray(chapterFlowOutput?.chapter_results) ? chapterFlowOutput.chapter_results : [];
      await runNode('end_chapter', { chapter_results: chapterResults }, async () => ({
        final_result: {
          intent: intentKey,
          intent_name: intentName,
          novel_id: effectiveNovelId,
          chapter_start: chapterStartNum,
          chapter_count_requested: chapterCountNum,
          chapter_count_executed: chapterResults.length,
          chapter_results: chapterResults,
          finished_at: new Date().toISOString(),
        },
      }));

      appendAssistantMessage(
        `章节创作流程完成：执行 ${chapterResults.length} 章，已完成写入 ${chapterResults.filter((item) => item.status === 'completed').length} 章。`,
      );
      addToast('小说工作流执行完成', 'success');
    } catch (error) {
      const errorMessage = getErrorMessage(error);
      if (errorMessage === WORKFLOW_TERMINATED_ERROR) {
        // Termination feedback is handled by the terminate action itself.
      } else {
        appendAssistantMessage(`执行失败：${errorMessage}`);
        addToast(`工作流执行失败：${errorMessage}`, 'error');
      }
    } finally {
      const pendingCollect = pendingCollectRequestRef.current;
      if (pendingCollect?.id) {
        pendingCollectRequestRef.current = null;
        updateCollectFormMessage(pendingCollect.id, {
          status: 'cancelled',
          error: '当前流程已结束，信息收集已取消',
        });
        if (pendingCollect.reject) {
          pendingCollect.reject(new Error(WORKFLOW_TERMINATED_ERROR));
        }
      }
      pauseRequestedRef.current = false;
      terminateRequestedRef.current = false;
      resolvePauseWaiters();
      terminateControllerRef.current = null;
      currentRunningNodeRef.current = null;
      nodeStartTimesRef.current = {};
      setIsPaused(false);
      if (mountedRef.current) {
        setRunning(false);
      }
    }
  };

  return (
    <div className="flex h-full flex-col bg-slate-50">
      <div className="border-b border-slate-200 bg-white px-6 py-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[260px] flex-1">
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">小说</label>
            <select
              value={activeNovelId}
              onChange={(event) => onNovelChange(event.target.value)}
              disabled={running || isPaused}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-700 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            >
              <option value="">请选择小说</option>
              {novels.map((novel) => (
                <option key={novel.id} value={novel.id}>
                  {novel.title}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={openStartPanel}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm text-slate-700 hover:bg-slate-100"
          >
            <MessageSquare className="h-4 w-4" />
            工作流对话
          </button>

          <button
            type="button"
            onClick={handleResumeWorkflow}
            disabled={!running || !isPaused}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Play className="h-4 w-4" />
            开始/继续
          </button>

          <button
            type="button"
            onClick={handlePauseWorkflow}
            disabled={!running || isPaused}
            className="inline-flex items-center gap-2 rounded-lg border border-amber-300 bg-amber-50 px-4 py-2 text-sm text-amber-700 hover:bg-amber-100 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Pause className="h-4 w-4" />
            暂停
          </button>

          <button
            type="button"
            onClick={handleTerminateWorkflow}
            disabled={!running}
            className="inline-flex items-center gap-2 rounded-lg border border-rose-300 bg-rose-50 px-4 py-2 text-sm text-rose-700 hover:bg-rose-100 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Power className="h-4 w-4" />
            终止
          </button>

          <button
            type="button"
            onClick={handleReset}
            disabled={running || isPaused}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm text-slate-700 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RotateCcw className="h-4 w-4" />
            重置
          </button>

          <button
            type="button"
            onClick={handleTidyLayout}
            disabled={running || isPaused}
            title="自动拉开节点距离并重排画布，减少拥挤与重叠"
            className="inline-flex items-center gap-2 rounded-lg border border-sky-300 bg-sky-50 px-4 py-2 text-sm text-sky-700 hover:bg-sky-100 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Wand2 className="h-4 w-4" />
            智能整理（增距）
          </button>

          {(running || isPaused) && (
            <div
              className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium ${
                autoFollowEnabled
                  ? 'border border-sky-200 bg-sky-50 text-sky-700'
                  : 'border border-slate-300 bg-white text-slate-600'
              }`}
            >
              <Zap className="h-3.5 w-3.5" />
              {autoFollowEnabled ? '画布自动跟随中' : '自动跟随已手动打断'}
            </div>
          )}

          {(running || isPaused) && !autoFollowEnabled && (
            <button
              type="button"
              onClick={handleResumeAutoFollow}
              className="inline-flex items-center gap-2 rounded-lg border border-sky-200 bg-sky-50 px-3 py-2 text-xs font-medium text-sky-700 hover:bg-sky-100"
            >
              <Zap className="h-3.5 w-3.5" />
              恢复跟随
            </button>
          )}
        </div>

        {startInstruction && (
          <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
            <span className="font-semibold text-slate-700">开始指令：</span>
            {trimPreview(startInstruction, 260)}
          </div>
        )}
      </div>

      <div className="flex-1 flex overflow-hidden">
        <aside className={`${nodeLibraryCollapsed ? 'w-[52px]' : 'w-[260px]'} border-r border-slate-200 bg-white flex flex-col transition-all duration-200`}>
          <div className="border-b border-slate-200 px-3 py-3 flex items-center justify-between">
            {!nodeLibraryCollapsed ? (
              <div>
                <h3 className="text-sm font-semibold text-slate-800">节点库</h3>
                <p className="mt-1 text-xs text-slate-500">可复用节点模板</p>
              </div>
            ) : (
              <span className="text-[10px] font-semibold tracking-wide text-slate-400">库</span>
            )}
            <button
              type="button"
              onClick={() => setNodeLibraryCollapsed((prev) => !prev)}
              className="rounded-md border border-slate-200 p-1 text-slate-500 hover:bg-slate-100"
              title={nodeLibraryCollapsed ? '展开节点库' : '收起节点库'}
            >
              {nodeLibraryCollapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
            </button>
          </div>

          {nodeLibraryCollapsed ? (
            <div className="flex-1 flex flex-col items-center justify-start gap-2 pt-4 text-slate-400">
              <Layers className="h-4 w-4" />
              <span className="[writing-mode:vertical-rl] text-[10px] tracking-wide">节点库</span>
            </div>
          ) : (
            <div className="h-full overflow-y-auto p-4 space-y-5">
              {NODE_LIBRARY_SECTIONS.map((section) => (
                <div key={section.title} className="space-y-3">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">{section.title}</p>
                    <p className="mt-1 text-xs text-slate-500">{section.description}</p>
                  </div>
                  <div className="space-y-2">
                    {section.nodes.map((nodeItem) => {
                      const Icon = REUSABLE_NODE_TEMPLATES[nodeItem.key]?.icon || GitBranch;
                      return (
                        <div
                          key={nodeItem.key}
                          className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2"
                        >
                          <div className="flex items-center gap-2">
                            <div className="flex h-7 w-7 items-center justify-center rounded-md bg-white text-slate-600 shadow-sm">
                              <Icon className="h-4 w-4" />
                            </div>
                            <p className="text-sm font-medium text-slate-700">{nodeItem.name}</p>
                          </div>
                          <p className="mt-1 text-xs leading-5 text-slate-500">{nodeItem.description}</p>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          )}
        </aside>

        <div className="flex-1 overflow-hidden">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            onNodesChange={onNodesChange}
            onMoveStart={interruptAutoFollow}
            onNodeDragStart={interruptAutoFollow}
            fitView
            fitViewOptions={{ padding: 0.18 }}
            minZoom={0.25}
            maxZoom={1.6}
            defaultViewport={{ x: 0, y: 0, zoom: 0.42 }}
            snapToGrid
            snapGrid={[WORKFLOW_GRID_SIZE, WORKFLOW_GRID_SIZE]}
            panOnScroll
            panOnDrag
            selectionOnDrag
            proOptions={{ hideAttribution: true }}
          >
            <Background variant="dots" gap={24} size={1} color="#94a3b8" />
            <Controls showInteractive={false} />
          </ReactFlow>
        </div>

        {startPanelOpen && (
          <aside className="w-[420px] border-l border-slate-200 bg-white flex flex-col">
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
              <div className="flex items-center gap-2">
                <button className="rounded border border-slate-200 p-1 text-slate-500 hover:bg-slate-100">
                  <Play className="h-4 w-4" />
                </button>
                <h3 className="text-base font-semibold text-slate-800">Start 节点对话</h3>
              </div>
              <div className="flex items-center gap-2 text-slate-500">
                <Volume2 className="h-4 w-4" />
                <Phone className="h-4 w-4" />
                <Wrench className="h-4 w-4" />
                <button
                  type="button"
                  onClick={() => setStartPanelOpen(false)}
                  className="rounded p-1 hover:bg-slate-100"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-slate-50/60">
              <div className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm">
                <p className="text-xs font-semibold text-slate-700">预制问题</p>
                <p className="mt-1 text-[11px] text-slate-500">点击即可直接提问并触发对应分支</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  {START_PRESET_QUESTIONS.map((item) => (
                    <button
                      key={item.key}
                      type="button"
                      disabled={running || isPaused}
                      onClick={() => handlePresetQuestionClick(item.prompt)}
                      className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
                      title={item.prompt}
                    >
                      {item.label}
                      <span className="ml-1 text-[10px] text-slate-400">#{item.branch}</span>
                    </button>
                  ))}
                </div>
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm">
                <p className="text-xs font-semibold text-slate-700">章节分支配置</p>
                <p className="mt-1 text-[11px] text-slate-500">仅影响“章节创作”链路的后端执行参数</p>
                <div className="mt-3 grid grid-cols-2 gap-2">
                  <label className="col-span-2 flex items-center gap-2 text-xs text-slate-600">
                    <input
                      type="checkbox"
                      checked={Boolean(chapterPipelineConfig.review_enabled)}
                      onChange={(event) =>
                        setChapterPipelineConfig((prev) => ({
                          ...prev,
                          review_enabled: event.target.checked,
                        }))
                      }
                      disabled={running || isPaused}
                    />
                    启用评阅优化节点（节点9）
                  </label>
                  <label className="text-[11px] text-slate-500">
                    评阅阈值
                    <input
                      type="number"
                      min={60}
                      max={100}
                      value={chapterPipelineConfig.review_threshold}
                      onChange={(event) =>
                        setChapterPipelineConfig((prev) => ({
                          ...prev,
                          review_threshold: Math.max(60, Math.min(100, Number(event.target.value || 85))),
                        }))
                      }
                      disabled={running || isPaused}
                      className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-xs text-slate-700"
                    />
                  </label>
                  <label className="text-[11px] text-slate-500">
                    短期记忆章数
                    <input
                      type="number"
                      min={1}
                      max={5}
                      value={chapterPipelineConfig.short_term_window}
                      onChange={(event) =>
                        setChapterPipelineConfig((prev) => ({
                          ...prev,
                          short_term_window: Math.max(1, Math.min(5, Number(event.target.value || 3))),
                        }))
                      }
                      disabled={running || isPaused}
                      className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-xs text-slate-700"
                    />
                  </label>
                  <label className="text-[11px] text-slate-500">
                    中期检索TopK
                    <input
                      type="number"
                      min={2}
                      max={12}
                      value={chapterPipelineConfig.mid_term_top_k}
                      onChange={(event) =>
                        setChapterPipelineConfig((prev) => ({
                          ...prev,
                          mid_term_top_k: Math.max(2, Math.min(12, Number(event.target.value || 5))),
                        }))
                      }
                      disabled={running || isPaused}
                      className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-xs text-slate-700"
                    />
                  </label>
                  <label className="text-[11px] text-slate-500">
                    去AI强度
                    <input
                      type="number"
                      min={0}
                      max={1}
                      step={0.05}
                      value={chapterPipelineConfig.humanize_intensity}
                      onChange={(event) =>
                        setChapterPipelineConfig((prev) => ({
                          ...prev,
                          humanize_intensity: Math.max(0, Math.min(1, Number(event.target.value || 0.45))),
                        }))
                      }
                      disabled={running || isPaused}
                      className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-xs text-slate-700"
                    />
                  </label>
                  <label className="col-span-2 flex items-center gap-2 text-xs text-slate-600">
                    <input
                      type="checkbox"
                      checked={Boolean(chapterPipelineConfig.enable_online_fallback)}
                      onChange={(event) =>
                        setChapterPipelineConfig((prev) => ({
                          ...prev,
                          enable_online_fallback: event.target.checked,
                        }))
                      }
                      disabled={running || isPaused}
                    />
                    技巧/素材库未命中时启用联网补充
                  </label>
                  <label className="col-span-2 text-[11px] text-slate-500">
                    风格ID（可选）
                    <input
                      type="text"
                      value={chapterPipelineConfig.style_id}
                      onChange={(event) =>
                        setChapterPipelineConfig((prev) => ({
                          ...prev,
                          style_id: event.target.value,
                        }))
                      }
                      disabled={running || isPaused}
                      placeholder="留空则自动选择最新风格"
                      className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-xs text-slate-700"
                    />
                  </label>
                </div>
              </div>

              {startMessages.length === 0 && (
                <div className="h-full flex flex-col items-center justify-center text-slate-400">
                  <div className="h-20 w-20 rounded-xl bg-slate-200/70 mb-4" />
                  <p className="text-lg font-medium text-slate-600">工作流对话入口</p>
                  <p className="text-xs mt-2">发送后会自动从 Start 节点执行，例如：从第3章开始创作2章，重点写冲突与反转</p>
                </div>
              )}

              {startMessages.map((message, index) => {
                if (message.messageType === 'collect_form') {
                  const isPending = message.status === 'pending';
                  const statusText = isPending
                    ? '待填写'
                    : (message.status === 'submitted'
                      ? '已提交'
                      : (message.status === 'abandoned'
                        ? '已放弃'
                        : (message.status === 'terminated' ? '已终止' : '已取消')));
                  const statusClass = isPending
                    ? 'bg-amber-100 text-amber-700'
                    : (message.status === 'submitted' ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-200 text-slate-600');
                  return (
                    <div key={message.id || `collect-${index}`} className="flex justify-start">
                      <div className="w-[92%] rounded-2xl border border-slate-200 bg-white p-3 shadow-sm">
                        <div className="mb-2 flex items-center justify-between">
                          <p className="text-sm font-medium text-slate-700">{message.question || '请填写表单'}</p>
                          <span className={`rounded px-2 py-0.5 text-xs ${statusClass}`}>
                            {statusText}
                          </span>
                        </div>
                        <div className="space-y-2">
                          {(message.fields || []).map((field) => (
                            <div key={`${message.id}-${field.key}`} className="space-y-1">
                              <label className="block text-xs text-slate-500">
                                {field.label}
                                {field.required ? <span className="ml-1 text-rose-500">*</span> : null}
                              </label>
                              <input
                                type={field.type === 'number' ? 'number' : 'text'}
                                value={field.value ?? ''}
                                disabled={!isPending}
                                placeholder={field.placeholder || '请输入'}
                                onChange={(event) => updateCollectFieldValue(message.id, field.key, event.target.value)}
                                className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-sm text-slate-700 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100 disabled:cursor-not-allowed disabled:bg-slate-100"
                              />
                              {message.fieldErrors?.[field.key] ? (
                                <p className="text-xs text-rose-600">{message.fieldErrors[field.key]}</p>
                              ) : null}
                            </div>
                          ))}
                        </div>
                        {message.error ? (
                          <p className="mt-2 text-xs text-rose-600">{message.error}</p>
                        ) : null}
                        {isPending ? (
                          <div className="mt-3 flex justify-end gap-2">
                            <button
                              type="button"
                              onClick={() => abandonCollectForm(message.id)}
                              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100"
                            >
                              放弃提交
                            </button>
                            <button
                              type="button"
                              onClick={() => submitCollectForm(message.id)}
                              className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
                            >
                              提交表单
                            </button>
                          </div>
                        ) : null}
                      </div>
                    </div>
                  );
                }

                return (
                  <div
                    key={message.id || `${message.role}-${index}`}
                    className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    <div
                      className={`max-w-[88%] rounded-2xl px-3 py-2 text-sm whitespace-pre-wrap ${
                        message.role === 'user'
                          ? 'bg-blue-600 text-white'
                          : 'bg-white border border-slate-200 text-slate-700'
                      }`}
                    >
                      {message.content}
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="border-t border-slate-200 p-4 bg-white">
              <textarea
                value={startDraft}
                onChange={(event) => setStartDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey) {
                    event.preventDefault();
                    submitStartDraft();
                  }
                }}
                disabled={running || isPaused}
                placeholder={running || isPaused ? '工作流执行中/暂停中，请先继续或终止...' : '发送消息，可通过 shift + enter 换行'}
                className="w-full min-h-[96px] rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-700 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />
              <div className="mt-3 flex items-center justify-between">
                <button className="inline-flex items-center gap-1 rounded-full border border-slate-300 px-3 py-1.5 text-xs text-slate-600 hover:bg-slate-100">
                  <Upload className="h-3.5 w-3.5" />
                  上传文件
                </button>
                <button
                  type="button"
                  onClick={submitStartDraft}
                  disabled={running || isPaused}
                  className="inline-flex items-center justify-center rounded-full bg-blue-600 p-2 text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  <SendHorizontal className="h-4 w-4" />
                </button>
              </div>
              <p className="mt-2 text-[10px] text-center text-slate-400">内容由 AI 生成，仅供参考，请谨慎验证关键信息。</p>
            </div>
          </aside>
        )}
      </div>
    </div>
  );
};

export const NovelWorkflowView = (props) => (
  <ReactFlowProvider>
    <WorkflowCanvas {...props} />
  </ReactFlowProvider>
);
