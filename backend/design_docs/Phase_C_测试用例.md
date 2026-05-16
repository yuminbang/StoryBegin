# Phase C 前端测试用例

## 测试环境
- 测试小说: "玉米棒爱吃牛角包"
- 测试日期: 2026-03-15
- 测试重点: 三级大纲、Researcher 联网搜索、爽点节奏体系

---

## C1: 三级大纲体系测试

### 测试用例 C1-1: 总大纲生成
**测试步骤:**
1. 打开小说"玉米棒爱吃牛角包"
2. 进入"大纲管理"页面
3. 点击"生成总大纲"按钮
4. 等待 AI 生成完成

**预期结果:**
- 显示核心梗概 (core_synopsis)
- 显示主角成长弧线 (protagonist_arc)
- 显示结局方向 (ending_direction)
- 显示卷数规划 (volume_count)
- 显示总字数 (total_word_count)
- 显示主要冲突列表 (main_conflicts)

**验证 SQL:**
```sql
SELECT * FROM master_outlines WHERE novel_id = '小说ID';
```

### 测试用例 C1-2: 分卷大纲生成
**测试步骤:**
1. 在总大纲页面，点击"生成分卷大纲"
2. 确认生成所有卷的大纲
3. 检查每卷的主题和章节规划

**预期结果:**
- 显示每卷标题 (title)
- 显示每卷主题 (theme)
- 显示章节规划列表 (chapter_plans)
- 显示卷高潮事件 (volume_climax)
- 显示字数预算 (word_budget)

**验证 SQL:**
```sql
SELECT * FROM volume_outlines WHERE novel_id = '小说ID' ORDER BY volume_number;
```

### 测试用例 C1-3: 章节细纲生成
**测试步骤:**
1. 选择一个章节，点击"生成细纲"
2. 查看生成的 Beat 列表
3. 检查每个 Beat 的详细信息

**预期结果:**
- 显示章节标题 (title)
- 显示章节摘要 (summary)
- 显示 Beat 列表，包含:
  - beat_number: Beat 序号
  - type: 类型 (Action/Reaction/Conflict/Outcome)
  - content: 内容描述
  - mood: 情绪基调
  - tone: 叙述语调
  - word_budget: 字数预算
- 显示章节目标 (chapter_goals)
- 显示伏笔动作 (foreshadow_actions)
- 显示涉及角色 (involved_characters)
- 显示场景列表 (scenes)
- 显示可写性评分 (writability_score)

**验证 SQL:**
```sql
SELECT * FROM chapter_outlines WHERE novel_id = '小说ID' AND chapter_number = 1;
```

### 测试用例 C1-4: 大纲 QA 审查
**测试步骤:**
1. 在章节细纲页面，点击"QA 审查"
2. 查看审查结果

**预期结果:**
- 显示可写性评分
- 显示问题列表 (issues)
- 显示改进建议 (suggestions)
- 问题严重程度分类

---

## C2: Researcher Agent 联网搜索测试

### 测试用例 C2-1: 知识盲区检测
**测试步骤:**
1. 在智能写作对话中，输入涉及专业知识的请求
2. 例如: "帮我写一段关于法律诉讼的情节"
3. 观察系统是否自动检测知识盲区

**预期结果:**
- 系统提示检测到知识盲区
- 显示盲区类型 (fact/technique/setting)
- 显示盲区描述
- 显示检测到的关键词

### 测试用例 C2-2: 手动触发搜索
**测试步骤:**
1. 在对话中输入搜索请求
2. 例如: "请搜索关于悬疑小说写作技巧的内容"
3. 等待搜索结果

**预期结果:**
- 显示搜索关键词提取结果
- 显示搜索结果列表 (标题、链接、摘要)
- 每个结果显示相关性评分 (score)

### 测试用例 C2-3: 搜索结果入库
**测试步骤:**
1. 在搜索结果中，选择一条结果
2. 点击"保存为技巧"或"保存为素材"
3. 确认保存

**预期结果:**
- 系统显示保存成功
- 内容被自动摘要和改写
- 技巧/素材库中新增条目

**验证 SQL:**
```sql
SELECT * FROM techniques WHERE source LIKE '%联网搜索%';
SELECT * FROM materials WHERE source LIKE '%联网搜索%';
```

### 测试用例 C2-4: 内容摘要与改写
**测试步骤:**
1. 选择一篇较长的搜索结果
2. 点击"摘要"按钮
3. 点击"改写"按钮

**预期结果:**
- 摘要内容精简，保留核心信息
- 改写内容风格符合网文特点
- 改写内容与原文有明显差异，不直接搬运

---

## C3: 爽点节奏体系测试

### 测试用例 C3-1: 书级爽点规划
**测试步骤:**
1. 进入"爽点规划"页面
2. 选择节奏模式 (如: 升级流/复仇流/打脸流)
3. 设置总章节数
4. 点击"生成书级规划"

