#!/bin/sh
# herdr-traveler-enhance：在 hc 主机安装智能体桥接，在 GUI 客户端可选安装 Space 规则。
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_HOME=${HERDR_APP_HOME:-"$HOME/.config/herdr-app"}
HERMES_DIR=${HERMES_HOME:-"$HOME/.hermes"}
OMP_DIR=${OMP_AGENT_DIR:-"$HOME/.omp/agent"}
CODEX_DIR=${CODEX_HOME:-"$HOME/.codex"}
BACKUP="$APP_HOME/backups/traveler-enhance-$(date +%Y%m%d%H%M%S)-$$"
PYTHON=$(command -v python3 || true)
CLIENT=0
FORCE=0

usage() {
  printf '%s\n' '用法：sh install.sh [--force]' '默认要求从 Herdr 管理的本地或远程 Machine 终端运行；--force 仅跳过终端入口检查。'
}
while [ "$#" -gt 0 ]; do
  case "$1" in
    --force) FORCE=1 ;;
    -h|--help) usage; exit 0 ;;
    *) printf '未知参数：%s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

# 智能体主机只需要 herdr-core；Herdr App GUI 和 Traveler 主题不必装在服务器上。
if ! command -v hc >/dev/null 2>&1; then
  printf '%s\n' '错误：未检测到 hc（herdr-core）。请先安装 hc；没有 hc，Herdr App 无法管理此机器上的终端和智能体。' >&2
  exit 1
fi
if [ "$FORCE" -eq 1 ]; then
  printf '%s\n' '[跳过] --force：跳过 Herdr 托管终端入口检查，但不会跳过 hc 依赖'
else
  # HC_TERMINAL_ID 证明是 hc 终端；Space/Tab 标签进一步确认 Herdr 托管上下文。
  # 标签可手动添加，这只是安装防误操作检查，不是 GUI 身份认证。
  MANAGED=0
  TERMINAL_INFO=
  if [ -n "${HC_TERMINAL_ID:-}" ]; then
    TERMINAL_INFO=$(hc get "$HC_TERMINAL_ID" --json 2>/dev/null || true)
  fi
  if printf '%s' "$TERMINAL_INFO" | grep -Eq '"state"[[:space:]]*:[[:space:]]*"live"' \
    && printf '%s' "$TERMINAL_INFO" | grep -Eq '"herdr\.space"[[:space:]]*:[[:space:]]*"[^"]+"' \
    && printf '%s' "$TERMINAL_INFO" | grep -Eq '"herdr\.tab"[[:space:]]*:[[:space:]]*"[^"]+"'; then
    MANAGED=1
  fi
  if [ "$MANAGED" -ne 1 ]; then
    printf '%s\n' '错误：未检测到 Herdr 管理的终端上下文。' '请从 Herdr App 的本地 Space 或远程 Machine 终端运行；SSH/CI 可显式使用 sh install.sh --force。' >&2
    exit 1
  fi
  printf '%s\n' '[检测] Herdr 托管终端：安装此机器上检测到的智能体桥接'
fi

# Space 是客户端 mod。只有本机同时存在 GUI 和主题时才安装，纯服务器正常跳过。
if command -v herdr-app >/dev/null 2>&1; then
  if [ -f "$APP_HOME/layouts/traveler.json" ]; then
    CLIENT=1
  else
    printf '%s\n' '[跳过] 本机有 Herdr App，但未安装 herdr-traveler 主题；仅跳过客户端 Space 规则'
  fi
else
  printf '%s\n' '[跳过] 本机无 Herdr App GUI（服务器属正常情况）；智能体 HP/SP 不需要 GUI 或主题'
fi
mkdir -p "$BACKUP"

backup_file() {
  # 仅备份实际存在的用户文件；目标路径由调用方固定，不接受用户输入。
  if [ -f "$1" ]; then
    mkdir -p "$(dirname -- "$2")"
    cp "$1" "$2"
  fi
}

if [ "$CLIENT" -eq 1 ]; then
  printf '%s\n' '[安装] 当前 GUI 客户端的 Traveler Space 建筑规则'
  backup_file "$APP_HOME/mods/traveler-spaces/main.js" "$BACKUP/mods/traveler-spaces/main.js"
  mkdir -p "$APP_HOME/mods/traveler-spaces"
  cp "$ROOT/mods/traveler-spaces/main.js" "$APP_HOME/mods/traveler-spaces/main.js"

  # 角色卡片：亮色框线程序标签（codex/omp/hermes 等）+ 模型名 + HP/SP。
  # 覆盖上游 traveler-agents 的 main.js/lib.js，codex 行为以插件为准；art/sprites/jobs.json 仍由主题提供。
  printf '%s\n' '[安装] 当前 GUI 客户端的 Traveler 角色标签增强'
  backup_file "$APP_HOME/mods/traveler-agents/main.js" "$BACKUP/mods/traveler-agents/main.js"
  backup_file "$APP_HOME/mods/traveler-agents/lib.js" "$BACKUP/mods/traveler-agents/lib.js"
  mkdir -p "$APP_HOME/mods/traveler-agents"
  cp "$ROOT/mods/traveler-agents/main.js" "$APP_HOME/mods/traveler-agents/main.js"
  cp "$ROOT/mods/traveler-agents/lib.js" "$APP_HOME/mods/traveler-agents/lib.js"

  # 上游 traveler.json 可能漏写根级 preview 字段，导致设置里布局无缩略图。
  # 仅在缺失且 traveler.png 存在时补上；已有该字段则忽略，兼容上游未来的修复。
  if [ -n "$PYTHON" ]; then
    backup_file "$APP_HOME/layouts/traveler.json" "$BACKUP/layouts/traveler.json"
    "$PYTHON" - "$APP_HOME/layouts/traveler.json" "$APP_HOME/layouts/traveler.png" <<'PY'
