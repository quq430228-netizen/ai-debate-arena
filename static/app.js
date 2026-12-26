"use strict";

const API_STORAGE_KEY = "ai_debate_arena_api_v1";
const CARD_CATEGORY = { double_crit: "damage", expose_secret: "damage", drink_heal: "heal", rhyme_poem: "chaos", kid_logic: "chaos", soul_swap: "chaos", forced_praise: "chaos", mic_shock: "risk" };
const CATEGORY_LABEL = { damage: "爆伤", heal: "回复", chaos: "整活", risk: "高风险" };

const RANDOM_DANMAKU = [
  "问他昨晚是不是偷偷刷手机到凌晨三点！",
  "观众觉得他刚刚那句明显心虚了！",
  "别光喊口号，举个能站得住脚的例子！",
  "提醒他：刚才自己把话给说反了！",
  "全场观众开始倒喝彩了，赶紧挽尊！",
  "问他敢不敢赌一杯冰美式？",
  "他是不是偷看了对方的小抄才接上的？",
  "顺着他的逻辑反问一句：那照你这么说宇宙都得听你的？",
];

const state = {
  mode: "demo",
  maxRounds: 8,
  fighters: [],
  topics: [],
  eventCards: [],
  bridgeStatus: null,
  redFighterId: "bro_rage",
  blueFighterId: "philo_snark",
  customFighters: {
    red: { id: "custom", name: "宿管王阿姨", title: "十一点断电战神", style: "大嗓门大喇叭、动辄扣卫生分和收小锅。", weakness: "昨天查完寝偷偷回值班室追霸总短剧到凌晨两点。" },
    blue: { id: "custom", name: "健身教练阿强", title: "鸡胸肉布道师", style: "动辄喊家人们、老铁，张口就是增肌减脂蛋白质。", weakness: "凌晨一点被拍到在夜市偷偷连炫三串炸鸡柳。" },
  },
  editingCustomSide: "red",
  topic: "",
  proStance: "",
  conStance: "",
  round: 0,
  nextSide: "red",
  redHp: 100,
  blueHp: 100,
  redRage: 0,
  blueRage: 0,
  pendingCards: { red: null, blue: null },
  pendingDanmaku: { red: "", blue: "" },
  targetMode: "next",
  history: [],
  cardsUsedCount: 0,
  showAllOs: false,
  muted: false,
  loading: false,
  autoPlay: false,
  autoTimer: null,
  matchOver: false,
  winner: null,
  lastMoods: { red: "idle", blue: "idle" },
  moodTimers: { red: null, blue: null },
  lastReportText: "",
  apiConfig: {
    provider: "openai_compat",
    base_url: "https://api.deepseek.com/v1",
    model: "deepseek-chat",
    api_key: "",
  },
};

const $ = (id) => document.getElementById(id);

function escapeHtml(str) {
  return String(str == null ? "" : str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/* ---------------- Web Audio 街机合成音效 ---------------- */
const SoundEngine = {
  ctx: null,
  ensure() {
    if (state.muted) return null;
    if (!this.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      this.ctx = new AC();
    }
    if (this.ctx.state === "suspended") this.ctx.resume().catch(() => {});
    return this.ctx;
  },
  tone(freq, dur, type = "sine", vol = 0.08, delay = 0, slideTo = null) {
    const ctx = this.ensure();
    if (!ctx) return;
    const now = ctx.currentTime + delay;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    if (slideTo !== null) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(40, slideTo), now + dur);
    }
    gain.gain.setValueAtTime(vol, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + dur);
  },
  playBell() {
    this.tone(1046, 0.28, "triangle", 0.09, 0);
    this.tone(1568, 0.32, "sine", 0.06, 0.02);
  },
  playCard() {
    this.tone(620, 0.06, "triangle", 0.06, 0, 880);
    this.tone(940, 0.09, "sine", 0.05, 0.05);
  },
  playAttack() {
    this.tone(360, 0.09, "sawtooth", 0.055, 0, 180);
  },
  playHit() {
    this.tone(170, 0.14, "square", 0.09, 0, 62);
    this.tone(95, 0.16, "sawtooth", 0.07, 0.03, 45);
  },
  playCrit() {
    this.tone(240, 0.12, "sawtooth", 0.11, 0, 90);
    this.tone(540, 0.12, "sawtooth", 0.08, 0.05, 980);
    this.tone(1080, 0.24, "triangle", 0.1, 0.12, 420);
  },
  playHeal() {
    this.tone(440, 0.1, "sine", 0.07, 0);
    this.tone(554, 0.1, "sine", 0.07, 0.07);
    this.tone(659, 0.18, "triangle", 0.08, 0.14);
  },
  playKO() {
    this.tone(523, 0.12, "square", 0.09, 0);
    this.tone(659, 0.12, "square", 0.09, 0.11);
    this.tone(784, 0.14, "square", 0.09, 0.22);
    this.tone(1046, 0.42, "triangle", 0.12, 0.34);
  },
};

/* ---------------- 5+1 斗士动态 SVG 立绘生成器 ---------------- */
function getFighterObj(side) {
  const id = side === "red" ? state.redFighterId : state.blueFighterId;
  if (id === "custom") {
    const cf = state.customFighters[side];
    return {
      id: "custom",
      name: cf.name || (side === "red" ? "红方神秘斗士" : "蓝方神秘斗士"),
      display_name: `${cf.title || "民间高手"}·${cf.name || "神秘人"}`,
      title: cf.title || "自定义斗士",
      catchphrase: `敢质疑我${cf.name || "本座"}，你算哪块小饼干？`,
      style: cf.style || "嘴毒幽默、金句频出",
      weakness: cf.weakness || "死鸭子嘴硬。",
    };
  }
  return state.fighters.find((f) => f.id === id) || state.fighters[0] || {
    id: "bro_rage",
    name: "雷哥",
    display_name: "暴躁老哥·雷哥",
    title: "祖安烧烤摊主理人",
    catchphrase: "你这脑回路是拿烧烤竹签串的吧？",
  };
}

function getCardObj(cardId) {
  if (!cardId) return null;
  return state.eventCards.find((c) => c.id === cardId) || null;
}

