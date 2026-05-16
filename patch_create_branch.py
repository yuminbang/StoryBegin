import re

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "r", encoding="utf-8") as f:
    content = f.read()

new_volume_part = '''
        existing_volumes = _pick_first_array(outline_context.get("volume_outlines"))
        if not existing_volumes or getattr(self, "route_level", None) == "volume":
            volume_input = {"master_outline": master_output["master_outline"], "query": self.query}
            self._record_running("outline_volume_designer", volume_input)
            volume_design_result = await self._design_volume_outlines(
                master_output["master_outline"] or {},
                info_pack_output["outline_design_context"],
            )
            volume_payloads = _pick_first_array(volume_design_result.get("volume_list"))
            persisted_volumes: List[Dict[str, Any]] = []
            for payload in volume_payloads[:self.max_loop]:
                volume_number = _normalize_positive_int(
                    payload.get("volume_number") or payload.get("volume_index"),
                    len(persisted_volumes) + 1,
                )
                volume = await self._upsert_volume_outline(volume_number, payload)
                persisted_volumes.append(self._serialize_volume(volume))
            persisted_volumes.sort(key=lambda item: _normalize_positive_int(item.get("volume_number"), 0))
            inter_volume_connections = _pick_first_array(volume_design_result.get("inter_volume_connections"))
            global_foreshadowing_map = _pick_first_array(volume_design_result.get("global_foreshadowing_map"))
            novel_outline = self.novel.outline if isinstance(self.novel.outline, dict) else {}
            novel_outline["outline_inter_volume_connections"] = inter_volume_connections
            novel_outline["outline_global_foreshadowing_map"] = global_foreshadowing_map
            self.novel.outline = novel_outline
            self.db.commit()
            self.db.refresh(self.novel)
            volume_output = {
                "volume_outlines": persisted_volumes,
                "inter_volume_connections": inter_volume_connections,
                "global_foreshadowing_map": global_foreshadowing_map,
                "mode": "upsert",
            }
            self._record_success("outline_volume_designer", volume_input, volume_output)
        else:
            persisted_volumes = existing_volumes
            inter_volume_connections = []
            global_foreshadowing_map = []
            volume_output = {
                "volume_outlines": persisted_volumes,
                "inter_volume_connections": inter_volume_connections,
                "global_foreshadowing_map": global_foreshadowing_map,
                "mode": "reuse",
            }
            self._record_skipped("outline_volume_designer", "分卷已存在，跳过生成")

        if self.route_level == "volume":
'''

pattern = re.compile(r'        volume_input = \{"master_outline": master_output\["master_outline"\], "query": self.query\}.*?if self.route_level == "volume":', re.DOTALL)
new_content = pattern.sub(new_volume_part.strip() + "\n", content)

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "w", encoding="utf-8") as f:
    f.write(new_content)