import json, os, sys
layout, image = sys.argv[1], sys.argv[2]
try:
    with open(layout, encoding="utf-8") as f:
        data = json.load(f)
except (OSError, ValueError):
    print("[跳过] 无法解析 traveler.json，未改动 preview")
    sys.exit(0)
if not isinstance(data, dict):
    print("[跳过] traveler.json 格式异常，未改动 preview")
    sys.exit(0)
if "preview" in data:
    print("[忽略] traveler.json 已有 preview 字段")
    sys.exit(0)
if not os.path.isfile(image):
    print("[跳过] 未找到 layouts/traveler.png，未添加 preview")
    sys.exit(0)
data["preview"] = "layouts/traveler.png"
tmp = layout + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
    f.write("\n")
os.replace(tmp, layout)
print("[安装] 已为 traveler.json 补全 preview 缩略图字段")
PY
  else
    printf '%s\n' '[跳过] 未找到 python3，无法自动补全布局 preview 缩略图字段'
  fi
fi

# OMP：只有检测到 CLI 或已有配置目录时才安装，避免在无关机器上创建配置树。
if command -v omp >/dev/null 2>&1 || [ -d "$OMP_DIR" ]; then
  printf '%s\n' '[检测] OMP：安装 HP/SP 扩展'
  backup_file "$OMP_DIR/extensions/traveler-hp.ts" "$BACKUP/omp/traveler-hp.ts"
  mkdir -p "$OMP_DIR/extensions"
  cp "$ROOT/omp/traveler-hp.ts" "$OMP_DIR/extensions/traveler-hp.ts"
else
  printf '%s\n' '[跳过] 未检测到 OMP'
fi

# Codex：通过官方 Stop hook 写入 HP/SP，合并 hooks.json，不覆盖现有 notify/hooks。
if command -v codex >/dev/null 2>&1 || [ -d "$CODEX_DIR" ]; then
  if [ -z "$PYTHON" ]; then
    printf '%s\n' '错误：检测到 Codex，但 HP/SP 桥接需要 python3（3.11 或更新版本）。' >&2
    exit 1
  fi
  printf '%s\n' '[检测] Codex：安装 HP/SP Stop hook'
  mkdir -p "$CODEX_DIR/traveler-enhance"
  backup_file "$CODEX_DIR/traveler-enhance/traveler_vitals.py" "$BACKUP/codex/traveler_vitals.py"
  cp "$ROOT/codex/traveler_vitals.py" "$CODEX_DIR/traveler-enhance/traveler_vitals.py"
  "$PYTHON" "$ROOT/codex/install.py" \
    --codex-home "$CODEX_DIR" \
    --bridge "$CODEX_DIR/traveler-enhance/traveler_vitals.py" \
    --python "$PYTHON" \
    --backup "$BACKUP/codex/hooks.json"
else
  printf '%s\n' '[跳过] 未检测到 Codex'
fi

# Hermes：统一角色状态与 HP/SP；未检测到时不创建 Hermes 配置。
if command -v hermes >/dev/null 2>&1 || [ -d "$HERMES_DIR" ]; then
  printf '%s\n' '[检测] Hermes：安装状态与 HP/SP 插件'
  backup_file "$HERMES_DIR/plugins/traveler-enhance/__init__.py" "$BACKUP/hermes/__init__.py"
  backup_file "$HERMES_DIR/plugins/traveler-enhance/plugin.yaml" "$BACKUP/hermes/plugin.yaml"
  mkdir -p "$HERMES_DIR/plugins/traveler-enhance"
  cp "$ROOT/hermes/__init__.py" "$HERMES_DIR/plugins/traveler-enhance/__init__.py"
  cp "$ROOT/hermes/plugin.yaml" "$HERMES_DIR/plugins/traveler-enhance/plugin.yaml"
  if command -v hermes >/dev/null 2>&1; then
    hermes plugins enable traveler-enhance --no-allow-tool-override
  else
    printf '%s\n' 'Hermes 文件已安装；找到 Hermes CLI 后再启用 traveler-enhance。'
  fi
else
  printf '%s\n' '[跳过] 未检测到 Hermes'
fi

if [ "$CLIENT" -eq 1 ]; then
  herdr-app check "$APP_HOME/mods/traveler-spaces"
  printf '%s\n' 'Space 规则由当前 Herdr App 热加载；其他 GUI 客户端需分别安装此客户端组件。'
fi

printf 'herdr-traveler-enhance 安装完成。备份：%s\n' "$BACKUP"
printf '%s\n' '重启此机器上的 OMP、Codex 和 Hermes；连接的 Traveler 客户端可读取其 HP/SP 缓存。'
printf '%s\n' 'Codex 首次安装或 hook 变化后，请在 Codex 中执行 /hooks，审查并信任 Traveler hook。'
