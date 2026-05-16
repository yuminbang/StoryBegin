import React, { useState, useEffect, useCallback } from 'react';
import {
  ChevronDown, ChevronRight, Plus, Trash2, RefreshCw,
  FileText, Layers, CheckCircle, Loader2, Save, Edit3, X
} from 'lucide-react';
import { outlineApi } from '../lib/api';
import { useToast } from '../components/Toast';
import { ConfirmModal } from '../components/ConfirmModal';

// 大纲层级标签
const LEVEL_LABELS = {
  master: 'L1 总大纲',
  volume: 'L2 分卷大纲',
  chapter: 'L3 章节细纲',
};

// Beat 类型颜色
const BEAT_TYPE_COLORS = {
  Action: 'bg-blue-100 text-blue-800 border-blue-200',
  Reaction: 'bg-purple-100 text-purple-800 border-purple-200',
  Conflict: 'bg-red-100 text-red-800 border-red-200',
  Outcome: 'bg-green-100 text-green-800 border-green-200'
};

// 情绪基调颜色
const MOOD_COLORS = {
  '平静': 'bg-slate-100 text-slate-700',
  '紧张': 'bg-orange-100 text-orange-700',
  '期待': 'bg-cyan-100 text-cyan-700',
  '压抑': 'bg-gray-200 text-gray-700',
  '愤怒': 'bg-red-100 text-red-700',
  '悲伤': 'bg-indigo-100 text-indigo-700',
  '喜悦': 'bg-yellow-100 text-yellow-700',
  '恐惧': 'bg-purple-100 text-purple-700',
  '震惊': 'bg-pink-100 text-pink-700'
};

const toObj = (value) => (value && typeof value === 'object' && !Array.isArray(value) ? value : {});
const toArr = (value) => (Array.isArray(value) ? value : []);

const readMasterDoc = (masterOutline) => {
  const doc = masterOutline?.master_outline_document;
  if (doc && typeof doc === 'object' && !Array.isArray(doc)) {
    return doc;
  }
  return null;
};

const readVolumeDoc = (volume) => {
  const direct = volume?.volume_outline_document;
  if (direct && typeof direct === 'object' && !Array.isArray(direct)) {
    return direct;
  }
  const fromProgress = volume?.conflict_progress?.volume_outline_document;
  if (fromProgress && typeof fromProgress === 'object' && !Array.isArray(fromProgress)) {
    return fromProgress;
  }
  return null;
};

const toPositiveInt = (value, fallback = 0) => {
  const num = Number(value);
  if (!Number.isFinite(num) || num <= 0) {
    return fallback;
  }
  return Math.round(num);
};

const parseLineList = (value) =>
  String(value || '')
    .split('\n')
    .map((item) => item.trim())
    .filter(Boolean);

const stringifyLineList = (value) => toArr(value).map((item) => String(item || '').trim()).filter(Boolean).join('\n');

const createEmptyGrowthArcStage = (stage = 1) => ({
  stage,
  description: '',
  trigger: '',
  internal_change: '',
});
const createEmptyCoreCharacter = () => ({
  name: '',
  role_type: '',
  relationship_to_protagonist: '',
  function_in_story: '',
  arc_summary: '',
  entry_timing: '',
  exit_timing: '',
});
const createEmptyMasterForeshadowingSeed = () => ({
  foreshadowing_id: '',
  content: '',
  plant_timing: '',
  trigger_timing: '',
  significance: '',
});
const createEmptyEmotionalPeak = () => ({ timing: '', type: '', description: '' });
const createEmptyVolumeBlock = (index = 1) => ({
  block_id: '',
  block_index: index,
  block_title: '',
  tone: '',
  core_event: '',
  detail: '',
  estimated_chapters: 0,
  hook_in: '',
  hook_out: '',
});
const createEmptyVolumeCharacter = () => ({ name: '', role_in_volume: '', arc_in_volume: '' });
const createEmptyVolumeForeshadowing = () => ({ foreshadowing_id: '', content: '', expected_trigger_volume: '' });
const createEmptyTriggeredForeshadowing = () => ({ foreshadowing_id: '', trigger_description: '' });
const createEmptyInterVolumeConnection = () => ({
  from_volume: '',
  to_volume: '',
  connection_type: '',
  description: '',
});
const createEmptyGlobalForeshadowingMap = () => ({
  foreshadowing_id: '',
  content: '',
  planted_in_volume: '',
  status: '',
  expected_trigger_volume: '',
});
const createEmptyBeat = (beatNumber = 1) => ({
  beat_number: beatNumber,
  type: 'Action',
  content: '',
  mood: '平静',
  tone: '轻松',
  word_budget: 500,
});

const MASTER_OUTLINE_TEMPLATE = {
  master_outline: {
    basic_info: {
      title: '',
      genre: '',
      sub_genre: [],
      target_word_count: 0,
      target_audience: '',
      narrative_perspective: '',
      narrative_tone: '',
    },
    core_concept: {
      logline: '',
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
      hard_rules: [],
      narrative_forbidden_zones: [],
    },
    protagonist: {
      name: '',
      starting_state: '',
      ending_state: '',
      core_wound: '',
      core_desire: '',
      core_need: '',
      growth_arc_stages: [createEmptyGrowthArcStage(1)],
      fatal_flaw: '',
    },
    core_characters: [createEmptyCoreCharacter()],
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
    global_foreshadowing_seeds: [createEmptyMasterForeshadowingSeed()],
    emotional_rhythm_blueprint: {
      overall_tone_curve: '',
      key_emotional_peaks: [createEmptyEmotionalPeak()],
      pacing_notes: '',
    },
    series_potential: {
      is_standalone: true,
      sequel_hook: null,
    },
  },
};

const VOLUME_OUTLINE_TEMPLATE = {
  volume_list: [
    {
      volume_id: '',
      volume_index: 1,
      volume_title: '',
      volume_subtitle: '',
      scale: {
        word_count_target: 0,
        estimated_chapters: 0,
        chapters_per_block: '',
      },
      core_theme: '',
      conflict_stage: '',
      conflict_type: '',
      protagonist_goal: '',
      protagonist_arc: '',
      key_characters: [createEmptyVolumeCharacter()],
      plot_blocks: [createEmptyVolumeBlock(1)],
      volume_opening: {
        entry_point: '',
        inherit_from_prev: null,
        new_goal_established: '',
      },
      volume_ending: {
        goal_result: '',
        goal_result_detail: '',
        convergence: '',
        new_hidden_danger: '',
        cliffhanger_type: '',
      },
      conflict_escalation_vs_prev: null,
      foreshadowing: [createEmptyVolumeForeshadowing()],
      foreshadowing_triggered: [createEmptyTriggeredForeshadowing()],
      emotional_rhythm: '',
    },
  ],
  inter_volume_connections: [createEmptyInterVolumeConnection()],
  global_foreshadowing_map: [createEmptyGlobalForeshadowingMap()],
};

const deepClone = (value) => JSON.parse(JSON.stringify(value));
const toNumberOr = (value, fallback = 0) => {
  const num = Number(value);
  return Number.isFinite(num) ? Math.round(num) : fallback;
};
const toText = (value) => String(value ?? '');
const toNullableText = (value) => {
  const text = String(value ?? '').trim();
  return text ? text : null;
};
const ensureArrayWithTemplate = (value, fallbackFactory) => {
  const arr = toArr(value).map((item) => (item && typeof item === 'object' ? item : null)).filter(Boolean);
  return arr.length > 0 ? arr : [fallbackFactory(1)];
};
const sanitizeStringArray = (value) => toArr(value).map((item) => String(item ?? ''));

const normalizeMasterOutlineDocument = (rawDoc, fallbackTitle = '') => {
  const doc = toObj(rawDoc);
  const rawMaster = Object.keys(toObj(doc.master_outline)).length > 0 ? toObj(doc.master_outline) : doc;

  const basicInfo = toObj(rawMaster.basic_info);
  const coreConcept = toObj(rawMaster.core_concept);
  const coreAppeal = toObj(coreConcept.core_appeal);
  const worldRules = toObj(rawMaster.world_rules);
  const protagonist = toObj(rawMaster.protagonist);
  const conflict = toObj(rawMaster.global_conflict_structure);
  const threeAct = toObj(rawMaster.three_act_structure);
  const actOne = toObj(threeAct.act_one);
  const actTwo = toObj(threeAct.act_two);
  const actThree = toObj(threeAct.act_three);
  const emotional = toObj(rawMaster.emotional_rhythm_blueprint);
  const seriesPotential = toObj(rawMaster.series_potential);

  return {
    master_outline: {
      basic_info: {
        title: toText(basicInfo.title || fallbackTitle),
        genre: toText(basicInfo.genre),
        sub_genre: sanitizeStringArray(basicInfo.sub_genre),
        target_word_count: toNumberOr(basicInfo.target_word_count, 0),
        target_audience: toText(basicInfo.target_audience),
        narrative_perspective: toText(basicInfo.narrative_perspective),
        narrative_tone: toText(basicInfo.narrative_tone),
      },
      core_concept: {
        logline: toText(coreConcept.logline),
        core_theme: toText(coreConcept.core_theme),
        sub_themes: sanitizeStringArray(coreConcept.sub_themes),
        core_appeal: {
          power_fantasy: toText(coreAppeal.power_fantasy),
          emotional_core: toText(coreAppeal.emotional_core),
          unique_selling_point: toText(coreAppeal.unique_selling_point),
        },
      },
      world_rules: {
        core_system: toText(worldRules.core_system),
        power_ceiling: toText(worldRules.power_ceiling),
        hard_rules: sanitizeStringArray(worldRules.hard_rules),
        narrative_forbidden_zones: sanitizeStringArray(worldRules.narrative_forbidden_zones),
      },
      protagonist: {
        name: toText(protagonist.name),
        starting_state: toText(protagonist.starting_state),
        ending_state: toText(protagonist.ending_state),
        core_wound: toText(protagonist.core_wound),
        core_desire: toText(protagonist.core_desire),
        core_need: toText(protagonist.core_need),
        growth_arc_stages: ensureArrayWithTemplate(
          toArr(protagonist.growth_arc_stages).map((item, index) => ({
            stage: toNumberOr(item?.stage, index + 1),
            description: toText(item?.description),
            trigger: toText(item?.trigger),
            internal_change: toText(item?.internal_change),
          })),
          createEmptyGrowthArcStage,
        ),
        fatal_flaw: toText(protagonist.fatal_flaw),
      },
      core_characters: ensureArrayWithTemplate(
        toArr(rawMaster.core_characters).map((item) => ({
          name: toText(item?.name),
          role_type: toText(item?.role_type),
          relationship_to_protagonist: toText(item?.relationship_to_protagonist),
          function_in_story: toText(item?.function_in_story),
          arc_summary: toText(item?.arc_summary),
          entry_timing: toText(item?.entry_timing),
          exit_timing: toText(item?.exit_timing),
        })),
        createEmptyCoreCharacter,
      ),
      global_conflict_structure: {
        surface_conflict: toText(conflict.surface_conflict),
        deep_conflict: toText(conflict.deep_conflict),
        internal_conflict: toText(conflict.internal_conflict),
        antagonist_logic: toText(conflict.antagonist_logic),
      },
      three_act_structure: {
        act_one: {
          scope: toText(actOne.scope || '全书前约25%'),
          core_mission: toText(actOne.core_mission),
          inciting_incident: toText(actOne.inciting_incident),
          first_plot_point: toText(actOne.first_plot_point),
          key_events_summary: toText(actOne.key_events_summary),
        },
        act_two: {
          scope: toText(actTwo.scope || '全书25%～75%'),
          core_mission: toText(actTwo.core_mission),
          midpoint: toText(actTwo.midpoint),
          lowest_point: toText(actTwo.lowest_point),
          key_events_summary: toText(actTwo.key_events_summary),
        },
        act_three: {
          scope: toText(actThree.scope || '全书后25%'),
          core_mission: toText(actThree.core_mission),
          climax: toText(actThree.climax),
          resolution: toText(actThree.resolution),
          emotional_landing: toText(actThree.emotional_landing),
        },
      },
      global_foreshadowing_seeds: ensureArrayWithTemplate(
        toArr(rawMaster.global_foreshadowing_seeds).map((item) => ({
          foreshadowing_id: toText(item?.foreshadowing_id),
          content: toText(item?.content),
          plant_timing: toText(item?.plant_timing),
          trigger_timing: toText(item?.trigger_timing),
          significance: toText(item?.significance),
        })),
        createEmptyMasterForeshadowingSeed,
      ),
      emotional_rhythm_blueprint: {
        overall_tone_curve: toText(emotional.overall_tone_curve),
        key_emotional_peaks: ensureArrayWithTemplate(
          toArr(emotional.key_emotional_peaks).map((item) => ({
            timing: toText(item?.timing),
            type: toText(item?.type),
            description: toText(item?.description),
          })),
          createEmptyEmotionalPeak,
        ),
        pacing_notes: toText(emotional.pacing_notes),
      },
      series_potential: {
        is_standalone: typeof seriesPotential.is_standalone === 'boolean' ? seriesPotential.is_standalone : true,
        sequel_hook: seriesPotential.sequel_hook === null ? null : toNullableText(seriesPotential.sequel_hook),
      },
    },
  };
};

const normalizeVolumeEntry = (raw, fallbackNumber = 1, fallbackVolume = {}) => {
  const source = toObj(raw);
  const scale = toObj(source.scale);
  const opening = toObj(source.volume_opening);
  const ending = toObj(source.volume_ending);

  return {
    volume_id: toText(source.volume_id),
    volume_index: toPositiveInt(source.volume_index || source.volume_number, fallbackNumber),
    volume_title: toText(source.volume_title || source.title || fallbackVolume.title),
    volume_subtitle: toText(source.volume_subtitle),
    scale: {
      word_count_target: toNumberOr(scale.word_count_target || source.word_budget || fallbackVolume.word_budget, 0),
      estimated_chapters: toNumberOr(scale.estimated_chapters || toArr(fallbackVolume.chapter_plans).length, 0),
      chapters_per_block: toText(scale.chapters_per_block),
    },
    core_theme: toText(source.core_theme || source.theme || fallbackVolume.theme),
    conflict_stage: toText(source.conflict_stage),
    conflict_type: toText(source.conflict_type),
    protagonist_goal: toText(source.protagonist_goal),
    protagonist_arc: toText(source.protagonist_arc),
    key_characters: ensureArrayWithTemplate(
      toArr(source.key_characters).map((item) => ({
        name: toText(item?.name),
        role_in_volume: toText(item?.role_in_volume),
        arc_in_volume: toText(item?.arc_in_volume),
      })),
      createEmptyVolumeCharacter,
    ),
    plot_blocks: ensureArrayWithTemplate(
      toArr(source.plot_blocks).map((item, index) => ({
        block_id: toText(item?.block_id),
        block_index: toPositiveInt(item?.block_index, index + 1),
        block_title: toText(item?.block_title),
        tone: toText(item?.tone),
        core_event: toText(item?.core_event),
        detail: toText(item?.detail),
        estimated_chapters: toNumberOr(item?.estimated_chapters, 0),
        hook_in: toText(item?.hook_in),
        hook_out: toText(item?.hook_out),
      })),
      createEmptyVolumeBlock,
    ),
    volume_opening: {
      entry_point: toText(opening.entry_point),
      inherit_from_prev: opening.inherit_from_prev === null ? null : toNullableText(opening.inherit_from_prev),
      new_goal_established: toText(opening.new_goal_established),
    },
    volume_ending: {
      goal_result: toText(ending.goal_result),
      goal_result_detail: toText(ending.goal_result_detail || fallbackVolume.volume_climax),
      convergence: toText(ending.convergence),
      new_hidden_danger: toText(ending.new_hidden_danger),
      cliffhanger_type: toText(ending.cliffhanger_type),
    },
    conflict_escalation_vs_prev: source.conflict_escalation_vs_prev === null
      ? null
      : toNullableText(source.conflict_escalation_vs_prev),
    foreshadowing: ensureArrayWithTemplate(
      toArr(source.foreshadowing).map((item) => ({
        foreshadowing_id: toText(item?.foreshadowing_id),
        content: toText(item?.content),
        expected_trigger_volume: toText(item?.expected_trigger_volume),
      })),
      createEmptyVolumeForeshadowing,
    ),
    foreshadowing_triggered: ensureArrayWithTemplate(
      toArr(source.foreshadowing_triggered).map((item) => ({
        foreshadowing_id: toText(item?.foreshadowing_id),
        trigger_description: toText(item?.trigger_description),
      })),
      createEmptyTriggeredForeshadowing,
    ),
    emotional_rhythm: toText(source.emotional_rhythm),
  };
};

