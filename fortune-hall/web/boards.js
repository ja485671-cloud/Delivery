// 八字、奇門、塔羅、姻緣的盤面（three.js r128）。風格與紫微的「桌上的命盤紙」一致。
// 用法：const b = await Boards.create("bazi", container, apiChart, { brushFont, serifFont });
//       b.highlight(["pillar:day", "dayun:乙酉"]); b.clear(); b.dispose();
// 點亮代號與後端 reading/highlights.py 相同。
(function () {
  const TW = 2048;                       // 紙張貼圖寬
  const GOLD_TXT = ["#fff1b8", "#f0c35a", "#b9832a"];
  const INK = "#2b1a0e", INK2 = "#5a4330", RED = "#a3261c";
  const WUXING = { 甲: "木", 乙: "木", 丙: "火", 丁: "火", 戊: "土", 己: "土", 庚: "金", 辛: "金", 壬: "水", 癸: "水",
                   寅: "木", 卯: "木", 巳: "火", 午: "火", 辰: "土", 戌: "土", 丑: "土", 未: "土", 申: "金", 酉: "金",
                   亥: "水", 子: "水" };
  const WX_COLOR = { 木: "#2f7d4a", 火: "#b3261e", 土: "#9a6a1c", 金: "#7d7468", 水: "#1f3f73" };

  // ---------------------------------------------------------------- 共用：畫布工具
  function paperCanvas(w, h, tone = "#efe3c6") {
    const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
    const g = cv.getContext("2d");
    g.fillStyle = tone; g.fillRect(0, 0, w, h);
    // 紙纖維與暈染
    for (let i = 0; i < 2600; i++) {
      g.fillStyle = `rgba(${120 + Math.random() * 60},${90 + Math.random() * 40},50,${Math.random() * 0.05})`;
      g.fillRect(Math.random() * w, Math.random() * h, 1 + Math.random() * 3, 1 + Math.random() * 14);
    }
    const vg = g.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.3, w / 2, h / 2, Math.max(w, h) * 0.75);
    vg.addColorStop(0, "rgba(0,0,0,0)"); vg.addColorStop(1, "rgba(90,55,20,.28)");
    g.fillStyle = vg; g.fillRect(0, 0, w, h);
    return { cv, g };
  }
  function vtext(g, text, x, y, size, font, color, gap = 1.08) {   // 直書，(x, y) 是第一個字的中心
    g.font = `${size}px ${font}`; g.fillStyle = color; g.textAlign = "center"; g.textBaseline = "middle";
    [...text].forEach((ch, i) => g.fillText(ch, x, y + i * size * gap));
    return y + text.length * size * gap;
  }
  function htext(g, text, x, y, size, font, color, align = "center") {
    g.font = `${size}px ${font}`; g.fillStyle = color; g.textAlign = align; g.textBaseline = "middle";
    g.fillText(text, x, y);
  }
  function frame(g, x, y, w, h, color = INK2, lw = 3) { g.strokeStyle = color; g.lineWidth = lw; g.strokeRect(x, y, w, h); }
  function seal(g, text, x, y, s, font) {
    g.save(); g.translate(x, y); g.rotate(-0.06);
    g.fillStyle = RED; g.fillRect(-s / 2, -s / 2, s, s);
    g.strokeStyle = "rgba(255,230,210,.6)"; g.lineWidth = 4; g.strokeRect(-s / 2 + 8, -s / 2 + 8, s - 16, s - 16);
    g.font = `${s * 0.5}px ${font}`; g.fillStyle = "#fbe9e4"; g.textAlign = "center"; g.textBaseline = "middle";
    const t = [...text]; if (t.length <= 1) g.fillText(text, 0, 0);
    else { g.font = `${s * 0.36}px ${font}`; t.slice(0, 4).forEach((ch, i) => g.fillText(ch, (i < 2 ? 1 : -1) * s * 0.19, (i % 2 ? 1 : -1) * s * 0.19)); }
    g.restore();
  }
  const wx = (ch) => WX_COLOR[WUXING[ch]] || INK;

  function radialTexture(inner, outer) {
    const cv = document.createElement("canvas"); cv.width = cv.height = 256;
    const g = cv.getContext("2d"), gr = g.createRadialGradient(128, 128, 0, 128, 128, 128);
    gr.addColorStop(0, inner); gr.addColorStop(1, outer);
    g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
    return new THREE.CanvasTexture(cv);
  }
  function glowFrameTexture(rgb = "255,205,110") {
    const cv = document.createElement("canvas"); cv.width = cv.height = 256;
    const g = cv.getContext("2d");
    g.shadowColor = `rgba(${rgb},.95)`; g.shadowBlur = 20;
    g.strokeStyle = `rgba(${rgb},.95)`; g.lineWidth = 7; g.strokeRect(18, 18, 220, 220);
    g.shadowBlur = 0; g.fillStyle = `rgba(${rgb},.05)`; g.fillRect(22, 22, 212, 212);
    return new THREE.CanvasTexture(cv);
  }
  function surfaceTexture(base, streak) {
    const cv = document.createElement("canvas"); cv.width = 512; cv.height = 512;
    const g = cv.getContext("2d");
    g.fillStyle = base; g.fillRect(0, 0, 512, 512);
    for (let i = 0; i < 140; i++) {
      const y = Math.random() * 512, a = 0.04 + Math.random() * 0.08;
      g.strokeStyle = Math.random() < 0.5 ? `rgba(0,0,0,${a})` : `rgba(${streak},${a})`;
      g.lineWidth = 1 + Math.random() * 3;
      g.beginPath(); g.moveTo(0, y);
      for (let x = 0; x <= 512; x += 32) g.lineTo(x, y + Math.sin(x / 60 + i) * 4);
      g.stroke();
    }
    const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(5, 5);
    return t;
  }
  function floatText(text, { font, size = 96, scale = 1, color = GOLD_TXT }) {
    const cv = document.createElement("canvas"), g = cv.getContext("2d");
    g.font = `${size}px ${font}`;
    const w = Math.ceil(g.measureText(text).width + 90), h = Math.ceil(size * 1.7);
    cv.width = w; cv.height = h;
    const r = h * 0.32;
    g.fillStyle = "rgba(24,12,6,.84)";
    g.beginPath(); g.moveTo(r, 8); g.lineTo(w - r, 8); g.quadraticCurveTo(w - 8, 8, w - 8, r); g.lineTo(w - 8, h - r);
    g.quadraticCurveTo(w - 8, h - 8, w - r, h - 8); g.lineTo(r, h - 8); g.quadraticCurveTo(8, h - 8, 8, h - r);
    g.lineTo(8, r); g.quadraticCurveTo(8, 8, r, 8); g.fill();
    g.strokeStyle = "rgba(240,195,90,.7)"; g.lineWidth = 3; g.stroke();
    g.font = `${size}px ${font}`; g.textAlign = "center"; g.textBaseline = "middle";
    const gr = g.createLinearGradient(0, h * 0.2, 0, h * 0.8);
    gr.addColorStop(0, color[0]); gr.addColorStop(0.5, color[1]); gr.addColorStop(1, color[2]);
    g.fillStyle = gr; g.fillText(text, w / 2, h / 2);
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(cv), transparent: true, depthWrite: false }));
    const k = 0.0042 * scale; sp.scale.set(w * k, h * k, 1);
    sp.renderOrder = 20;
    return sp;
  }

  // ---------------------------------------------------------------- 各種紙面
  // 每個 draw 回傳 { canvas, regions: { 代號: {x,y,w,h,label} }, ...額外 }

  function drawBazi(c, f) {
    const W = TW, H = 2048, { cv, g } = paperCanvas(W, H);
    const regions = {};
    htext(g, "八字命盤", W / 2, 130, 110, f.brush, INK);
    htext(g, `${c.solar || ""}　${c.lunar || ""}　${c.gender || ""}命`, W / 2, 245, 44, f.serif, INK2);
    seal(g, "墨蘭", W - 170, 150, 150, f.brush);
    // 四柱：右到左（傳統由右往左讀：年、月、日、時）
    const pillars = c.pillars || [], colW = 330, x0 = W / 2 + colW * 1.5, top = 330;
    pillars.forEach((p, i) => {
      const x = x0 - i * colW, y = top;
      frame(g, x - colW / 2 + 16, y, colW - 32, 1020, "rgba(90,67,48,.45)", 2);
      htext(g, p.label, x, y + 60, 52, f.brush, INK2);
      htext(g, p.key === "day" ? "日主" : (p.shishen || ""), x, y + 150, 46, f.serif, p.key === "day" ? RED : INK2);
      htext(g, p.gan, x, y + 330, 210, f.brush, wx(p.gan));
      htext(g, p.zhi, x, y + 580, 210, f.brush, wx(p.zhi));
      (p.canggan || []).forEach((cg, k) => vtext(g, cg, x - 70 + k * 70, y + 760, 44, f.serif, INK2, 1.05));
      regions[`pillar:${p.key}`] = { x: x - colW / 2 + 16, y, w: colW - 32, h: 1020, label: `${p.label}　${p.gan}${p.zhi}` };
    });
    // 大運卷
    const dy = top + 1080, dayun = (c.dayun || []).filter((d) => !String(d.ganzhi).includes("小運"));
    htext(g, "大運", 140, dy + 120, 64, f.brush, INK);
    const n = Math.max(1, dayun.length), dw = (W - 340) / n;
    dayun.forEach((d, i) => {
      const x = 270 + dw * i + dw / 2;
      g.fillStyle = "rgba(154,106,28,.08)"; g.fillRect(x - dw / 2 + 6, dy, dw - 12, 250);
      htext(g, d.ganzhi.slice(0, 1), x, dy + 70, 92, f.brush, wx(d.ganzhi[0]));
      htext(g, d.ganzhi.slice(1, 2), x, dy + 160, 92, f.brush, wx(d.ganzhi[1]));
      htext(g, String(d.ages || "").replace("歲", ""), x, dy + 225, 30, f.serif, INK2);
      regions[`dayun:${d.ganzhi}`] = { x: x - dw / 2 + 6, y: dy, w: dw - 12, h: 250, label: `大運 ${d.ganzhi}（${d.ages}）` };
    });
    // 神煞
    const sy = dy + 330;
    htext(g, "神煞", 140, sy + 50, 64, f.brush, INK);
    (c.shensha || []).slice(0, 10).forEach((s, i) => {
      const col = i % 5, row = Math.floor(i / 5), x = 380 + col * 330, y = sy + 40 + row * 110;
      htext(g, s.name, x, y, 50, f.serif, INK);
      htext(g, s.where, x, y + 46, 28, f.serif, INK2);
      regions[`shensha:${s.name}`] = { x: x - 150, y: y - 40, w: 300, h: 110, label: `${s.name}（${s.where}）` };
    });
    if (c.current_year) htext(g, `今年 ${c.current_year.year} ${c.current_year.ganzhi}年`, W - 120, H - 70, 36, f.serif, INK2, "right");
    return { canvas: cv, regions, size: [W, H] };
  }

  // 洛書九宮在紙上的位置（上南下北：巽離坤 / 震中兌 / 艮坎乾）
  const QM_POS = { 4: [0, 0], 9: [1, 0], 2: [2, 0], 3: [0, 1], 5: [1, 1], 7: [2, 1], 8: [0, 2], 1: [1, 2], 6: [2, 2] };
  const GOOD_DOOR = ["開門", "休門", "生門"], BAD_DOOR = ["死門", "驚門", "傷門"];
  function drawQimen(apiChart, f) {
    const c = apiChart.chart || {}, W = TW, H = 2048, { cv, g } = paperCanvas(W, H, "#eadcbc");
    const regions = {}, M = 150, top = 330, cell = (W - M * 2) / 3;
    htext(g, "奇門遁甲", W / 2, 120, 110, f.brush, INK);
    const info = [`${c.dun_type || ""}${c.ju_number || ""}局`, c.zhifu ? `值符 ${c.zhifu.star}` : "",
                  c.zhishi ? `值使 ${c.zhishi.door}` : "", c.xunshou ? `旬首 ${c.xunshou}` : ""].filter(Boolean).join("　");
    htext(g, info, W / 2, 230, 46, f.serif, INK2);
    seal(g, "司南", W - 160, 140, 140, f.brush);
    const kong = new Set(c.kongwang_palaces || []);
    for (const p of c.palaces || []) {
      const [cx, cy] = QM_POS[p.palace] || [1, 1], x = M + cx * cell, y = top + cy * cell;
      frame(g, x, y, cell, cell, "rgba(90,67,48,.6)", 3);
      if (kong.has(p.palace)) { g.fillStyle = "rgba(120,120,130,.12)"; g.fillRect(x + 3, y + 3, cell - 6, cell - 6); }
      htext(g, `${p.name || ""}${p.palace}`, x + 24, y + 44, 38, f.serif, INK2, "left");
      if (p.direction) htext(g, p.direction, x + cell - 24, y + 44, 38, f.serif, INK2, "right");
      if (p.palace === 5 && !p.star) { htext(g, "中五宮", x + cell / 2, y + cell / 2, 70, f.brush, INK2); }
      if (p.god) htext(g, p.god, x + cell / 2, y + 120, 56, f.serif, "#4b2e83");
      if (p.star) htext(g, p.star, x + cell / 2, y + 210, 72, f.brush, INK);
      if (p.door) htext(g, p.door, x + cell / 2, y + 310, 84, f.brush,
        GOOD_DOOR.includes(p.door) ? "#9a6a1c" : BAD_DOOR.includes(p.door) ? RED : INK);
      const sky = (p.sky_stems || [p.sky_stem]).filter(Boolean).join("");
      htext(g, `天 ${sky || "—"}`, x + 40, y + cell - 60, 44, f.serif, INK2, "left");
      htext(g, `地 ${p.earth_stem || "—"}`, x + cell - 40, y + cell - 60, 44, f.serif, INK2, "right");
      if (kong.has(p.palace)) htext(g, "空", x + cell - 40, y + 110, 40, f.serif, "#7d7468", "right");
      const r = { x, y, w: cell, h: cell, label: `${p.name || ""}（${p.palace}）` };
      regions[`palace:${p.palace}`] = r;
      for (const [k, v] of [["door", p.door], ["star", p.star], ["god", p.god]])
        if (v) (regions[`${k}:${v}`] = regions[`${k}:${v}`] || { ...r, label: `${v}（${r.label}）` });
    }
    const q = (apiChart.normalized_input || {}).question;
    if (q) htext(g, `所問：${q}`.slice(0, 40), W / 2, H - 90, 44, f.serif, INK2);
    return { canvas: cv, regions, size: [W, H] };
  }

  function drawYinyuan(c, f) {
    const W = TW, H = 2048, { cv, g } = paperCanvas(W, H, "#f1dfc8");
    const regions = {}, anchors = {};
    htext(g, c.mode === "couple" ? "姻緣合盤" : "桃花姻緣", W / 2, 120, 110, f.brush, RED);
    seal(g, "紅線", W - 160, 140, 140, f.brush);
    const people = c.mode === "couple" ? ["a", "b"] : ["a"];
    people.forEach((who, i) => {
      const p = c[who] || {}, bz = p.bazi || {};
      const cx = people.length === 1 ? W / 2 : (i === 0 ? W * 0.27 : W * 0.73), top = 290;
      const pw = people.length === 1 ? 1100 : 820;
      g.fillStyle = "rgba(178,58,58,.05)"; g.fillRect(cx - pw / 2, top, pw, 1240);
      frame(g, cx - pw / 2, top, pw, 1240, "rgba(178,58,58,.45)", 3);
      htext(g, p.name || (who === "a" ? "你" : "對方"), cx, top + 80, 80, f.brush, INK);
      htext(g, `屬${p.zodiac || ""}　日主 ${bz.day_master || ""}`, cx, top + 170, 44, f.serif, INK2);
      regions[`person:${who}`] = { x: cx - pw / 2, y: top, w: pw, h: 1240, label: p.name || (who === "a" ? "你" : "對方") };
      const pl = bz.pillars || [], colW = pw / 4.3;
      pl.forEach((q, k) => {
        const x = cx + colW * 1.5 - k * colW, y = top + 250;
        htext(g, q.label, x, y + 30, 40, f.brush, INK2);
        htext(g, q.gan, x, y + 170, 150, f.brush, wx(q.gan));
        htext(g, q.zhi, x, y + 350, 150, f.brush, wx(q.zhi));
        htext(g, q.key === "day" ? "日主" : (q.shishen || ""), x, y + 470, 34, f.serif, q.key === "day" ? RED : INK2);
        const r = { x: x - colW / 2 + 8, y, w: colW - 16, h: 520, label: `${p.name || who} ${q.label} ${q.gan}${q.zhi}` };
        regions[`${who}.pillar:${q.key}`] = r;
        anchors[`${who}.${q.label}`] = { x, y: y + 260 };
      });
      (bz.shensha || []).slice(0, 6).forEach((s, k) => {
        const x = cx - pw / 2 + 140 + (k % 3) * (pw - 280) / 2, y = top + 870 + Math.floor(k / 3) * 90;
        htext(g, s.name, x, y, 40, f.serif, INK2);
        regions[`${who}.shensha:${s.name}`] = { x: x - 110, y: y - 40, w: 220, h: 80, label: s.name };
      });
      const dy = (bz.dayun || []).filter((d) => !String(d.ganzhi).includes("小運")).slice(0, 6);
      dy.forEach((d, k) => {
        const x = cx - pw / 2 + 80 + k * (pw - 160) / Math.max(1, dy.length - 1), y = top + 1110;
        htext(g, d.ganzhi, x, y, 40, f.brush, INK2);
        regions[`${who}.dayun:${d.ganzhi}`] = { x: x - 60, y: y - 40, w: 120, h: 80, label: `大運 ${d.ganzhi}` };
      });
    });
    // 合沖清單
    const rel = c.relations || [], ry = 1600;
    if (rel.length) htext(g, "合 · 沖", 160, ry, 60, f.brush, RED);
    rel.slice(0, 8).forEach((r, i) => {
      const x = 380 + (i % 4) * 420, y = ry - 20 + Math.floor(i / 4) * 130;
      const good = r.tone === "合";
      htext(g, `${r.position} ${r.detail}`, x, y, 44, f.serif, good ? "#9a2a2a" : INK);
      htext(g, r.kind || "", x, y + 52, 30, f.serif, INK2);
      regions[`relation:${i}`] = { x: x - 190, y: y - 50, w: 380, h: 120, label: `${r.position}　${r.detail}`, rel: r };
    });
    return { canvas: cv, regions, anchors, size: [W, H] };
  }

  // ---------------------------------------------------------------- 塔羅牌面
  const ROMAN = ["0", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV",
                 "XVI", "XVII", "XVIII", "XIX", "XX", "XXI"];
  // 與排盤腳本（轉成台灣繁體後）的牌名一致
  const MAJOR = ["愚者", "魔術師", "女祭司", "女皇", "皇帝", "教皇", "戀人", "戰車", "力量", "隱士", "命運之輪", "正義",
                 "倒吊人", "死神", "節制", "惡魔", "高塔", "星星", "月亮", "太陽", "審判", "世界"];
  const SUIT = { 權杖: "#c0662a", 聖杯: "#2c5f9e", 聖盃: "#2c5f9e", 寶劍: "#7d8a99", 星幣: "#b8902b" };
  function cardFace(card, f) {
    const W = 512, H = 860, cv = document.createElement("canvas"); cv.width = W; cv.height = H;
    const g = cv.getContext("2d");
    const suit = Object.keys(SUIT).find((s) => card.card.startsWith(s));
    const tone = card.is_major ? "#3a2a6e" : (SUIT[suit] || "#3a3f8f");
    const bg = g.createLinearGradient(0, 0, 0, H); bg.addColorStop(0, "#f6ecd6"); bg.addColorStop(1, "#e6d3ad");
    g.fillStyle = bg; g.fillRect(0, 0, W, H);
    g.strokeStyle = "#b9832a"; g.lineWidth = 10; g.strokeRect(18, 18, W - 36, H - 36);
    g.strokeStyle = tone; g.lineWidth = 4; g.strokeRect(36, 36, W - 72, H - 72);
    // 中央圖騰：大牌是日月星，小牌依花色畫簡單符號
    g.save(); g.translate(W / 2, H * 0.47);
    const halo = g.createRadialGradient(0, 0, 10, 0, 0, 190); halo.addColorStop(0, tone + "55"); halo.addColorStop(1, tone + "00");
    g.fillStyle = halo; g.beginPath(); g.arc(0, 0, 190, 0, Math.PI * 2); g.fill();
    g.strokeStyle = tone; g.fillStyle = tone; g.lineWidth = 6;
    if (card.is_major) {
      for (let i = 0; i < 12; i++) { g.rotate(Math.PI / 6); g.beginPath(); g.moveTo(0, 70); g.lineTo(0, 120); g.stroke(); }
      g.beginPath(); g.arc(0, 0, 55, 0, Math.PI * 2); g.stroke();
      g.beginPath(); g.arc(14, -6, 40, 0.6, Math.PI * 2 - 0.6); g.fill();
    } else if (suit === "聖杯" || suit === "聖盃") {
      g.beginPath(); g.moveTo(-70, -80); g.quadraticCurveTo(-70, 40, 0, 40); g.quadraticCurveTo(70, 40, 70, -80); g.closePath(); g.stroke();
      g.beginPath(); g.moveTo(0, 40); g.lineTo(0, 100); g.moveTo(-50, 110); g.lineTo(50, 110); g.stroke();
    } else if (suit === "寶劍") {
      g.beginPath(); g.moveTo(0, -140); g.lineTo(18, 60); g.lineTo(-18, 60); g.closePath(); g.stroke();
      g.beginPath(); g.moveTo(-60, 60); g.lineTo(60, 60); g.moveTo(0, 60); g.lineTo(0, 130); g.stroke();
    } else if (suit === "星幣") {
      g.beginPath(); g.arc(0, 0, 90, 0, Math.PI * 2); g.stroke();
      g.beginPath(); for (let i = 0; i < 5; i++) { const a = -Math.PI / 2 + i * 4 * Math.PI / 5; g.lineTo(Math.cos(a) * 75, Math.sin(a) * 75); } g.closePath(); g.stroke();
    } else {
      g.lineWidth = 16; g.beginPath(); g.moveTo(-30, 130); g.lineTo(30, -130); g.stroke();
      g.lineWidth = 6; for (const [x, y] of [[-10, -60], [12, -10], [-4, 40]]) { g.beginPath(); g.arc(x + 22, y, 12, 0, Math.PI * 2); g.stroke(); }
    }
    g.restore();
    const idx = MAJOR.indexOf(card.card);
    if (idx >= 0) htext(g, ROMAN[idx], W / 2, 110, 64, "Georgia, serif", tone);
    htext(g, card.card, W / 2, H - 130, card.card.length > 4 ? 62 : 72, f.brush, "#2b1a0e");
    htext(g, card.position || "", W / 2, H - 62, 30, f.serif, "#5a4330");
    return cv;
  }
  // AI 生成的牌面（content/tarot/<代號>.jpg，由 art/make_tarot.py 產生）。牌名、數字由這裡疊上去，不靠 AI 寫字
  const RANKS = ["Ace", "二", "三", "四", "五", "六", "七", "八", "九", "十", "侍從", "騎士", "皇后", "國王"];
  const SUIT_KEY = { 權杖: "wands", 聖杯: "cups", 聖盃: "cups", 寶劍: "swords", 星幣: "pentacles" };
  function cardKey(name) {
    const m = MAJOR.indexOf(name);
    if (m >= 0) return `major_${String(m).padStart(2, "0")}`;
    const suit = Object.keys(SUIT_KEY).find((s) => name.startsWith(s));
    const r = suit ? RANKS.indexOf(name.slice(suit.length)) : -1;
    return suit && r >= 0 ? `${SUIT_KEY[suit]}_${String(r + 1).padStart(2, "0")}` : null;
  }
  const loadImg = (src) => new Promise((ok) => { const im = new Image(); im.onload = () => ok(im); im.onerror = () => ok(null); im.src = src; });
  function plate(g, x, y, w, h) {
    const r = h / 2;
    g.fillStyle = "rgba(14,10,30,.82)"; g.strokeStyle = "#d9b45c"; g.lineWidth = 3;
    g.beginPath(); g.moveTo(x + r, y); g.lineTo(x + w - r, y); g.arc(x + w - r, y + r, r, -Math.PI / 2, Math.PI / 2);
    g.lineTo(x + r, y + h); g.arc(x + r, y + r, r, Math.PI / 2, Math.PI * 1.5); g.fill(); g.stroke();
  }
  async function cardFaceArt(card, f, base) {
    const key = cardKey(card.card), im = key && await loadImg(`${base}${key}.jpg`);
    if (!im) return cardFace(card, f);                         // 沒有圖就用簡單的畫法
    const W = 512, H = 860, cv = document.createElement("canvas"); cv.width = W; cv.height = H;
    const g = cv.getContext("2d");
    const k = Math.max(W / im.width, H / im.height), iw = im.width * k, ih = im.height * k;
    g.drawImage(im, (W - iw) / 2, (H - ih) / 2, iw, ih);
    // 上方名牌：大牌寫羅馬數字，小牌寫點數或宮廷牌（也順便蓋掉 AI 偶爾自己寫上的字）
    const idx = MAJOR.indexOf(card.card), suit = Object.keys(SUIT_KEY).find((x) => card.card.startsWith(x));
    const rank = suit ? card.card.slice(suit.length) : "";
    const top = idx >= 0 ? ROMAN[idx] : RANKS.indexOf(rank) >= 0 && RANKS.indexOf(rank) < 10 ? (rank === "Ace" ? "ACE" : ROMAN[RANKS.indexOf(rank) + 1]) : rank;
    const tw = top.length > 2 && /[^\x00-\x7f]/.test(top) ? 150 : 132;
    plate(g, W / 2 - tw / 2, 22, tw, 58);
    htext(g, top, W / 2, 52, /[^\x00-\x7f]/.test(top) ? 32 : 34, /[^\x00-\x7f]/.test(top) ? f.brush : "Georgia, serif", "#f3d98c");
    plate(g, 56, H - 128, W - 112, 84);
    htext(g, card.card, W / 2, H - 98, card.card.length > 4 ? 40 : 46, f.brush, "#f6e2a6");
    htext(g, card.position || "", W / 2, H - 60, 24, f.serif, "#d8c9a8");
    return cv;
  }
  function cardBack() {
    const W = 512, H = 860, cv = document.createElement("canvas"); cv.width = W; cv.height = H;
    const g = cv.getContext("2d");
    g.fillStyle = "#1c1a3f"; g.fillRect(0, 0, W, H);
    g.strokeStyle = "#c9a24a"; g.lineWidth = 8; g.strokeRect(20, 20, W - 40, H - 40);
    g.strokeStyle = "rgba(201,162,74,.5)"; g.lineWidth = 2;
    for (let i = 0; i < 14; i++) { g.beginPath(); g.arc(W / 2, H / 2, 20 + i * 20, 0, Math.PI * 2); g.stroke(); }
    g.fillStyle = "#e8d39a"; g.beginPath(); g.arc(W / 2, H / 2, 40, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#1c1a3f"; g.beginPath(); g.arc(W / 2 + 16, H / 2 - 6, 34, 0, Math.PI * 2); g.fill();
    return cv;
  }
  // 牌陣位置（單位：牌寬），中心為 0,0
  function spreadLayout(n, key) {
    // y 的單位約是 0.66 張牌高（見 create 的 base）
    if (key === "celtic" && n === 10)
      return [[-2.2, 0], [-2.2, 0, 1], [-2.2, -1.55], [-2.2, 1.55], [-3.5, 0], [-0.9, 0], [1.6, 2.4], [1.6, 0.8], [1.6, -0.8], [1.6, -2.4]];
    if (key === "diamond" && n === 5) return [[0, 0], [0, 1.55], [-1.3, 0], [1.3, 0], [0, -1.55]];
    if (key === "horseshoe" && n === 7)
      return Array.from({ length: 7 }, (_, i) => [(i - 3) * 1.15, Math.abs(i - 3) * 0.55 - 0.8]);
    const gap = 1.25;
    return Array.from({ length: n }, (_, i) => [(i - (n - 1) / 2) * gap, 0]);
  }

  // ---------------------------------------------------------------- 場景
  async function create(kind, container, apiChart, opts = {}) {
    const f = { brush: opts.brushFont || '"Masa", serif', serif: opts.serifFont || '"Noto Serif TC", serif' };
    await Promise.all([document.fonts.load(`64px ${f.brush}`, "八字奇門塔羅姻緣"), document.fonts.load(`500 48px ${f.serif}`, "日主天乙")]).catch(() => {});
    const W = () => container.clientWidth, H = () => container.clientHeight;
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(W(), H());
    container.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(38, W() / H(), 0.1, 200);
    const LOOK = new THREE.Vector3(0, 0, 0), DIR = new THREE.Vector3(0, -0.42, 0.91).normalize();

    const surface = { bazi: ["#2a1709", "120,70,30"], qimen: ["#1d1a17", "90,80,60"], tarot: ["#2a1240", "120,60,150"],
                      yinyuan: ["#3a1712", "150,60,40"] }[kind] || ["#2a1709", "120,70,30"];
    const desk = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.MeshBasicMaterial({ map: surfaceTexture(...surface) }));
    desk.position.z = -0.08; scene.add(desk);
    const glowColor = { tarot: "rgba(190,140,255,.3)", yinyuan: "rgba(255,90,80,.26)" }[kind] || "rgba(255,170,80,.28)";
    const candle = new THREE.Mesh(new THREE.PlaneGeometry(26, 26), new THREE.MeshBasicMaterial({
      map: radialTexture(glowColor, "rgba(0,0,0,0)"), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
    candle.position.set(0, 1, -0.07); scene.add(candle);
    const vignette = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.MeshBasicMaterial({
      map: radialTexture("rgba(0,0,0,0)", "rgba(0,0,0,.85)"), transparent: true, depthWrite: false }));
    vignette.position.z = -0.075; scene.add(vignette);

    const fx = new THREE.Group(); scene.add(fx);
    const anims = [], pulsing = [];
    const glowTex = glowFrameTexture(kind === "yinyuan" ? "255,120,110" : "255,205,110");
    const dotTex = radialTexture("rgba(255,230,160,1)", "rgba(255,190,90,0)");
    let halfW = 5.4;   // 鏡頭要放得下的半寬
    let regions = {}, toWorld = null, extra = {}, cards = [];

    if (kind === "tarot") {
      const list = apiChart.cards || [];
      const layout = spreadLayout(list.length, apiChart.spread);
      const cw = list.length > 7 ? 1.6 : list.length > 3 ? 2.0 : 2.4, ch = cw * 860 / 512;
      const base = opts.tarotBase || "assets/tarot/";
      const backImg = await loadImg(`${base}back.jpg`);
      const back = new THREE.CanvasTexture(backImg || cardBack());
      const faces = await Promise.all(list.map((card) => cardFaceArt(card, f, base)));
      list.forEach((card, i) => {
        const [lx, ly, rot] = layout[i] || [0, 0];
        const face = new THREE.CanvasTexture(faces[i]);
        face.anisotropy = renderer.capabilities.getMaxAnisotropy();
        const side = new THREE.MeshBasicMaterial({ color: 0xc9a24a });
        const mesh = new THREE.Mesh(new THREE.BoxGeometry(cw, ch, 0.03), [side, side, side, side,
          new THREE.MeshBasicMaterial({ map: face }), new THREE.MeshBasicMaterial({ map: back })]);
        const base = new THREE.Vector3(lx * cw, ly * ch * 0.66, 0.02 + i * 0.004);
        mesh.position.copy(base); mesh.rotation.y = Math.PI;            // 先背面朝上
        mesh.rotation.z = (rot ? Math.PI / 2 : 0) + (card.orientation === "逆位" ? Math.PI : 0);
        scene.add(mesh);
        cards.push({ mesh, base, card, i });
        anims.push({ kind: "flip", obj: mesh, delay: 0.5 + i * 0.45, t: 0 });   // 逐張翻開
      });
      const xs = cards.map((c) => Math.abs(c.base.x) + cw / 2), ys = cards.map((c) => Math.abs(c.base.y) + ch / 2);
      halfW = Math.max(3.2, ...xs) + 0.4;
      extra.halfH = Math.max(2.5, ...ys) + 0.4;
    } else {
      const drawn = kind === "bazi" ? drawBazi(apiChart, f) : kind === "qimen" ? drawQimen(apiChart, f) : drawYinyuan(apiChart, f);
      regions = drawn.regions; extra = drawn;
      const [tw, th] = drawn.size, SW = 10, SH = SW * th / tw;
      halfW = SW / 2 + 0.4; extra.halfH = SH / 2 + 0.9;
      toWorld = (px, py, z = 0) => new THREE.Vector3((px / tw - 0.5) * SW, (0.5 - py / th) * SH, z);
      const tex = new THREE.CanvasTexture(drawn.canvas);
      tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
      const edge = new THREE.MeshBasicMaterial({ color: 0xcdb689 });
      const paper = new THREE.Mesh(new THREE.BoxGeometry(SW, SH, 0.05), [edge, edge, edge, edge, new THREE.MeshBasicMaterial({ map: tex }), edge]);
      paper.position.z = -0.025; scene.add(paper);
      const shadow = new THREE.Mesh(new THREE.PlaneGeometry(SW * 1.18, SH * 1.18), new THREE.MeshBasicMaterial({
        map: radialTexture("rgba(0,0,0,.75)", "rgba(0,0,0,0)"), transparent: true, depthWrite: false }));
      shadow.position.set(0.25, -0.35, -0.06); scene.add(shadow);
    }

    // ---------- 點亮 ----------
    function glowRect(r, label) {
      const a = toWorld(r.x, r.y), b = toWorld(r.x + r.w, r.y + r.h);
      const w = Math.abs(b.x - a.x), h = Math.abs(b.y - a.y);
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w * 1.06, h * 1.06), new THREE.MeshBasicMaterial({
        map: glowTex, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
      m.position.set((a.x + b.x) / 2, (a.y + b.y) / 2, 0.012); m.renderOrder = 5; fx.add(m);
      if (label) {
        const sp = floatText(label, { font: f.brush, size: 96, scale: 0.95 });
        const base = new THREE.Vector3((a.x + b.x) / 2, Math.max(a.y, b.y) + 0.15, 0.05);
        sp.position.copy(base); fx.add(sp);
        anims.push({ kind: "rise", obj: sp, from: 0.05, to: 0.7, t: 0 });
      }
    }
    function tube(p0, p2, color, lift = 1.6) {
      const mid = p0.clone().lerp(p2, 0.5); mid.z = lift;
      const curve = new THREE.QuadraticBezierCurve3(p0, mid, p2);
      const geo = new THREE.TubeGeometry(curve, 48, 0.05, 8, false);
      const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.95, depthWrite: false }));
      mesh.renderOrder = 10;
      const spark = new THREE.Sprite(new THREE.SpriteMaterial({ map: dotTex, color, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
      spark.scale.setScalar(0.7); spark.renderOrder = 11;
      geo.setDrawRange(0, 0); fx.add(mesh, spark);
      anims.push({ kind: "draw", geo, total: geo.index.count, curve, spark, t: 0 });
    }
    function relationThread(rel) {
      const pa = extra.anchors?.[`a.${rel.position}`], pb = extra.anchors?.[`b.${rel.position}`];
      if (!pa || !pb) return;
      tube(toWorld(pa.x, pa.y, 0.08), toWorld(pb.x, pb.y, 0.08), rel.tone === "合" ? 0xc0392b : 0x3b2a20, rel.tone === "合" ? 1.4 : 2.2);
    }
    function clear() {
      while (fx.children.length) { const o = fx.children.pop(); o.geometry?.dispose(); o.material?.map?.dispose?.(); o.material?.dispose(); }
      for (let i = anims.length - 1; i >= 0; i--) if (anims[i].kind !== "flip" && anims[i].kind !== "lift") anims.splice(i, 1);
      pulsing.length = 0;
      for (const c of cards) anims.push({ kind: "lift", c, to: 0, t: 0 });
    }
    function highlight(codes = []) {
      clear();
      let labels = 0;
      const maxLabels = codes.length > 2 ? 1 : 2;   // 一次點亮很多處時，只浮出一個標籤，避免疊在一起
      for (const code of codes) {
        if (kind === "tarot") {
          const m = code.match(/^card:(\d+)$/); const c = m && cards[+m[1]]; if (!c) continue;
          anims.push({ kind: "lift", c, to: 0.6, t: 0 });
          const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: dotTex, color: 0xc9a0ff, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
          halo.position.set(c.base.x, c.base.y, 0.05); halo.scale.setScalar(4.2); halo.renderOrder = 1; fx.add(halo); pulsing.push(halo);
          if (labels++ < maxLabels) {
            const sp = floatText(`${c.card.position}　${c.card.card}${c.card.orientation === "逆位" ? "（逆）" : ""}`, { font: f.brush, size: 90, scale: 0.9 });
            const base = new THREE.Vector3(c.base.x, c.base.y + 1.9, 0.7); sp.position.copy(base); fx.add(sp);
            anims.push({ kind: "rise", obj: sp, from: 0.7, to: 1.4, t: 0 });
          }
          continue;
        }
        const r = regions[code];
        if (!r) continue;
        glowRect(r, labels++ < maxLabels ? r.label : null);
        if (r.rel) relationThread(r.rel);
      }
    }

    // ---------- 動畫 ----------
    let raf = 0, last = performance.now(), clock = 0;
    function update(dt) {
      clock += dt;
      for (let i = anims.length - 1; i >= 0; i--) {
        const a = anims[i];
        if (a.kind === "flip") {
          if ((a.delay -= dt) > 0) continue;
          a.t = Math.min(1, a.t + dt / 0.6); const e = 1 - Math.pow(1 - a.t, 3);
          a.obj.rotation.y = Math.PI * (1 - e); a.obj.position.z = 0.02 + Math.sin(e * Math.PI) * 0.8;
          if (a.t >= 1) anims.splice(i, 1);
          continue;
        }
        if (a.kind === "lift") {
          a.t = Math.min(1, a.t + dt / 0.5);
          a.c.mesh.position.z += ((a.c.base.z + a.to) - a.c.mesh.position.z) * Math.min(1, dt * 8);
          if (a.t >= 1 && a.to === 0) anims.splice(i, 1);
          continue;
        }
        a.t = Math.min(1, a.t + dt / (a.kind === "draw" ? 1.1 : 0.7));
        const e = 1 - Math.pow(1 - a.t, 3);
        if (a.kind === "rise") { a.obj.position.z = a.from + (a.to - a.from) * e; a.obj.material.opacity = e; }
        else if (a.kind === "draw") {
          a.geo.setDrawRange(0, Math.floor(a.total * a.t / 6) * 6);
          a.spark.position.copy(a.curve.getPoint(a.t));
          a.spark.material.opacity = a.t < 1 ? 1 : Math.max(0, a.spark.material.opacity - dt * 2);
        }
      }
      const k = 1 + 0.12 * Math.sin(clock * 4);
      for (const d of pulsing) d.material.opacity = 0.55 * k;
      candle.material.opacity = 0.9 + 0.1 * Math.sin(clock * 7.3) * Math.sin(clock * 3.1);
    }
    function frameLoop(now) {
      update(Math.min(0.05, (now - last) / 1000)); last = now;
      renderer.render(scene, camera);
      raf = requestAnimationFrame(frameLoop);
    }
    raf = requestAnimationFrame(frameLoop);

    const onResize = () => {
      renderer.setSize(W(), H()); camera.aspect = W() / H(); camera.updateProjectionMatrix();
      const tanV = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)), tanH = tanV * camera.aspect;
      let dist = Math.max(kind === "tarot" ? 9 : 15, halfW / tanH);
      if (extra.halfH) dist = Math.max(dist, extra.halfH / tanV);
      camera.position.copy(LOOK).addScaledVector(DIR, dist);
      const portrait = camera.aspect < 0.8, drop = portrait ? (kind === "tarot" ? 1.2 : 3.2) : 0;
      camera.position.y -= drop;
      camera.lookAt(LOOK.x, LOOK.y - drop, LOOK.z);
    };
    window.addEventListener("resize", onResize); onResize();

    return {
      highlight, clear, idle: clear,
      _step(seconds) { const n = Math.ceil(seconds / 0.05); for (let i = 0; i < n; i++) update(0.05); renderer.render(scene, camera); },
      dispose() { cancelAnimationFrame(raf); window.removeEventListener("resize", onResize); clear(); renderer.dispose(); renderer.domElement.remove(); },
    };
  }

  window.Boards = { create };
})();
