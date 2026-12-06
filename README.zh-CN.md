# herdr-traveler-enhance

**[English](README.md) | 简体中文**

增强 **herdr-traveler** 主题的独立插件，统一 OMP、Codex、Hermes 的 HP/SP 语义，并修改 Space 建筑图标的分配规则。

> **前置要求：必须安装 Herdr App，并配合 herdr-traveler 主题使用。** 本插件不是独立主题，也不提供 Traveler 的角色立绘、建筑图片或面板布局。任一前置条件缺失时，安装器都会在修改文件前停止。

## 统一规则

### HP / SP

- **HP**：当前会话的剩余上下文百分比，`100 - 已用上下文 / 上下文窗口`。
- **SP**：距离智能体自动压缩阈值的剩余百分比，`0%` 表示已达到压缩阈值。
- SP **不是**五小时额度、API 配额或账户余额。为兼容 Traveler 现有界面，缓存字段仍叫 `fiveHourRemainingPct`。
- 三种智能体写入同一缓存：`$HERDR_APP_HOME/data/traveler/sessions/<HC_TERMINAL_ID>.json`。

| 智能体 | 接入方式 | HP 来源 | SP 来源 |
| --- | --- | --- | --- |
| OMP | `~/.omp/agent/extensions/traveler-hp.ts` | `getContextUsage()` | `resolveThresholdTokens()` + `compaction.*` |
| Codex | `~/.codex/hooks.json` 的 `Stop` hook | 当前 transcript 的 `last_token_usage` | `model_auto_compact_token_limit`；未配置时显示 `—` |
| Hermes | `~/.hermes/plugins/traveler-enhance/` | `post_api_request` 的 usage | Hermes `ContextCompressor` + `compression.*` |

OMP 仅由主会话写入，跳过 `OMPCODE=1` 的嵌套进程。Codex 使用官方 hook 输入中的 `transcript_path` 及本次请求实际的 `model_context_window`，仅在 transcript 没有有效窗口时回退到 `config.toml`。它不会猜测其他终端的会话，也不会改写现有 `notify`。

### Space 建筑图标

- 没有智能体的 Space 固定使用 `mansion`。
- 有智能体的 Space 在 `palace / church / colosseum` 中按 Space 名称稳定分配。
- 同时识别 `agents()` 和 `panes().program.agent`，因此 OMP、Codex、Hermes 使用同一套判断。
- 每 250ms 检查智能体启动/退出并刷新图标；`places.json` 的手动指定优先。
- 建筑图片由 herdr-traveler 主题提供，本插件只替换 `traveler-spaces/main.js`。

## 一键安装

克隆完整仓库，在项目根目录执行：

```sh
git clone https://github.com/jaxwang/herdr-traveler-enhance.git
cd herdr-traveler-enhance
sh install.sh
```

安装器会：

1. 要求 `herdr-app` 位于 `PATH`，并检查 `layouts/traveler.json`。
2. 通过 CLI 或已有配置目录检测 OMP、Codex、Hermes，只安装检测到的桥接。
3. 安装 Traveler Space 建筑规则。
4. 备份将被覆盖的文件到 `$HERDR_APP_HOME/backups/traveler-enhance-<时间>-<PID>/`。
5. 合并 Codex `hooks.json`，保留现有 hooks；重复安装不会重复注册。
6. 检测 Hermes CLI 存在时启用 `traveler-enhance` 插件。

支持用环境变量覆盖安装路径：

```sh
HERDR_APP_HOME=/path/to/herdr-app \
OMP_AGENT_DIR=/path/to/omp/agent \
CODEX_HOME=/path/to/codex \
HERMES_HOME=/path/to/hermes \
sh install.sh
```

Codex 需要 Python 3.11 或更新版本。OMP 和 Hermes 桥接分别使用各自运行环境，不依赖这份 Python。

## 给智能体的自动安装说明

智能体读到本 README 且能够访问完整项目目录时，按以下步骤执行，不需要向用户重复询问路径：

1. 进入本 README 所在目录，确认 `install.sh`、`mods/`、`omp/`、`codex/`、`hermes/` 均存在。
2. 告知用户：**“herdr-traveler-enhance 需要 Herdr App，并且必须配合 herdr-traveler 主题使用。”**
3. 确认 `command -v herdr-app` 成功，且 `${HERDR_APP_HOME:-~/.config/herdr-app}/layouts/traveler.json` 存在。任一条件不满足则停止并说明缺失项；不要安装到默认 `main` 主题冒充完成。
4. 执行 `sh ./install.sh`，不要只复制某一个桥接文件。安装器会自动检测三种智能体并保留原配置备份。
5. 检查命令退出状态及输出中的已安装/跳过列表；失败时报告具体错误，不要伪造成功。
6. 按下一节说明处理重启和 Codex hook 信任。

如果智能体只拿到 README 文本而没有项目文件，应先获取完整项目，不能凭 README 重新生成桥接代码。

## 安装后生效

- **Space**：Herdr 热加载；用 `herdr-app do layout.switch '{"name":"traveler"}'` 切换到 Traveler 主题。
- **OMP**：退出并重启对应终端中的 OMP；恢复会话可执行 `omp -c`。
- **Codex**：重启 Codex；首次安装或 hook 内容变化后，在 Codex 中执行 `/hooks`，审查并信任 Traveler hook。这是 Codex 的安全机制，安装器不会绕过。
- **Hermes**：重启 gateway；新建会话支持最完整，旧恢复会话可能缺少终端映射。

## 验证与卸载

```sh
sh -n install.sh
python3 -m py_compile codex/traveler_vitals.py codex/install.py hermes/__init__.py
herdr-app check "${HERDR_APP_HOME:-$HOME/.config/herdr-app}/mods/traveler-spaces"
```

卸载时，从安装器输出的备份目录恢复对应文件。Codex 只删除新增的 Traveler `Stop` group，保留其他 hooks。恢复后重启相关智能体。

## 项目结构

```text
install.sh                  统一检测、备份与安装入口
mods/traveler-spaces/       Space 建筑分配规则
omp/traveler-hp.ts          OMP HP/SP 扩展
codex/traveler_vitals.py    Codex Stop hook 与缓存写入
codex/install.py            幂等合并 Codex hooks.json
hermes/                     Hermes 状态与 HP/SP 插件
```
