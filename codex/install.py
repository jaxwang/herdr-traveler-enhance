#!/usr/bin/env python3
"""把 Traveler 的 Stop hook 合并进 Codex hooks.json，保留所有现有 hook。"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import tempfile
import tomllib
from pathlib import Path
from typing import Any


def _load(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"hooks": {}}
    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict) or not isinstance(data.get("hooks", {}), dict):
        raise ValueError(f"{path} 必须是包含 hooks 对象的 JSON")
    data.setdefault("hooks", {})
    return data


def _write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _contains_bridge(groups: Any, bridge: Path) -> bool:
    """只按脚本绝对路径判重；用户其它 Stop hook 原样保留。"""
    if not isinstance(groups, list):
        return False
    marker = str(bridge)
    return any(
        isinstance(group, dict)
        and isinstance(group.get("hooks"), list)
        and any(
            isinstance(handler, dict)
            and handler.get("type") == "command"
            and marker in str(handler.get("command", ""))
            for handler in group["hooks"]
        )
        for group in groups
    )


def install(codex_home: Path, bridge: Path, python: str, backup: Path) -> bool:
    config_path = codex_home / "config.toml"
    if config_path.exists():
        with config_path.open("rb") as stream:
            config = tomllib.load(stream)
        features = config.get("features") or {}
        if isinstance(features, dict) and features.get("hooks") is False:
            raise ValueError("Codex features.hooks=false；请先在 config.toml 中启用 hooks")

    path = codex_home / "hooks.json"
    data = _load(path)
    hooks = data["hooks"]
    stop = hooks.setdefault("Stop", [])
    if not isinstance(stop, list):
        raise ValueError(f"{path} 的 hooks.Stop 必须是数组")
    if _contains_bridge(stop, bridge):
        return False

    if path.exists():
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, backup)
    handler = {
        "type": "command",
        "command": f"{shlex.quote(python)} {shlex.quote(str(bridge))}",
        "timeout": 10,
        "async": True,
    }
    # 独立 matcher group，既不修改已有 hook，也便于用户通过 /hooks 单独审查。
    stop.append({"hooks": [handler]})
    _write(path, data)
    return True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--codex-home", type=Path, required=True)
    parser.add_argument("--bridge", type=Path, required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--backup", type=Path, required=True)
    args = parser.parse_args()
    changed = install(args.codex_home.expanduser().resolve(), args.bridge.expanduser().resolve(), args.python, args.backup)
    print("installed" if changed else "unchanged")


if __name__ == "__main__":
    main()
