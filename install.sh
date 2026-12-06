#!/bin/sh
# herdr-traveler-enhance 统一安装：Traveler Space 规则及检测到的智能体桥接。
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_HOME=${HERDR_APP_HOME:-"$HOME/.config/herdr-app"}
HERMES_DIR=${HERMES_HOME:-"$HOME/.hermes"}
OMP_DIR=${OMP_AGENT_DIR:-"$HOME/.omp/agent"}
CODEX_DIR=${CODEX_HOME:-"$HOME/.codex"}
BACKUP="$APP_HOME/backups/traveler-enhance-$(date +%Y%m%d%H%M%S)-$$"
PYTHON=$(command -v python3 || true)

printf '%s\n' 'herdr-traveler-enhance: 此插件需要 herdr-app，并且必须配合 herdr-traveler 主题使用。'
if ! command -v herdr-app >/dev/null 2>&1; then
  printf '%s\n' '错误：未检测到 herdr-app CLI。请先安装 Herdr App 并确保 herdr-app 在 PATH 中，再运行本安装器。' >&2
  exit 1
fi
if [ ! -f "$APP_HOME/layouts/traveler.json" ]; then
  printf '错误：未找到 %s/layouts/traveler.json。请先安装并启用 herdr-traveler 主题，再运行本安装器。\n' "$APP_HOME" >&2
  exit 1
fi
mkdir -p "$BACKUP"

backup_file() {
  # 仅备份实际存在的用户文件；目标路径由调用方固定，不接受用户输入。
  if [ -f "$1" ]; then
    mkdir -p "$(dirname -- "$2")"
    cp "$1" "$2"
  fi
}

# Traveler Spaces：无 agent 用 mansion，有 agent 使用另外三种建筑。
printf '%s\n' '[安装] Traveler Space 建筑规则'
backup_file "$APP_HOME/mods/traveler-spaces/main.js" "$BACKUP/mods/traveler-spaces/main.js"
mkdir -p "$APP_HOME/mods/traveler-spaces"
cp "$ROOT/mods/traveler-spaces/main.js" "$APP_HOME/mods/traveler-spaces/main.js"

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

if command -v herdr-app >/dev/null 2>&1; then
  herdr-app check "$APP_HOME/mods/traveler-spaces"
fi

printf 'herdr-traveler-enhance 安装完成。备份：%s\n' "$BACKUP"
printf '%s\n' '生效：Space 规则由 Herdr 热加载；重启 OMP、Codex 和 Hermes。'
printf '%s\n' 'Codex 首次安装或 hook 变化后，请在 Codex 中执行 /hooks，审查并信任 Traveler hook。'
