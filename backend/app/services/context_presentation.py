"""Translate generated metadata without editing the learner's own source prose."""
_ENUMS = {"candidate": "待核对", "reference_only": "仅供回顾",
          "sql_record": "学习记录", "sql_baseline": "学习记录"}


def learner_context_view(value):
    if isinstance(value, dict):
        return {("仅供回顾" if key == "reference_only" else key): learner_context_view(item)
                for key, item in value.items() if key not in {"backend", "prompt_version"}}
    if isinstance(value, list):
        return [learner_context_view(item) for item in value]
    if isinstance(value, str):
        return _ENUMS.get(value, value)
    return value
