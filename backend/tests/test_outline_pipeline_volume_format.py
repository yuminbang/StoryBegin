from app.services.outline_pipeline_service import (
    _extract_json_from_text,
    _sanitize_global_foreshadowing_map,
    _sanitize_inter_volume_connections,
    _sanitize_key_characters,
    _sanitize_plot_blocks,
)


def test_extract_json_from_text_handles_duplicate_json_blocks():
    text = """```json
{"volume_list":[{"volume_id":"vol_001"}]}
```
```json
{"volume_list":[{"volume_id":"vol_002"}]}
```"""
    parsed = _extract_json_from_text(text)
    assert isinstance(parsed, dict)
    assert parsed.get("volume_list", [{}])[0].get("volume_id") == "vol_001"

    raw = '{"a": 1}\n{"b": 2}'
    parsed_raw = _extract_json_from_text(raw)
    assert parsed_raw == {"a": 1}


def test_sanitize_key_characters_filters_extra_fields_and_dedupes():
    raw = [
        {
            "name": "林夜",
            "role_in_volume": "盟友",
            "arc_in_volume": "从观望到站队",
            "unexpected": "drop-me",
        },
        {
            "name": "林夜",
            "role_in_volume": "盟友",
            "arc_in_volume": "从观望到站队",
        },
    ]
    cleaned = _sanitize_key_characters(raw)
    assert len(cleaned) == 1
    assert cleaned[0] == {
        "name": "林夜",
        "role_in_volume": "盟友",
        "arc_in_volume": "从观望到站队",
    }


def test_sanitize_plot_blocks_enforces_schema_and_removes_duplicates():
    raw = [
        {
            "block_id": "vol_001_b01",
            "block_index": 1,
            "block_title": "风暴前夜",
            "tone": "铺垫",
            "core_event": "危机浮现",
            "detail": "detail",
            "estimated_chapters": 3,
            "hook_in": "承接前卷",
            "hook_out": "进入对抗",
            "extra": "drop-me",
        },
        {
            "block_id": "vol_001_b01",
            "block_index": 2,
            "block_title": "重复块",
        },
    ]
    cleaned = _sanitize_plot_blocks(raw, volume_id="vol_001")
    assert 3 <= len(cleaned) <= 6
    assert set(cleaned[0].keys()) == {
        "block_id",
        "block_index",
        "block_title",
        "tone",
        "core_event",
        "detail",
        "estimated_chapters",
        "hook_in",
        "hook_out",
    }
    assert cleaned[0]["block_id"] == "vol_001_b01"
    assert len([item for item in cleaned if item["block_id"] == "vol_001_b01"]) == 1


def test_sanitize_inter_connections_dedupes_and_backfills_adjacent_links():
    volumes = [
        {"volume_id": "vol_001", "foreshadowing": []},
        {"volume_id": "vol_002", "foreshadowing": []},
        {"volume_id": "vol_003", "foreshadowing": []},
    ]
    raw_connections = [
        {"from_volume": "vol_001", "to_volume": "vol_002", "connection_type": "承接", "description": "A"},
        {"from_volume": "vol_001", "to_volume": "vol_002", "connection_type": "承接", "description": "重复"},
        {"from_volume": "vol_999", "to_volume": "vol_003", "connection_type": "无效", "description": "bad"},
    ]
    cleaned = _sanitize_inter_volume_connections(raw_connections, volumes)
    keys = {f"{item['from_volume']}->{item['to_volume']}" for item in cleaned}
    assert "vol_001->vol_002" in keys
    assert "vol_002->vol_003" in keys
    assert len(cleaned) == 2


def test_sanitize_global_foreshadowing_map_dedupes_and_normalizes_status():
    volumes = [
        {
            "volume_id": "vol_001",
            "foreshadowing": [
                {"foreshadowing_id": "fs_001", "content": "伏笔1", "expected_trigger_volume": "vol_002"},
                {"foreshadowing_id": "fs_002", "content": "伏笔2", "expected_trigger_volume": "vol_003"},
            ],
        },
        {"volume_id": "vol_002", "foreshadowing": []},
    ]
    raw_map = [
        {
            "foreshadowing_id": "fs_001",
            "content": "重复但保留首条",
            "planted_in_volume": "vol_001",
            "status": "未知状态",
            "expected_trigger_volume": "vol_002",
        },
        {
            "foreshadowing_id": "fs_001",
            "content": "重复项",
            "planted_in_volume": "vol_001",
            "status": "已触发",
            "expected_trigger_volume": "vol_002",
        },
    ]
    cleaned = _sanitize_global_foreshadowing_map(raw_map, volumes)
    by_id = {item["foreshadowing_id"]: item for item in cleaned}
    assert "fs_001" in by_id
    assert "fs_002" in by_id
    assert by_id["fs_001"]["status"] == "未触发"
