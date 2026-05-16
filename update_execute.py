import re

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "r", encoding="utf-8") as f:
    content = f.read()

new_execute = '''
    async def execute(self) -> Dict[str, Any]:
        from app.core.context import current_novel_id_ctx, current_user_id_ctx
        novel_token = current_novel_id_ctx.set(self.novel_id)
        user_token = current_user_id_ctx.set(self.user_id)
        try:
            if not self.query:
                raise ValueError("query is required")

            self.novel = self.db.query(Novel).filter(
                and_(Novel.id == self.novel_id, Novel.user_id == self.user_id)
            ).first()
            if not self.novel:
                self.novel = self.db.query(Novel).filter(Novel.id == self.novel_id).first()
            if not self.novel:
                raise ValueError("Novel not found")

            outline_ctx_input = {"novel_id": self.novel_id}
            self._record_running("outline_ctx_load", outline_ctx_input)
            outline_context = self._load_outline_context()
            self._record_success(
                "outline_ctx_load",
                outline_ctx_input,
                {"outline_context_all": outline_context},
            )
            is_empty = self._is_outline_create_needed(outline_context)
            outline_gate_input = {"outline_context_all": outline_context}
            self._record_running("outline_ctx_gate", outline_gate_input)
            gate_output = {
                "is_outline_empty": is_empty,
                "outline_total_count": _normalize_positive_int(outline_context.get("outline_total_count"), 0),
                "matched_branch": "if" if is_empty else "else",
            }
            self._record_success(
                "outline_ctx_gate",
                outline_gate_input,
                gate_output,
                matched_branch=gate_output["matched_branch"],
            )

            if is_empty:
                result = await self._build_create_branch(outline_context)
                snapshot = await self._persist_snapshot(
                    route_level="create",
                    diff_summary="大纲新建流程执行完成",
                    extra={
                        "master_created": bool(_pick_first_object(result.get("outline_result")).get("master_outline")),
                        "volume_count": len(_pick_first_array(_pick_first_object(result.get("outline_result")).get("volume_outlines"))),
                    },
                )
                result["version_snapshot"] = snapshot
            else:
                result = await self._build_optimize_branch(outline_context)

            self._ensure_all_nodes_recorded()
            return {
                "mode": result.get("mode"),
                "route_level": result.get("route_level"),
                "outline_result": result.get("outline_result"),
                "outline_loop": result.get("outline_loop"),
                "version_snapshot": result.get("version_snapshot"),
                "clarify_message": result.get("clarify_message", ""),
                "node_outputs": self.node_outputs,
            }
        finally:
            current_novel_id_ctx.reset(novel_token)
            current_user_id_ctx.reset(user_token)
'''

pattern = re.compile(r'    async def execute\(self\) -> Dict\[str, Any\]:.*?(?=\n\s*$)', re.DOTALL)
new_content = pattern.sub(new_execute, content)

with open("/Users/bytedance/PythonProject/StoryBegin/backend/app/services/outline_pipeline_service.py", "w", encoding="utf-8") as f:
    f.write(new_content)