const normalizeVolumeOutlineDocument = (rawDoc, fallbackNumber = 1, fallbackVolume = {}) => {
  const doc = toObj(rawDoc);
  const baseVolumeList = Array.isArray(doc.volume_list)
    ? doc.volume_list
    : (Object.keys(toObj(doc.volume)).length > 0 ? [doc.volume] : [doc]);
  const normalizedVolumeList = baseVolumeList.length > 0
    ? baseVolumeList.map((item, index) => normalizeVolumeEntry(item, index + 1, fallbackVolume))
    : [normalizeVolumeEntry({}, fallbackNumber, fallbackVolume)];

  const progress = toObj(fallbackVolume.conflict_progress);
  const interConnections = ensureArrayWithTemplate(
    toArr(doc.inter_volume_connections).length > 0
      ? toArr(doc.inter_volume_connections)
      : toArr(progress.inter_volume_connections),
    createEmptyInterVolumeConnection,
  ).map((item) => ({
    from_volume: toText(item?.from_volume),
    to_volume: toText(item?.to_volume),
    connection_type: toText(item?.connection_type),
    description: toText(item?.description),
  }));

  const globalForeshadowingMap = ensureArrayWithTemplate(
    toArr(doc.global_foreshadowing_map).length > 0
      ? toArr(doc.global_foreshadowing_map)
      : toArr(progress.global_foreshadowing_map),
    createEmptyGlobalForeshadowingMap,
  ).map((item) => ({
    foreshadowing_id: toText(item?.foreshadowing_id),
    content: toText(item?.content),
    planted_in_volume: toText(item?.planted_in_volume),
    status: toText(item?.status),
    expected_trigger_volume: toText(item?.expected_trigger_volume),
  }));

  return {
    volume_list: normalizedVolumeList,
    inter_volume_connections: interConnections,
    global_foreshadowing_map: globalForeshadowingMap,
  };
};

const buildMasterFormValues = (masterOutline, selectedNovel) => {
  const normalized = normalizeMasterOutlineDocument(readMasterDoc(masterOutline), selectedNovel?.title || '');

  return {
    master_outline: toObj(normalized.master_outline),
    _volume_count: toPositiveInt(masterOutline?.volume_count, 1),
    _original_document: readMasterDoc(masterOutline) || {},
    _original_qa_result: toObj(masterOutline?.qa_result),
  };
};

const buildVolumeFormValues = (volume, nextVolumeNumber = 1) => {
  const fallbackNumber = toPositiveInt(volume?.volume_number, nextVolumeNumber);
  const normalized = normalizeVolumeOutlineDocument(readVolumeDoc(volume), fallbackNumber, volume);
  const firstVolume = toObj(normalized.volume_list[0]);
  const scale = toObj(firstVolume.scale);

  return {
    volume_outline_document: normalized,
    _target_volume_number: firstVolume.volume_index || fallbackNumber,
    _original_document: readVolumeDoc(volume) || {},
    _original_conflict_progress: toObj(volume?.conflict_progress),
    _original_character_arc_progress: toObj(volume?.character_arc_progress),
    _original_chapter_plans: toArr(volume?.chapter_plans),
    _original_word_budget: toPositiveInt(volume?.word_budget || scale.word_count_target, 30000),
  };
};

const buildChapterFormValues = (chapterOutline, chapterNumber = 1) => ({
  chapter_number: chapterOutline?.chapter_number || chapterNumber,
  title: chapterOutline?.title || '',
  summary: chapterOutline?.summary || '',
  word_budget: chapterOutline?.word_budget || 3000,
  beats: toArr(chapterOutline?.beats).length > 0 ? toArr(chapterOutline?.beats) : [createEmptyBeat(1)],
  chapter_goals_text: stringifyLineList(chapterOutline?.chapter_goals),
  involved_characters_text: stringifyLineList(chapterOutline?.involved_characters),
  foreshadow_plant_text: stringifyLineList(toObj(chapterOutline?.foreshadow_actions).plant),
  foreshadow_strengthen_text: stringifyLineList(toObj(chapterOutline?.foreshadow_actions).strengthen),
  foreshadow_payoff_text: stringifyLineList(toObj(chapterOutline?.foreshadow_actions).payoff),
  scenes_text: toArr(chapterOutline?.scenes)
    .map((scene) => [scene?.location, scene?.time, scene?.atmosphere].filter(Boolean).join(' | '))
    .filter(Boolean)
    .join('\n'),
});

const buildMasterPayload = (values, selectedNovel) => {
  const normalizedDoc = normalizeMasterOutlineDocument({ master_outline: toObj(values?.master_outline) }, selectedNovel?.title || '');
  const master = toObj(normalizedDoc.master_outline);
  const protagonist = toObj(master.protagonist);
  const conflict = toObj(master.global_conflict_structure);
  const actThree = toObj(toObj(master.three_act_structure).act_three);
  const growthStages = toArr(protagonist.growth_arc_stages);
  const keyMilestones = growthStages
    .map((item, index) => ({
      chapter: toPositiveInt(item?.stage, index + 1),
      event: String(item?.description || '').trim(),
    }))
    .filter((item) => item.chapter || item.event);

  const mainConflicts = [
    {
      name: String(conflict.surface_conflict || '').trim(),
      description: String(conflict.deep_conflict || conflict.internal_conflict || '').trim(),
    },
  ].filter((item) => item.name || item.description);

  const totalWordCount = toNumberOr(toObj(master.basic_info).target_word_count, 0);
  const volumeCount = toPositiveInt(values?._volume_count, 1);

  return {
    core_synopsis: String(toObj(master.core_concept).logline || '').trim(),
    ending_direction: String(actThree.resolution || '').trim(),
    volume_count: volumeCount,
    total_word_count: totalWordCount,
    protagonist_arc: {
      start_state: String(protagonist.starting_state || '').trim(),
      midpoint_change: '',
      end_state: String(protagonist.ending_state || '').trim(),
      growth_points: growthStages
        .map((item) => String(item?.description || '').trim())
        .filter(Boolean),
    },
    main_conflicts: mainConflicts,
    key_milestones: keyMilestones,
    qa_result: toObj(values?._original_qa_result),
    master_outline_document: normalizedDoc,
  };
};

const buildVolumePayload = (values) => {
  const fallbackNumber = toPositiveInt(values?._target_volume_number, 1);
  const normalizedDoc = normalizeVolumeOutlineDocument(toObj(values?.volume_outline_document), fallbackNumber, {
    volume_number: fallbackNumber,
    conflict_progress: values?._original_conflict_progress,
    chapter_plans: values?._original_chapter_plans,
  });

  const preferredVolume = toArr(normalizedDoc.volume_list).find(
    (item) => toPositiveInt(item?.volume_index, 0) === fallbackNumber,
  ) || toArr(normalizedDoc.volume_list)[0];
  const volumeEntry = normalizeVolumeEntry(preferredVolume, fallbackNumber, {});
  const scale = toObj(volumeEntry.scale);
  const goalResultDetail = toText(toObj(volumeEntry.volume_ending).goal_result_detail);
  const wordBudget = toPositiveInt(scale.word_count_target, toPositiveInt(values?._original_word_budget, 30000));

  return {
    volume_number: toPositiveInt(volumeEntry.volume_index, fallbackNumber),
    title: String(volumeEntry.volume_title || '').trim(),
    theme: String(volumeEntry.core_theme || '').trim(),
    chapter_plans: toArr(values?._original_chapter_plans),
    volume_climax: goalResultDetail,
    word_budget: wordBudget,
    conflict_progress: {
      ...toObj(values?._original_conflict_progress),
      conflict_stage: toText(volumeEntry.conflict_stage),
      conflict_type: toText(volumeEntry.conflict_type),
      conflict_escalation_vs_prev: volumeEntry.conflict_escalation_vs_prev,
      emotional_rhythm: toText(volumeEntry.emotional_rhythm),
      inter_volume_connections: toArr(normalizedDoc.inter_volume_connections),
      global_foreshadowing_map: toArr(normalizedDoc.global_foreshadowing_map),
    },
    character_arc_progress: toObj(values?._original_character_arc_progress),
    volume_outline_document: normalizedDoc,
  };
};

const buildChapterPayload = (values) => ({
  chapter_number: toPositiveInt(values?.chapter_number, 1),
  title: String(values?.title || '').trim(),
  summary: String(values?.summary || '').trim(),
  beats: toArr(values?.beats)
    .map((item, index) => ({
      beat_number: toPositiveInt(item?.beat_number, index + 1),
      type: String(item?.type || 'Action').trim() || 'Action',
      content: String(item?.content || '').trim(),
      mood: String(item?.mood || '平静').trim() || '平静',
      tone: String(item?.tone || '轻松').trim() || '轻松',
      word_budget: toPositiveInt(item?.word_budget, 500),
    }))
    .filter((item) => item.content),
  word_budget: toPositiveInt(values?.word_budget, 3000),
  chapter_goals: parseLineList(values?.chapter_goals_text),
  foreshadow_actions: {
    plant: parseLineList(values?.foreshadow_plant_text),
    strengthen: parseLineList(values?.foreshadow_strengthen_text),
    payoff: parseLineList(values?.foreshadow_payoff_text),
  },
  involved_characters: parseLineList(values?.involved_characters_text),
  scenes: String(values?.scenes_text || '')
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [location = '', time = '', atmosphere = ''] = line.split('|').map((item) => item.trim());
      return { location, time, atmosphere };
    }),
});

const getByPath = (obj, path) => {
  if (!path) return obj;
  return String(path)
    .split('.')
    .reduce((acc, key) => (acc && Object.prototype.hasOwnProperty.call(acc, key) ? acc[key] : undefined), obj);
};