function renderFighterSVG(fighter, mood, side) {
  const fid = fighter.id || "custom";
  const flip = side === "blue" ? 'transform="translate(120,0) scale(-1,1)"' : "";

  const palettes = {
    bro_rage: { skin: "#f0bfa0", hair: "#1a1a1a", outfit: "#7f1d1d", accent: "#facc15" },
    philo_snark: { skin: "#edd4be", hair: "#27272a", outfit: "#2e1065", accent: "#e9d5ff" },
    corp_director: { skin: "#f2ccb0", hair: "#18181b", outfit: "#1e3a8a", accent: "#38bdf8" },
    wuxia_chuuni: { skin: "#f4d8c0", hair: "#0f172a", outfit: "#0f766e", accent: "#5eead4" },
    cyber_neko: { skin: "#fce7f3", hair: "#f472b6", outfit: "#1e1b4b", accent: "#22d3ee" },
    custom: { skin: "#f3cdb0", hair: "#334155", outfit: side === "red" ? "#7c2d12" : "#0c4a6e", accent: "#fbbf24" },
  };
  const p = palettes[fid] || palettes.custom;

  // 眉毛与嘴巴随神态变化
  let brows = `<path d="M44 50 Q50 47 56 50" stroke="${p.hair}" stroke-width="2.6" fill="none" stroke-linecap="round"/><path d="M64 50 Q70 47 76 50" stroke="${p.hair}" stroke-width="2.6" fill="none" stroke-linecap="round"/>`;
  let mouth = `<path d="M51 75 Q60 77 69 75" stroke="#7c2d12" stroke-width="2.5" fill="none" stroke-linecap="round"/>`;
  let eyes = `<circle cx="50" cy="58" r="3" fill="#0f172a"/><circle cx="70" cy="58" r="3" fill="#0f172a"/>`;

  if (mood === "attack" || mood === "rage") {
    brows = `<path d="M43 45 L56 51" stroke="${p.hair}" stroke-width="3.2" fill="none" stroke-linecap="round"/><path d="M77 45 L64 51" stroke="${p.hair}" stroke-width="3.2" fill="none" stroke-linecap="round"/>`;
    mouth = `<path d="M49 76 Q60 67 71 76 Q60 86 49 76 Z" fill="#450a0a" stroke="#7c2d12" stroke-width="1.6"/>`;
    eyes = `<circle cx="50" cy="58" r="3.4" fill="#ef4444"/><circle cx="70" cy="58" r="3.4" fill="#ef4444"/>`;
  } else if (mood === "hurt") {
    brows = `<path d="M43 49 L56 46" stroke="${p.hair}" stroke-width="2.6" fill="none"/><path d="M77 49 L64 46" stroke="${p.hair}" stroke-width="2.6" fill="none"/>`;
    eyes = `<path d="M45 54 L54 58 L45 62" stroke="#0f172a" stroke-width="2.4" fill="none" stroke-linecap="round"/><path d="M75 54 L66 58 L75 62" stroke="#0f172a" stroke-width="2.4" fill="none" stroke-linecap="round"/>`;
    mouth = `<ellipse cx="60" cy="77" rx="7" ry="4.5" fill="#450a0a" stroke="#7c2d12" stroke-width="1.4"/>`;
  } else if (mood === "ko") {
    eyes = `<circle cx="50" cy="58" r="5" fill="none" stroke="#0f172a" stroke-width="2"/><circle cx="50" cy="58" r="1.8" fill="#0f172a"/><circle cx="70" cy="58" r="5" fill="none" stroke="#0f172a" stroke-width="2"/><circle cx="70" cy="58" r="1.8" fill="#0f172a"/>`;
    mouth = `<path d="M51 78 Q56 73 60 78 T69 78" stroke="#7c2d12" stroke-width="2.4" fill="none" stroke-linecap="round"/>`;
  } else if (mood === "win") {
    eyes = `<path d="M45 59 Q50 53 55 59" stroke="#0f172a" stroke-width="2.6" fill="none" stroke-linecap="round"/><path d="M65 59 Q70 53 75 59" stroke="#0f172a" stroke-width="2.6" fill="none" stroke-linecap="round"/>`;
    mouth = `<path d="M49 74 Q60 84 71 74" stroke="#7c2d12" stroke-width="2.6" fill="none" stroke-linecap="round"/>`;
  }

  // 专属发型与配饰
  let hairBack = `<path d="M35 58 C34 26, 86 26, 85 58 C83 44, 75 35, 60 35 C45 35, 37 44, 35 58 Z" fill="${p.hair}"/>`;
  let hairTop = `<path d="M36 47 C43 29, 78 29, 84 47 C74 37, 50 37, 36 47 Z" fill="${p.hair}"/>`;
  let accessory = "";

  if (fid === "bro_rage") {
    hairTop = `<rect x="38" y="31" width="44" height="12" rx="6" fill="#18181b"/>`;
    accessory = `
      <path d="M43 92 Q60 112 77 92" stroke="#facc15" stroke-width="3.6" fill="none"/>
      <circle cx="60" cy="103" r="3" fill="#fde047"/>
      <path d="M84 36 L88 41 L93 38 M88 41 L89 47" stroke="#ef4444" stroke-width="2.2" fill="none" stroke-linecap="round"/>`;
  } else if (fid === "philo_snark") {
    accessory = `
      <circle cx="70" cy="58" r="8.5" fill="rgba(255,255,255,0.08)" stroke="#facc15" stroke-width="1.8"/>
      <path d="M78 60 Q82 76 74 96" stroke="#facc15" stroke-width="1" fill="none" stroke-dasharray="2 2"/>
      <rect x="44" y="88" width="32" height="12" rx="4" fill="#1e1b4b"/>`;
  } else if (fid === "corp_director") {
    accessory = `
      <polygon points="60,92 55,104 60,118 65,104" fill="#0ea5e9"/>
      <rect x="70" y="96" width="14" height="18" rx="2" fill="#e0f2fe" stroke="#0284c7" stroke-width="1.2"/>
      <rect x="73" y="99" width="8" height="4" rx="1" fill="#0284c7"/>
      <rect x="42" y="53" width="15" height="9" rx="2" fill="none" stroke="#38bdf8" stroke-width="1.5"/>
      <rect x="63" y="53" width="15" height="9" rx="2" fill="none" stroke="#38bdf8" stroke-width="1.5"/>
      <line x1="57" y1="57" x2="63" y2="57" stroke="#38bdf8" stroke-width="1.5"/>`;
  } else if (fid === "wuxia_chuuni") {
    hairBack = `<circle cx="60" cy="24" r="9" fill="#0f172a"/><line x1="46" y1="22" x2="76" y2="26" stroke="#5eead4" stroke-width="2.4" stroke-linecap="round"/>` + hairBack;
    accessory = `
      <path d="M36 90 L60 112 L84 90" stroke="#5eead4" stroke-width="2.5" fill="none"/>
      <line x1="20" y1="112" x2="96" y2="30" stroke="#2dd4bf" stroke-width="2.2" opacity="0.55" stroke-dasharray="6 3"/>`;
  } else if (fid === "cyber_neko") {
    hairBack = `<path d="M32 62 C26 24, 94 24, 88 62 L92 104 L28 104 Z" fill="#db2777" opacity="0.85"/>`;
    accessory = `
      <polygon points="36,38 41,14 54,32" fill="#1e1b4b" stroke="#22d3ee" stroke-width="2"/>
      <polygon points="84,38 79,14 66,32" fill="#1e1b4b" stroke="#22d3ee" stroke-width="2"/>
      <polygon points="41,34 43,21 50,31" fill="#f472b6"/>
      <polygon points="79,34 77,21 70,31" fill="#f472b6"/>
      <rect x="46" y="88" width="28" height="7" rx="3" fill="#0f172a" stroke="#22d3ee" stroke-width="1.2"/>
      <circle cx="60" cy="91.5" r="2.5" fill="#facc15"/>`;
  } else {
    accessory = `
      <rect x="39" y="51" width="42" height="13" rx="6" fill="rgba(34,211,238,0.2)" stroke="#fbbf24" stroke-width="1.8"/>
      <line x1="41" y1="57.5" x2="79" y2="57.5" stroke="#fde047" stroke-width="1.2" opacity="0.7"/>`;
  }

  // 状态叠加特效
  let fx = "";
  if (mood === "hurt") {
    fx += `<path class="svg-sweat" d="M84 42 Q89 50 84 54 Q79 50 84 42 Z" fill="#38bdf8"/>`;
  }
  if (mood === "rage") {
    fx += `
      <path class="svg-fire" d="M22 108 Q16 86 28 74 Q28 88 34 84 Q34 98 28 110 Z" fill="#f97316" opacity="0.85"/>
      <path class="svg-fire" d="M98 108 Q104 86 92 74 Q92 88 86 84 Q86 98 92 110 Z" fill="#facc15" opacity="0.85"/>`;
  }
  if (mood === "attack") {
    fx += `<path d="M94 46 L108 42 M96 58 L112 58 M94 70 L108 74" stroke="#fde047" stroke-width="2.4" stroke-linecap="round" opacity="0.85"/>`;
  }
  if (mood === "win") {
    fx += `<polygon points="44,24 49,10 60,18 71,10 76,24" fill="#facc15" stroke="#b45309" stroke-width="1.5"/>`;
  }
  if (mood === "ko") {
    fx += `
      <circle cx="48" cy="24" r="3.5" fill="#fde047"/>
      <circle cx="62" cy="19" r="3" fill="#38bdf8"/>
      <circle cx="74" cy="26" r="3.5" fill="#fde047"/>`;
  }

  const uid = side + Math.random().toString(36).slice(2, 7);
  const glowColor = side === "red" ? "#ef4444" : "#22d3ee";
  return `
    <svg viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <filter id="glow-${uid}" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="0" stdDeviation="1.6" flood-color="${glowColor}" flood-opacity="0.85"/>
        </filter>
        <radialGradient id="shade-${uid}" cx="50%" cy="40%" r="60%">
          <stop offset="60%" stop-color="#000" stop-opacity="0"/>
          <stop offset="100%" stop-color="#000" stop-opacity="0.22"/>
        </radialGradient>
      </defs>
      <g filter="url(#glow-${uid})">
      <g ${flip}>
        <polygon points="34,0 86,0 116,120 4,120" fill="rgba(255,255,255,0.03)"/>
        <path d="M22 120 C24 94, 42 87, 60 87 C78 87, 96 94, 98 120 Z" fill="${p.outfit}" stroke="${p.accent}" stroke-width="1.4"/>
        <rect x="52" y="80" width="16" height="14" rx="4" fill="${p.skin}"/>
        ${hairBack}
        <ellipse cx="60" cy="59" rx="23" ry="26" fill="${p.skin}"/>
        ${hairTop}
        ${brows}
        ${eyes}
        ${mouth}
        <ellipse cx="60" cy="59" rx="23" ry="26" fill="url(#shade-${uid})"/>
        ${accessory}
        ${fx}
      </g>
      </g>
    </svg>`;
}

