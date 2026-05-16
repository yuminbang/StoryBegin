import re

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "r", encoding="utf-8") as f:
    content = f.read()

new_method = '''
    async def _generate_chapter_batch(
        self,
        *,
        volume_number: int,
        volume_outline: Dict[str, Any],
        chapter_allocation: Dict[str, Any],
        start_chapter_no: int,
        prev_tail_summary: str,
        retry_hint: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        from app.services.agent.tools import WORLD_TOOLS, CHARACTER_TOOLS
        from app.core.prompts import CHAPTER_OUTLINE_AGENT_PROMPT
        from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage, AIMessage
        from app.services.llm_service import llm_service
        import json

        flattened_targets: List[Dict[str, Any]] = []
        
        allocations = _pick_first_array(chapter_allocation.get("allocations"))
        chapter_total = sum(max(1, _normalize_positive_int(item.get("chapter_count"), 1)) for item in allocations)
        remaining_budget = max(0, MAX_TOTAL_CHAPTERS - self.global_generated_chapter_count)
        chapter_total = max(1, min(chapter_total, remaining_budget, MAX_CHAPTERS_PER_VOLUME))
        if chapter_total <= 0:
            return []

        chapter_cursor = start_chapter_no
        for allocation in allocations:
            quota = max(1, _normalize_positive_int(allocation.get("chapter_count"), 1))
            for _ in range(quota):
                if len(flattened_targets) >= chapter_total:
                    break
                flattened_targets.append({
                    "chapter_number": chapter_cursor,
                    "block_theme": allocation.get("theme"),
                    "block_tone": allocation.get("tone"),
                    "block_id": allocation.get("block_id"),
                    "core_event": allocation.get("core_event") or allocation.get("theme"),
                    "detail": allocation.get("detail") or "",
                })
                chapter_cursor += 1
            if len(flattened_targets) >= chapter_total:
                break

        if not flattened_targets:
            return []

        # 分批处理，每批 5 章
        chunk_size = 5
        output: List[Dict[str, Any]] = []
        previous_hook = prev_tail_summary or "承接上一卷/上一阶段冲突"
        
        tools = WORLD_TOOLS + CHARACTER_TOOLS
        tool_map = {t.name: t for t in tools}

        llm = llm_service._get_active_llm(self.db, self.user_id)
        if not llm:
            raise ValueError("No active LLM found")
            
        llm_with_tools = llm.bind_tools(tools)

        for i in range(0, len(flattened_targets), chunk_size):
            chunk_targets = flattened_targets[i:i + chunk_size]
            
            user_input = (
                f"用户指令：{self.query}\\n"
                f"当前卷号：{volume_number}\\n"
                f"当前卷核心主题：{volume_outline.get('core_theme')}\\n"
                f"本批次需生成章节号列表：{[t['chapter_number'] for t in chunk_targets]}\\n"
                f"剧情块设定：\\n"
            )
            for t in chunk_targets:
                user_input += f"  - 第{t['chapter_number']}章 目标：{t['block_theme']} | 事件：{t['core_event']} | 详细：{t['detail']}\\n"
                
            user_input += (
                f"\\n前一章/卷尾钩子：{previous_hook}\\n"
                f"重试建议：{json.dumps(retry_hint or [], ensure_ascii=False)}"
            )

            logger.info(f"正在为第 {volume_number} 卷生成细纲 (批次 {i//chunk_size + 1})，共 {len(chunk_targets)} 章...")
            if self.progress_callback:
                self.progress_callback({
                    "node_id": "outline_loop_chapter_batch",
                    "status": "running",
                    "reason": f"正在生成第 {volume_number} 卷细纲 (第 {i//chunk_size + 1} 批，含 {len(chunk_targets)} 章)..."
                })

            messages = [
                SystemMessage(content=CHAPTER_OUTLINE_AGENT_PROMPT),
                HumanMessage(content=user_input)
            ]

            parsed_chapters = []
            for _ in range(15): # 最大循环次数
                response = await llm_with_tools.ainvoke(messages)
                messages.append(response)

                if not response.tool_calls:
                    parsed = _extract_json_array_from_text(str(response.content))
                    if parsed:
                        parsed_chapters = parsed
                    break
                    
                for tool_call in response.tool_calls:
                    tool_name = tool_call["name"]
                    tool_func = tool_map.get(tool_name)
                    if tool_func:
                        try:
                            tool_result = await tool_func.ainvoke(tool_call["args"])
                            messages.append(ToolMessage(content=str(tool_result), tool_call_id=tool_call["id"]))
                        except Exception as e:
                            messages.append(ToolMessage(content=f"Error calling tool: {e}", tool_call_id=tool_call["id"]))
                    else:
                        messages.append(ToolMessage(content="Tool not found", tool_call_id=tool_call["id"]))

            # 后处理和入库
            parsed_map = {}
            for item in parsed_chapters:
                c_no = _normalize_positive_int(item.get("chapter_number"), 0)
                if c_no > 0:
                    parsed_map[c_no] = item

            for target in chunk_targets:
                chapter_no = target["chapter_number"]
                source = parsed_map.get(chapter_no, {})
                hook_start = _trim_text(source.get("hook_start"), 220) or _trim_text(previous_hook, 220)
                hook_end = _trim_text(source.get("hook_end"), 220) or f"第{chapter_no}章后出现新阻碍"
                
                raw_chars = source.get("characters", [])
                if isinstance(raw_chars, list) and len(raw_chars) > 0 and isinstance(raw_chars[0], str):
                    chars = [{"name": c, "role": "出场角色", "description": ""} for c in raw_chars]
                else:
                    chars = raw_chars if isinstance(raw_chars, list) else []

                chapter_item = {
                    "chapter_number": chapter_no,
                    "volume_number": volume_number,
                    "title": _trim_text(source.get("title"), 255) or f"第{chapter_no}章",
                    "scene": _trim_text(source.get("scene"), 220) or "核心场景推进",
                    "characters": chars,
                    "goal": _trim_text(source.get("goal"), 240) or "推进阶段目标",
                    "main_actions": _trim_text(source.get("main_actions"), 260) or "执行行动并遭遇阻碍",
                    "conflict": _trim_text(source.get("conflict"), 260) or "外部压力升级",
                    "turning_point": _trim_text(source.get("turning_point"), 260) or "局势发生反转",
                    "result_and_cost": _trim_text(source.get("result_and_cost"), 260) or "阶段目标推进并付出代价",
                    "emotion_point": _trim_text(source.get("emotion_point"), 260) or "情绪回报与期待并存",
                    "hook_start": hook_start,
                    "hook_end": hook_end,
                    "block_id": target.get("block_id"),
                    "block_theme": target.get("block_theme"),
                    "block_tone": target.get("block_tone"),
                }
                chapter_item["summary"] = _build_chapter_summary(chapter_item)
                chapter_item["chapter_goals"] = [chapter_item["goal"]]
                chapter_item["beats"] = [
                    {"beat_number": 1, "type": "Action", "content": chapter_item["main_actions"], "mood": "紧张", "tone": "推进", "word_budget": 700},
                    {"beat_number": 2, "type": "Conflict", "content": chapter_item["conflict"], "mood": "压迫", "tone": "冲突", "word_budget": 900},
                    {"beat_number": 3, "type": "Outcome", "content": chapter_item["result_and_cost"], "mood": "反转", "tone": "悬念", "word_budget": 900},
                ]
                chapter_item["foreshadow_actions"] = {
                    "hook_start": hook_start,
                    "hook_end": hook_end,
                    "volume_number": volume_number,
                    "block_id": target.get("block_id"),
                }
                chapter_item["involved_characters"] = chapter_item["characters"]
                chapter_item["scenes"] = [{"location": chapter_item["scene"], "time": "本章", "atmosphere": chapter_item["emotion_point"]}]
                chapter_item["word_budget"] = 2500
                output.append(chapter_item)
                previous_hook = hook_end
                
                # 每章生成后立即持久化并推送
                await self._upsert_chapter_outline(chapter_no, chapter_item)
                if self.progress_callback:
                    self.progress_callback({
                        "node_id": "outline_chapter_incremental_update",
                        "status": "success",
                        "chapter_number": chapter_no,
                        "chapter_outline": chapter_item
                    })

        self.global_generated_chapter_count += len(output)
        return output
'''

pattern = re.compile(r'    async def _generate_chapter_batch\(.*?\n        return output', re.DOTALL)
new_content = pattern.sub(new_method, content)

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "w", encoding="utf-8") as f:
    f.write(new_content)

