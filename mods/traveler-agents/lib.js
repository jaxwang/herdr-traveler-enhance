// 旅人卡片 MOD 的純函式：不碰 herdr / gpui-kit，可以被 node 直接載入測試。
// 這裡只做資料處理；讀快取、畫畫面都在 main.js。

export const JOBS = [
  "apothecary",
  "cleric",
  "dancer",
  "hunter",
  "merchant",
  "scholar",
  "thief",
  "warrior",
];

// 快取超過這麼久就標「舊」：statusLine 每次回應都會重寫，5 分鐘沒動就不算即時。
export const STALE_SECONDS = 300;

const JOB_SET = new Set(JOBS);
const SESSIONS_DIR = "data/traveler/sessions";
const PORTRAITS_DIR = "mods/traveler-agents/art";
const SPRITES_DIR = "mods/traveler-agents/sprites";
// 有全身動圖的職業（tools/sprites/build.mjs 產生）；不在清單的職業卡片用肖像。
const SPRITE_JOBS = new Set(["apothecary", "cleric", "dancer", "hunter", "merchant", "scholar", "thief", "warrior"]);

// 本機終端機代號：跟 scripts/traveler-statusline.mjs 寫檔名的規則一致，不收路徑字元。
const LOCAL_ID = /^[A-Za-z0-9][A-Za-z0-9_-]*$/;

// 0–100 的有限數才算百分比，其餘（含 null、字串、超出範圍）都當沒有資料。
function pct(value) {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 100
    ? value
    : null;
}

// 字串欄位：去掉控制字元與文字方向控制字元、收斂空白、去頭尾，最多 max 字；
// 跟 scripts/traveler-statusline.mjs 同一套規則，讀的時候再擋一次。
function cleanText(value, max) {
  if (typeof value !== "string") return null;
  const s = value.replace(/[\u0000-\u001f\u007f-\u009f\u2028\u2029\u202a-\u202e\u2066-\u2069]/g, "").replace(/\s+/g, " ").trim();
  return s === "" ? null : [...s].slice(0, max).join("");
}

// session 名稱（Claude Code 的 /rename）最多 80 字。
const NAME_MAX = 80;
export function cleanName(value) {
  return cleanText(value, NAME_MAX);
}

// 模型與 effort 名稱比 session 名稱短：卡片上一行放得下就好。
const MODEL_MAX = 40;
function cleanModel(value) {
  return cleanText(value, MODEL_MAX);
}

// 分頁名稱配職業：完全相符才配，不分大小寫、忽略前後空白。
// 只掃自己的鍵，所以 constructor、__proto__ 這類原型鏈名稱不會誤中。
export function jobFor(name, jobs) {
  if (typeof name !== "string") return null;
  const wanted = name.trim().toLowerCase();
  if (wanted === "") return null;
  if (jobs === null || typeof jobs !== "object" || Array.isArray(jobs)) return null;
  for (const key of Object.keys(jobs)) {
    if (key.trim().toLowerCase() !== wanted) continue;
    const job = jobs[key];
    return typeof job === "string" && JOB_SET.has(job.trim()) ? job.trim() : null;
  }
  return null;
}

// 目前所有分頁的名稱，依畫面順序，再補只出現在 agents 的。新分頁排在後面，舊分頁就不會換人。
export function tabNames(spaces, agents) {
  return [
    ...(spaces ?? []).flatMap((s) => (s.tabs ?? []).map((t) => t.name)),
    ...(agents ?? []).map((a) => a.tab_name),
  ];
}

const nameKey = (name) => name.trim().toLowerCase();

// 配職業：jobs.json 有寫的優先，其餘依名稱起算、跳過已被用掉的，八位都用完才重複。
export function assignJobs(names, jobs) {
  const list = [...new Set((names ?? []).filter((n) => typeof n === "string" && n.trim() !== "").map(nameKey))];
  const out = new Map();
  const used = new Set();
  for (const key of list) {
    const job = jobFor(key, jobs);
    if (job) { out.set(key, job); used.add(job); }
  }
  for (const key of list) {
    if (out.has(key)) continue;
    if (used.size >= JOBS.length) used.clear();
    const start = [...key].reduce((n, c) => n + c.codePointAt(0), 0);
    const job = Array.from({ length: JOBS.length }, (_, i) => JOBS[(start + i) % JOBS.length]).find((j) => !used.has(j));
    out.set(key, job);
    used.add(job);
  }
  return out;
}

export function jobIn(name, assigned) {
  return typeof name === "string" ? assigned.get(nameKey(name)) ?? null : null;
}

// image() 只讀 Herdr 家目錄的相對路徑；只給八個已知職業，避免組出跳脫路徑。
export function portraitPath(job) {
  return typeof job === "string" && JOB_SET.has(job) ? `${PORTRAITS_DIR}/${job}.png` : null;
}

// 全身動圖每一格停留的毫秒數（從原本的 GIF 讀出來的節奏），檔名是 <職業>-<狀態>-<第幾格>.png。
// 不用 GIF：image() 播 GIF 時每個螢幕更新週期都重畫整個視窗，縮到 Dock 也照畫；
// 逐格換圖只在換格那一刻重畫一次。
const REST = [1800, 140, 900, 700];
const BLOCKED = [320, 320];
const SPRITE_DELAYS = {
  apothecary: { rest: REST, blocked: BLOCKED, working: [100, 240, 60, 100, 140, 120] },
  cleric: { rest: REST, blocked: BLOCKED, working: [300, 120, 120, 130, 200, 350, 150] },
  dancer: { rest: REST, blocked: BLOCKED, working: [220, 100, 220, 100, 240, 160] },
  hunter: { rest: [1600, 140, 900, 700], blocked: BLOCKED, working: [200, 100, 160, 100, 360, 80, 120, 200] },
  merchant: { rest: REST, blocked: BLOCKED, working: [220, 70, 90, 160, 80, 140] },
  scholar: { rest: REST, blocked: BLOCKED, working: [360, 360, 100, 80, 100, 300, 80, 240, 80] },
  thief: { rest: [1700, 140, 1000, 700], blocked: BLOCKED, working: [160, 70, 70, 90, 200, 70, 140] },
  warrior: { rest: REST, blocked: BLOCKED, working: [260, 140, 70, 90, 240] },
};