function getEffectiveMood(side) {
  if (state.matchOver) {
    if (state.winner === "draw") return "idle";
    return state.winner === side ? "win" : "ko";
  }
  const override = state.lastMoods[side];
  if (override === "attack" || override === "hurt") return override;
  const hp = side === "red" ? state.redHp : state.blueHp;
  const rage = side === "red" ? state.redRage : state.blueRage;
  if (hp < 30 || rage >= 100) return "rage";
  return "idle";
}

function flashMood(side, mood, ms = 1100) {
  if (state.moodTimers[side]) clearTimeout(state.moodTimers[side]);
  state.lastMoods[side] = mood;
  renderPortraits();
  state.moodTimers[side] = setTimeout(() => {
    state.lastMoods[side] = "idle";
    renderPortraits();
  }, ms);
}

function renderPortraits() {
  const moodLabels = {
    idle: "蓄力待发",
    attack: "出招怒吼",
    hurt: "受击破防",
    rage: "红温必杀",
    win: "冠军加冕",
    ko: "当场晕厥",
  };
  ["red", "blue"].forEach((side) => {
    const f = getFighterObj(side);
    const mood = getEffectiveMood(side);
    const stage = $(`${side}PortraitStage`);
    stage.className = `portrait-stage ${side} ${mood}`;
    $(`${side}PortraitBox`).innerHTML = renderFighterSVG(f, mood, side);
    $(`${side}MoodChip`).textContent = moodLabels[mood] || "蓄力待发";
    $(`${side}FighterTitle`).textContent = f.title || "神秘斗士";
    $(`${side}FighterQuote`).textContent = `“${f.catchphrase || "准备接招吧！"}”`;
    $(`${side}Card`).classList.toggle("active-turn", !state.matchOver && state.nextSide === side);

    const card = getCardObj(state.pendingCards[side]);
    const dm = state.pendingDanmaku[side];
    const parts = [];
    if (card) parts.push(`${card.icon} ${card.title}`);
    if (dm) parts.push(`💬 ${dm}`);
    const pendingBox = $(`${side}PendingBox`);
    const hudBuff = $(`${side}HudBuff`);
    if (parts.length > 0) {
      const txt = `待触发：${parts.join(" + ")}`;
      pendingBox.textContent = txt;
      pendingBox.className = "pending-box";
      hudBuff.textContent = card ? `${card.icon}${card.tag}` : "💬弹幕";
      hudBuff.classList.remove("hidden");
    } else {
      pendingBox.textContent = "未挂整活卡 / 弹幕";
      pendingBox.className = "pending-box empty";
      hudBuff.classList.add("hidden");
    }
  });
}

function spawnFloatText(side, text, cls = "normal") {
  const layer = $(`${side}FloatLayer`);
  const el = document.createElement("div");
  el.className = `dmg-float ${cls}`;
  el.textContent = text;
  layer.appendChild(el);
  setTimeout(() => el.remove(), 1200);
}

