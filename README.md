# herdr-traveler-enhance

**English | [简体中文](README.zh-CN.md)**

> Based on the [herdr-traveler](https://github.com/franky5440-afk/herdr-traveler) theme by franky5440-afk.

Host-side HP/SP bridges for OMP, Codex, and Hermes, plus an optional client-side Space building mod for the **herdr-traveler** theme.

It also fixes an upstream issue where the Traveler layout shows no thumbnail in the Herdr App layout settings: the installer adds the missing root `preview` field to `traveler.json` so the layout previews correctly.

## Deployment model

Herdr has two separate programs:

- **herdr-core (`hc`)** runs terminals and agents and keeps them alive. It is the component a Herdr App connects to on a local or remote machine.
- **Herdr App (`herdr-app`)** is a GUI client of herdr-core. Themes and mods run in this client, not on every server it manages.

Accordingly, this plugin has two installation roles:

| Role | Requirements on that machine | Installed components | Scope |
| --- | --- | --- | --- |
| Agent host | `hc` and any supported agents | OMP/Codex/Hermes HP/SP bridges | Any connected Herdr App using Traveler can read the host's HP/SP |
| GUI client | `hc`, Herdr App, and herdr-traveler | Traveler Space building rules | Only the GUI client where the mod is installed |
| Combined machine | All applicable requirements above | Both component groups | Host metrics plus local Space customization |

**A headless agent server does not need Herdr App or the Traveler theme.** It only needs `hc` and the supported agents. The `~/.config/herdr-app/data/` path created on such a server is just a cache location; it does not imply that the GUI is installed.

Host HP/SP and client Space rules have different distribution semantics:

- **HP/SP:** install once on each agent host. Every connected Traveler client can read that host's cache without installing this enhancement locally.
- **Space icons:** install on each GUI client where you want the changed building assignment. Installing the plugin on a server cannot modify mods in another machine's GUI.

Agents must run in Herdr-managed `hc` terminals so that `HC_TERMINAL_ID` identifies their cache files.

## HP / SP semantics

- **HP**: remaining context in the current session: `100 - used context / context window`.
- **SP**: remaining headroom before the agent's automatic-compaction threshold. `0%` means the threshold has been reached.
- SP is **not** a five-hour quota, API allowance, or account balance. The cache field remains `fiveHourRemainingPct` for compatibility with the existing Traveler UI.
- Agent bridges write to `$HERDR_APP_HOME/data/traveler/sessions/<HC_TERMINAL_ID>.json` on their own host. Traveler reads remote hosts through `hc`.

| Agent | Integration | HP source | SP source |
| --- | --- | --- | --- |
| OMP | `~/.omp/agent/extensions/traveler-hp.ts` | `getContextUsage()` | `resolveThresholdTokens()` + `compaction.*` |
| Codex | `Stop` hook in `~/.codex/hooks.json` | `last_token_usage` in the current transcript | `model_auto_compact_token_limit`; `—` when unset |
| Hermes | `~/.hermes/plugins/traveler-enhance/` | usage from `post_api_request` | Hermes `ContextCompressor` + `compression.*` |

Only the main OMP session writes metrics; nested `OMPCODE=1` processes are skipped. Codex uses the official hook's `transcript_path` and its actual `model_context_window`, falling back to `config.toml` only when the transcript has no valid window. It does not guess another terminal's session or replace an existing `notify` command.

## Space building icons

- Spaces without an agent use `mansion`.
- Spaces with an agent are stably assigned `palace`, `church`, or `colosseum` by Space name.
- Both `agents()` and `panes().program.agent` are recognized, so local and remote OMP, Codex, and Hermes agents share the same logic.
- Agent starts and exits are checked every 250 ms. Manual assignments in `places.json` take precedence.
- Building artwork comes from herdr-traveler; this plugin replaces only `traveler-spaces/main.js` on the current GUI client.

## Agent program tags

The agent card shows a framed program tag beside the model name, above the HP/SP bars. This plugin extends the upstream `traveler-agents` mod (`main.js` + `lib.js`) so the tag, model name, and HP/SP bars appear for every supported agent:

| `app` (OSC 7501) | Tag | Frame color |
| --- | --- | --- |
| `claude-code` | Claude | gold `#e5c07b` |
| `codex` | Codex | purple `#c084fc` |
| `opencode` | OpenCode | cyan `#22d3ee` |
| `omp` | OMP | green `#4ade80` |
| `hermes` | Hermes | orange `#fb923c` |

- Bright fixed colors stay legible on the dark Traveler theme and distinguish each agent.
- Upstream treats Codex/OpenCode as "builders" with no HP/SP; this plugin overrides that so Codex, OMP, and Hermes show HP/SP from the bridges plus the model name. On conflict, the plugin wins.
- The model name (`model · effort`) comes from the same HP/SP cache and sits to the right of the tag. A provider prefix is stripped — only the part after the last `/` is shown, so `self-host/kimi-k3.1-pro` displays as `kimi-k3.1-pro`.
- Portraits, sprites, and `jobs.json` still come from the theme; only `main.js`/`lib.js` are replaced on the current GUI client.

## Install

Clone the complete repository on each machine where a component is needed, then run from a Herdr-managed terminal:

```sh
git clone https://github.com/jaxwang/herdr-traveler-enhance.git
cd herdr-traveler-enhance
sh install.sh
```

By default, the installer requires all of the following installation context:

- `hc` on `PATH`.
- A non-empty `HC_TERMINAL_ID`.
- `hc get "$HC_TERMINAL_ID" --json` reporting a live terminal with non-empty `herdr.space` and `herdr.tab` labels.

This supports terminals in both local Spaces and remote Machines shown by Herdr App. It is an installation guardrail, **not authentication**: labels can be added manually, so the check cannot prove that a GUI created the terminal.

For intentional installation from ordinary SSH, CI, or configuration management, explicitly bypass only this entry check:

```sh
sh install.sh --force
```

`--force` does not bypass the `hc` dependency or change component detection. Run `sh install.sh --help` for usage.

The installer:

1. Requires `hc`; without herdr-core, Herdr App cannot manage the machine's terminals or agents.
2. Applies the managed-terminal guardrail unless `--force` is explicit.
3. Detects OMP, Codex, and Hermes through their CLIs or existing configuration directories and installs their host bridges.
4. Does **not** require Herdr App or Traveler on a headless host.
5. Installs the client-side Space rules and agent-tag enhancement only when the same machine also has `herdr-app` and `layouts/traveler.json`; otherwise it skips only those client components.
6. On that GUI client, adds the root `preview` field to `traveler.json` (pointing to `layouts/traveler.png`) when the upstream layout omits it, so the layout shows a thumbnail in Settings. If the field already exists — including a future upstream fix — it is left untouched. Requires `python3`; skipped otherwise.
7. Backs up replaced files to `$HERDR_APP_HOME/backups/traveler-enhance-<timestamp>-<PID>/`.
8. Merges Codex `hooks.json` without removing existing hooks. Repeated installs do not duplicate the hook.
9. Enables the Hermes `traveler-enhance` plugin when the Hermes CLI is available.

Override installation paths with environment variables when needed:

```sh
HERDR_APP_HOME=/path/to/herdr-app \
OMP_AGENT_DIR=/path/to/omp/agent \
CODEX_HOME=/path/to/codex \
HERMES_HOME=/path/to/hermes \
sh install.sh
```

Codex requires Python 3.11 or newer. The OMP and Hermes bridges use their own runtimes and do not depend on this Python installation.

## Agent-guided installation

An agent reading this README with access to the complete repository can install the plugin without asking for paths again:

1. Enter this README's directory and verify that `install.sh`, `mods/`, `omp/`, `codex/`, and `hermes/` exist.
2. Tell the user: **“Agent hosts need hc, not Herdr App or Traveler. Space icon rules additionally require Herdr App and Traveler on each GUI client.”**
3. Require `command -v hc` to succeed. If it fails, stop and identify herdr-core as the missing prerequisite.
4. By default, require the Herdr terminal context described above. If installation is intentionally running outside Herdr, use `--force` explicitly rather than fabricating labels.
5. Treat Herdr App and `${HERDR_APP_HOME:-~/.config/herdr-app}/layouts/traveler.json` as optional client-side prerequisites. Their absence skips Space rules, not host bridges.
6. Run `sh ./install.sh`, or `sh ./install.sh --force` only for the intentional non-Herdr case. Do not copy only one bridge manually; the installer handles detection and backups.
7. Check the exit status and installed/skipped list. Report the actual error on failure.
8. Follow the activation steps below, including Codex hook trust.

If an agent has only this README text but not the repository files, it must obtain the complete repository first rather than recreating the bridges from the documentation.

## Activation

- **Remote HP/SP:** Restart the relevant agents on their host. Connected Traveler clients read new values after the agents publish them; no GUI or theme installation is required on that host.
- **Space:** Herdr hot-reloads the mod on the client where it was installed. Switch themes with `herdr-app do layout.switch '{"name":"traveler"}'`. Repeat the client installation on other GUI clients if desired.
- **OMP:** Restart OMP in the relevant terminal; use `omp -c` to resume the previous session.
- **Codex:** Restart Codex. After the first install or a hook change, run `/hooks`, review, and trust the Traveler hook. The installer does not bypass this Codex security check.
- **Hermes:** Restart the gateway. New sessions have the most complete support; older resumed sessions may lack terminal mapping.

## Verify and uninstall

```sh
sh -n install.sh
python3 -m py_compile codex/traveler_vitals.py codex/install.py hermes/__init__.py
# Only on a GUI client where the client components were installed:
herdr-app check "${HERDR_APP_HOME:-$HOME/.config/herdr-app}/mods/traveler-spaces"
herdr-app check "${HERDR_APP_HOME:-$HOME/.config/herdr-app}/mods/traveler-agents"
```

Restore replaced files from the backup directory printed by the installer. For Codex, remove only the Traveler `Stop` group; preserve all other hooks. Restart the affected agents after restoration. To remove Space customization, restore the client-side `traveler-spaces/main.js` backup.

## Project layout

```text
install.sh                  hc host detection and optional GUI client installation
mods/traveler-spaces/       Client-side Space building assignment rules
mods/traveler-agents/       Client-side agent program tags, model name, and HP/SP bars
omp/traveler-hp.ts          OMP host HP/SP extension
codex/traveler_vitals.py    Codex host Stop hook and cache writer
codex/install.py            Idempotent Codex hooks.json merger
hermes/                     Hermes host status and HP/SP plugin
```