**预期结果:**
- 显示节奏模式 (rhythm_mode)
- 显示主要爽点分布 (main_cool_points)
- 显示高潮章节列表 (climax_chapters)
- 显示爽点密度 (cool_point_density)

**验证 SQL:**
```sql
SELECT * FROM novel_cool_point_plans WHERE novel_id = '小说ID';
```

### 测试用例 C3-2: 卷级爽点规划
**测试步骤:**
1. 在书级规划页面，点击"生成卷级规划"
2. 选择某一卷查看详情

**预期结果:**
- 显示卷高潮事件 (volume_climax)
- 显示章节分布 (chapter_distribution)
- 每章爽点类型和强度

**验证 SQL:**
```sql
SELECT * FROM volume_cool_point_plans WHERE novel_id = '小说ID' ORDER BY volume_number;
```

### 测试用例 C3-3: 章级爽点曲线
**测试步骤:**
1. 选择某一章节
2. 点击"生成爽点曲线"
3. 查看情绪曲线图

**预期结果:**
- 显示曲线模式 (curve_pattern): 压抬爆收/平爆收/压爆
- 显示情绪曲线 (emotion_curve):
  - beat: Beat 序号
  - mood: 情绪状态
  - cool_potential: 爽点潜力值
- 显示爽点分布 (cool_points)

**验证 SQL:**
```sql
SELECT * FROM chapter_cool_point_plans WHERE novel_id = '小说ID' AND chapter_number = 1;
```

### 测试用例 C3-4: 场景爽点标注
**测试步骤:**
1. 在章节内容中，选中一段爽点场景
2. 点击"标注爽点"
3. 填写爽点信息:
   - 类型: 打脸/逆袭/装逼/升级/反转/复仇/奖励/感情/解谜/史诗
   - 强度: 1-10
   - 描述
   - 关键要素
   - 涉及角色

**预期结果:**
- 标注成功，显示在场景中
- 爽点统计更新

**验证 SQL:**
```sql
SELECT * FROM scene_cool_points WHERE novel_id = '小说ID' ORDER BY chapter_number, beat_number;
```

### 测试用例 C3-5: 节奏校验闸门
**测试步骤:**
1. 完成章节写作后
2. 点击"节奏校验"
3. 查看校验报告

**预期结果:**
- 显示是否通过 (valid)
- 显示节奏评分 (score)
- 显示问题列表 (issues):
  - 情绪变化不足
  - 缺少爽点
- 显示改进建议 (suggestions)

### 测试用例 C3-6: 爽点统计
**测试步骤:**
1. 进入"爽点统计"页面
2. 查看整体统计

**预期结果:**
- 显示总场景爽点数
- 显示各类型爽点数量 (by_type)
- 显示平均强度 (avg_intensity)
- 显示高强度爽点数 (high_intensity_count)

### 测试用例 C3-7: 爽点模板库
**测试步骤:**
1. 进入"爽点模板"页面
2. 查看预置模板
3. 创建自定义模板

**预期结果:**
- 显示模板列表，按效果评分排序
- 模板包含:
  - 爽点类型 (point_type)
  - 名称 (name)
  - 描述 (description)
  - 典型结构 (structure)
  - 关键要素 (key_elements)
  - 示例 (example)
  - 适用场景 (applicable_scenarios)
  - 效果评分 (effectiveness_score)

---

## 集成测试用例

### 测试用例 INT-1: 大纲到写作的完整流程
**测试步骤:**
1. 生成总大纲
2. 生成分卷大纲
3. 生成章节细纲
4. 基于细纲开始写作
5. 检查写作上下文是否正确加载

**预期结果:**
- 写作时自动加载章节上下文
- 包含: 章节摘要、Beat 列表、章节目标、伏笔动作

### 测试用例 INT-2: 爽点规划到校验的完整流程
**测试步骤:**
1. 设置书级爽点规划
2. 生成章节爽点曲线
3. 按照曲线写作
4. 标注场景爽点
5. 执行节奏校验

**预期结果:**
- 章节内容符合爽点曲线
- 节奏校验通过
- 爽点统计正确

### 测试用例 INT-3: Researcher 到知识库的完整流程
**测试步骤:**
1. 在写作中触发知识盲区检测
2. 系统自动搜索相关知识
3. 选择结果保存到技巧库/素材库
4. 在后续写作中引用

**预期结果:**
- 搜索结果正确入库
- 向量化后可通过语义检索
- RAG 系统能检索到新增知识

---

## 测试总结

| 模块 | 测试用例数 | 通过 | 失败 |
|------|-----------|------|------|
| C1 大纲体系 | 4 | - | - |
| C2 Researcher | 4 | - | - |
| C3 爽点节奏 | 7 | - | - |
| 集成测试 | 3 | - | - |
| **总计** | **18** | - | - |

---

## 注意事项

1. **Tavily API**: 测试 C2 需要配置有效的 TAVILY_API_KEY
2. **数据库**: 测试前确认 Phase C 表已创建
3. **向量存储**: Researcher 入库的内容需要向量化
4. **权限**: 确保 API 调用有足够权限