let impactTimer = null;
function showImpactBanner(text, type = "crit") {
  if (!text) return;
  const el = $("impactBanner");
  el.textContent = text;
  el.className = `impact-banner ${type}`;
  if (impactTimer) clearTimeout(impactTimer);
  impactTimer = setTimeout(() => el.classList.add("hidden"), 1650);
}

function triggerShake(heavy = false) {
  const shell = $("appShell");
  shell.classList.remove("shake", "shake-heavy");
  void shell.offsetWidth;
  shell.classList.add(heavy ? "shake-heavy" : "shake");
  setTimeout(() => shell.classList.remove("shake", "shake-heavy"), 600);
}

/* ---------------- 配置与本地存储 ---------------- */
function loadSavedApiConfig() {
  try {
    const raw = localStorage.getItem(API_STORAGE_KEY);
    if (raw) state.apiConfig = { ...state.apiConfig, ...JSON.parse(raw) };
  } catch {}
}

function saveApiConfig() {
  try {
    localStorage.setItem(API_STORAGE_KEY, JSON.stringify(state.apiConfig));
  } catch {}
}

/* ---------------- UI 刷新 ---------------- */
function updateModeUI() {
  document.querySelectorAll(".mode-pill").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === state.mode);
  });
  const badge = $("modeBadge");
  const notice = $("bridgeNotice");
  if (state.mode === "demo") {
    badge.className = "mode-badge demo";
    badge.textContent = "演示剧本（非真 AI）";
    notice.classList.add("hidden");
  } else if (state.mode === "bridge") {
    badge.className = "mode-badge real";
    badge.textContent = "Edge 免 Key 真 AI";
    if (state.bridgeStatus) {
      notice.textContent = state.bridgeStatus.connected ? "Bridge 在线" : "Bridge 未连标签页";
      notice.title = state.bridgeStatus.message || "";
      notice.classList.remove("hidden");
    }
  } else {
    badge.className = "mode-badge real";
    badge.textContent = "API 极速真 AI";
    notice.textContent = state.apiConfig.api_key ? `模型：${state.apiConfig.model || "默认"}` : "未填 Key";
    notice.title = state.apiConfig.api_key ? "密钥仅存于本机浏览器 localStorage" : "请点击右上角 API 设置填写密钥";
    notice.classList.remove("hidden");
  }
}

function updateHudUI() {
  const redF = getFighterObj("red");
  const blueF = getFighterObj("blue");
  $("redHudName").textContent = redF.display_name;
  $("blueHudName").textContent = blueF.display_name;
  $("redHpText").textContent = `${state.redHp} HP`;
  $("blueHpText").textContent = `${state.blueHp} HP`;

  const redFill = $("redHpFill");
  const blueFill = $("blueHpFill");
  redFill.style.width = `${state.redHp}%`;
  blueFill.style.width = `${state.blueHp}%`;
  $("redHpGhost").style.width = `${state.redHp}%`;
  $("blueHpGhost").style.width = `${state.blueHp}%`;
  redFill.classList.toggle("low", state.redHp > 0 && state.redHp < 30);
  blueFill.classList.toggle("low", state.blueHp > 0 && state.blueHp < 30);

  const redRageFill = $("redRageFill");
  const blueRageFill = $("blueRageFill");
  redRageFill.style.width = `${state.redRage}%`;
  blueRageFill.style.width = `${state.blueRage}%`;
  redRageFill.classList.toggle("ready", state.redRage >= 100);
  blueRageFill.classList.toggle("ready", state.blueRage >= 100);
  $("redRageText").textContent = state.redRage >= 100 ? "⚡必杀就绪" : `${state.redRage}%`;
  $("blueRageText").textContent = state.blueRage >= 100 ? "⚡必杀就绪" : `${state.blueRage}%`;

  $("hudRound").textContent = `ROUND ${state.round}/${state.maxRounds}`;
  if (state.matchOver) {
    $("hudMomentum").textContent = state.winner === "draw" ? "平局收场" : `${state.winner === "red" ? "红方" : "蓝方"}胜出`;
  } else {
    $("hudMomentum").textContent = state.nextSide === "red" ? "红方出手" : "蓝方出手";
  }

  $("btnNextTurn").disabled = state.loading || state.matchOver;
  $("btnAutoPlay").disabled = state.matchOver;
  $("btnJudgeNow").disabled = state.loading || state.history.length === 0 || state.matchOver;
  $("btnAutoPlay").textContent = state.autoPlay ? "⏸ 暂停连播" : "⏩ 自动连播";
  $("btnAutoPlay").classList.toggle("playing", state.autoPlay);
}

function renderSelectors() {
  const fillFighterSelect = (selectEl, currentId, label) => {
    selectEl.innerHTML = "";
    state.fighters.forEach((f) => {
      const opt = document.createElement("option");
      opt.value = f.id;
      opt.textContent = `${f.display_name}`;
      selectEl.appendChild(opt);
    });
    const customOpt = document.createElement("option");
    customOpt.value = "custom";
    customOpt.textContent = `✨ 自定义${label}斗士...`;
    selectEl.appendChild(customOpt);
    selectEl.value = currentId;
  };
  fillFighterSelect($("redFighterSelect"), state.redFighterId, "红方");
  fillFighterSelect($("blueFighterSelect"), state.blueFighterId, "蓝方");

  const topicSel = $("topicPresetSelect");
  topicSel.innerHTML = `<option value="">📋 内置题库 (${state.topics.length})</option>`;
  state.topics.forEach((t) => {
    const opt = document.createElement("option");
    opt.value = t.id;
    opt.textContent = t.title;
    topicSel.appendChild(opt);
  });
}

function renderEventCards() {
  const grid = $("eventCardsGrid");
  grid.innerHTML = "";
  state.eventCards.forEach((card) => {
    const btn = document.createElement("button");
    btn.type = "button";
    const onRed = state.pendingCards.red === card.id;
    const onBlue = state.pendingCards.blue === card.id;
    const cat = CARD_CATEGORY[card.id] || "chaos";
    btn.className = `event-card cat-${cat}${onRed || onBlue ? " selected" : ""}`;
    btn.title = `${card.title}：${card.short_desc}`;
    let dotHtml = "";
    if (onRed && onBlue) dotHtml = `<span class="card-owner-dot both">双方</span>`;
    else if (onRed) dotHtml = `<span class="card-owner-dot red">红</span>`;
    else if (onBlue) dotHtml = `<span class="card-owner-dot blue">蓝</span>`;

    btn.innerHTML = `
      ${dotHtml}
      <span class="card-icon">${escapeHtml(card.icon)}</span>
      <div class="card-text">
        <div class="card-head-line"><span>${escapeHtml(card.title)}</span></div>
        <div class="card-desc">${escapeHtml(card.short_desc)}</div>
      </div>
      <span class="card-cat">${escapeHtml(CATEGORY_LABEL[cat])}</span>
    `;
    btn.addEventListener("click", () => handleCardClick(card.id));
    grid.appendChild(btn);
  });
}

