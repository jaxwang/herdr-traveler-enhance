#!/usr/bin/env python3
"""Codex Stop hook：把当前会话的 HP/SP 写入 Traveler 缓存。"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
import tomllib
from pathlib import Path
from typing import Any

TERMINAL_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


def _percent(numerator: float, denominator: float) -> int:
    """把比例限制在 0–100，统一三种智能体的百分比显示。"""
    return max(0, min(100, round(numerator * 100 / denominator)))


def _config(codex_home: Path) -> dict[str, Any]:
    """只读取 HP/SP 所需配置；配置不存在或损坏时不输出伪造数值。"""
    try:
        with (codex_home / "config.toml").open("rb") as stream:
            raw = tomllib.load(stream)
        return raw if isinstance(raw, dict) else {}
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def _vitals(transcript: Path) -> tuple[dict[str, Any], str | None]:
    """取最后一次 token_count；last_token_usage 才是当前上下文，而非累计消耗。"""
    latest: dict[str, Any] | None = None
    model: str | None = None
    with transcript.open("r", encoding="utf-8") as stream:
        for line in stream:
            if '"model"' not in line and '"token_count"' not in line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            payload = event.get("payload") or {}
            if not isinstance(payload, dict):
                continue
            candidate = payload.get("model") or (payload.get("thread_settings") or {}).get("model")
            if isinstance(candidate, str) and candidate:
                model = candidate
            if payload.get("type") == "token_count":
                latest = payload
    return latest or {}, model


def publish(event: dict[str, Any]) -> None:
    terminal = os.environ.get("HC_TERMINAL_ID", "").strip()
    if not TERMINAL_ID.fullmatch(terminal):
        return
    transcript_value = event.get("transcript_path")
    if not isinstance(transcript_value, str) or not transcript_value:
        return
    transcript = Path(transcript_value).expanduser()
    if not transcript.is_file():
        return

    codex_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))).expanduser()
    latest, transcript_model = _vitals(transcript)
    info = latest.get("info") or {}
    if not isinstance(info, dict):
        return
    usage = info.get("last_token_usage") or {}
    used = usage.get("total_tokens") if isinstance(usage, dict) else None
    window = info.get("model_context_window")
    if not isinstance(used, (int, float)) or used < 0:
        return

    config = _config(codex_home)
    # rollout 记录的是该次请求的实际窗口；config 可能含有不同的全局覆盖值，仅作回退。
    if not isinstance(window, (int, float)) or window <= 0:
        window = config.get("model_context_window")
    if not isinstance(window, (int, float)) or window <= 0:
        return
    threshold = config.get("model_auto_compact_token_limit")
    hp = _percent(window - used, window)
    # 未显式配置阈值时使用 Codex 的模型默认值，本地无法可靠得知，故 SP 留空。
    sp = _percent(threshold - used, threshold) if isinstance(threshold, (int, float)) and threshold > 0 else None
    event_model = event.get("model")
    configured_model = config.get("model")
    model = next((value for value in (event_model, transcript_model, configured_model, "codex") if isinstance(value, str) and value), "codex")

    app_home = Path(os.environ.get("HERDR_APP_HOME", str(Path.home() / ".config" / "herdr-app"))).expanduser()
    target = app_home / "data" / "traveler" / "sessions" / f"{terminal}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updatedAt": int(time.time()),
        "contextRemainingPct": hp,
        # Traveler 的历史字段名保留用于兼容；其语义是压缩余量，不是五小时额度。
        "fiveHourRemainingPct": sp,
        "sessionName": None,
        "model": model[:40],
        "effort": config.get("model_reasoning_effort") if isinstance(config.get("model_reasoning_effort"), str) else None,
    }
    # 同目录原子替换，避免 Traveler 读到只写了一半的 JSON。
    fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
        os.replace(temporary, target)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def main() -> None:
    # Stop hook 必须输出 JSON；指标失败不能改变 Codex 的停止/继续决策。
    try:
        event = json.load(sys.stdin)
        if isinstance(event, dict):
            publish(event)
    except Exception:
        pass
    sys.stdout.write("{}\n")


if __name__ == "__main__":
    main()
