// Traveler HP/SP bridge for OMP.
// HP: remaining context. SP: remaining headroom before OMP's automatic-compaction threshold.
// SP=0 means the threshold is reached; it is not a provider quota.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import type { ExtensionAPI } from "@oh-my-pi/pi-coding-agent";
import {
  type CompactionSettings,
  resolveThresholdTokens,
} from "@oh-my-pi/pi-agent-core/compaction";

const terminalId = process.env.HC_TERMINAL_ID;
const nestedOmp = process.env.OMPCODE === "1";
const localId = typeof terminalId === "string" && /^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(terminalId);
const appHome = process.env.HERDR_APP_HOME || path.join(os.homedir(), ".config", "herdr-app");
const cacheFile = localId && !nestedOmp
  ? path.join(appHome, "data", "traveler", "sessions", `${terminalId}.json`)
  : null;

export default function (pi: ExtensionAPI) {
  if (!cacheFile) return;
  let settingsPromise: Promise<CompactionSettings> | undefined;

  const readSetting = async (key: string): Promise<unknown> => {
    const result = await pi.exec("omp", ["config", "get", `compaction.${key}`, "--json"]);
    if (result.code !== 0) throw new Error(result.stderr || `omp config get ${key} failed`);
    const parsed: unknown = JSON.parse(result.stdout);
    if (!parsed || typeof parsed !== "object" || !("value" in parsed)) return undefined;
    return parsed.value;
  };

  const loadSettings = () => {
    settingsPromise ??= Promise.all([
      readSetting("enabled"),
      readSetting("thresholdTokens"),
      readSetting("thresholdPercent"),
      readSetting("reserveTokens"),
    ]).then(([enabled, thresholdTokens, thresholdPercent, reserveTokens]) => ({
      enabled: enabled !== false,
      thresholdTokens: typeof thresholdTokens === "number" ? thresholdTokens : undefined,
      thresholdPercent: typeof thresholdPercent === "number" ? thresholdPercent : undefined,
      reserveTokens: typeof reserveTokens === "number" ? reserveTokens : undefined,
    }));
    return settingsPromise;
  };

  const publish = async (ctx: unknown) => {
    if (!ctx || typeof ctx !== "object") return;
    // OMP extension context probed via ctx.getContextUsage()/ctx.model/ctx.agent.
    const c = ctx as {
      agent?: { kind?: unknown };
      model?: { name?: unknown; id?: unknown };
      getContextUsage?: () => unknown;
    };
    if (c.agent?.kind !== "main") return;
    const usage = await c.getContextUsage?.();
    if (
      !usage || typeof usage !== "object" ||
      !("percent" in usage) || !("tokens" in usage) || !("contextWindow" in usage)
    ) return;
    const { percent, tokens, contextWindow } = usage;
    if (
      typeof percent !== "number" || !Number.isFinite(percent) ||
      typeof tokens !== "number" || !Number.isFinite(tokens) ||
      typeof contextWindow !== "number" || !Number.isFinite(contextWindow) || contextWindow <= 0
    ) return;

    const remaining = Math.max(0, Math.min(100, Math.round(100 - percent)));
    const compaction = await loadSettings();
    const threshold = resolveThresholdTokens(contextWindow, compaction);
    const compactionRemaining = compaction.enabled && threshold > 0
      ? Math.max(0, Math.min(100, Math.round(((threshold - tokens) / threshold) * 100)))
      : null;
    const model = c.model?.name ?? c.model?.id;
    const payload = {
      updatedAt: Math.floor(Date.now() / 1000),
      contextRemainingPct: remaining,
      fiveHourRemainingPct: compactionRemaining,
      sessionName: null,
      model: typeof model === "string" ? model.slice(0, 40) : null,
      effort: null,
    };
    fs.mkdirSync(path.dirname(cacheFile), { recursive: true });
    const tmp = `${cacheFile}.${process.pid}.tmp`;
    fs.writeFileSync(tmp, `${JSON.stringify(payload)}\n`);
    fs.renameSync(tmp, cacheFile);
  };

  const safePublish = async (ctx: unknown) => {
    try {
      await publish(ctx);
    } catch {
      // Traveler metrics are best-effort; never break an OMP turn.
    }
  };

  pi.on("session_start", async (_event, ctx) => safePublish(ctx));
  pi.on("turn_end", async (_event, ctx) => safePublish(ctx));
  pi.on("agent_end", async (_event, ctx) => safePublish(ctx));
}