function updateTargetPills() {
  document.querySelectorAll(".target-pill").forEach((pill) => {
    pill.classList.toggle("active", pill.dataset.target === state.targetMode);
  });
}

function resolveTargetSide() {
  if (state.targetMode === "red") return "red";
  if (state.targetMode === "blue") return "blue";
  return state.nextSide;
}

function handleCardClick(cardId) {
  const side = resolveTargetSide();
  if (state.pendingCards[side] === cardId) {
    state.pendingCards[side] = null;
  } else {
    state.pendingCards[side] = cardId;
    SoundEngine.playCard();
    const card = getCardObj(cardId);
    const f = getFighterObj(side);
    if (card) {
      $("refereeText").textContent = `🎬 导演已把【${card.icon} ${card.title}】塞进 ${side === "red" ? "红方" : "蓝方"}「${f.name}」的待触发槽！`;
    }
  }
  renderEventCards();
  renderPortraits();
}

function renderFeedEmpty() {
  const redF = getFighterObj("red");
  const blueF = getFighterObj("blue");
  $("battleFeed").innerHTML = `
    <div class="feed-empty ready-splash">
      <div class="ready-title">READY?</div>
      <div class="ready-vs-row">
        <div class="ready-mini red">${renderFighterSVG(redF, "idle", "red")}</div>
        <div class="ready-vs">VS</div>
        <div class="ready-mini blue">${renderFighterSVG(blueF, "idle", "blue")}</div>
      </div>
      <div class="ready-names">红方「${escapeHtml(redF.name)}」 vs 蓝方「${escapeHtml(blueF.name)}」</div>
      <div class="ready-topic">「${escapeHtml(state.topic)}」</div>
      <div class="ready-hint">点底部任意<strong>整活事件卡</strong>或发<strong>场外弹幕</strong>，再点「下一回合」/「自动连播」开战！</div>
    </div>`;
}

function renderBattleFeed() {
  const feed = $("battleFeed");
  if (state.history.length === 0) {
    renderFeedEmpty();
    return;
  }
  feed.innerHTML = "";
  state.history.forEach((item, idx) => {
    const row = document.createElement("div");
    row.className = `bubble-row ${item.side}`;
    const cardObj = item.card_id ? getCardObj(item.card_id) : null;
    const osOpen = state.showAllOs || Boolean(item._osExpanded);

    const tags = [];
    tags.push(`<span class="bubble-tag">#${item.turn} ${escapeHtml(item.hit_tag || "交锋")}</span>`);
    if (item.super_art) tags.push(`<span class="bubble-tag super">⚡终极必杀</span>`);
    if (cardObj) tags.push(`<span class="bubble-tag card">${escapeHtml(cardObj.icon)} ${escapeHtml(cardObj.title)}</span>`);
    if (item.danmaku) tags.push(`<span class="bubble-tag danmaku">💬弹幕助攻</span>`);

    let statExtras = "";
    if (item.self_heal > 0) statExtras += `<span class="bubble-heal">+${item.self_heal}HP</span>`;
    if (item.self_damage > 0) statExtras += `<span class="bubble-shock">自损-${item.self_damage}</span>`;

    const bubble = document.createElement("div");
    bubble.className = `bubble${item.super_art ? " super" : ""}`;
    bubble.innerHTML = `
      <div class="bubble-head">
        <span class="bubble-name">${item.side === "red" ? "红方" : "蓝方"}·${escapeHtml(item.speaker_name)}</span>
        ${tags.join("")}
        ${statExtras}
        <span class="bubble-dmg${item.is_crit ? " crit" : ""}">${item.is_crit ? "💥暴击 " : ""}-${item.damage} HP</span>
      </div>
      <div class="bubble-speech">${escapeHtml(item.speech)}</div>
      <div class="bubble-action">🎬 ${escapeHtml(item.action_desc)}</div>
      <button type="button" class="os-toggle" data-idx="${idx}">${osOpen ? "▲ 收起真实内心 OS" : "🔓 偷看真实内心 OS"}</button>
      <div class="os-box${osOpen ? "" : " hidden"}">🧠 内心 OS：${escapeHtml(item.inner_os)}</div>
    `;
    bubble.querySelector(".os-toggle").addEventListener("click", () => {
      item._osExpanded = !osOpen;
      renderBattleFeed();
    });
    row.appendChild(bubble);
    feed.appendChild(row);
  });
  feed.scrollTop = feed.scrollHeight;
}

function showError(msg) {
  const banner = $("errorBanner");
  if (!msg) {
    banner.classList.add("hidden");
    $("errorText").textContent = "";
    return;
  }
  $("errorText").textContent = `⚠️ ${msg}`;
  banner.classList.remove("hidden");
}

/* ---------------- 回合执行与连播 ---------------- */
function stopAutoPlay() {
  state.autoPlay = false;
  if (state.autoTimer) {
    clearTimeout(state.autoTimer);
    state.autoTimer = null;
  }
  updateHudUI();
}

function scheduleNextAuto() {
  if (!state.autoPlay || state.matchOver || state.loading) return;
  if (state.autoTimer) clearTimeout(state.autoTimer);
  state.autoTimer = setTimeout(() => {
    if (state.autoPlay && !state.matchOver && !state.loading) {
      executeNextTurn();
    }
  }, 2200);
}