const setByPath = (obj, path, value) => {
  const keys = String(path).split('.');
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

export const OutlineManagementView = ({ novels, selectedNovel, setSelectedNovel }) => {
  const [masterOutline, setMasterOutline] = useState(null);
  const [volumeOutlines, setVolumeOutlines] = useState([]);
  const [chapterOutlines, setChapterOutlines] = useState([]);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [activeLevel, setActiveLevel] = useState('master');
  const [selectedVolume, setSelectedVolume] = useState(1);
  const [selectedVolumeFilter, setSelectedVolumeFilter] = useState(1);
  const [selectedChapter, setSelectedChapter] = useState(1);
  const [batchDeleteMode, setBatchDeleteMode] = useState(false);
  const [selectedChaptersForDelete, setSelectedChaptersForDelete] = useState([]);
  const [expandedVolumes, setExpandedVolumes] = useState({});
  const [formEditorOpen, setFormEditorOpen] = useState(false);
  const [formEditorLevel, setFormEditorLevel] = useState('master');
  const [formEditorMode, setFormEditorMode] = useState('edit');
  const [formEditorTitle, setFormEditorTitle] = useState('');
  const [formEditorValues, setFormEditorValues] = useState({});
  const [formEditorMeta, setFormEditorMeta] = useState({});
  const [editorSaving, setEditorSaving] = useState(false);
  const [deletingOutline, setDeletingOutline] = useState(false);
  const [deleteConfirmState, setDeleteConfirmState] = useState({
    isOpen: false,
    level: 'master',
    meta: {},
    title: '',
    message: '',
    label: '',
  });
  const { addToast } = useToast();

  const loadChapterOutlinesByVolume = useCallback(async (volumeNumber) => {
    if (!selectedNovel) return;
    try {
      const chapterRes = await outlineApi.getChapterOutlines(selectedNovel.id, volumeNumber || null).catch(() => ({ data: [] }));
      const chapters = Array.isArray(chapterRes?.data) ? chapterRes.data : [];
      setChapterOutlines(chapters);
      if (chapters.length > 0) {
        const chapterNumbers = chapters
          .map((item) => Number(item?.chapter_number || 0))
          .filter((num) => Number.isFinite(num) && num > 0)
          .sort((a, b) => a - b);
        if (chapterNumbers.length > 0) {
          setSelectedChapter((prev) => (chapterNumbers.includes(Number(prev || 0)) ? prev : chapterNumbers[0]));
        }
      }
    } catch (error) {
      console.error('加载章节细纲失败:', error);
    }
  }, [selectedNovel]);

  // 加载大纲数据
  const loadOutlines = useCallback(async () => {
    if (!selectedNovel) return;
    setLoading(true);
    try {
      const [masterRes, volumesRes] = await Promise.all([
        outlineApi.getMasterOutline(selectedNovel.id).catch(() => ({ data: null })),
        outlineApi.getVolumeOutlines(selectedNovel.id).catch(() => ({ data: [] })),
      ]);

      const master = masterRes.data?.plan || masterRes.data || null;
      const volumes = Array.isArray(volumesRes.data) ? volumesRes.data : [];
      setMasterOutline(master);
      setVolumeOutlines(volumes);

      const sortedVolumes = [...volumes].sort((a, b) => Number(a?.volume_number || 0) - Number(b?.volume_number || 0));
      const availableVolumeNumbers = sortedVolumes
        .map((item) => Number(item?.volume_number || 0))
        .filter((num) => Number.isFinite(num) && num > 0);
      const fallbackVolume = availableVolumeNumbers[0] || 1;
      const nextVolumeFilter = availableVolumeNumbers.includes(Number(selectedVolumeFilter || 0))
        ? Number(selectedVolumeFilter || 0)
        : fallbackVolume;
      if (nextVolumeFilter !== selectedVolumeFilter) {
        setSelectedVolumeFilter(nextVolumeFilter);
      }
      await loadChapterOutlinesByVolume(nextVolumeFilter);
    } catch (error) {
      console.error('加载大纲失败:', error);
      addToast('加载大纲失败', 'error');
    } finally {
      setLoading(false);
    }
  }, [selectedNovel, addToast, selectedVolumeFilter, loadChapterOutlinesByVolume]);

  useEffect(() => {
    void loadOutlines();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedNovel]);

  useEffect(() => {
    if (!selectedNovel || activeLevel !== 'chapter') return;
    let cancelled = false;
    const pull = async () => {
      try {
        const res = await outlineApi.getChapterOutlines(selectedNovel.id, selectedVolumeFilter || null);
        if (cancelled) return;
        setChapterOutlines(Array.isArray(res?.data) ? res.data : []);
      } catch (error) {
        if (!cancelled) {
          console.error('轮询章节细纲失败:', error);
        }
      }
    };
    void pull();
    const timer = setInterval(() => {
      void pull();
    }, 2500);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [selectedNovel, activeLevel, selectedVolumeFilter]);

  // 生成总大纲
  const generateMasterOutline = async () => {
    if (!selectedNovel) return;
    setGenerating(true);
    try {
      const response = await outlineApi.generateMasterOutline(selectedNovel.id);
      setMasterOutline(response.data);
      addToast('总大纲生成成功', 'success');
    } catch (error) {
      console.error('生成总大纲失败:', error);
      addToast('生成总大纲失败', 'error');
    } finally {
      setGenerating(false);
    }
  };

  // 生成分卷大纲
  const generateVolumeOutlines = async () => {
    if (!selectedNovel) return;
    setGenerating(true);
    try {
      const response = await outlineApi.generateVolumeOutlines(selectedNovel.id);
      setVolumeOutlines(response.data || []);
      addToast('分卷大纲生成成功', 'success');
    } catch (error) {
      console.error('生成分卷大纲失败:', error);
      addToast('生成分卷大纲失败', 'error');
    } finally {
      setGenerating(false);
    }
  };

  // 生成章节细纲
  const generateChapterOutline = async (chapterNumber) => {
    if (!selectedNovel) return;
    const normalizedChapter = toPositiveInt(chapterNumber, 1);
    setGenerating(true);
    try {
      const response = await outlineApi.generateChapterOutline(selectedNovel.id, normalizedChapter);
      const saved = response?.data || null;
      if (saved) {
        setChapterOutlines((prev) => {
          const filtered = prev.filter((item) => Number(item?.chapter_number || 0) !== Number(saved?.chapter_number || 0));
          const next = [...filtered, saved];
          return next.sort((a, b) => Number(a?.chapter_number || 0) - Number(b?.chapter_number || 0));
        });
      }
      setSelectedChapter(normalizedChapter);
      await loadChapterOutlinesByVolume(selectedVolumeFilter || null);
      addToast(`第${normalizedChapter}章细纲生成成功`, 'success');
    } catch (error) {
      console.error('生成章节细纲失败:', error);
      addToast(`生成第${normalizedChapter}章细纲失败`, 'error');
    } finally {
      setGenerating(false);
    }
  };

  // QA 审查章节细纲
  const reviewChapter = async (chapterNumber) => {
    if (!selectedNovel) return;
    const normalizedChapter = toPositiveInt(chapterNumber, 1);
    try {
      const response = await outlineApi.reviewChapterOutline(selectedNovel.id, normalizedChapter);
      const review = toObj(response?.data);
      if (review.error) {
        addToast(`第${normalizedChapter}章审查失败：${review.error}`, 'error');
        return;
      }
      const score = toNumberOr(review?.score, -1);
      if (score >= 0) {
        addToast(`第${normalizedChapter}章审查完成，评分 ${score}/10`, score >= 7 ? 'success' : 'warning');
      } else {
        addToast(`第${normalizedChapter}章审查完成`, 'success');
      }
    } catch (error) {
      console.error('章节 QA 审查失败:', error);
      addToast(`第${normalizedChapter}章审查失败`, 'error');
    }
  };

  const openFormEditor = (level, mode, title, payload = null, meta = {}) => {
    const nextValues = level === 'master'
      ? buildMasterFormValues(payload, selectedNovel)
      : level === 'volume'
        ? buildVolumeFormValues(payload, meta.nextVolumeNumber)
        : buildChapterFormValues(payload, meta.chapter_number || selectedChapter || 1);
    setFormEditorLevel(level);
    setFormEditorMode(mode);
    setFormEditorTitle(title);
    setFormEditorMeta(meta || {});
    setFormEditorValues(nextValues);
    setFormEditorOpen(true);
  };

  const closeFormEditor = () => {
    if (editorSaving) return;
    setFormEditorOpen(false);
  };

  const saveFormEditor = async () => {
    if (!selectedNovel) return;
    setEditorSaving(true);
    try {
      if (formEditorLevel === 'master') {
        const payload = buildMasterPayload(formEditorValues, selectedNovel);
        const response = formEditorMode === 'create'
          ? await outlineApi.createMasterOutline(selectedNovel.id, payload)
          : await outlineApi.updateMasterOutline(selectedNovel.id, payload);
        setMasterOutline(response.data || null);
      } else if (formEditorLevel === 'volume') {
        const payload = buildVolumePayload(formEditorValues);
        const response = formEditorMode === 'create'
          ? await outlineApi.createVolumeOutline(selectedNovel.id, payload)
          : await outlineApi.updateVolumeOutline(selectedNovel.id, formEditorMeta.volume_number, payload);
        const saved = response.data;
        setVolumeOutlines((prev) => {
          const previousNumber = Number(formEditorMeta.volume_number || 0);
          const filtered = prev.filter((item) => Number(item.volume_number || 0) !== previousNumber);
          const next = [...filtered, saved];
          return next.sort((a, b) => Number(a.volume_number || 0) - Number(b.volume_number || 0));
        });
        setExpandedVolumes((prev) => ({ ...prev, [saved.volume_number]: true }));
      } else if (formEditorLevel === 'chapter') {
        const payload = buildChapterPayload(formEditorValues);
        const chapterNumber = toPositiveInt(formEditorMeta.chapter_number, payload.chapter_number || 1);
        const response = formEditorMode === 'create'
          ? await outlineApi.createChapterOutline(selectedNovel.id, payload)
          : await outlineApi.updateChapterOutline(selectedNovel.id, chapterNumber, payload);
        const saved = response?.data || null;
        if (saved) {
          setChapterOutlines((prev) => {
            const filtered = prev.filter((item) => Number(item?.chapter_number || 0) !== Number(saved?.chapter_number || 0));
            const next = [...filtered, saved];
            return next.sort((a, b) => Number(a?.chapter_number || 0) - Number(b?.chapter_number || 0));
          });
          setSelectedChapter(toPositiveInt(saved.chapter_number, chapterNumber));
        }
      }
      await loadOutlines();
      addToast('保存成功', 'success');
      setFormEditorOpen(false);
    } catch (error) {
      console.error('保存大纲失败:', error);
      addToast(error?.message || '保存失败', 'error');
    } finally {
      setEditorSaving(false);
    }
  };

  const updateFormValue = (field, value) => {
    setFormEditorValues((prev) => ({ ...prev, [field]: value }));
  };

  const updateNestedFormValue = (rootField, path, value) => {
    setFormEditorValues((prev) => {
      const root = deepClone(toObj(prev[rootField]));
      setByPath(root, path, value);
      return { ...prev, [rootField]: root };
    });
  };

  const updateNestedArrayItem = (rootField, arrayPath, index, key, value) => {
    setFormEditorValues((prev) => {
      const root = deepClone(toObj(prev[rootField]));
      const items = toArr(getByPath(root, arrayPath));
      const nextItems = [...items];
      nextItems[index] = {
        ...toObj(nextItems[index]),
        [key]: value,
      };
      setByPath(root, arrayPath, nextItems);
      return { ...prev, [rootField]: root };
    });
  };

  const addNestedArrayItem = (rootField, arrayPath, factory) => {
    setFormEditorValues((prev) => {
      const root = deepClone(toObj(prev[rootField]));
      const items = [...toArr(getByPath(root, arrayPath))];
      const nextItems = [...items, factory(items.length + 1)];
      setByPath(root, arrayPath, nextItems);
      return { ...prev, [rootField]: root };
    });
  };

  const removeNestedArrayItem = (rootField, arrayPath, index, fallbackFactory) => {
    setFormEditorValues((prev) => {
      const root = deepClone(toObj(prev[rootField]));
      const items = [...toArr(getByPath(root, arrayPath))];
      items.splice(index, 1);
      const nextItems = items.length > 0 ? items : [fallbackFactory(1)];
      setByPath(root, arrayPath, nextItems);
      return { ...prev, [rootField]: root };
    });
  };

  const updateArrayItem = (field, index, key, value) => {
    setFormEditorValues((prev) => {
      const items = [...toArr(prev[field])];
      items[index] = {
        ...toObj(items[index]),
        [key]: value,
      };
      return { ...prev, [field]: items };
    });
  };

  const addArrayItem = (field, factory) => {
    setFormEditorValues((prev) => {
      const items = [...toArr(prev[field])];
      return { ...prev, [field]: [...items, factory(items.length + 1)] };
    });
  };

  const removeArrayItem = (field, index, fallbackFactory) => {
    setFormEditorValues((prev) => {
      const items = [...toArr(prev[field])];
      items.splice(index, 1);
      return { ...prev, [field]: items.length > 0 ? items : [fallbackFactory(1)] };
    });
  };

  const openDeleteConfirm = (level, meta = {}) => {
    const label = level === 'master'
      ? '总大纲'
      : level === 'volume'
        ? `第${meta.volume_number}卷大纲`
        : level === 'chapter'
          ? `第${meta.chapter_number}章细纲`
          : level === 'chapter_batch'
            ? `${toArr(meta.chapter_numbers).length}章细纲`
            : '';
    const message = level === 'master'
      ? '确认删除总大纲吗？该操作不可撤销，并将级联删除该小说下所有分卷大纲与章节细纲。'
      : level === 'volume'
        ? `确认删除第${meta.volume_number}卷大纲吗？该操作不可撤销，并会删除关联章节细纲。`
        : level === 'chapter'
          ? `确认删除第${meta.chapter_number}章细纲吗？该操作不可撤销。`
          : level === 'chapter_batch'
            ? `确认批量删除 ${toArr(meta.chapter_numbers).length} 章细纲吗？该操作不可撤销。`
            : '确认删除该项吗？该操作不可撤销。';

    setDeleteConfirmState({
      isOpen: true,
      level,
      meta,
      title: `删除${label}`,
      message,
      label,
    });
  };

  const closeDeleteConfirm = (force = false) => {
    if (deletingOutline && !force) return;
    setDeleteConfirmState({
      isOpen: false,
      level: 'master',
      meta: {},
      title: '',
      message: '',
      label: '',
    });
  };

  const deleteOutline = async () => {
    if (!selectedNovel || deletingOutline || !deleteConfirmState.isOpen) return;
    const { level, meta, label } = deleteConfirmState;
    setDeletingOutline(true);
    try {
      if (level === 'master') {
        const res = await outlineApi.deleteMasterOutline(selectedNovel.id);
        const deletedVolumeCount = Number(res?.data?.deleted_volume_count || 0);
        const deletedChapterCount = Number(res?.data?.deleted_chapter_count || 0);
        if (deletedVolumeCount > 0 || deletedChapterCount > 0) {
          addToast(`已级联删除分卷大纲 ${deletedVolumeCount} 条、章节细纲 ${deletedChapterCount} 条`, 'success');
        }
      } else if (level === 'volume') {
        const res = await outlineApi.deleteVolumeOutline(selectedNovel.id, meta.volume_number);
        const deletedChapterCount = Number(res?.data?.deleted_chapter_count || 0);
        if (deletedChapterCount > 0) {
          addToast(`已删除分卷及关联细纲 ${deletedChapterCount} 章`, 'success');
        }
      } else if (level === 'chapter') {
        await outlineApi.deleteChapterOutline(selectedNovel.id, meta.chapter_number);
      } else if (level === 'chapter_batch') {
        const chapterNumbers = toArr(meta.chapter_numbers)
          .map((item) => toPositiveInt(item, 0))
          .filter((num) => num > 0);
        if (chapterNumbers.length > 0) {
          const res = await outlineApi.deleteChapterOutlinesBatch(selectedNovel.id, chapterNumbers);
          const deletedCount = Number(res?.data?.deleted_count || 0);
          if (deletedCount > 0) {
            addToast(`已批量删除 ${deletedCount} 章细纲`, 'success');
          }
        }
        setBatchDeleteMode(false);
        setSelectedChaptersForDelete([]);
      }
      await loadOutlines();
      addToast(`已删除${label}`, 'success');
      closeDeleteConfirm(true);
    } catch (error) {
      console.error('删除大纲失败:', error);
      addToast(`删除${label}失败`, 'error');
    } finally {
      setDeletingOutline(false);
    }
  };

  // 渲染总大纲
  const renderMasterOutline = () => {
    const normalized = normalizeMasterOutlineDocument(readMasterDoc(masterOutline), selectedNovel?.title || '');
    const master = toObj(normalized.master_outline);
    const basicInfo = toObj(master.basic_info);
    const coreConcept = toObj(master.core_concept);
    const coreAppeal = toObj(coreConcept.core_appeal);
    const worldRules = toObj(master.world_rules);
    const protagonist = toObj(master.protagonist);
    const conflict = toObj(master.global_conflict_structure);
    const threeAct = toObj(master.three_act_structure);
    const actOne = toObj(threeAct.act_one);
    const actTwo = toObj(threeAct.act_two);
    const actThree = toObj(threeAct.act_three);
    const emotional = toObj(master.emotional_rhythm_blueprint);
    const seriesPotential = toObj(master.series_potential);
    const targetWordCount = toNumberOr(basicInfo.target_word_count || masterOutline?.total_word_count, 0);
    const volumeCount = toPositiveInt(masterOutline?.volume_count, 1);

    if (!masterOutline) {
      return (
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
          <div className="flex items-center justify-between mb-6">
            <h3 className="text-lg font-semibold text-gray-800">总大纲 (L1)</h3>
            <div className="flex items-center gap-2">
              <button
                onClick={() => openFormEditor('master', 'create', '新建总大纲', null)}
                className="flex items-center gap-2 px-4 py-2 border border-gray-300 bg-white text-gray-700 rounded-lg hover:bg-gray-50"
              >
                <Plus className="w-4 h-4" />
                新建
              </button>
              <button
                onClick={generateMasterOutline}
                disabled={generating}
                className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
              >
                {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
                AI 生成
              </button>
            </div>
          </div>
          <div className="text-center py-12 text-gray-400">
            <FileText className="w-12 h-12 mx-auto mb-3 opacity-50" />
            <p>暂无总大纲</p>
            <p className="text-sm mt-1">点击“新建”或“AI 生成”开始</p>
          </div>
        </div>
      );
    }

    return (
      <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6 space-y-5">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold text-gray-800">总大纲 (L1)</h3>
          <div className="flex items-center gap-2">
            <button
              onClick={() => openFormEditor('master', 'edit', '编辑总大纲', masterOutline)}
              className="flex items-center gap-2 px-3 py-2 border border-gray-300 bg-white text-gray-700 rounded-lg hover:bg-gray-50"
            >
              <Edit3 className="w-4 h-4" />
              编辑
            </button>
            <button
              onClick={() => openDeleteConfirm('master')}
              className="flex items-center gap-2 px-3 py-2 border border-red-300 bg-red-50 text-red-700 rounded-lg hover:bg-red-100"
            >
              <Trash2 className="w-4 h-4" />
              删除
            </button>
            <button
              onClick={generateMasterOutline}
              disabled={generating}
              className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
            >
              {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
              AI 生成
            </button>
          </div>
        </div>

        <div className="grid grid-cols-4 gap-3">
          <div className="bg-gray-50 rounded-lg p-3 min-h-[74px]">
            <div className="text-xs text-gray-500">小说标题</div>
            <div className="mt-1 text-sm text-gray-900 whitespace-pre-wrap">{toText(basicInfo.title)}</div>
          </div>
          <div className="bg-gray-50 rounded-lg p-3 min-h-[74px]">
            <div className="text-xs text-gray-500">主类型</div>
            <div className="mt-1 text-sm text-gray-900 whitespace-pre-wrap">{toText(basicInfo.genre)}</div>
          </div>
          <div className="bg-gray-50 rounded-lg p-3 min-h-[74px]">
            <div className="text-xs text-gray-500">目标总字数</div>
            <div className="mt-1 text-sm text-gray-900">{targetWordCount ? targetWordCount.toLocaleString() : ''}</div>
          </div>
          <div className="bg-gray-50 rounded-lg p-3 min-h-[74px]">
            <div className="text-xs text-gray-500">卷数 / 状态</div>
            <div className="mt-1 text-sm text-gray-900">
              {volumeCount} / {masterOutline.status === 'approved' ? '已审批' : '草稿'}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="border border-gray-200 rounded-lg p-3">
            <div className="text-xs text-gray-500 mb-1">子类型（sub_genre）</div>
            <div className="text-sm text-gray-800 whitespace-pre-wrap">{stringifyLineList(basicInfo.sub_genre)}</div>
          </div>
          <div className="border border-gray-200 rounded-lg p-3">
            <div className="text-xs text-gray-500 mb-1">目标读者 / 叙事视角 / 文风</div>
            <div className="text-sm text-gray-800 whitespace-pre-wrap">
              {toText(basicInfo.target_audience)}{"\n"}
              {toText(basicInfo.narrative_perspective)}{"\n"}
              {toText(basicInfo.narrative_tone)}
            </div>
          </div>
        </div>

        <div className="border border-gray-200 rounded-lg p-3">
          <div className="text-xs text-gray-500 mb-1">核心概念</div>
          <div className="text-sm text-gray-900 font-medium whitespace-pre-wrap">{toText(coreConcept.logline)}</div>
          <div className="text-sm text-gray-800 mt-2 whitespace-pre-wrap">{toText(coreConcept.core_theme)}</div>
          <div className="grid grid-cols-3 gap-2 mt-3">
            <div className="bg-gray-50 rounded p-2 text-sm whitespace-pre-wrap">{toText(coreAppeal.power_fantasy)}</div>
            <div className="bg-gray-50 rounded p-2 text-sm whitespace-pre-wrap">{toText(coreAppeal.emotional_core)}</div>
            <div className="bg-gray-50 rounded p-2 text-sm whitespace-pre-wrap">{toText(coreAppeal.unique_selling_point)}</div>
          </div>
          <div className="mt-2 text-xs text-gray-500">子主题</div>
          <div className="text-sm text-gray-800 whitespace-pre-wrap">{stringifyLineList(coreConcept.sub_themes)}</div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="border border-gray-200 rounded-lg p-3">
            <div className="text-xs text-gray-500 mb-1">世界规则</div>
            <div className="text-sm text-gray-800 whitespace-pre-wrap">{toText(worldRules.core_system)}</div>
            <div className="text-sm text-gray-800 mt-2 whitespace-pre-wrap">{toText(worldRules.power_ceiling)}</div>
            <div className="mt-2 text-xs text-gray-500">hard_rules</div>
            <div className="text-sm text-gray-800 whitespace-pre-wrap">{stringifyLineList(worldRules.hard_rules)}</div>
            <div className="mt-2 text-xs text-gray-500">narrative_forbidden_zones</div>
            <div className="text-sm text-gray-800 whitespace-pre-wrap">{stringifyLineList(worldRules.narrative_forbidden_zones)}</div>
          </div>
          <div className="border border-gray-200 rounded-lg p-3">
            <div className="text-xs text-gray-500 mb-1">主角信息</div>
            <div className="text-sm text-gray-800 whitespace-pre-wrap">
              {toText(protagonist.name)}{"\n"}
              {toText(protagonist.starting_state)}{"\n"}
              {toText(protagonist.ending_state)}
            </div>
            <div className="mt-2 text-xs text-gray-500">core_wound / core_desire / core_need / fatal_flaw</div>
            <div className="text-sm text-gray-800 whitespace-pre-wrap">
              {toText(protagonist.core_wound)}{"\n"}
              {toText(protagonist.core_desire)}{"\n"}
              {toText(protagonist.core_need)}{"\n"}
              {toText(protagonist.fatal_flaw)}
            </div>
          </div>
        </div>

        <div className="border border-gray-200 rounded-lg p-3">
          <div className="text-xs text-gray-500 mb-2">主角成长阶段（growth_arc_stages）</div>
          <div className="space-y-2">
            {toArr(protagonist.growth_arc_stages).map((item, idx) => (
              <div key={`growth-${idx}`} className="bg-gray-50 rounded p-2 text-sm whitespace-pre-wrap">
                {`阶段 ${item?.stage || idx + 1}\n${toText(item?.description)}\n触发：${toText(item?.trigger)}\n内在变化：${toText(item?.internal_change)}`}
              </div>
            ))}
          </div>
        </div>

        <div className="border border-gray-200 rounded-lg p-3">
          <div className="text-xs text-gray-500 mb-2">核心角色（core_characters）</div>
          <div className="space-y-2">
            {toArr(master.core_characters).map((item, idx) => (
              <div key={`core-char-${idx}`} className="bg-gray-50 rounded p-2 text-sm whitespace-pre-wrap">
                {`${toText(item?.name)} | ${toText(item?.role_type)}\n关系：${toText(item?.relationship_to_protagonist)}\n作用：${toText(item?.function_in_story)}\n弧线：${toText(item?.arc_summary)}\n出场：${toText(item?.entry_timing)} 退场：${toText(item?.exit_timing)}`}
              </div>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="border border-gray-200 rounded-lg p-3">
            <div className="text-xs text-gray-500 mb-1">全局冲突结构</div>
            <div className="text-sm text-gray-800 whitespace-pre-wrap">
              {`surface_conflict: ${toText(conflict.surface_conflict)}\n`}
              {`deep_conflict: ${toText(conflict.deep_conflict)}\n`}
              {`internal_conflict: ${toText(conflict.internal_conflict)}\n`}
              {`antagonist_logic: ${toText(conflict.antagonist_logic)}`}
            </div>
          </div>
          <div className="border border-gray-200 rounded-lg p-3">
            <div className="text-xs text-gray-500 mb-1">三幕结构</div>
            <div className="text-sm text-gray-800 whitespace-pre-wrap">
              {`第一幕(${toText(actOne.scope)}): ${toText(actOne.core_mission)} | ${toText(actOne.inciting_incident)} | ${toText(actOne.first_plot_point)} | ${toText(actOne.key_events_summary)}\n\n`}
              {`第二幕(${toText(actTwo.scope)}): ${toText(actTwo.core_mission)} | ${toText(actTwo.midpoint)} | ${toText(actTwo.lowest_point)} | ${toText(actTwo.key_events_summary)}\n\n`}
              {`第三幕(${toText(actThree.scope)}): ${toText(actThree.core_mission)} | ${toText(actThree.climax)} | ${toText(actThree.resolution)} | ${toText(actThree.emotional_landing)}`}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="border border-gray-200 rounded-lg p-3">
            <div className="text-xs text-gray-500 mb-2">全局伏笔（global_foreshadowing_seeds）</div>
            <div className="space-y-2">
              {toArr(master.global_foreshadowing_seeds).map((item, idx) => (
                <div key={`seed-${idx}`} className="bg-gray-50 rounded p-2 text-sm whitespace-pre-wrap">
                  {`${toText(item?.foreshadowing_id)}\n${toText(item?.content)}\n埋入:${toText(item?.plant_timing)} 触发:${toText(item?.trigger_timing)}\n意义:${toText(item?.significance)}`}
                </div>
              ))}
            </div>
          </div>
          <div className="border border-gray-200 rounded-lg p-3">
            <div className="text-xs text-gray-500 mb-1">情绪节奏蓝图</div>
            <div className="text-sm text-gray-800 whitespace-pre-wrap">{toText(emotional.overall_tone_curve)}</div>
            <div className="mt-2 space-y-2">
              {toArr(emotional.key_emotional_peaks).map((item, idx) => (
                <div key={`peak-${idx}`} className="bg-gray-50 rounded p-2 text-sm whitespace-pre-wrap">
                  {`${toText(item?.timing)} | ${toText(item?.type)}\n${toText(item?.description)}`}
                </div>
              ))}
            </div>
            <div className="mt-2 text-sm text-gray-800 whitespace-pre-wrap">{toText(emotional.pacing_notes)}</div>
            <div className="mt-2 text-xs text-gray-500">系列潜力</div>
            <div className="text-sm text-gray-800 whitespace-pre-wrap">
              {`is_standalone: ${seriesPotential.is_standalone ? 'true' : 'false'}\nsequel_hook: ${seriesPotential.sequel_hook === null ? '' : toText(seriesPotential.sequel_hook)}`}
            </div>
          </div>
        </div>
      </div>
    );
  };

  // 渲染分卷大纲
  const renderVolumeOutlines = () => {
    const normalizedVolumes = volumeOutlines.map((volume, index) => {
      const volumeNumber = toPositiveInt(volume?.volume_number, index + 1);
      const normalizedDoc = normalizeVolumeOutlineDocument(readVolumeDoc(volume), volumeNumber, volume);
      const currentEntry = normalizeVolumeEntry(
        toArr(normalizedDoc.volume_list).find((item) => toPositiveInt(item?.volume_index, 0) === volumeNumber) || toArr(normalizedDoc.volume_list)[0],
        volumeNumber,
        volume,
      );
      return { volume, volumeNumber, normalizedDoc, currentEntry };
    });

    return (
      <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold text-gray-800">分卷大纲 (L2)</h3>
          <div className="flex items-center gap-2">
            <button
              onClick={() => openFormEditor('volume', 'create', '新增分卷大纲', null, {
                nextVolumeNumber: Math.max(0, ...volumeOutlines.map((item) => Number(item.volume_number || 0))) + 1,
              })}
              className="flex items-center gap-2 px-4 py-2 border border-gray-300 bg-white text-gray-700 rounded-lg hover:bg-gray-50"
            >
              <Plus className="w-4 h-4" />
              新增分卷
            </button>
            <button
              onClick={generateVolumeOutlines}
              disabled={generating || !masterOutline}
              className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
            >
              {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
              AI 生成
            </button>
          </div>
        </div>

        {normalizedVolumes.length > 0 ? (
          <div className="space-y-3">
            {normalizedVolumes.map(({ volume, volumeNumber, normalizedDoc, currentEntry }) => {
              const wordCountTarget = toNumberOr(toObj(currentEntry.scale).word_count_target, 0);
              const heading = `第${volumeNumber}卷：${toText(currentEntry.volume_title)}`;
              const scale = toObj(currentEntry.scale);
              const opening = toObj(currentEntry.volume_opening);
              const ending = toObj(currentEntry.volume_ending);
              return (
                <div key={volume.id || volumeNumber} className="border border-gray-200 rounded-lg overflow-hidden">
                  <div
                    className="flex items-center justify-between p-4 bg-gray-50 cursor-pointer hover:bg-gray-100"
                    onClick={() => setExpandedVolumes((prev) => ({ ...prev, [volumeNumber]: !prev[volumeNumber] }))}
                  >
                    <div className="flex items-center gap-3">
                      {expandedVolumes[volumeNumber] ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                      <span className="font-medium text-gray-800">{heading}</span>
                      <span className="text-xs text-gray-500 bg-white px-2 py-1 rounded">
                        {wordCountTarget ? wordCountTarget.toLocaleString() : ''} 字
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={(event) => {
                          event.stopPropagation();
                          openFormEditor('volume', 'edit', `编辑第${volumeNumber}卷`, volume, { volume_number: volumeNumber });
                        }}
                        className="inline-flex items-center gap-1 px-2 py-1 text-xs border border-gray-300 rounded-md bg-white hover:bg-gray-50"
                      >
                        <Edit3 className="w-3.5 h-3.5" />
                        编辑
                      </button>
                      <button
                        onClick={(event) => {
                          event.stopPropagation();
                          openDeleteConfirm('volume', { volume_number: volumeNumber });
                        }}
                        className="inline-flex items-center gap-1 px-2 py-1 text-xs border border-red-300 rounded-md bg-red-50 text-red-700 hover:bg-red-100"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        删除
                      </button>
                    </div>
                  </div>
                  {expandedVolumes[volumeNumber] ? (
                    <div className="p-4 border-t border-gray-200 space-y-4">
                      <div className="grid grid-cols-3 gap-4">
                        <div className="bg-gray-50 rounded-lg p-3 text-sm space-y-1">
                          <div className="text-gray-500 mb-2 border-b pb-1 font-medium">基本信息</div>
                          <div className="flex"><span className="text-gray-500 w-20">卷 ID：</span><span className="flex-1 text-gray-800">{toText(currentEntry.volume_id) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">卷序号：</span><span className="flex-1 text-gray-800">{toText(currentEntry.volume_index) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">副标题：</span><span className="flex-1 text-gray-800">{toText(currentEntry.volume_subtitle) || '-'}</span></div>
                        </div>
                        <div className="bg-gray-50 rounded-lg p-3 text-sm space-y-1">
                          <div className="text-gray-500 mb-2 border-b pb-1 font-medium">规模预期</div>
                          <div className="flex"><span className="text-gray-500 w-20">目标字数：</span><span className="flex-1 text-gray-800">{toText(scale.word_count_target) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">预计章数：</span><span className="flex-1 text-gray-800">{toText(scale.estimated_chapters) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">章节分配：</span><span className="flex-1 text-gray-800">{toText(scale.chapters_per_block) || '-'}</span></div>
                        </div>
                        <div className="bg-gray-50 rounded-lg p-3 text-sm space-y-1">
                          <div className="text-gray-500 mb-2 border-b pb-1 font-medium">核心定位</div>
                          <div className="flex"><span className="text-gray-500 w-20">核心主题：</span><span className="flex-1 text-gray-800">{toText(currentEntry.core_theme) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">冲突阶段：</span><span className="flex-1 text-gray-800">{toText(currentEntry.conflict_stage) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">冲突类型：</span><span className="flex-1 text-gray-800">{toText(currentEntry.conflict_type) || '-'}</span></div>
                        </div>
                      </div>

                      <div className="grid grid-cols-2 gap-4">
                        <div className="border border-gray-200 rounded-lg p-3 text-sm space-y-1">
                          <div className="text-gray-500 mb-2 border-b pb-1 font-medium">主角成长与情绪</div>
                          <div className="flex"><span className="text-gray-500 w-20">主角目标：</span><span className="flex-1 text-gray-800">{toText(currentEntry.protagonist_goal) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">成长弧线：</span><span className="flex-1 text-gray-800">{toText(currentEntry.protagonist_arc) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">情绪节奏：</span><span className="flex-1 text-gray-800">{toText(currentEntry.emotional_rhythm) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">冲突升级：</span><span className="flex-1 text-gray-800">{currentEntry.conflict_escalation_vs_prev === null ? '-' : toText(currentEntry.conflict_escalation_vs_prev)}</span></div>
                        </div>
                        <div className="border border-gray-200 rounded-lg p-3 text-sm space-y-1">
                          <div className="text-gray-500 mb-2 border-b pb-1 font-medium">卷首与卷尾</div>
                          <div className="flex"><span className="text-gray-500 w-20">开篇切入：</span><span className="flex-1 text-gray-800">{toText(opening.entry_point) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">承接前卷：</span><span className="flex-1 text-gray-800">{opening.inherit_from_prev === null ? '-' : toText(opening.inherit_from_prev)}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">新目标：</span><span className="flex-1 text-gray-800">{toText(opening.new_goal_established) || '-'}</span></div>
                          <div className="flex mt-2"><span className="text-gray-500 w-20">目标结果：</span><span className="flex-1 text-gray-800">{toText(ending.goal_result) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">结果细节：</span><span className="flex-1 text-gray-800">{toText(ending.goal_result_detail) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">本卷收束：</span><span className="flex-1 text-gray-800">{toText(ending.convergence) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">新危机：</span><span className="flex-1 text-gray-800">{toText(ending.new_hidden_danger) || '-'}</span></div>
                          <div className="flex"><span className="text-gray-500 w-20">悬念类型：</span><span className="flex-1 text-gray-800">{toText(ending.cliffhanger_type) || '-'}</span></div>
                        </div>
                      </div>

                      <div className="border border-gray-200 rounded-lg p-3">
                        <div className="text-sm font-medium text-gray-700 mb-2">关键角色</div>
                        <div className="space-y-2">
                          {toArr(currentEntry.key_characters).map((item, idx) => (
                            <div key={`k-${idx}`} className="bg-gray-50 rounded-md p-2 text-sm flex gap-4">
                              <div className="w-32 font-medium text-indigo-600">{toText(item?.name) || '-'}</div>
                              <div className="w-32 text-gray-600">{toText(item?.role_in_volume) || '-'}</div>
                              <div className="flex-1 text-gray-800">{toText(item?.arc_in_volume) || '-'}</div>
                            </div>
                          ))}
                          {toArr(currentEntry.key_characters).length === 0 && <div className="text-sm text-gray-400">暂无数据</div>}
                        </div>
                      </div>

                      <div className="border border-gray-200 rounded-lg p-3">
                        <div className="text-sm font-medium text-gray-700 mb-2">剧情块划分</div>
                        <div className="space-y-3">
                          {toArr(currentEntry.plot_blocks).map((item, idx) => (
                            <div key={`pb-${idx}`} className="bg-gray-50 rounded-md p-3 text-sm">
                              <div className="flex items-center gap-3 mb-2 border-b border-gray-200 pb-2">
                                <span className="font-semibold text-gray-800">块 {toText(item?.block_index)}：{toText(item?.block_title) || '-'}</span>
                                <span className="text-xs bg-indigo-100 text-indigo-700 px-2 py-0.5 rounded">基调: {toText(item?.tone) || '-'}</span>
                                <span className="text-xs bg-gray-200 text-gray-700 px-2 py-0.5 rounded">预计 {toText(item?.estimated_chapters) || '0'} 章</span>
                                <span className="text-xs text-gray-400 ml-auto">ID: {toText(item?.block_id) || '-'}</span>
                              </div>
                              <div className="space-y-1">
                                <div className="flex"><span className="text-gray-500 w-16">核心事件:</span><span className="flex-1 text-gray-800 font-medium">{toText(item?.core_event) || '-'}</span></div>
                                <div className="flex"><span className="text-gray-500 w-16">详细描述:</span><span className="flex-1 text-gray-700">{toText(item?.detail) || '-'}</span></div>
                                <div className="flex mt-1 pt-1"><span className="text-gray-500 w-16">入钩:</span><span className="flex-1 text-gray-600">{toText(item?.hook_in) || '-'}</span></div>
                                <div className="flex"><span className="text-gray-500 w-16">出钩:</span><span className="flex-1 text-gray-600">{toText(item?.hook_out) || '-'}</span></div>
                              </div>
                            </div>
                          ))}
                          {toArr(currentEntry.plot_blocks).length === 0 && <div className="text-sm text-gray-400">暂无数据</div>}
                        </div>
                      </div>

                      <div className="grid grid-cols-2 gap-4">
                        <div className="border border-gray-200 rounded-lg p-3">
                          <div className="text-sm font-medium text-gray-700 mb-2">本卷埋下的伏笔</div>
                          <div className="space-y-2">
                            {toArr(currentEntry.foreshadowing).map((item, idx) => (
                              <div key={`fs-${idx}`} className="bg-gray-50 rounded-md p-2 text-sm">
                                <div className="flex justify-between mb-1">
                                  <span className="text-xs text-gray-500">ID: {toText(item?.foreshadowing_id) || '-'}</span>
                                  <span className="text-xs text-indigo-600">预计触发: {toText(item?.expected_trigger_volume) || '-'}</span>
                                </div>
                                <div className="text-gray-800">{toText(item?.content) || '-'}</div>
                              </div>
                            ))}
                            {toArr(currentEntry.foreshadowing).length === 0 && <div className="text-sm text-gray-400">暂无数据</div>}
                          </div>
                        </div>
                        <div className="border border-gray-200 rounded-lg p-3">
                          <div className="text-sm font-medium text-gray-700 mb-2">本卷触发的伏笔</div>
                          <div className="space-y-2">
                            {toArr(currentEntry.foreshadowing_triggered).map((item, idx) => (
                              <div key={`fst-${idx}`} className="bg-gray-50 rounded-md p-2 text-sm">
                                <div className="text-xs text-gray-500 mb-1">触发 ID: {toText(item?.foreshadowing_id) || '-'}</div>
                                <div className="text-gray-800">{toText(item?.trigger_description) || '-'}</div>
                              </div>
                            ))}
                            {toArr(currentEntry.foreshadowing_triggered).length === 0 && <div className="text-sm text-gray-400">暂无数据</div>}
                          </div>
                        </div>
                      </div>

                      <div className="grid grid-cols-2 gap-4">
                        <div className="border border-gray-200 rounded-lg p-3">
                          <div className="text-sm font-medium text-gray-700 mb-2">卷间关联 (全局)</div>
                          <div className="space-y-2">
                            {toArr(normalizedDoc.inter_volume_connections).map((item, idx) => (
                              <div key={`ivc-${idx}`} className="bg-gray-50 rounded-md p-2 text-sm">
                                <div className="flex items-center gap-2 mb-1">
                                  <span className="font-medium text-gray-700">{toText(item?.from_volume) || '-'}</span>
                                  <span className="text-gray-400">→</span>
                                  <span className="font-medium text-gray-700">{toText(item?.to_volume) || '-'}</span>
                                  <span className="text-xs bg-blue-50 text-blue-600 px-2 py-0.5 rounded ml-auto">{toText(item?.connection_type) || '-'}</span>
                                </div>
                                <div className="text-gray-600">{toText(item?.description) || '-'}</div>
                              </div>
                            ))}
                            {toArr(normalizedDoc.inter_volume_connections).length === 0 && <div className="text-sm text-gray-400">暂无数据</div>}
                          </div>
                        </div>
                        <div className="border border-gray-200 rounded-lg p-3">
                          <div className="text-sm font-medium text-gray-700 mb-2">全局伏笔追踪 (全局)</div>
                          <div className="space-y-2">
                            {toArr(normalizedDoc.global_foreshadowing_map).map((item, idx) => (
                              <div key={`gfm-${idx}`} className="bg-gray-50 rounded-md p-2 text-sm">
                                <div className="flex items-center gap-2 mb-1 flex-wrap">
                                  <span className="text-xs text-gray-500">ID: {toText(item?.foreshadowing_id) || '-'}</span>
                                  <span className={`text-xs px-2 py-0.5 rounded ml-auto ${item?.status?.includes('已触发') ? 'bg-green-50 text-green-600' : 'bg-amber-50 text-amber-600'}`}>{toText(item?.status) || '-'}</span>
                                </div>
                                <div className="text-gray-800 mb-1">{toText(item?.content) || '-'}</div>
                                <div className="flex gap-4 text-xs text-gray-500">
                                  <span>埋伏于: {toText(item?.planted_in_volume) || '-'}</span>
                                  <span>预计触发: {toText(item?.expected_trigger_volume) || '-'}</span>
                                </div>
                              </div>
                            ))}
                            {toArr(normalizedDoc.global_foreshadowing_map).length === 0 && <div className="text-sm text-gray-400">暂无数据</div>}
                          </div>
                        </div>
                      </div>
                    </div>
                  ) : null}
                </div>
              );
            })}
          </div>
        ) : (
          <div className="text-center py-8 text-gray-400">
            <Layers className="w-10 h-10 mx-auto mb-2 opacity-50" />
            <p>暂无分卷大纲</p>
            <p className="text-sm mt-1">{masterOutline ? '点击“新增分卷”或“AI 生成”开始' : '请先完成总大纲'}</p>
          </div>
        )}
      </div>
    );
  };

  // 渲染章节细纲
  const renderChapterOutlines = () => {
    const sortedVolumes = [...volumeOutlines].sort((a, b) => Number(a.volume_number || 0) - Number(b.volume_number || 0));
    const getVolumePlanNumbers = (volume) =>
      Array.from(
        new Set(
          toArr(volume?.chapter_plans)
            .map((item) => toPositiveInt(item?.chapter_number, 0))
            .filter((num) => num > 0),
        ),
      ).sort((a, b) => a - b);

    const currentVol = sortedVolumes.find((v) => Number(v?.volume_number || 0) === Number(selectedVolumeFilter || 0)) || sortedVolumes[0] || null;
    const currentPlanNumbers = getVolumePlanNumbers(currentVol);

    let chapterOptions = [];
    if (currentPlanNumbers.length > 0) {
      chapterOptions = [...currentPlanNumbers];
    } else if (currentVol) {
      const currentVolNo = Number(currentVol?.volume_number || 1);
      let startChapter = 1;
      for (const volume of sortedVolumes) {
        const volumeNo = Number(volume?.volume_number || 0);
        if (volumeNo >= currentVolNo) break;
        const planNumbers = getVolumePlanNumbers(volume);
        if (planNumbers.length > 0) {
          startChapter = Math.max(startChapter, Math.max(...planNumbers) + 1);
          continue;
        }
        const volDoc = readVolumeDoc(volume);
        const volList = toArr(toObj(volDoc).volume_list);
        const estimated = toPositiveInt(toObj(volList[0]).scale?.estimated_chapters, 0);
        startChapter += estimated > 0 ? estimated : 50;
      }

      const currentDoc = readVolumeDoc(currentVol);
      const currentList = toArr(toObj(currentDoc).volume_list);
      const estimatedCount = toPositiveInt(toObj(currentList[0]).scale?.estimated_chapters, 0) || 50;
      chapterOptions = Array.from({ length: estimatedCount }, (_, idx) => startChapter + idx);
    } else {
      const maxChapterNumber = Math.max(
        100,
        toPositiveInt(selectedChapter, 1),
        ...chapterOutlines.map((item) => Number(item?.chapter_number || 0)),
      );
      chapterOptions = Array.from({ length: maxChapterNumber }, (_, idx) => idx + 1);
    }

    const existingChapterNumbers = chapterOutlines
      .map((item) => toPositiveInt(item?.chapter_number, 0))
      .filter((num) => num > 0);
    chapterOptions = Array.from(new Set([...chapterOptions, ...existingChapterNumbers])).sort((a, b) => a - b);
    if (chapterOptions.length === 0) {
      chapterOptions = [1];
    }
    if (!chapterOptions.includes(Number(selectedChapter || 0))) {
      setTimeout(() => setSelectedChapter(chapterOptions[0]), 0);
    }

    const selectedOutline = chapterOutlines.find((c) => Number(c?.chapter_number || 0) === Number(selectedChapter || 0));

    return (
      <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
        <div className="flex flex-col gap-4 mb-6">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-semibold text-gray-800">章节细纲 (L3)</h3>
            <div className="flex items-center gap-2">
              {selectedOutline ? (
                <>
                  <button
                    onClick={() => openFormEditor('chapter', 'edit', `编辑第${selectedChapter}章细纲`, selectedOutline, { chapter_number: selectedChapter })}
                    className="flex items-center gap-2 px-3 py-2 border border-gray-300 bg-white text-gray-700 rounded-lg hover:bg-gray-50"
                  >
                    <Edit3 className="w-4 h-4" />
                    编辑
                  </button>
                  <button
                    onClick={() => openDeleteConfirm('chapter', { chapter_number: selectedChapter })}
                    className="flex items-center gap-2 px-3 py-2 border border-red-300 bg-red-50 text-red-700 rounded-lg hover:bg-red-100"
                  >
                    <Trash2 className="w-4 h-4" />
                    删除
                  </button>
                </>
              ) : (
                <button
                  onClick={() => openFormEditor('chapter', 'create', `新建第${selectedChapter}章细纲`, null, { chapter_number: selectedChapter })}
                  className="flex items-center gap-2 px-3 py-2 border border-gray-300 bg-white text-gray-700 rounded-lg hover:bg-gray-50"
                >
                  <Plus className="w-4 h-4" />
                  新建
                </button>
              )}
              <button
                onClick={() => reviewChapter(selectedChapter)}
                className="flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700"
              >
                <CheckCircle className="w-4 h-4" />
                QA 审查
              </button>
              <button
                onClick={() => generateChapterOutline(selectedChapter)}
                disabled={generating}
                className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50"
              >
                {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
                AI 生成
              </button>
            </div>
          </div>
          
          <div className="flex items-center justify-between bg-gray-50 p-3 rounded-lg border border-gray-200">
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-2">
                <span className="text-sm text-gray-600 font-medium">所属分卷:</span>
                <select
                  value={selectedVolumeFilter}
                  onChange={(e) => {
                    setSelectedVolumeFilter(Number(e.target.value));
                    setBatchDeleteMode(false);
                    setSelectedChaptersForDelete([]);
                  }}
                  className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm bg-white min-w-[150px]"
                >
                  {sortedVolumes.length > 0 ? (
                    sortedVolumes.map(v => {
                      const doc = readVolumeDoc(v);
                      const list = toArr(toObj(doc).volume_list);
                      const title = list.length > 0 ? list[0].volume_title : '';
                      return (
                        <option key={v.volume_number} value={v.volume_number}>
                          第{v.volume_number}卷 {title ? `- ${title}` : ''}
                        </option>
                      );
                    })
                  ) : (
                    <option value={1}>默认分卷</option>
                  )}
                </select>
              </div>
              
              {!batchDeleteMode && (
                <>
                  <div className="w-px h-6 bg-gray-300"></div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm text-gray-600 font-medium">选择章节:</span>
                    <select
                      value={selectedChapter}
                      onChange={(e) => setSelectedChapter(Number(e.target.value))}
                      className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm bg-white min-w-[120px]"
                    >
                      {chapterOptions.map(n => (
                        <option key={n} value={n}>第 {n} 章</option>
                      ))}
                    </select>
                  </div>
                </>
              )}
            </div>

            <div className="flex items-center gap-2">
              {batchDeleteMode ? (
                <>
                  <button
                    onClick={() => {
                      if (selectedChaptersForDelete.length === chapterOptions.length) {
                        setSelectedChaptersForDelete([]);
                      } else {
                        setSelectedChaptersForDelete([...chapterOptions]);
                      }
                    }}
                    className="text-sm px-3 py-1.5 text-gray-600 hover:text-gray-900"
                  >
                    {selectedChaptersForDelete.length === chapterOptions.length ? '取消全选' : '全选本卷'}
                  </button>
                  <button
                    onClick={() => {
                      setBatchDeleteMode(false);
                      setSelectedChaptersForDelete([]);
                    }}
                    className="text-sm px-3 py-1.5 text-gray-600 hover:text-gray-900"
                  >
                    取消
                  </button>
                  <button
                    onClick={() => {
                      if (selectedChaptersForDelete.length > 0) {
                        openDeleteConfirm('chapter_batch', { chapter_numbers: selectedChaptersForDelete });
                      }
                    }}
                    disabled={selectedChaptersForDelete.length === 0}
                    className="text-sm px-3 py-1.5 bg-red-600 text-white rounded hover:bg-red-700 disabled:opacity-50"
                  >
                    确认删除 ({selectedChaptersForDelete.length})
                  </button>
                </>
              ) : (
                <button
                  onClick={() => setBatchDeleteMode(true)}
                  className="text-sm px-3 py-1.5 text-red-600 hover:bg-red-50 rounded"
                >
                  批量删除
                </button>
              )}
            </div>
          </div>
        </div>

        {batchDeleteMode ? (
          <div className="grid grid-cols-4 sm:grid-cols-6 md:grid-cols-8 gap-3">
            {chapterOptions.map(n => {
              const hasOutline = chapterOutlines.some(c => c.chapter_number === n);
              const isSelected = selectedChaptersForDelete.includes(n);
              return (
                <button
                  key={n}
                  onClick={() => {
                    if (isSelected) {
                      setSelectedChaptersForDelete(prev => prev.filter(id => id !== n));
                    } else {
                      setSelectedChaptersForDelete(prev => [...prev, n]);
                    }
                  }}
                  className={`p-3 rounded-lg border text-center transition-colors ${
                    isSelected 
                      ? 'border-red-500 bg-red-50 text-red-700' 
                      : hasOutline 
                        ? 'border-gray-300 bg-white hover:border-red-300 hover:bg-red-50' 
                        : 'border-gray-200 bg-gray-50 text-gray-400 opacity-60'
                  }`}
                  disabled={!hasOutline && !isSelected}
                >
                  第 {n} 章
                </button>
              );
            })}
          </div>
        ) : selectedOutline ? (
          <div className="space-y-6">
            {/* 基本信息 */}
            <div className="grid grid-cols-3 gap-4">
              <div className="bg-gray-50 p-4 rounded-lg">
                <span className="text-xs text-gray-500">标题</span>
                <p className="text-gray-800 font-medium mt-1">{selectedOutline.title || '未命名'}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg">
                <span className="text-xs text-gray-500">字数预算</span>
                <p className="text-gray-800 font-medium mt-1">{selectedOutline.word_budget?.toLocaleString() || 3000} 字</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg">
                <span className="text-xs text-gray-500">可写性评分</span>
                <div className="flex items-center gap-2 mt-1">
                  <span className="text-2xl font-bold text-indigo-600">{selectedOutline.writability_score || 0}</span>
                  <span className="text-xs text-gray-400">/10</span>
                </div>
              </div>
            </div>

            {/* 摘要 */}
            <div>
              <label className="block text-sm font-medium text-gray-500 mb-2">章节摘要</label>
              <p className="text-gray-700 bg-gray-50 p-3 rounded-lg">{selectedOutline.summary || '暂无摘要'}</p>
            </div>

            {/* Beat 列表 */}
            {selectedOutline.beats && selectedOutline.beats.length > 0 && (
              <div>
                <label className="block text-sm font-medium text-gray-500 mb-3">Beat 节奏</label>
                <div className="space-y-3">
                  {selectedOutline.beats.map((beat, idx) => (
                    <div key={idx} className="border border-gray-200 rounded-lg p-4 hover:border-indigo-300 transition-colors">
                      <div className="flex items-center justify-between mb-2">
                        <div className="flex items-center gap-3">
                          <span className="w-8 h-8 bg-indigo-100 text-indigo-600 rounded-full flex items-center justify-center font-medium">
                            {beat.beat_number}
                          </span>
                          <span className={`px-2 py-1 text-xs rounded border ${BEAT_TYPE_COLORS[beat.type] || 'bg-gray-100 text-gray-700'}`}>
                            {beat.type}
                          </span>
                          <span className={`px-2 py-1 text-xs rounded ${MOOD_COLORS[beat.mood] || 'bg-gray-100 text-gray-700'}`}>
                            {beat.mood}
                          </span>
                        </div>
                        <span className="text-xs text-gray-400">{beat.word_budget || 500} 字</span>
                      </div>
                      <p className="text-gray-700 ml-11">{beat.content}</p>
                      {beat.tone && (
                        <div className="ml-11 mt-2">
                          <span className="text-xs text-gray-400">语调：{beat.tone}</span>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* 章节目标 */}
            {selectedOutline.chapter_goals && selectedOutline.chapter_goals.length > 0 && (
              <div>
                <label className="block text-sm font-medium text-gray-500 mb-2">章节目标</label>
                <div className="flex flex-wrap gap-2">
                  {selectedOutline.chapter_goals.map((goal, idx) => (
                    <span key={idx} className="px-3 py-1 bg-indigo-50 text-indigo-700 rounded-full text-sm">
                      ✓ {goal}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* 涉及角色 */}
            {selectedOutline.involved_characters && selectedOutline.involved_characters.length > 0 && (
              <div>
                <label className="block text-sm font-medium text-gray-500 mb-2">涉及角色</label>
                <div className="flex flex-wrap gap-2">
                  {selectedOutline.involved_characters.map((char, idx) => (
                    <span key={idx} className="px-3 py-1 bg-purple-50 text-purple-700 rounded-full text-sm">
                      {typeof char === 'string' ? char : (char.name || JSON.stringify(char))}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="text-center py-12 text-gray-400">
            <FileText className="w-12 h-12 mx-auto mb-3 opacity-50" />
            <p>暂无章节细纲</p>
            <p className="text-sm mt-1">点击"AI 生成"按钮自动生成第{selectedChapter}章细纲</p>
          </div>
        )}
      </div>
    );
  };

  const renderFormEditorContent = () => {
    if (formEditorLevel === 'master') {
      const master = toObj(formEditorValues.master_outline);
      const basicInfo = toObj(master.basic_info);
      const coreConcept = toObj(master.core_concept);
      const coreAppeal = toObj(coreConcept.core_appeal);
      const worldRules = toObj(master.world_rules);
      const protagonist = toObj(master.protagonist);
      const conflict = toObj(master.global_conflict_structure);
      const threeAct = toObj(master.three_act_structure);
      const actOne = toObj(threeAct.act_one);
      const actTwo = toObj(threeAct.act_two);
      const actThree = toObj(threeAct.act_three);
      const emotional = toObj(master.emotional_rhythm_blueprint);
      const seriesPotential = toObj(master.series_potential);
      return (
        <div className="space-y-6">
          <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-3 text-xs leading-5 text-indigo-700">
            结构化编辑模式：所有字段对应标准 schema，未填写字段会按空值持久化。
          </div>

          <div className="rounded-lg border border-gray-200 p-4 space-y-4">
            <h4 className="font-medium text-gray-800">basic_info</h4>
            <div className="grid grid-cols-2 gap-3">
              <label className="text-sm text-gray-600">title<input value={basicInfo.title || ''} onChange={(e) => updateNestedFormValue('master_outline', 'basic_info.title', e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">genre<input value={basicInfo.genre || ''} onChange={(e) => updateNestedFormValue('master_outline', 'basic_info.genre', e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">target_word_count<input type="number" min="0" value={basicInfo.target_word_count || 0} onChange={(e) => updateNestedFormValue('master_outline', 'basic_info.target_word_count', toNumberOr(e.target.value, 0))} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">target_audience<input value={basicInfo.target_audience || ''} onChange={(e) => updateNestedFormValue('master_outline', 'basic_info.target_audience', e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">narrative_perspective<input value={basicInfo.narrative_perspective || ''} onChange={(e) => updateNestedFormValue('master_outline', 'basic_info.narrative_perspective', e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">narrative_tone<input value={basicInfo.narrative_tone || ''} onChange={(e) => updateNestedFormValue('master_outline', 'basic_info.narrative_tone', e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
            </div>
            <label className="text-sm text-gray-600">sub_genre（每行一项）
              <textarea value={stringifyLineList(basicInfo.sub_genre)} onChange={(e) => updateNestedFormValue('master_outline', 'basic_info.sub_genre', parseLineList(e.target.value))} className="mt-1 min-h-[88px] w-full rounded border border-gray-300 px-3 py-2" />
            </label>
          </div>

          <div className="rounded-lg border border-gray-200 p-4 space-y-4">
            <h4 className="font-medium text-gray-800">core_concept</h4>
            <label className="text-sm text-gray-600">logline<textarea value={coreConcept.logline || ''} onChange={(e) => updateNestedFormValue('master_outline', 'core_concept.logline', e.target.value)} className="mt-1 min-h-[72px] w-full rounded border border-gray-300 px-3 py-2" /></label>
            <label className="text-sm text-gray-600">core_theme<textarea value={coreConcept.core_theme || ''} onChange={(e) => updateNestedFormValue('master_outline', 'core_concept.core_theme', e.target.value)} className="mt-1 min-h-[72px] w-full rounded border border-gray-300 px-3 py-2" /></label>
            <label className="text-sm text-gray-600">sub_themes（每行一项）
              <textarea value={stringifyLineList(coreConcept.sub_themes)} onChange={(e) => updateNestedFormValue('master_outline', 'core_concept.sub_themes', parseLineList(e.target.value))} className="mt-1 min-h-[72px] w-full rounded border border-gray-300 px-3 py-2" />
            </label>
            <div className="grid grid-cols-3 gap-3">
              <label className="text-sm text-gray-600">power_fantasy<textarea value={coreAppeal.power_fantasy || ''} onChange={(e) => updateNestedFormValue('master_outline', 'core_concept.core_appeal.power_fantasy', e.target.value)} className="mt-1 min-h-[72px] w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">emotional_core<textarea value={coreAppeal.emotional_core || ''} onChange={(e) => updateNestedFormValue('master_outline', 'core_concept.core_appeal.emotional_core', e.target.value)} className="mt-1 min-h-[72px] w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">unique_selling_point<textarea value={coreAppeal.unique_selling_point || ''} onChange={(e) => updateNestedFormValue('master_outline', 'core_concept.core_appeal.unique_selling_point', e.target.value)} className="mt-1 min-h-[72px] w-full rounded border border-gray-300 px-3 py-2" /></label>
            </div>
          </div>

          <div className="rounded-lg border border-gray-200 p-4 space-y-4">
            <h4 className="font-medium text-gray-800">world_rules</h4>
            <div className="grid grid-cols-2 gap-3">
              <label className="text-sm text-gray-600">core_system<textarea value={worldRules.core_system || ''} onChange={(e) => updateNestedFormValue('master_outline', 'world_rules.core_system', e.target.value)} className="mt-1 min-h-[72px] w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">power_ceiling<textarea value={worldRules.power_ceiling || ''} onChange={(e) => updateNestedFormValue('master_outline', 'world_rules.power_ceiling', e.target.value)} className="mt-1 min-h-[72px] w-full rounded border border-gray-300 px-3 py-2" /></label>
            </div>
            <label className="text-sm text-gray-600">hard_rules（每行一项）
              <textarea value={stringifyLineList(worldRules.hard_rules)} onChange={(e) => updateNestedFormValue('master_outline', 'world_rules.hard_rules', parseLineList(e.target.value))} className="mt-1 min-h-[90px] w-full rounded border border-gray-300 px-3 py-2" />
            </label>
            <label className="text-sm text-gray-600">narrative_forbidden_zones（每行一项）
              <textarea value={stringifyLineList(worldRules.narrative_forbidden_zones)} onChange={(e) => updateNestedFormValue('master_outline', 'world_rules.narrative_forbidden_zones', parseLineList(e.target.value))} className="mt-1 min-h-[90px] w-full rounded border border-gray-300 px-3 py-2" />
            </label>
          </div>

          <div className="rounded-lg border border-gray-200 p-4 space-y-4">
            <h4 className="font-medium text-gray-800">protagonist</h4>
            <div className="grid grid-cols-3 gap-3">
              <label className="text-sm text-gray-600">name<input value={protagonist.name || ''} onChange={(e) => updateNestedFormValue('master_outline', 'protagonist.name', e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">starting_state<input value={protagonist.starting_state || ''} onChange={(e) => updateNestedFormValue('master_outline', 'protagonist.starting_state', e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">ending_state<input value={protagonist.ending_state || ''} onChange={(e) => updateNestedFormValue('master_outline', 'protagonist.ending_state', e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <label className="text-sm text-gray-600">core_wound<textarea value={protagonist.core_wound || ''} onChange={(e) => updateNestedFormValue('master_outline', 'protagonist.core_wound', e.target.value)} className="mt-1 min-h-[68px] w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">core_desire<textarea value={protagonist.core_desire || ''} onChange={(e) => updateNestedFormValue('master_outline', 'protagonist.core_desire', e.target.value)} className="mt-1 min-h-[68px] w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">core_need<textarea value={protagonist.core_need || ''} onChange={(e) => updateNestedFormValue('master_outline', 'protagonist.core_need', e.target.value)} className="mt-1 min-h-[68px] w-full rounded border border-gray-300 px-3 py-2" /></label>
            </div>
            <label className="text-sm text-gray-600">fatal_flaw<textarea value={protagonist.fatal_flaw || ''} onChange={(e) => updateNestedFormValue('master_outline', 'protagonist.fatal_flaw', e.target.value)} className="mt-1 min-h-[68px] w-full rounded border border-gray-300 px-3 py-2" /></label>

            <div className="rounded border border-gray-200 p-3">
              <div className="mb-2 flex items-center justify-between">
                <span className="text-sm font-medium text-gray-700">growth_arc_stages</span>
                <button type="button" onClick={() => addNestedArrayItem('master_outline', 'protagonist.growth_arc_stages', createEmptyGrowthArcStage)} className="inline-flex items-center gap-1 rounded border border-gray-300 px-2 py-1 text-xs"><Plus className="h-3.5 w-3.5" />新增</button>
              </div>
              <div className="space-y-2">
                {toArr(protagonist.growth_arc_stages).map((item, idx) => (
                  <div key={`ga-${idx}`} className="grid grid-cols-[80px,1fr,1fr,1fr,auto] gap-2">
                    <input type="number" min="1" value={item?.stage || idx + 1} onChange={(e) => updateNestedArrayItem('master_outline', 'protagonist.growth_arc_stages', idx, 'stage', toNumberOr(e.target.value, idx + 1))} className="rounded border border-gray-300 px-2 py-1.5" />
                    <input value={item?.description || ''} onChange={(e) => updateNestedArrayItem('master_outline', 'protagonist.growth_arc_stages', idx, 'description', e.target.value)} placeholder="description" className="rounded border border-gray-300 px-2 py-1.5" />
                    <input value={item?.trigger || ''} onChange={(e) => updateNestedArrayItem('master_outline', 'protagonist.growth_arc_stages', idx, 'trigger', e.target.value)} placeholder="trigger" className="rounded border border-gray-300 px-2 py-1.5" />
                    <input value={item?.internal_change || ''} onChange={(e) => updateNestedArrayItem('master_outline', 'protagonist.growth_arc_stages', idx, 'internal_change', e.target.value)} placeholder="internal_change" className="rounded border border-gray-300 px-2 py-1.5" />
                    <button type="button" onClick={() => removeNestedArrayItem('master_outline', 'protagonist.growth_arc_stages', idx, createEmptyGrowthArcStage)} className="rounded border border-red-300 px-2 py-1.5 text-red-700"><Trash2 className="h-3.5 w-3.5" /></button>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="rounded-lg border border-gray-200 p-4 space-y-4">
            <h4 className="font-medium text-gray-800">core_characters</h4>
            <button type="button" onClick={() => addNestedArrayItem('master_outline', 'core_characters', createEmptyCoreCharacter)} className="inline-flex items-center gap-1 rounded border border-gray-300 px-2 py-1 text-xs"><Plus className="h-3.5 w-3.5" />新增角色</button>
            <div className="space-y-2">
              {toArr(master.core_characters).map((item, idx) => (
                <div key={`cc-${idx}`} className="grid grid-cols-7 gap-2">
                  {['name', 'role_type', 'relationship_to_protagonist', 'function_in_story', 'arc_summary', 'entry_timing', 'exit_timing'].map((field) => (
                    <input key={`${field}-${idx}`} value={item?.[field] || ''} onChange={(e) => updateNestedArrayItem('master_outline', 'core_characters', idx, field, e.target.value)} placeholder={field} className="rounded border border-gray-300 px-2 py-1.5" />
                  ))}
                  <button type="button" onClick={() => removeNestedArrayItem('master_outline', 'core_characters', idx, createEmptyCoreCharacter)} className="rounded border border-red-300 px-2 py-1.5 text-red-700"><Trash2 className="h-3.5 w-3.5" /></button>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-gray-200 p-4 space-y-4">
            <h4 className="font-medium text-gray-800">global_conflict_structure</h4>
            <div className="grid grid-cols-2 gap-3">
              {['surface_conflict', 'deep_conflict', 'internal_conflict', 'antagonist_logic'].map((field) => (
                <label key={field} className="text-sm text-gray-600">{field}
                  <textarea value={conflict[field] || ''} onChange={(e) => updateNestedFormValue('master_outline', `global_conflict_structure.${field}`, e.target.value)} className="mt-1 min-h-[68px] w-full rounded border border-gray-300 px-3 py-2" />
                </label>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-gray-200 p-4 space-y-4">
            <h4 className="font-medium text-gray-800">three_act_structure</h4>
            <div className="grid grid-cols-3 gap-3">
              <div className="rounded border border-gray-200 p-2 space-y-2">
                <div className="text-xs text-gray-500">act_one</div>
                {['scope', 'core_mission', 'inciting_incident', 'first_plot_point', 'key_events_summary'].map((field) => (
                  <input key={field} value={actOne[field] || ''} onChange={(e) => updateNestedFormValue('master_outline', `three_act_structure.act_one.${field}`, e.target.value)} placeholder={field} className="w-full rounded border border-gray-300 px-2 py-1.5" />
                ))}
              </div>
              <div className="rounded border border-gray-200 p-2 space-y-2">
                <div className="text-xs text-gray-500">act_two</div>
                {['scope', 'core_mission', 'midpoint', 'lowest_point', 'key_events_summary'].map((field) => (
                  <input key={field} value={actTwo[field] || ''} onChange={(e) => updateNestedFormValue('master_outline', `three_act_structure.act_two.${field}`, e.target.value)} placeholder={field} className="w-full rounded border border-gray-300 px-2 py-1.5" />
                ))}
              </div>
              <div className="rounded border border-gray-200 p-2 space-y-2">
                <div className="text-xs text-gray-500">act_three</div>
                {['scope', 'core_mission', 'climax', 'resolution', 'emotional_landing'].map((field) => (
                  <input key={field} value={actThree[field] || ''} onChange={(e) => updateNestedFormValue('master_outline', `three_act_structure.act_three.${field}`, e.target.value)} placeholder={field} className="w-full rounded border border-gray-300 px-2 py-1.5" />
                ))}
              </div>
            </div>
          </div>

          <div className="rounded-lg border border-gray-200 p-4 space-y-4">
            <h4 className="font-medium text-gray-800">global_foreshadowing_seeds</h4>
            <button type="button" onClick={() => addNestedArrayItem('master_outline', 'global_foreshadowing_seeds', createEmptyMasterForeshadowingSeed)} className="inline-flex items-center gap-1 rounded border border-gray-300 px-2 py-1 text-xs"><Plus className="h-3.5 w-3.5" />新增伏笔</button>
            <div className="space-y-2">
              {toArr(master.global_foreshadowing_seeds).map((item, idx) => (
                <div key={`mfs-${idx}`} className="grid grid-cols-[150px,1fr,180px,180px,1fr,auto] gap-2">
                  <input value={item?.foreshadowing_id || ''} onChange={(e) => updateNestedArrayItem('master_outline', 'global_foreshadowing_seeds', idx, 'foreshadowing_id', e.target.value)} placeholder="foreshadowing_id" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.content || ''} onChange={(e) => updateNestedArrayItem('master_outline', 'global_foreshadowing_seeds', idx, 'content', e.target.value)} placeholder="content" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.plant_timing || ''} onChange={(e) => updateNestedArrayItem('master_outline', 'global_foreshadowing_seeds', idx, 'plant_timing', e.target.value)} placeholder="plant_timing" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.trigger_timing || ''} onChange={(e) => updateNestedArrayItem('master_outline', 'global_foreshadowing_seeds', idx, 'trigger_timing', e.target.value)} placeholder="trigger_timing" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.significance || ''} onChange={(e) => updateNestedArrayItem('master_outline', 'global_foreshadowing_seeds', idx, 'significance', e.target.value)} placeholder="significance" className="rounded border border-gray-300 px-2 py-1.5" />
                  <button type="button" onClick={() => removeNestedArrayItem('master_outline', 'global_foreshadowing_seeds', idx, createEmptyMasterForeshadowingSeed)} className="rounded border border-red-300 px-2 py-1.5 text-red-700"><Trash2 className="h-3.5 w-3.5" /></button>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-gray-200 p-4 space-y-4">
            <h4 className="font-medium text-gray-800">emotional_rhythm_blueprint / series_potential</h4>
            <label className="text-sm text-gray-600">overall_tone_curve<textarea value={emotional.overall_tone_curve || ''} onChange={(e) => updateNestedFormValue('master_outline', 'emotional_rhythm_blueprint.overall_tone_curve', e.target.value)} className="mt-1 min-h-[72px] w-full rounded border border-gray-300 px-3 py-2" /></label>
            <label className="text-sm text-gray-600">pacing_notes<textarea value={emotional.pacing_notes || ''} onChange={(e) => updateNestedFormValue('master_outline', 'emotional_rhythm_blueprint.pacing_notes', e.target.value)} className="mt-1 min-h-[72px] w-full rounded border border-gray-300 px-3 py-2" /></label>
            <button type="button" onClick={() => addNestedArrayItem('master_outline', 'emotional_rhythm_blueprint.key_emotional_peaks', createEmptyEmotionalPeak)} className="inline-flex items-center gap-1 rounded border border-gray-300 px-2 py-1 text-xs"><Plus className="h-3.5 w-3.5" />新增情绪峰值</button>
            <div className="space-y-2">
              {toArr(emotional.key_emotional_peaks).map((item, idx) => (
                <div key={`ep-${idx}`} className="grid grid-cols-[1fr,1fr,2fr,auto] gap-2">
                  <input value={item?.timing || ''} onChange={(e) => updateNestedArrayItem('master_outline', 'emotional_rhythm_blueprint.key_emotional_peaks', idx, 'timing', e.target.value)} placeholder="timing" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.type || ''} onChange={(e) => updateNestedArrayItem('master_outline', 'emotional_rhythm_blueprint.key_emotional_peaks', idx, 'type', e.target.value)} placeholder="type" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.description || ''} onChange={(e) => updateNestedArrayItem('master_outline', 'emotional_rhythm_blueprint.key_emotional_peaks', idx, 'description', e.target.value)} placeholder="description" className="rounded border border-gray-300 px-2 py-1.5" />
                  <button type="button" onClick={() => removeNestedArrayItem('master_outline', 'emotional_rhythm_blueprint.key_emotional_peaks', idx, createEmptyEmotionalPeak)} className="rounded border border-red-300 px-2 py-1.5 text-red-700"><Trash2 className="h-3.5 w-3.5" /></button>
                </div>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <label className="text-sm text-gray-600">is_standalone
                <select value={seriesPotential.is_standalone ? 'true' : 'false'} onChange={(e) => updateNestedFormValue('master_outline', 'series_potential.is_standalone', e.target.value === 'true')} className="mt-1 w-full rounded border border-gray-300 px-3 py-2">
                  <option value="true">true</option>
                  <option value="false">false</option>
                </select>
              </label>
              <label className="text-sm text-gray-600">sequel_hook（为空将存 null）
                <input value={seriesPotential.sequel_hook === null ? '' : toText(seriesPotential.sequel_hook)} onChange={(e) => updateNestedFormValue('master_outline', 'series_potential.sequel_hook', e.target.value.trim() ? e.target.value : null)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" />
              </label>
            </div>
          </div>
        </div>
      );
    }

    if (formEditorLevel === 'volume') {
      const targetVolume = toPositiveInt(formEditorValues._target_volume_number, 1);
      const volumeDoc = normalizeVolumeOutlineDocument(toObj(formEditorValues.volume_outline_document), targetVolume, { volume_number: targetVolume });
      const volumeList = toArr(volumeDoc.volume_list);
      const currentIndex = Math.max(0, volumeList.findIndex((item) => toPositiveInt(item?.volume_index, -1) === targetVolume));
      const currentVolume = toObj(volumeList[currentIndex] || {});
      const scale = toObj(currentVolume.scale);
      const opening = toObj(currentVolume.volume_opening);
      const ending = toObj(currentVolume.volume_ending);
      const volumePath = `volume_list.${currentIndex}`;

      return (
        <div className="space-y-6">
          <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-3 text-xs leading-5 text-indigo-700">
            结构化编辑模式：当前编辑第 {targetVolume} 卷，字段严格对应 volume schema。
          </div>

          <div className="rounded-lg border border-gray-200 p-4 space-y-4">
            <h4 className="font-medium text-gray-800">volume_list[{currentIndex}]</h4>
            <div className="grid grid-cols-4 gap-3">
              <label className="text-sm text-gray-600">volume_id<input value={currentVolume.volume_id || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.volume_id`, e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">volume_index<input type="number" min="1" value={currentVolume.volume_index || targetVolume} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.volume_index`, toPositiveInt(e.target.value, targetVolume))} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">volume_title<input value={currentVolume.volume_title || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.volume_title`, e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">volume_subtitle<input value={currentVolume.volume_subtitle || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.volume_subtitle`, e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <label className="text-sm text-gray-600">word_count_target<input type="number" min="0" value={scale.word_count_target || 0} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.scale.word_count_target`, toNumberOr(e.target.value, 0))} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">estimated_chapters<input type="number" min="0" value={scale.estimated_chapters || 0} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.scale.estimated_chapters`, toNumberOr(e.target.value, 0))} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">chapters_per_block<input value={scale.chapters_per_block || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.scale.chapters_per_block`, e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <label className="text-sm text-gray-600">core_theme<textarea value={currentVolume.core_theme || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.core_theme`, e.target.value)} className="mt-1 min-h-[68px] w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">conflict_stage<textarea value={currentVolume.conflict_stage || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.conflict_stage`, e.target.value)} className="mt-1 min-h-[68px] w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">conflict_type<textarea value={currentVolume.conflict_type || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.conflict_type`, e.target.value)} className="mt-1 min-h-[68px] w-full rounded border border-gray-300 px-3 py-2" /></label>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <label className="text-sm text-gray-600">protagonist_goal<textarea value={currentVolume.protagonist_goal || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.protagonist_goal`, e.target.value)} className="mt-1 min-h-[68px] w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">protagonist_arc<textarea value={currentVolume.protagonist_arc || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.protagonist_arc`, e.target.value)} className="mt-1 min-h-[68px] w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">emotional_rhythm<textarea value={currentVolume.emotional_rhythm || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.emotional_rhythm`, e.target.value)} className="mt-1 min-h-[68px] w-full rounded border border-gray-300 px-3 py-2" /></label>
            </div>
            <label className="text-sm text-gray-600">conflict_escalation_vs_prev（为空将存 null）
              <input value={currentVolume.conflict_escalation_vs_prev === null ? '' : toText(currentVolume.conflict_escalation_vs_prev)} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.conflict_escalation_vs_prev`, e.target.value.trim() ? e.target.value : null)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" />
            </label>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="rounded-lg border border-gray-200 p-4 space-y-3">
              <h4 className="font-medium text-gray-800">volume_opening</h4>
              <label className="text-sm text-gray-600">entry_point<textarea value={opening.entry_point || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.volume_opening.entry_point`, e.target.value)} className="mt-1 min-h-[72px] w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">inherit_from_prev（为空将存 null）<input value={opening.inherit_from_prev === null ? '' : toText(opening.inherit_from_prev)} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.volume_opening.inherit_from_prev`, e.target.value.trim() ? e.target.value : null)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label>
              <label className="text-sm text-gray-600">new_goal_established<textarea value={opening.new_goal_established || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.volume_opening.new_goal_established`, e.target.value)} className="mt-1 min-h-[72px] w-full rounded border border-gray-300 px-3 py-2" /></label>
            </div>
            <div className="rounded-lg border border-gray-200 p-4 space-y-3">
              <h4 className="font-medium text-gray-800">volume_ending</h4>
              {['goal_result', 'goal_result_detail', 'convergence', 'new_hidden_danger', 'cliffhanger_type'].map((field) => (
                <label key={field} className="text-sm text-gray-600">{field}
                  <input value={ending[field] || ''} onChange={(e) => updateNestedFormValue('volume_outline_document', `${volumePath}.volume_ending.${field}`, e.target.value)} className="mt-1 w-full rounded border border-gray-300 px-3 py-2" />
                </label>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-gray-200 p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="font-medium text-gray-800">key_characters</h4>
              <button type="button" onClick={() => addNestedArrayItem('volume_outline_document', `${volumePath}.key_characters`, createEmptyVolumeCharacter)} className="inline-flex items-center gap-1 rounded border border-gray-300 px-2 py-1 text-xs"><Plus className="h-3.5 w-3.5" />新增</button>
            </div>
            {toArr(currentVolume.key_characters).map((item, idx) => (
              <div key={`vk-${idx}`} className="grid grid-cols-[1fr,1fr,1fr,auto] gap-2">
                <input value={item?.name || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.key_characters`, idx, 'name', e.target.value)} placeholder="name" className="rounded border border-gray-300 px-2 py-1.5" />
                <input value={item?.role_in_volume || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.key_characters`, idx, 'role_in_volume', e.target.value)} placeholder="role_in_volume" className="rounded border border-gray-300 px-2 py-1.5" />
                <input value={item?.arc_in_volume || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.key_characters`, idx, 'arc_in_volume', e.target.value)} placeholder="arc_in_volume" className="rounded border border-gray-300 px-2 py-1.5" />
                <button type="button" onClick={() => removeNestedArrayItem('volume_outline_document', `${volumePath}.key_characters`, idx, createEmptyVolumeCharacter)} className="rounded border border-red-300 px-2 py-1.5 text-red-700"><Trash2 className="h-3.5 w-3.5" /></button>
              </div>
            ))}
          </div>

          <div className="rounded-lg border border-gray-200 p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="font-medium text-gray-800">plot_blocks</h4>
              <button type="button" onClick={() => addNestedArrayItem('volume_outline_document', `${volumePath}.plot_blocks`, createEmptyVolumeBlock)} className="inline-flex items-center gap-1 rounded border border-gray-300 px-2 py-1 text-xs"><Plus className="h-3.5 w-3.5" />新增</button>
            </div>
            {toArr(currentVolume.plot_blocks).map((item, idx) => (
              <div key={`pb-${idx}`} className="rounded border border-gray-200 p-2 space-y-2">
                <div className="grid grid-cols-[1fr,90px,1fr,110px,auto] gap-2">
                  <input value={item?.block_id || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.plot_blocks`, idx, 'block_id', e.target.value)} placeholder="block_id" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input type="number" min="1" value={item?.block_index || idx + 1} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.plot_blocks`, idx, 'block_index', toPositiveInt(e.target.value, idx + 1))} placeholder="block_index" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.block_title || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.plot_blocks`, idx, 'block_title', e.target.value)} placeholder="block_title" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input type="number" min="0" value={item?.estimated_chapters || 0} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.plot_blocks`, idx, 'estimated_chapters', toNumberOr(e.target.value, 0))} placeholder="estimated_chapters" className="rounded border border-gray-300 px-2 py-1.5" />
                  <button type="button" onClick={() => removeNestedArrayItem('volume_outline_document', `${volumePath}.plot_blocks`, idx, createEmptyVolumeBlock)} className="rounded border border-red-300 px-2 py-1.5 text-red-700"><Trash2 className="h-3.5 w-3.5" /></button>
                </div>
                <div className="grid grid-cols-4 gap-2">
                  <input value={item?.tone || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.plot_blocks`, idx, 'tone', e.target.value)} placeholder="tone" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.core_event || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.plot_blocks`, idx, 'core_event', e.target.value)} placeholder="core_event" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.hook_in || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.plot_blocks`, idx, 'hook_in', e.target.value)} placeholder="hook_in" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.hook_out || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.plot_blocks`, idx, 'hook_out', e.target.value)} placeholder="hook_out" className="rounded border border-gray-300 px-2 py-1.5" />
                </div>
                <textarea value={item?.detail || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.plot_blocks`, idx, 'detail', e.target.value)} placeholder="detail" className="min-h-[70px] w-full rounded border border-gray-300 px-2 py-1.5" />
              </div>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="rounded-lg border border-gray-200 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h4 className="font-medium text-gray-800">foreshadowing</h4>
                <button type="button" onClick={() => addNestedArrayItem('volume_outline_document', `${volumePath}.foreshadowing`, createEmptyVolumeForeshadowing)} className="inline-flex items-center gap-1 rounded border border-gray-300 px-2 py-1 text-xs"><Plus className="h-3.5 w-3.5" />新增</button>
              </div>
              {toArr(currentVolume.foreshadowing).map((item, idx) => (
                <div key={`vf-${idx}`} className="grid grid-cols-[1fr,1fr,1fr,auto] gap-2">
                  <input value={item?.foreshadowing_id || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.foreshadowing`, idx, 'foreshadowing_id', e.target.value)} placeholder="foreshadowing_id" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.content || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.foreshadowing`, idx, 'content', e.target.value)} placeholder="content" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.expected_trigger_volume || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.foreshadowing`, idx, 'expected_trigger_volume', e.target.value)} placeholder="expected_trigger_volume" className="rounded border border-gray-300 px-2 py-1.5" />
                  <button type="button" onClick={() => removeNestedArrayItem('volume_outline_document', `${volumePath}.foreshadowing`, idx, createEmptyVolumeForeshadowing)} className="rounded border border-red-300 px-2 py-1.5 text-red-700"><Trash2 className="h-3.5 w-3.5" /></button>
                </div>
              ))}
            </div>

            <div className="rounded-lg border border-gray-200 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h4 className="font-medium text-gray-800">foreshadowing_triggered</h4>
                <button type="button" onClick={() => addNestedArrayItem('volume_outline_document', `${volumePath}.foreshadowing_triggered`, createEmptyTriggeredForeshadowing)} className="inline-flex items-center gap-1 rounded border border-gray-300 px-2 py-1 text-xs"><Plus className="h-3.5 w-3.5" />新增</button>
              </div>
              {toArr(currentVolume.foreshadowing_triggered).map((item, idx) => (
                <div key={`vft-${idx}`} className="grid grid-cols-[1fr,2fr,auto] gap-2">
                  <input value={item?.foreshadowing_id || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.foreshadowing_triggered`, idx, 'foreshadowing_id', e.target.value)} placeholder="foreshadowing_id" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.trigger_description || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', `${volumePath}.foreshadowing_triggered`, idx, 'trigger_description', e.target.value)} placeholder="trigger_description" className="rounded border border-gray-300 px-2 py-1.5" />
                  <button type="button" onClick={() => removeNestedArrayItem('volume_outline_document', `${volumePath}.foreshadowing_triggered`, idx, createEmptyTriggeredForeshadowing)} className="rounded border border-red-300 px-2 py-1.5 text-red-700"><Trash2 className="h-3.5 w-3.5" /></button>
                </div>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="rounded-lg border border-gray-200 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h4 className="font-medium text-gray-800">inter_volume_connections</h4>
                <button type="button" onClick={() => addNestedArrayItem('volume_outline_document', 'inter_volume_connections', createEmptyInterVolumeConnection)} className="inline-flex items-center gap-1 rounded border border-gray-300 px-2 py-1 text-xs"><Plus className="h-3.5 w-3.5" />新增</button>
              </div>
              {toArr(volumeDoc.inter_volume_connections).map((item, idx) => (
                <div key={`ivc-${idx}`} className="grid grid-cols-[1fr,1fr,1fr,2fr,auto] gap-2">
                  <input value={item?.from_volume || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', 'inter_volume_connections', idx, 'from_volume', e.target.value)} placeholder="from_volume" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.to_volume || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', 'inter_volume_connections', idx, 'to_volume', e.target.value)} placeholder="to_volume" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.connection_type || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', 'inter_volume_connections', idx, 'connection_type', e.target.value)} placeholder="connection_type" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.description || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', 'inter_volume_connections', idx, 'description', e.target.value)} placeholder="description" className="rounded border border-gray-300 px-2 py-1.5" />
                  <button type="button" onClick={() => removeNestedArrayItem('volume_outline_document', 'inter_volume_connections', idx, createEmptyInterVolumeConnection)} className="rounded border border-red-300 px-2 py-1.5 text-red-700"><Trash2 className="h-3.5 w-3.5" /></button>
                </div>
              ))}
            </div>

            <div className="rounded-lg border border-gray-200 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h4 className="font-medium text-gray-800">global_foreshadowing_map</h4>
                <button type="button" onClick={() => addNestedArrayItem('volume_outline_document', 'global_foreshadowing_map', createEmptyGlobalForeshadowingMap)} className="inline-flex items-center gap-1 rounded border border-gray-300 px-2 py-1 text-xs"><Plus className="h-3.5 w-3.5" />新增</button>
              </div>
              {toArr(volumeDoc.global_foreshadowing_map).map((item, idx) => (
                <div key={`gfm-${idx}`} className="grid grid-cols-[1fr,1fr,1fr,1fr,1fr,auto] gap-2">
                  <input value={item?.foreshadowing_id || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', 'global_foreshadowing_map', idx, 'foreshadowing_id', e.target.value)} placeholder="foreshadowing_id" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.content || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', 'global_foreshadowing_map', idx, 'content', e.target.value)} placeholder="content" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.planted_in_volume || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', 'global_foreshadowing_map', idx, 'planted_in_volume', e.target.value)} placeholder="planted_in_volume" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.status || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', 'global_foreshadowing_map', idx, 'status', e.target.value)} placeholder="status" className="rounded border border-gray-300 px-2 py-1.5" />
                  <input value={item?.expected_trigger_volume || ''} onChange={(e) => updateNestedArrayItem('volume_outline_document', 'global_foreshadowing_map', idx, 'expected_trigger_volume', e.target.value)} placeholder="expected_trigger_volume" className="rounded border border-gray-300 px-2 py-1.5" />
                  <button type="button" onClick={() => removeNestedArrayItem('volume_outline_document', 'global_foreshadowing_map', idx, createEmptyGlobalForeshadowingMap)} className="rounded border border-red-300 px-2 py-1.5 text-red-700"><Trash2 className="h-3.5 w-3.5" /></button>
                </div>
              ))}
            </div>
          </div>
        </div>
      );
    }

    return (
      <div className="space-y-6">
        <div className="grid grid-cols-3 gap-4">
          <label className="block text-sm text-gray-600">
            章节号
            <input type="number" min="1" value={formEditorValues.chapter_number || 1} onChange={(e) => updateFormValue('chapter_number', e.target.value)} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" />
          </label>
          <label className="col-span-2 block text-sm text-gray-600">
            章节标题
            <input type="text" value={formEditorValues.title || ''} onChange={(e) => updateFormValue('title', e.target.value)} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" />
          </label>
        </div>

        <div className="grid grid-cols-[200px,1fr] gap-4">
          <label className="block text-sm text-gray-600">
            字数预算
            <input type="number" min="0" value={formEditorValues.word_budget || 3000} onChange={(e) => updateFormValue('word_budget', e.target.value)} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" />
          </label>
          <label className="block text-sm text-gray-600">
            章节摘要
            <textarea value={formEditorValues.summary || ''} onChange={(e) => updateFormValue('summary', e.target.value)} className="mt-1 min-h-[110px] w-full rounded-lg border border-gray-300 px-3 py-2" />
          </label>
        </div>

        <div className="rounded-lg border border-gray-200 p-4">
          <div className="mb-3 flex items-center justify-between">
            <h4 className="font-medium text-gray-800">Beat 列表</h4>
            <button type="button" onClick={() => addArrayItem('beats', createEmptyBeat)} className="inline-flex items-center gap-1 rounded-md border border-gray-300 px-3 py-1 text-sm text-gray-700">
              <Plus className="h-4 w-4" />
              新增 Beat
            </button>
          </div>
          <div className="space-y-4">
            {toArr(formEditorValues.beats).map((item, index) => (
              <div key={`beat-${index}`} className="rounded-lg border border-gray-200 p-4">
                <div className="mb-3 grid grid-cols-[100px,140px,140px,140px,120px,auto] gap-3">
                  <input type="number" min="1" value={item?.beat_number || index + 1} onChange={(e) => updateArrayItem('beats', index, 'beat_number', e.target.value)} placeholder="序号" className="rounded-lg border border-gray-300 px-3 py-2" />
                  <select value={item?.type || 'Action'} onChange={(e) => updateArrayItem('beats', index, 'type', e.target.value)} className="rounded-lg border border-gray-300 px-3 py-2">
                    {['Action', 'Reaction', 'Conflict', 'Outcome'].map((option) => (
                      <option key={option} value={option}>{option}</option>
                    ))}
                  </select>
                  <select value={item?.mood || '平静'} onChange={(e) => updateArrayItem('beats', index, 'mood', e.target.value)} className="rounded-lg border border-gray-300 px-3 py-2">
                    {Object.keys(MOOD_COLORS).map((option) => (
                      <option key={option} value={option}>{option}</option>
                    ))}
                  </select>
                  <input type="text" value={item?.tone || ''} onChange={(e) => updateArrayItem('beats', index, 'tone', e.target.value)} placeholder="语调" className="rounded-lg border border-gray-300 px-3 py-2" />
                  <input type="number" min="0" value={item?.word_budget || 500} onChange={(e) => updateArrayItem('beats', index, 'word_budget', e.target.value)} placeholder="字数" className="rounded-lg border border-gray-300 px-3 py-2" />
                  <button type="button" onClick={() => removeArrayItem('beats', index, createEmptyBeat)} className="rounded-lg border border-red-300 px-3 py-2 text-red-700">
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
                <textarea value={item?.content || ''} onChange={(e) => updateArrayItem('beats', index, 'content', e.target.value)} placeholder="Beat 内容" className="min-h-[96px] w-full rounded-lg border border-gray-300 px-3 py-2" />
              </div>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <label className="block text-sm text-gray-600">
            章节目标
            <textarea value={formEditorValues.chapter_goals_text || ''} onChange={(e) => updateFormValue('chapter_goals_text', e.target.value)} placeholder="每行一个目标" className="mt-1 min-h-[110px] w-full rounded-lg border border-gray-300 px-3 py-2" />
          </label>
          <label className="block text-sm text-gray-600">
            涉及角色
            <textarea value={formEditorValues.involved_characters_text || ''} onChange={(e) => updateFormValue('involved_characters_text', e.target.value)} placeholder="每行一个角色" className="mt-1 min-h-[110px] w-full rounded-lg border border-gray-300 px-3 py-2" />
          </label>
        </div>

        <div className="grid grid-cols-3 gap-4">
          <label className="block text-sm text-gray-600">
            伏笔埋设
            <textarea value={formEditorValues.foreshadow_plant_text || ''} onChange={(e) => updateFormValue('foreshadow_plant_text', e.target.value)} placeholder="每行一条" className="mt-1 min-h-[100px] w-full rounded-lg border border-gray-300 px-3 py-2" />
          </label>
          <label className="block text-sm text-gray-600">
            伏笔强化
            <textarea value={formEditorValues.foreshadow_strengthen_text || ''} onChange={(e) => updateFormValue('foreshadow_strengthen_text', e.target.value)} placeholder="每行一条" className="mt-1 min-h-[100px] w-full rounded-lg border border-gray-300 px-3 py-2" />
          </label>
          <label className="block text-sm text-gray-600">
            伏笔回收
            <textarea value={formEditorValues.foreshadow_payoff_text || ''} onChange={(e) => updateFormValue('foreshadow_payoff_text', e.target.value)} placeholder="每行一条" className="mt-1 min-h-[100px] w-full rounded-lg border border-gray-300 px-3 py-2" />
          </label>
        </div>

        <label className="block text-sm text-gray-600">
          场景设定
          <textarea
            value={formEditorValues.scenes_text || ''}
            onChange={(e) => updateFormValue('scenes_text', e.target.value)}
            placeholder="每行一个场景，格式：地点 | 时间 | 氛围"
            className="mt-1 min-h-[110px] w-full rounded-lg border border-gray-300 px-3 py-2"
          />
        </label>
      </div>
    );
  };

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
            <h2 className="text-xl font-bold text-gray-800">三级大纲管理</h2>
          </div>

          {/* 层级切换 */}
          <div className="flex items-center bg-gray-100 rounded-lg p-1">
            {['master', 'volume', 'chapter'].map(level => (
              <button
                key={level}
                onClick={() => setActiveLevel(level)}
                className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors ${
                  activeLevel === level
                    ? 'bg-white text-indigo-600 shadow-sm'
                    : 'text-gray-600 hover:text-gray-800'
                }`}
              >
                {LEVEL_LABELS[level]}
              </button>
            ))}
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
            {activeLevel === 'master' && renderMasterOutline()}
            {activeLevel === 'volume' && renderVolumeOutlines()}
            {activeLevel === 'chapter' && renderChapterOutlines()}
          </div>
        )}
      </div>

      {formEditorOpen ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="w-full max-w-6xl rounded-xl bg-white shadow-2xl border border-gray-200">
            <div className="flex items-center justify-between border-b border-gray-200 px-4 py-3">
              <h3 className="text-base font-semibold text-gray-800">{formEditorTitle || '编辑大纲'}</h3>
              <button
                type="button"
                onClick={closeFormEditor}
                className="rounded-md p-1 text-gray-500 hover:bg-gray-100"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="max-h-[75vh] overflow-y-auto p-4">
              <p className="mb-4 text-xs text-gray-500">
                {formEditorLevel === 'chapter'
                  ? '使用结构化表单编辑并保存，保存后会立即同步到数据库。'
                  : '使用标准结构字段编辑并保存，保存时会按既定 schema 自动标准化。'}
              </p>
              {renderFormEditorContent()}
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-gray-200 px-4 py-3">
              <button
                type="button"
                onClick={closeFormEditor}
                disabled={editorSaving}
                className="px-4 py-2 rounded-lg border border-gray-300 text-gray-700 bg-white hover:bg-gray-50 disabled:opacity-50"
              >
                取消
              </button>
              <button
                type="button"
                onClick={saveFormEditor}
                disabled={editorSaving}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {editorSaving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                保存
              </button>
            </div>
          </div>
        </div>
      ) : null}

      <ConfirmModal
        isOpen={deleteConfirmState.isOpen}
        onClose={closeDeleteConfirm}
        onConfirm={deleteOutline}
        title={deleteConfirmState.title}
        message={deleteConfirmState.message}
        confirmText={deletingOutline ? '删除中...' : '删除'}
        cancelText="取消"
        isDangerous
      />
    </div>
  );
};

export default OutlineManagementView;