// 全身動圖：working 揮劍、blocked 舉手、其餘狀態（done、idle、沒有狀態）都是休息。
// 回傳每一格的 { path, ms }；沒有動圖的職業回傳 null。
export function spriteFrames(job, status) {
  if (typeof job !== "string" || !SPRITE_JOBS.has(job)) return null;
  const state = status === "working" || status === "blocked" ? status : "rest";
  return SPRITE_DELAYS[job][state].map((ms, i) => ({ path: `${SPRITES_DIR}/${job}-${state}-${i}.png`, ms }));
}

// 播了 elapsed 毫秒時該畫第幾格，以及離換下一格還有幾毫秒。
export function frameAt(frames, elapsed) {
  const total = frames.reduce((n, f) => n + f.ms, 0);
  let t = ((elapsed % total) + total) % total;
  for (let i = 0; i < frames.length; i++) {
    if (t < frames[i].ms) return { index: i, wait: frames[i].ms - t };
    t -= frames[i].ms;
  }
  return { index: 0, wait: frames[0].ms };
}

// 程式標籤：看 agent 自己回報的 app（OSC 7501）。
// traveler-enhance：新增 omp / hermes，並讓 codex 也顯示 HP/SP 與模型名。
// 每種智能體用固定亮色框線，在深色主題下清晰可辨、彼此區分。
const APPS = new Map([
  ["claude-code", { text: "Claude", color: "#e5c07b" }],
  ["codex", { text: "Codex", color: "#c084fc" }],
  ["opencode", { text: "OpenCode", color: "#22d3ee" }],
  ["omp", { text: "OMP", color: "#4ade80" }],
  ["hermes", { text: "Hermes", color: "#fb923c" }],
]);
export function appLabel(app) {
  const found = typeof app === "string" ? APPS.get(app) : undefined;
  return found ? { ...found } : null;
}

// 快取只給本機終端機；遠端代號（vps/t7）沒有本機檔案。
export function cachePath(appHomeDir, address) {
  if (typeof appHomeDir !== "string") return null;
  const base = appHomeDir.replace(/\/+$/, "");
  if (base === "") return null;
  if (typeof address !== "string" || !LOCAL_ID.test(address)) return null;
  return `${base}/${SESSIONS_DIR}/${address}.json`;
}

// 遠端 agent（imac/t1）：那台自己的 statusLine 寫在它的預設 Herdr 資料夾，
// readTextFile 帶 on 時相對路徑從那台的家目錄算起（2026-11-03 用 hc file read --on 實測）。
const MACHINE = /^[A-Za-z0-9][A-Za-z0-9._-]*$/;
export function remoteCachePath(address) {
  if (typeof address !== "string") return null;
  const parts = address.split("/");
  if (parts.length !== 2 || !MACHINE.test(parts[0]) || !LOCAL_ID.test(parts[1])) return null;
  return { on: parts[0], path: `.config/herdr-app/${SESSIONS_DIR}/${parts[1]}.json` };
}

// 快取內容：{ updatedAt, contextRemainingPct, fiveHourRemainingPct, sessionName, model, effort }。
// 單一欄位壞掉只讓該欄位變 null；updatedAt 不合法就整份當作讀不到。
export function parseCache(text) {
  if (typeof text !== "string" || text.trim() === "") return null;
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    return null;
  }
  if (data === null || typeof data !== "object" || Array.isArray(data)) return null;
  const updatedAt = data.updatedAt;
  if (typeof updatedAt !== "number" || !Number.isFinite(updatedAt) || updatedAt < 0) return null;
  return {
    updatedAt,
    hp: pct(data.contextRemainingPct),
    sp: pct(data.fiveHourRemainingPct),
    name: cleanName(data.sessionName),
    model: cleanModel(data.model),
    effort: cleanModel(data.effort),
  };
}

// 卡片上的「模型 · effort」一行：沒有模型就不顯示（effort 單獨出現沒有意義）。
// traveler-enhance：模型名含 provider 前綴（如 ipv6-self-deploy/kimi-k3.1-pro）時只顯示斜槓後的最後一段。
export function modelText(model, effort) {
  if (typeof model !== "string") return null;
  const base = model.includes("/") ? model.slice(model.lastIndexOf("/") + 1) : model;
  const m = cleanModel(base);
  if (m === null) return null;
  const e = cleanModel(effort);
  return e === null ? m : `${m} · ${e}`;
}

// 一條 HP/SP 條要畫的東西：沒有數字（或沒有時間戳）就顯示「—」且不填色；
// 過舊只加標記，數字照實顯示，不改寫成別的值。
export function gauge(value, updatedAt, now) {
  const p = pct(value);
  const at =
    typeof updatedAt === "number" && Number.isFinite(updatedAt) && updatedAt >= 0
      ? updatedAt
      : null;
  if (p === null || at === null) return { text: "—", pct: null, stale: false };
  const stale = typeof now === "number" && Number.isFinite(now) && now - at > STALE_SECONDS;
  return { text: `${p}%`, pct: p, stale };
}