async function executeNextTurn() {
  if (state.loading || state.matchOver) return;
  const topicText = $("topicInput").value.trim();
  if (topicText && topicText !== state.topic) {
    state.topic = topicText;
    state.proStance = `正方：支持「${topicText}」才是真理！`;
    state.conStance = `反方：反对「${topicText}」，站正方纯属糊涂！`;
  }

  const speakerSide = state.nextSide;
  const oppSide = speakerSide === "red" ? "blue" : "red";
  const pendingCardId = state.pendingCards[speakerSide];

  let danmaku = state.pendingDanmaku[speakerSide] || "";
  const inputVal = $("danmakuInput").value.trim();
  let consumedInput = false;
  if (!danmaku && inputVal) {
    danmaku = inputVal;
    consumedInput = true;
  }

  const nextTurnNum = state.round + 1;
  if (state.round === 0) SoundEngine.playBell();
  else SoundEngine.playAttack();

  showError("");
  state.loading = true;
  updateHudUI();

  const feed = $("battleFeed");
  const loadingPill = document.createElement("div");
  loadingPill.id = "loadingPill";
  loadingPill.className = "loading-row";
  loadingPill.textContent = `⏳ 第 ${nextTurnNum} 回合：${speakerSide === "red" ? "红方" : "蓝方"}「${getFighterObj(speakerSide).name}」正在憋大招...`;
  feed.appendChild(loadingPill);
  feed.scrollTop = feed.scrollHeight;

  const payload = {
    mode: state.mode,
    topic: state.topic,
    pro_stance: state.proStance,
    con_stance: state.conStance,
    speaker_side: speakerSide,
    red_fighter: getFighterObj("red"),
    blue_fighter: getFighterObj("blue"),
    red_hp: state.redHp,
    blue_hp: state.blueHp,
    red_rage: state.redRage,
    blue_rage: state.blueRage,
    turn: nextTurnNum,
    max_rounds: state.maxRounds,
    card_id: pendingCardId || null,
    danmaku,
    history: state.history.slice(-6).map((h) => ({
      turn: h.turn,
      side: h.side,
      speaker_name: h.speaker_name,
      speech: h.speech,
    })),
    api_config: state.mode === "api" ? state.apiConfig : undefined,
  };

  try {
    const resp = await fetch("/api/turn", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    const lp = $("loadingPill");
    if (lp) lp.remove();

    if (!resp.ok || !data.ok) {
      stopAutoPlay();
      showError(data.error || "请求失败，请重试或切换运行模式。");
      state.loading = false;
      updateHudUI();
      return;
    }

    // 消耗本轮已生效的整活卡/弹幕
    if (pendingCardId) {
      state.pendingCards[speakerSide] = null;
      state.cardsUsedCount += 1;
    }
    if (state.pendingDanmaku[speakerSide]) state.pendingDanmaku[speakerSide] = "";
    if (consumedInput) $("danmakuInput").value = "";

    state.round = data.turn;
    state.redHp = data.red_hp;
    state.blueHp = data.blue_hp;
    state.redRage = data.red_rage;
    state.blueRage = data.blue_rage;
    state.history.push(data);

    $("refereeText").textContent = data.referee_comment || "火药味持续升温！";
    renderEventCards();
    renderBattleFeed();

    // 演出反馈：立绘神态、飘字、震屏、横幅与音效
    flashMood(speakerSide, "attack", 950);
    setTimeout(() => flashMood(oppSide, "hurt", 950), 120);

    spawnFloatText(oppSide, `-${data.damage}${data.is_crit ? "!" : ""}`, data.is_crit ? "crit" : "normal");
    if (data.self_heal > 0) {
      spawnFloatText(speakerSide, `+${data.self_heal}`, "heal");
      SoundEngine.playHeal();
    }
    if (data.self_damage > 0) {
      spawnFloatText(speakerSide, `-${data.self_damage}`, "shock");
    }

    if (data.ko || data.super_art) {
      triggerShake(true);
      SoundEngine.playCrit();
    } else if (data.is_crit) {
      triggerShake(false);
      SoundEngine.playCrit();
    } else {
      SoundEngine.playHit();
    }

    if (data.banner_text) {
      showImpactBanner(data.banner_text, data.event_type || "crit");
    }

    if (data.match_over) {
      stopAutoPlay();
      state.matchOver = true;
      state.winner = data.winner;
      updateHudUI();
      renderPortraits();
      setTimeout(() => openKoModal(data.time_up ? "time_up" : "ko"), 650);
    } else {
      state.nextSide = oppSide;
      updateHudUI();
      renderPortraits();
      if (state.autoPlay) scheduleNextAuto();
    }
  } catch (err) {
    const lp = $("loadingPill");
    if (lp) lp.remove();
    stopAutoPlay();
    showError("连接本地斗兽场服务失败，请确认 server.py 正在运行后重试。");
  } finally {
    state.loading = false;
    updateHudUI();
  }
}

/* ---------------- 结算海报与战报 ---------------- */
function openKoModal(reason = "ko") {
  if (state.history.length === 0) return;
  stopAutoPlay();
  state.matchOver = true;
  if (!state.winner) {
    state.winner = state.redHp > state.blueHp ? "red" : (state.blueHp > state.redHp ? "blue" : "draw");
  }
  SoundEngine.playKO();
  updateHudUI();
  renderPortraits();

  const maxDmgItem = state.history.reduce((best, cur) => (cur.damage > (best?.damage || 0) ? cur : best), state.history[0]);
  const maxDmg = maxDmgItem ? maxDmgItem.damage : 0;
  const hasSuper = state.history.some((h) => h.super_art);

  let grade = "B";
  if (state.cardsUsedCount >= 3 || (hasSuper && maxDmg >= 42)) grade = "SSS";
  else if (state.cardsUsedCount >= 1 || maxDmg >= 34 || hasSuper) grade = "S";
  else if (state.history.length >= 4) grade = "A";

  const isDraw = state.winner === "draw";
  const winSide = isDraw ? "red" : state.winner;
  const winFighter = getFighterObj(winSide);
  const winHp = winSide === "red" ? state.redHp : state.blueHp;

  $("koTitle").textContent = reason === "ko"
    ? "🏆 K.O.！终极嘴炮冠军诞生"
    : (reason === "manual" ? "🏁 提前裁决 · 战局结算" : "⏱️ 回合打满 · 裁判举牌判定");
  $("koWinnerSvg").innerHTML = renderFighterSVG(winFighter, isDraw ? "idle" : "win", winSide);
  $("koWinnerName").textContent = isDraw ? "平分秋色·双王打平！" : `${winFighter.display_name}`;
  $("koWinnerSub").textContent = isDraw
    ? `双方血量同为 ${state.redHp} HP，不相上下`
    : `${winSide === "red" ? "红方正方" : "蓝方反方"} · 第 ${state.round} 回合${reason === "ko" ? "绝杀 K.O." : "点数胜出"}`;
  $("koGrade").textContent = grade;
  $("statRounds").textContent = `${state.round}/${state.maxRounds}`;
  $("statMaxDmg").textContent = `${maxDmg}`;
  $("statCardsUsed").textContent = `${state.cardsUsedCount}`;
  $("statWinnerHp").textContent = isDraw ? `${state.redHp}` : `${winHp}`;
  $("koMvpSpeech").textContent = maxDmgItem ? `「${maxDmgItem.speech}」（${maxDmgItem.speaker_name} · -${maxDmgItem.damage} HP）` : "暂无";
  $("koMvpOs").textContent = maxDmgItem ? maxDmgItem.inner_os : "暂无";

  const redF = getFighterObj("red");
  const blueF = getFighterObj("blue");
  state.lastReportText = [
    `【AI 嘴炮斗兽场 v2.0 战报】`,
    `模式：${state.mode === "demo" ? "离线演示剧本（非真 AI）" : (state.mode === "bridge" ? "Edge 免 Key 真 AI" : "API 极速真 AI")}`,
    `辩题：${state.topic}`,
    `对阵：红方「${redF.display_name}」 vs 蓝方「${blueF.display_name}」`,
    `结果：${isDraw ? "平局" : `${winSide === "red" ? "红方" : "蓝方"}「${winFighter.name}」获胜`}（余血 ${state.redHp}:${state.blueHp}，共 ${state.round} 回合，整活卡 ${state.cardsUsedCount} 次，节目效果 ${grade}）`,
    maxDmgItem ? `全场 MVP 金句（-${maxDmgItem.damage} HP）：${maxDmgItem.speaker_name}「${maxDmgItem.speech}」` : "",
    maxDmgItem ? `当时真实内心 OS：${maxDmgItem.inner_os}` : "",
  ].filter(Boolean).join("\n");

  $("koModal").classList.remove("hidden");
}

/* ---------------- 重开 / 换题 / 互换 ---------------- */
function resetMatch(keepTopic = true) {
  stopAutoPlay();
  showError("");
  if (!keepTopic) pickRandomTopic();
  const inputTopic = $("topicInput").value.trim();
  if (inputTopic) state.topic = inputTopic;

  state.round = 0;
  state.nextSide = "red";
  state.redHp = 100;
  state.blueHp = 100;
  state.redRage = 0;
  state.blueRage = 0;
  state.pendingCards = { red: null, blue: null };
  state.pendingDanmaku = { red: "", blue: "" };
  state.history = [];
  state.cardsUsedCount = 0;
  state.matchOver = false;
  state.winner = null;
  state.lastMoods = { red: "idle", blue: "idle" };
  $("koModal").classList.add("hidden");
  $("refereeText").textContent = "斗兽场已重置！点击「下一回合」或「自动连播」，随时往场里砸整活卡！";
  renderEventCards();
  renderBattleFeed();
  updateHudUI();
  renderPortraits();
}

function applyTopicObj(t) {
  if (!t) return;
  state.topic = t.title;
  state.proStance = t.pro_stance;
  state.conStance = t.con_stance;
  $("topicInput").value = t.title;
}

function pickRandomTopic() {
  if (state.topics.length === 0) return;
  const others = state.topics.filter((t) => t.title !== state.topic);
  const pool = others.length > 0 ? others : state.topics;
  applyTopicObj(pool[Math.floor(Math.random() * pool.length)]);
  $("topicPresetSelect").value = "";
}

function swapSides() {
  const tmpId = state.redFighterId;
  state.redFighterId = state.blueFighterId;
  state.blueFighterId = tmpId;
  const tmpCf = state.customFighters.red;
  state.customFighters.red = state.customFighters.blue;
  state.customFighters.blue = tmpCf;
  $("redFighterSelect").value = state.redFighterId;
  $("blueFighterSelect").value = state.blueFighterId;
  resetMatch(true);
}

/* ---------------- 自定义斗士弹窗 ---------------- */
function openCustomFighterModal(side) {
  state.editingCustomSide = side;
  const cf = state.customFighters[side];
  $("customModalTitle").textContent = `✨ 自定义${side === "red" ? "红方（正方）" : "蓝方（反方）"}斗士`;
  $("customFighterName").value = cf.name || "";
  $("customFighterTitle").value = cf.title || "";
  $("customFighterStyle").value = cf.style || "";
  $("customFighterWeakness").value = cf.weakness || "";
  $("customFighterModal").classList.remove("hidden");
}

/* ---------------- 事件绑定 ---------------- */
function bindEvents() {
  document.querySelectorAll(".mode-pill").forEach((btn) => {
    btn.addEventListener("click", async () => {
      state.mode = btn.dataset.mode;
      stopAutoPlay();
      if (state.mode === "bridge") {
        await refreshStatus();
      }
      updateModeUI();
      showError("");
    });
  });

  $("maxRoundsSelect").addEventListener("change", (e) => {
    state.maxRounds = parseInt(e.target.value, 10) || 8;
    updateHudUI();
  });

  $("btnToggleAllOs").addEventListener("click", () => {
    state.showAllOs = !state.showAllOs;
    const btn = $("btnToggleAllOs");
    btn.classList.toggle("active", state.showAllOs);
    btn.textContent = state.showAllOs ? "🔓 透视OS开" : "🔒 透视OS";
    renderBattleFeed();
  });

  $("btnSound").addEventListener("click", () => {
    state.muted = !state.muted;
    $("btnSound").textContent = state.muted ? "🔇 已静音" : "🔊 音效开";
  });

  $("btnRestart").addEventListener("click", () => resetMatch(true));

  $("redFighterSelect").addEventListener("change", (e) => {
    state.redFighterId = e.target.value;
    if (e.target.value === "custom") openCustomFighterModal("red");
    resetMatch(true);
  });
  $("blueFighterSelect").addEventListener("change", (e) => {
    state.blueFighterId = e.target.value;
    if (e.target.value === "custom") openCustomFighterModal("blue");
    resetMatch(true);
  });

  $("topicPresetSelect").addEventListener("change", (e) => {
    const t = state.topics.find((x) => x.id === e.target.value);
    if (t) {
      applyTopicObj(t);
      if (state.history.length === 0) renderFeedEmpty();
    }
  });
  $("topicInput").addEventListener("input", (e) => {
    const val = e.target.value.trim();
    if (val) {
      state.topic = val;
      state.proStance = `正方：支持「${val}」才是真理！`;
      state.conStance = `反方：反对「${val}」，站正方纯属糊涂！`;
      if (state.history.length === 0) renderFeedEmpty();
    }
  });
  $("btnRandomTopic").addEventListener("click", () => {
    pickRandomTopic();
    if (state.history.length === 0) renderFeedEmpty();
    else resetMatch(true);
  });
  $("btnSwapSides").addEventListener("click", swapSides);

  $("btnCustomRed").addEventListener("click", () => openCustomFighterModal("red"));
  $("btnCustomBlue").addEventListener("click", () => openCustomFighterModal("blue"));

  document.querySelectorAll(".target-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      state.targetMode = pill.dataset.target;
      updateTargetPills();
    });
  });

  $("btnClearBuffs").addEventListener("click", () => {
    state.pendingCards = { red: null, blue: null };
    state.pendingDanmaku = { red: "", blue: "" };
    renderEventCards();
    renderPortraits();
    $("refereeText").textContent = "已清空双方待触发的整活卡与弹幕。";
  });

  $("btnRandomDanmaku").addEventListener("click", () => {
    const pick = RANDOM_DANMAKU[Math.floor(Math.random() * RANDOM_DANMAKU.length)];
    $("danmakuInput").value = pick;
    $("danmakuInput").focus();
  });

  $("btnPinDanmaku").addEventListener("click", () => {
    const txt = $("danmakuInput").value.trim();
    if (!txt) return;
    const side = resolveTargetSide();
    state.pendingDanmaku[side] = txt;
    $("danmakuInput").value = "";
    SoundEngine.playCard();
    $("refereeText").textContent = `📣 场外弹幕已锁定给${side === "red" ? "红方" : "蓝方"}：「${txt}」`;
    renderPortraits();
  });

  $("danmakuInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      if ($("danmakuInput").value.trim()) $("btnPinDanmaku").click();
      else executeNextTurn();
    }
  });

  $("btnNextTurn").addEventListener("click", () => {
    stopAutoPlay();
    executeNextTurn();
  });

  $("btnAutoPlay").addEventListener("click", () => {
    if (state.autoPlay) {
      stopAutoPlay();
    } else {
      if (state.matchOver) return;
      state.autoPlay = true;
      updateHudUI();
      if (!state.loading) executeNextTurn();
    }
  });

  $("btnJudgeNow").addEventListener("click", () => openKoModal("manual"));
  $("btnRetryError").addEventListener("click", () => executeNextTurn());

  // K.O. 弹窗
  $("btnCloseKo").addEventListener("click", () => $("koModal").classList.add("hidden"));
  $("btnCopyReport").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(state.lastReportText);
      $("btnCopyReport").textContent = "✅ 已复制战报";
      setTimeout(() => { $("btnCopyReport").textContent = "📋 复制战报"; }, 1800);
    } catch {
      showError("复制失败，请手动选中复制。");
    }
  });
  $("btnSwapRematch").addEventListener("click", swapSides);
  $("btnNewTopicMatch").addEventListener("click", () => resetMatch(false));

  // API 设置弹窗
  $("btnApiSettings").addEventListener("click", () => {
    $("apiProvider").value = state.apiConfig.provider || "openai_compat";
    $("apiBaseUrl").value = state.apiConfig.base_url || "";
    $("apiModel").value = state.apiConfig.model || "";
    $("apiKey").value = state.apiConfig.api_key || "";
    $("baseUrlField").classList.toggle("hidden", $("apiProvider").value === "gemini");
    $("apiModal").classList.remove("hidden");
  });
  $("btnCloseApi").addEventListener("click", () => $("apiModal").classList.add("hidden"));
  $("apiProvider").addEventListener("change", () => {
    $("baseUrlField").classList.toggle("hidden", $("apiProvider").value === "gemini");
  });
  document.querySelectorAll("[data-preset]").forEach((chip) => {
    chip.addEventListener("click", () => {
      const p = chip.dataset.preset;
      if (p === "deepseek") {
        $("apiProvider").value = "openai_compat";
        $("apiBaseUrl").value = "https://api.deepseek.com/v1";
        $("apiModel").value = "deepseek-chat";
      } else if (p === "siliconflow") {
        $("apiProvider").value = "openai_compat";
        $("apiBaseUrl").value = "https://api.siliconflow.cn/v1";
        $("apiModel").value = "deepseek-ai/DeepSeek-V3";
      } else if (p === "gemini") {
        $("apiProvider").value = "gemini";
        $("apiModel").value = "gemini-2.5-flash";
      }
      $("baseUrlField").classList.toggle("hidden", $("apiProvider").value === "gemini");
    });
  });
  $("btnClearApiKey").addEventListener("click", () => {
    state.apiConfig.api_key = "";
    $("apiKey").value = "";
    saveApiConfig();
    updateModeUI();
  });
  $("btnSaveApi").addEventListener("click", () => {
    state.apiConfig = {
      provider: $("apiProvider").value,
      base_url: $("apiBaseUrl").value.trim(),
      model: $("apiModel").value.trim(),
      api_key: $("apiKey").value.trim(),
    };
    saveApiConfig();
    state.mode = "api";
    $("apiModal").classList.add("hidden");
    updateModeUI();
    showError("");
  });

  // 自定义斗士弹窗
  const closeCustom = () => $("customFighterModal").classList.add("hidden");
  $("btnCloseCustomFighter").addEventListener("click", closeCustom);
  $("btnCancelCustomFighter").addEventListener("click", closeCustom);
  $("btnSaveCustomFighter").addEventListener("click", () => {
    const side = state.editingCustomSide;
    state.customFighters[side] = {
      id: "custom",
      name: $("customFighterName").value.trim() || (side === "red" ? "红方神秘人" : "蓝方神秘人"),
      title: $("customFighterTitle").value.trim() || "自定义斗士",
      style: $("customFighterStyle").value.trim() || "金句频出、毒舌幽默",
      weakness: $("customFighterWeakness").value.trim() || "死鸭子嘴硬。",
    };
    if (side === "red") {
      state.redFighterId = "custom";
      $("redFighterSelect").value = "custom";
    } else {
      state.blueFighterId = "custom";
      $("blueFighterSelect").value = "custom";
    }
    closeCustom();
    resetMatch(true);
  });

  // 键盘快捷键：ESC 关闭弹窗；非输入态 Space 下一回合、A 切换自动连播
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      $("koModal").classList.add("hidden");
      $("apiModal").classList.add("hidden");
      $("customFighterModal").classList.add("hidden");
      return;
    }
    const tag = (document.activeElement && document.activeElement.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    const modalOpen = !($("koModal").classList.contains("hidden") && $("apiModal").classList.contains("hidden") && $("customFighterModal").classList.contains("hidden"));
    if (modalOpen) return;
    if (e.code === "Space" && !state.loading && !state.matchOver) {
      e.preventDefault();
      stopAutoPlay();
      executeNextTurn();
    } else if (e.code === "KeyA" && !state.matchOver) {
      $("btnAutoPlay").click();
    }
  });
}

/* ---------------- 初始化 ---------------- */
async function refreshStatus() {
  try {
    const resp = await fetch("/api/status");
    const data = await resp.json();
    if (data.ok) {
      state.bridgeStatus = data.bridge || null;
      if (state.fighters.length === 0) state.fighters = data.fighters || [];
      if (state.topics.length === 0) state.topics = data.topics || [];
      if (state.eventCards.length === 0) state.eventCards = data.event_cards || [];
      if (data.default_max_rounds && state.round === 0) {
        state.maxRounds = data.default_max_rounds;
        $("maxRoundsSelect").value = String(state.maxRounds);
      }
    }
  } catch {
    showError("无法连接本地斗兽场后端服务，请检查 server.py 是否在运行。");
  }
}

async function init() {
  loadSavedApiConfig();
  bindEvents();
  await refreshStatus();
  renderSelectors();
  renderEventCards();
  if (state.topics.length > 0) applyTopicObj(state.topics[0]);
  updateTargetPills();
  updateModeUI();
  updateHudUI();
  renderPortraits();
  renderFeedEmpty();
}

init();
