"""Hermes → Traveler 独立桥接：角色状态、HP（剩余上下文）和 SP（剩余压缩空间）。

不依赖 Pixel HQ。仅在 Hermes 交互会话中工作；旧版恢复会话若缺少终端映射，保持无输出。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

_INTERACTIVE = {"cli", "tui"}
_OWN = os.environ.get("HC_TERMINAL_ID", "").strip()
_children: dict[str, str] = {}
_term_of: dict[str, str] = {}
_waiting: dict[str, int] = {}
_last: dict[str, str] = {}
# 每个终端的轮次开关：False 表示本轮已结束，之后的内部后台工作（Hermes 的自我回顾 fork
# 复用同一 session_id 触发 pre_llm_call/pre_tool_call）不应再把角色卡片刷回 working。
_turn_open: dict[str, bool] = {}


def _terminal(kwargs):
    if _OWN:
        return _OWN
    ids = [v for v in (kwargs.get("session_id"), kwargs.get("session_key"), kwargs.get("parent_session_id")) if isinstance(v, str) and v]
    try:
        from agent.session_client_env import bound_client_env
        env = bound_client_env()
    except Exception:
        env = None
    if isinstance(env, dict):
        term = env.get("HC_TERMINAL_ID")
        if isinstance(term, str) and term.strip():
            for name in ids:
                _term_of[name] = term
            return term
    for name in ids:
        if name in _term_of:
            return _term_of[name]
    parent = _children.get(ids[0]) if ids else None
    return _term_of.get(parent) if parent else None


def _device(term):
    """找到 Herdr 终端 tty；兼容 Hermes 打包后前台显示 python3.14 的情况。"""
    if not term or "/" in term or os.name == "nt":
        return None
    hc = shutil.which("hc") or str(Path.home() / ".local" / "bin" / "hc")
    try:
        out = subprocess.run([hc, "get", term, "--json"], capture_output=True, text=True, timeout=3)
        info = json.loads(out.stdout or "{}")
        fg = info.get("foreground") or {}
        name = fg.get("name")
        argv = "\n".join(str(a) for a in fg.get("argv") or [])
        if info.get("state") != "live" or (name != "hermes" and "hermes-agent" not in argv):
            return None
        pid = int(info["pid"])
        tty = subprocess.run(["ps", "-o", "tty=", "-p", str(pid)], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return None
    return f"/dev/{tty}" if tty and tty not in ("?", "??") else None


def _report(term, state):
    if not term or _last.get(term) == state:
        return
    _last[term] = state
    seq = f"\x1b]7501;state={state}:app=hermes\x1b\\".encode()
    if _OWN and term == _OWN:
        try:
            with open("/dev/tty", "wb", buffering=0) as tty:
                tty.write(seq)
        except OSError:
            pass
        return
    dev = _device(term)
    if dev:
        try:
            fd = os.open(dev, os.O_WRONLY | os.O_NOCTTY | os.O_NONBLOCK)
            try:
                os.write(fd, seq)
            finally:
                os.close(fd)
        except OSError:
            pass


def _interactive(kwargs):
    return str(kwargs.get("platform") or "").lower() in _INTERACTIVE


def _session_start(**kwargs):
    term = _terminal(kwargs)
    if term:
        # 新会话/重置开始新一轮：重新打开轮次开关。
        _turn_open[term] = True
        _report(term, "idle")


def _working(**kwargs):
    """pre_llm_call / pre_api_request：轮次开始或轮次内的模型调用。

    轮次已结束（_turn_open is False）后，Hermes 的自我回顾 fork 复用同一
    session_id 也会触发这两个钩子；它们属于内部后台工作，不能把角色卡片
    刷回 working，否则智能体输出完后卡片一直停留在 working 动画。"""
    if not _interactive(kwargs):
        return
    sid = kwargs.get("session_id")
    if sid in _children:
        return
    term = _terminal(kwargs)
    if not term:
        return
    if _turn_open.get(term) is False:
        return
    _turn_open[term] = True
    # blocked 等待用户时不刷回 working（与官方 pixel-hq-status 行为一致）。
    if not _waiting.get(term) and _last.get(term) != "blocked":
        _report(term, "working")


def _tool_work(**kwargs):
    """pre_tool_call：用户轮次内的工具调用是最可靠的"正在工作"信号。

    即使插件在轮次中途才加载（错过 pre_llm_call），真实工具调用也应重新
    打开轮次并点亮卡片；只有轮次明确结束后的后台回顾才应被 _working 忽略。"""
    if not _interactive(kwargs):
        return
    sid = kwargs.get("session_id")
    if sid in _children:
        return
    term = _terminal(kwargs)
    if not term:
        return
    _turn_open[term] = True
    # blocked 等待用户时不刷回 working（与官方 pixel-hq-status 行为一致）。
    if _waiting.get(term) or _last.get(term) == "blocked":
        return
    _report(term, "working")


def _idle(**kwargs):
    term = _terminal(kwargs)
    if term:
        # 本轮结束：关闭轮次开关，之后的内部后台工作不再点亮卡片。
        _turn_open[term] = False
        _waiting[term] = 0
        _report(term, "idle")


def _ask(**kwargs):
    term = _terminal(kwargs)
    if term:
        _waiting[term] = _waiting.get(term, 0) + 1
        _report(term, "blocked")


def _answered(**kwargs):
    term = _terminal(kwargs)
    if not term:
        return
    _waiting[term] = max(0, _waiting.get(term, 0) - 1)
    if not _waiting[term] and _last.get(term) == "blocked":
        _report(term, "working")


def _subagent(**kwargs):
    child = kwargs.get("child_session_id")
    parent = kwargs.get("parent_session_id")
    if isinstance(child, str) and child:
        _children[child] = parent if isinstance(parent, str) else ""


def _compression_settings():
    home = Path(os.environ.get("HERMES_HOME", str(Path.home() / ".hermes")))
    try:
        import yaml
        raw = yaml.safe_load((home / "config.yaml").read_text(encoding="utf-8")) or {}
        compression = raw.get("compression") if isinstance(raw, dict) else {}
        if not isinstance(compression, dict):
            compression = {}
        return {
            "enabled": compression.get("enabled", True) is not False,
            "percent": float(compression.get("threshold", 0.50)),
            "threshold_tokens": compression.get("threshold_tokens"),
            "max_tokens": compression.get("max_tokens"),
        }
    except Exception:
        return {"enabled": True, "percent": 0.50, "threshold_tokens": None, "max_tokens": None}


def _threshold(context_length, settings):
    fixed = settings["threshold_tokens"]
    if isinstance(fixed, (int, float)) and fixed > 0:
        return int(fixed)
    try:
        from agent.context_compressor import ContextCompressor
        percent = ContextCompressor._effective_threshold_percent(context_length, settings["percent"])
        return ContextCompressor._compute_threshold_tokens(context_length, percent, settings["max_tokens"])
    except Exception:
        return 0


def _api_done(**kwargs):
    if not _interactive(kwargs):
        return
    term = _terminal(kwargs)
    if not term:
        return
    usage = kwargs.get("usage") or {}
    try:
        used = int(usage.get("total_tokens") or 0)
        limit = int(kwargs.get("context_length") or 0)
    except (TypeError, ValueError, AttributeError):
        return
    if used < 0 or limit <= 0:
        return
    settings = _compression_settings()
    threshold = _threshold(limit, settings) if settings["enabled"] else 0
    hp = max(0, min(100, round(100 - used * 100 / limit)))
    sp = max(0, min(100, round((threshold - used) * 100 / threshold))) if threshold > 0 else None
    model = str(kwargs.get("response_model") or kwargs.get("model") or "hermes")[:40]
    payload = {
        "updatedAt": int(time.time()),
        "contextRemainingPct": hp,
        "fiveHourRemainingPct": sp,
        "sessionName": None,
        "model": model,
        "effort": None,
    }
    app_home = Path(os.environ.get("HERDR_APP_HOME", str(Path.home() / ".config" / "herdr-app")))
    target = app_home / "data" / "traveler" / "sessions" / f"{term}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f"{target.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    os.replace(tmp, target)


def _announce():
    if not _OWN:
        return
    import sys
    if any(a in ("-Q", "--quiet", "--oneshot", "-z", "--tui") for a in sys.argv[1:]):
        return
    if not (os.isatty(0) and os.isatty(1)):
        return
    def later():
        time.sleep(2)
        if _OWN not in _last:
            _report(_OWN, "idle")
    threading.Thread(target=later, name="traveler-enhance-announce", daemon=True).start()


def register(ctx):
    _announce()
    ctx.register_hook("on_session_start", _session_start)
    ctx.register_hook("on_session_reset", _session_start)
    ctx.register_hook("on_session_end", _idle)
    ctx.register_hook("pre_llm_call", _working)
    ctx.register_hook("pre_api_request", _working)
    ctx.register_hook("post_llm_call", _idle)
    ctx.register_hook("agent_loop_stopped", _idle)
    ctx.register_hook("pre_approval_request", _ask)
    ctx.register_hook("post_approval_response", _answered)
    ctx.register_hook("on_human_input_request", _ask)
    ctx.register_hook("on_human_input_resolved", _answered)
    ctx.register_hook("subagent_start", _subagent)
    ctx.register_hook("pre_tool_call", _tool_work)
    ctx.register_hook("post_api_request", _api_done)
