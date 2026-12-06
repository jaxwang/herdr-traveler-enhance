# herdr-traveler-enhance

**English | [简体中文](README.zh-CN.md)**

An independent enhancement plugin for the **herdr-traveler** theme. It unifies HP/SP semantics across OMP, Codex, and Hermes, and changes how Space building icons are assigned.

> **Requirements:** Herdr App and the herdr-traveler theme. This repository is not a standalone theme and does not include Traveler portraits, building artwork, or panel layouts. The installer exits before changing files if either prerequisite is missing.

## Behavior

### HP / SP

- **HP**: remaining context in the current session: `100 - used context / context window`.
- **SP**: remaining headroom before the agent's automatic-compaction threshold. `0%` means the threshold has been reached.
- SP is **not** a five-hour quota, API allowance, or account balance. The cache field remains `fiveHourRemainingPct` for compatibility with the existing Traveler UI.
- All three agents write to `$HERDR_APP_HOME/data/traveler/sessions/<HC_TERMINAL_ID>.json`.

| Agent | Integration | HP source | SP source |
| --- | --- | --- | --- |
| OMP | `~/.omp/agent/extensions/traveler-hp.ts` | `getContextUsage()` | `resolveThresholdTokens()` + `compaction.*` |
| Codex | `Stop` hook in `~/.codex/hooks.json` | `last_token_usage` in the current transcript | `model_auto_compact_token_limit`; `—` when unset |
| Hermes | `~/.hermes/plugins/traveler-enhance/` | usage from `post_api_request` | Hermes `ContextCompressor` + `compression.*` |

Only the main OMP session writes metrics; nested `OMPCODE=1` processes are skipped. Codex uses the official hook's `transcript_path` and its actual `model_context_window`, falling back to `config.toml` only when the transcript has no valid window. It does not guess another terminal's session or replace an existing `notify` command.

### Space building icons

- Spaces without an agent use `mansion`.
- Spaces with an agent are stably assigned `palace`, `church`, or `colosseum` by Space name.
- Both `agents()` and `panes().program.agent` are recognized, so OMP, Codex, and Hermes share the same logic.
- Agent starts and exits are checked every 250 ms. Manual assignments in `places.json` take precedence.
- Building artwork comes from herdr-traveler; this plugin replaces only `traveler-spaces/main.js`.

## Install

Clone the complete repository and run the installer from its root:

```sh
git clone https://github.com/jaxwang/herdr-traveler-enhance.git
cd herdr-traveler-enhance
sh install.sh
```

The installer:

1. Requires `herdr-app` on `PATH` and checks for `layouts/traveler.json`.
2. Detects OMP, Codex, and Hermes through their CLIs or existing configuration directories; missing agents are skipped.
3. Installs the Traveler Space rules and detected agent bridges.
4. Backs up replaced files to `$HERDR_APP_HOME/backups/traveler-enhance-<timestamp>-<PID>/`.
5. Merges Codex `hooks.json` without removing existing hooks. Repeated installs do not duplicate the hook.
6. Enables the Hermes `traveler-enhance` plugin when the Hermes CLI is available.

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
2. Tell the user: **“herdr-traveler-enhance requires Herdr App and the herdr-traveler theme.”**
3. Require `command -v herdr-app` to succeed and `${HERDR_APP_HOME:-~/.config/herdr-app}/layouts/traveler.json` to exist. If either is missing, stop and identify the prerequisite; do not install into the default `main` theme and claim success.
4. Run `sh ./install.sh`. Do not copy only one bridge manually; the installer handles detection and backups.
5. Check the exit status and installed/skipped list. Report the actual error on failure.
6. Follow the activation steps below, including Codex hook trust.

If an agent has only this README text but not the repository files, it must obtain the complete repository first rather than recreating the bridges from the documentation.

## Activation

- **Space**: Herdr hot-reloads the mod. Switch themes with `herdr-app do layout.switch '{"name":"traveler"}'`.
- **OMP**: Restart OMP in the relevant terminal; use `omp -c` to resume the previous session.
- **Codex**: Restart Codex. After the first install or a hook change, run `/hooks`, review, and trust the Traveler hook. The installer does not bypass this Codex security check.
- **Hermes**: Restart the gateway. New sessions have the most complete support; older resumed sessions may lack terminal mapping.

## Verify and uninstall

```sh
sh -n install.sh
python3 -m py_compile codex/traveler_vitals.py codex/install.py hermes/__init__.py
herdr-app check "${HERDR_APP_HOME:-$HOME/.config/herdr-app}/mods/traveler-spaces"
```

Restore replaced files from the backup directory printed by the installer. For Codex, remove only the Traveler `Stop` group; preserve all other hooks. Restart the affected agents after restoration.

## Project layout

```text
install.sh                  Detection, backup, and installation entry point
mods/traveler-spaces/       Space building assignment rules
omp/traveler-hp.ts          OMP HP/SP extension
codex/traveler_vitals.py    Codex Stop hook and cache writer
codex/install.py            Idempotent Codex hooks.json merger
hermes/                     Hermes status and HP/SP plugin
```
