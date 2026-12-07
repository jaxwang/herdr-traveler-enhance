# herdr-traveler-enhance

**[English](README.md) | 简体中文**

> 基于 franky5440-afk 的 [herdr-traveler](https://github.com/franky5440-afk/herdr-traveler) 主题。

为 OMP、Codex、Hermes 提供主机侧 HP/SP 桥接，并为 **herdr-traveler** 主题提供可选的客户端 Space 建筑规则。

同时修复了上游的一个问题：Traveler 布局在 Herdr App 布局设置页面不显示缩略图。安装脚本会为 `traveler.json` 补上缺失的根级 `preview` 字段，使布局设置中正常显示缩略图。

## 部署模型

Herdr 由两个职责不同的程序组成：

- **herdr-core（`hc`）**运行并保持终端和智能体。Herdr App 通过它管理本机或远程机器。
- **Herdr App（`herdr-app`）**是 herdr-core 的一个 GUI 客户端。主题和 mod 运行在客户端，不要求每台被管理的服务器都安装 GUI。

因此，本插件分为两种安装角色：

| 角色 | 该机器的要求 | 安装内容 | 生效范围 |
| --- | --- | --- | --- |
| 智能体主机 | `hc` 和任意受支持的智能体 | OMP/Codex/Hermes HP/SP 桥接 | 任何连接此主机且启用 Traveler 的 Herdr App 都能读取 HP/SP |
| GUI 客户端 | `hc`、Herdr App、herdr-traveler | Traveler Space 建筑规则 | 仅安装了此 mod 的 GUI 客户端 |
| 同一机器兼有两种角色 | 上述对应要求 | 两类组件 | 主机指标和本机 Space 定制 |

**无界面的智能体服务器不需要安装 Herdr App 或 Traveler 主题。** 它只需要 `hc` 和受支持的智能体。服务器上出现的 `~/.config/herdr-app/data/` 仅是缓存目录，不代表安装了 GUI。

主机 HP/SP 和客户端 Space 规则的传播方式不同：

- **HP/SP**：每台智能体主机安装一次。所有连接到它的 Traveler 客户端都能读取该主机缓存，客户端自身不必安装本增强插件。
- **Space 图标**：每个需要修改建筑分配规则的 GUI 客户端分别安装。服务器上的插件无法修改另一台机器 GUI 中的 mod。

智能体必须运行在 Herdr 管理的 `hc` 终端中，以便通过 `HC_TERMINAL_ID` 确定缓存文件。

## HP / SP 语义

- **HP**：当前会话的剩余上下文百分比，`100 - 已用上下文 / 上下文窗口`。
- **SP**：距离智能体自动压缩阈值的剩余百分比，`0%` 表示已达到压缩阈值。
- SP **不是**五小时额度、API 配额或账户余额。为兼容 Traveler 现有界面，缓存字段仍叫 `fiveHourRemainingPct`。
- 桥接写入自己所在主机的 `$HERDR_APP_HOME/data/traveler/sessions/<HC_TERMINAL_ID>.json`；Traveler 通过 `hc` 读取远程主机缓存。

| 智能体 | 接入方式 | HP 来源 | SP 来源 |
| --- | --- | --- | --- |
| OMP | `~/.omp/agent/extensions/traveler-hp.ts` | `getContextUsage()` | `resolveThresholdTokens()` + `compaction.*` |
| Codex | `~/.codex/hooks.json` 的 `Stop` hook | 当前 transcript 的 `last_token_usage` | `model_auto_compact_token_limit`；未配置时显示 `—` |
| Hermes | `~/.hermes/plugins/traveler-enhance/` | `post_api_request` 的 usage | Hermes `ContextCompressor` + `compression.*` |

OMP 仅由主会话写入，跳过 `OMPCODE=1` 的嵌套进程。Codex 使用官方 hook 输入中的 `transcript_path` 及本次请求实际的 `model_context_window`，仅在 transcript 没有有效窗口时回退到 `config.toml`。它不会猜测其他终端的会话，也不会改写现有 `notify`。

## Space 建筑图标

- 没有智能体的 Space 固定使用 `mansion`。
- 有智能体的 Space 在 `palace / church / colosseum` 中按 Space 名称稳定分配。
- 同时识别 `agents()` 和 `panes().program.agent`，本机和远程 OMP、Codex、Hermes 使用同一套判断。
- 每 250ms 检查智能体启动/退出并刷新图标；`places.json` 的手动指定优先。
- 建筑图片由 herdr-traveler 主题提供，本插件只替换当前 GUI 客户端的 `traveler-spaces/main.js`。

## 角色程序标签

角色卡片在 HP/SP 条上方显示一个框线程序标签，右侧紧挨模型名。本插件增强上游 `traveler-agents` mod（`main.js` + `lib.js`），让所有受支持的智能体都显示标签、模型名和 HP/SP 条：

| `app`（OSC 7501） | 标签 | 框线颜色 |
| --- | --- | --- |
| `claude-code` | Claude | 金 `#e5c07b` |
| `codex` | Codex | 紫 `#c084fc` |
| `opencode` | OpenCode | 青 `#22d3ee` |
| `omp` | OMP | 绿 `#4ade80` |
| `hermes` | Hermes | 橙 `#fb923c` |

- 固定亮色在深色 Traveler 主题下清晰可辨，且每种智能体彼此区分。
- 上游把 Codex/OpenCode 当作没有 HP/SP 的 “builder”；本插件覆盖该行为，让 Codex、OMP、Hermes 都显示来自桥接的 HP/SP 及模型名。冲突时以插件为准。
- 模型名（`model · effort`）来自同一份 HP/SP 缓存，显示在标签右侧。含 provider 前缀时只取最后一个斜杠后的部分，例如 `self-host/kimi-k3.1-pro` 显示为 `kimi-k3.1-pro`。
- 立绘、动图、`jobs.json` 仍由主题提供；只替换当前 GUI 客户端的 `main.js`/`lib.js`。

## 安装

在需要组件的每台机器上克隆完整仓库，并从 Herdr 管理的终端执行：

```sh
git clone https://github.com/jaxwang/herdr-traveler-enhance.git
cd herdr-traveler-enhance
sh install.sh
```

默认要求以下安装上下文：

- `hc` 位于 `PATH`。
- `HC_TERMINAL_ID` 非空。
- `hc get "$HC_TERMINAL_ID" --json` 显示终端为 `live`，且具有非空的 `herdr.space` 和 `herdr.tab` 标签。

Herdr App 中本地 Space 和远程 Machine 的终端都支持这种检测。它只是安装防误操作检查，**不是身份认证**：标签可以手动添加，因此不能证明终端一定由 GUI 创建。

如果明确需要通过普通 SSH、CI 或配置管理工具安装，可只跳过这个入口检查：

```sh
sh install.sh --force
```

`--force` 不会跳过 `hc` 依赖，也不改变组件检测。帮助命令为 `sh install.sh --help`。

安装器会：

1. 要求 `hc`；没有 herdr-core，Herdr App 无法管理此机器的终端和智能体。
2. 未显式指定 `--force` 时，检查 Herdr 托管终端上下文。
3. 通过 CLI 或已有配置目录检测 OMP、Codex、Hermes，并安装对应主机桥接。
4. **不要求**无界面主机安装 Herdr App 或 Traveler。
5. 仅当同一机器还有 `herdr-app` 和 `layouts/traveler.json` 时安装客户端 Space 规则与角色标签增强；否则只跳过这些客户端组件。
6. 在该 GUI 客户端上，若上游 `traveler.json` 漏写根级 `preview` 字段，则补上（指向 `layouts/traveler.png`），让布局在设置里显示缩略图。若该字段已存在（包括上游未来的修复），则原样保留。需要 `python3`，否则跳过。
7. 备份将被覆盖的文件到 `$HERDR_APP_HOME/backups/traveler-enhance-<时间>-<PID>/`。
8. 合并 Codex `hooks.json`，保留现有 hooks；重复安装不会重复注册。
9. 检测 Hermes CLI 存在时启用 `traveler-enhance` 插件。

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
2. 告知用户：**“智能体主机需要 hc，不需要 Herdr App 或 Traveler；Space 图标规则额外要求每个 GUI 客户端安装 Herdr App 和 Traveler。”**
3. 确认 `command -v hc` 成功。失败则停止并说明缺少 herdr-core。
4. 默认检查上述 Herdr 终端上下文。如果明确要在 Herdr 之外安装，应显式使用 `--force`，不要伪造标签。
5. 将 Herdr App 和 `${HERDR_APP_HOME:-~/.config/herdr-app}/layouts/traveler.json` 视为可选客户端条件；缺失时只跳过 Space 规则，不影响主机桥接。
6. 执行 `sh ./install.sh`；仅在明确的非 Herdr 安装场景使用 `sh ./install.sh --force`。不要只复制某一个桥接文件，安装器会自动检测并备份。
7. 检查命令退出状态及输出中的已安装/跳过列表；失败时报告具体错误，不要伪造成功。
8. 按下一节说明处理重启和 Codex hook 信任。

如果智能体只拿到 README 文本而没有项目文件，应先获取完整项目，不能凭 README 重新生成桥接代码。

## 安装后生效

- **远程 HP/SP**：重启主机上的相关智能体。智能体发布数据后，连接的 Traveler 客户端即可读取；该主机不需要 GUI 或主题。
- **Space**：安装了 mod 的客户端由 Herdr 热加载；用 `herdr-app do layout.switch '{"name":"traveler"}'` 切换主题。其他 GUI 客户端如有需要则分别安装。
- **OMP**：退出并重启对应终端中的 OMP；恢复会话可执行 `omp -c`。
- **Codex**：重启 Codex；首次安装或 hook 内容变化后，在 Codex 中执行 `/hooks`，审查并信任 Traveler hook。这是 Codex 的安全机制，安装器不会绕过。
- **Hermes**：重启 gateway；新建会话支持最完整，旧恢复会话可能缺少终端映射。

## 验证与卸载

```sh
sh -n install.sh
python3 -m py_compile codex/traveler_vitals.py codex/install.py hermes/__init__.py
# 仅在安装了客户端组件的 GUI 客户端执行：
herdr-app check "${HERDR_APP_HOME:-$HOME/.config/herdr-app}/mods/traveler-spaces"
herdr-app check "${HERDR_APP_HOME:-$HOME/.config/herdr-app}/mods/traveler-agents"
```

卸载时，从安装器输出的备份目录恢复对应文件。Codex 只删除新增的 Traveler `Stop` group，保留其他 hooks。恢复后重启相关智能体。移除 Space 定制时，恢复客户端的 `traveler-spaces/main.js` 备份。

## 项目结构

```text
install.sh                  hc 主机检测与可选 GUI 客户端安装
mods/traveler-spaces/       客户端 Space 建筑分配规则
mods/traveler-agents/       客户端角色程序标签、模型名与 HP/SP 条
omp/traveler-hp.ts          OMP 主机 HP/SP 扩展
codex/traveler_vitals.py    Codex 主机 Stop hook 与缓存写入
codex/install.py            幂等合并 Codex hooks.json
hermes/                     Hermes 主机状态与 HP/SP 插件
```
