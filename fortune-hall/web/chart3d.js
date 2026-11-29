/* 紫微命盤：放在桌上的命盤紙（three.js r128，全域 THREE）。
 *
 * 傳統 4×4 宮格、星曜直書；不旋轉。講到哪裡，那一格發金光、宮名與星名浮起來；
 * 三方四正浮出連線；四化從中宮飛出一道彩色光弧到那顆星。
 *
 * 用法（與先前版本相同）：
 *   const chart = await ZiweiChart3D.create(containerEl, apiChart, { brushFont, serifFont });
 *   chart.highlight(["palace:命宮", "star:七殺", "link:三方四正", "sihua:化祿"]);
 *   chart.clear(); chart.idle(); chart.dispose();
 * apiChart：後端 POST /api/chart/ziwei 的回傳（原封不動）。代號規則見 server/app/reading/highlights.py。
 */
(function () {
  "use strict";

  // 傳統命盤格位：巳午未申在上，寅丑子亥在下
  const POS = { 巳: [0, 0], 午: [1, 0], 未: [2, 0], 申: [3, 0], 辰: [0, 1], 酉: [3, 1],
                卯: [0, 2], 戌: [3, 2], 寅: [0, 3], 丑: [1, 3], 子: [2, 3], 亥: [3, 3] };
  const SIHUA = { 化祿: { c: "#1f8a4c", hex: 0x3ddc84, ch: "祿" }, 化權: { c: "#b3261e", hex: 0xff4d4d, ch: "權" },
                  化科: { c: "#1f5fae", hex: 0x4da3ff, ch: "科" }, 化忌: { c: "#5b2a86", hex: 0xb07cff, ch: "忌" } };
  const GOLD = 0xf0c35a;
  const TEX = 2048, MARGIN = 64, CELL = (TEX - MARGIN * 2) / 4;   // 紙張貼圖尺寸
  const SIZE = 10;                                                  // 紙張在 3D 空間的邊長

  const toWorld = (px, py, z = 0.02) => new THREE.Vector3((px / TEX - 0.5) * SIZE, (0.5 - py / TEX) * SIZE, z);

  // ---------- 畫紙（Canvas） ----------
  function drawPaper(c, cal, fonts) {
    const cv = document.createElement("canvas"); cv.width = cv.height = TEX;
    const g = cv.getContext("2d");
    // 紙底：米黃、邊緣稍暗、細微紙紋
    const bg = g.createRadialGradient(TEX / 2, TEX / 2, TEX * 0.2, TEX / 2, TEX / 2, TEX * 0.75);
    bg.addColorStop(0, "#f1e6cb"); bg.addColorStop(1, "#d9c49b");
    g.fillStyle = bg; g.fillRect(0, 0, TEX, TEX);
    for (let i = 0; i < 9000; i++) {
      g.fillStyle = `rgba(90,60,20,${Math.random() * 0.05})`;
      g.fillRect(Math.random() * TEX, Math.random() * TEX, 1 + Math.random() * 3, 1 + Math.random() * 3);
    }
    // 外框（雙線）與宮格線
    const ink = "#2b1a0e";
    g.strokeStyle = ink; g.lineWidth = 6; g.strokeRect(MARGIN - 18, MARGIN - 18, TEX - (MARGIN - 18) * 2, TEX - (MARGIN - 18) * 2);
    g.lineWidth = 3;
    const cellsDrawn = {};
    for (const [b, [cx, cy]] of Object.entries(POS)) {
      g.strokeRect(MARGIN + cx * CELL, MARGIN + cy * CELL, CELL, CELL);
      cellsDrawn[b] = [MARGIN + cx * CELL, MARGIN + cy * CELL];
    }
    g.strokeRect(MARGIN + CELL, MARGIN + CELL, CELL * 2, CELL * 2);

    // 中宮：標題與基本資料
    const mid = TEX / 2;
    g.fillStyle = ink; g.textAlign = "center"; g.textBaseline = "middle";
    g.font = `150px ${fonts.brush}`; g.fillText("紫微命盤", mid, mid - 250);
    g.font = `500 52px ${fonts.serif}`;
    const info = [
      cal.lunar_text ? `農曆　${cal.lunar_text}` : null,
      cal.hour_branch ? `${cal.year_yinyang || ""}${cal.hour_branch ? "　" + cal.hour_branch : ""}` : null,
      `命宮　${c.ming_gong.ganzhi}　　${c.wuxing_ju.name}`,
      `命主　${c.ming_zhu}　　身主　${c.shen_zhu}`,
    ].filter(Boolean);
    info.forEach((t, i) => g.fillText(t, mid, mid - 60 + i * 86));
    // 生年四化圖例
    const ys = mid + 310;
    let x0 = mid - 4 * 105 + 52;
    for (const s of c.year_sihua || []) {
      const m = SIHUA[s.type]; if (!m) continue;
      g.fillStyle = m.c; g.fillRect(x0 - 46, ys - 46, 92, 92);
      g.fillStyle = "#fff8e8"; g.font = `60px ${fonts.brush}`; g.fillText(m.ch, x0, ys + 2);
      g.fillStyle = ink; g.font = `500 38px ${fonts.serif}`; g.fillText(s.star, x0, ys + 90);
      x0 += 210;
    }

    // 十二宮
    const anchors = { palaces: {}, stars: {} };
    for (const p of c.palaces) {
      const [x, y] = cellsDrawn[p.branch];
      const isMing = p.name === "命宮";
      if (isMing) { g.fillStyle = "rgba(179,38,30,.06)"; g.fillRect(x + 2, y + 2, CELL - 4, CELL - 4); }
      // 星曜直書：由右往左，主星→輔星→乙級星
      let colX = x + CELL - 44;
      const groups = [
        { list: p.major_stars || [], size: 54, color: ink, weight: 700, w: 66 },
        { list: p.minor_stars || [], size: 42, color: "#4a3420", weight: 500, w: 52 },
        { list: (p.adjective_stars || []).map((n) => ({ name: n })), size: 32, color: "#7a6448", weight: 500, w: 40 },
      ];
      for (const grp of groups) {
        for (const s of grp.list) {
          const name = typeof s === "string" ? s : s.name;
          if (colX < x + 40) break;   // 格子放不下就不畫（極少見）
          let cy = y + 36;
          g.fillStyle = grp.color; g.font = `${grp.weight} ${grp.size}px ${fonts.serif}`; g.textAlign = "center"; g.textBaseline = "top";
          for (const ch of name) { g.fillText(ch, colX, cy); cy += grp.size * 1.04; }
          const nameMid = (y + 36 + cy) / 2;
          if (s.brightness) {
            g.fillStyle = "#8a6d45"; g.font = `500 ${Math.round(grp.size * 0.5)}px ${fonts.serif}`;
            g.fillText(s.brightness.slice(0, 2), colX, cy + 4); cy += grp.size * 0.62;
          }
          if (s.sihua && SIHUA[s.sihua]) {
            const m = SIHUA[s.sihua], bx = grp.size * 0.78;
            g.fillStyle = m.c; g.fillRect(colX - bx / 2, cy + 8, bx, bx);
            g.fillStyle = "#fff8e8"; g.font = `${Math.round(bx * 0.72)}px ${fonts.brush}`; g.textBaseline = "middle";
            g.fillText(m.ch, colX, cy + 8 + bx / 2 + 2); g.textBaseline = "top";
          }
          (anchors.stars[name] = anchors.stars[name] || []).push({ px: colX, py: nameMid, palace: p.name, sihua: s.sihua || null });
          colX -= grp.w;
        }
      }
      // 格底：大限歲數（左）、宮名（中，命宮用朱紅）、干支（右）
      const by = y + CELL - 30;
      g.textBaseline = "bottom";
      g.fillStyle = isMing ? "#a3261c" : ink; g.textAlign = "center"; g.font = `${isMing ? 74 : 66}px ${fonts.brush}`;
      g.fillText(p.name, x + CELL / 2, by);
      if (p.is_shen_gong) {
        g.fillStyle = "#a3261c"; g.fillRect(x + CELL / 2 + 92, by - 62, 50, 50);
        g.fillStyle = "#fff8e8"; g.font = `40px ${fonts.brush}`; g.textBaseline = "middle"; g.fillText("身", x + CELL / 2 + 117, by - 36);
        g.textBaseline = "bottom";
      }
      g.fillStyle = "#6b5236"; g.font = `500 34px ${fonts.serif}`;
      g.textAlign = "right"; g.fillText(p.ganzhi || p.branch, x + CELL - 22, by - 4);
      if (p.decadal) { g.textAlign = "left"; g.fillText(`${p.decadal.start_age}–${p.decadal.end_age}`, x + 22, by - 4); }
      anchors.palaces[p.name] = { x, y, cx: x + CELL / 2, cy: y + CELL / 2, nameY: by - 34 };
    }
    return { canvas: cv, anchors };
  }

  // 桌面木紋
  function woodTexture() {
    const cv = document.createElement("canvas"); cv.width = 512; cv.height = 512;
    const g = cv.getContext("2d");
    g.fillStyle = "#2a1709"; g.fillRect(0, 0, 512, 512);
    for (let i = 0; i < 140; i++) {
      const y = Math.random() * 512, a = 0.04 + Math.random() * 0.08;
      g.strokeStyle = Math.random() < 0.5 ? `rgba(0,0,0,${a})` : `rgba(120,70,30,${a})`;
      g.lineWidth = 1 + Math.random() * 3;
      g.beginPath(); g.moveTo(0, y);
      for (let x = 0; x <= 512; x += 32) g.lineTo(x, y + Math.sin(x / 60 + i) * 4);
      g.stroke();
    }
    const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(5, 5);
    return t;
  }
  function radialTexture(inner, outer) {
    const cv = document.createElement("canvas"); cv.width = cv.height = 256;
    const g = cv.getContext("2d"), gr = g.createRadialGradient(128, 128, 0, 128, 128, 128);
    gr.addColorStop(0, inner); gr.addColorStop(1, outer);
    g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
    return new THREE.CanvasTexture(cv);
  }
  // 宮格發光框
  function cellGlowTexture() {
    const cv = document.createElement("canvas"); cv.width = cv.height = 256;
    const g = cv.getContext("2d");
    // 只留金框與外光暈，格子內部只淡淡上色，才不會蓋掉格內的字
    g.shadowColor = "rgba(255,190,80,.9)"; g.shadowBlur = 22;
    g.strokeStyle = "rgba(255,205,110,.95)"; g.lineWidth = 7; g.strokeRect(20, 20, 216, 216);
    g.shadowBlur = 0; g.fillStyle = "rgba(255,200,90,.035)"; g.fillRect(24, 24, 208, 208);
    return new THREE.CanvasTexture(cv);
  }
  // 浮起來的金字
  function floatText(text, { font, size = 96, scale = 1 }) {
    const cv = document.createElement("canvas"), g = cv.getContext("2d");
    g.font = `${size}px ${font}`;
    const w = Math.ceil(g.measureText(text).width + 90), h = Math.ceil(size * 1.7);
    cv.width = w; cv.height = h;
    // 深色底牌：淺色紙上的金字才看得清楚
    const r = h * 0.32;
    g.fillStyle = "rgba(24,12,6,.82)";
    g.beginPath(); g.moveTo(r, 8); g.lineTo(w - r, 8); g.quadraticCurveTo(w - 8, 8, w - 8, r); g.lineTo(w - 8, h - r);
    g.quadraticCurveTo(w - 8, h - 8, w - r, h - 8); g.lineTo(r, h - 8); g.quadraticCurveTo(8, h - 8, 8, h - r);
    g.lineTo(8, r); g.quadraticCurveTo(8, 8, r, 8); g.fill();
    g.strokeStyle = "rgba(240,195,90,.7)"; g.lineWidth = 3; g.stroke();
    g.font = `${size}px ${font}`; g.textAlign = "center"; g.textBaseline = "middle";
    g.shadowColor = "rgba(0,0,0,.85)"; g.shadowBlur = 10;
    const gr = g.createLinearGradient(0, h * 0.2, 0, h * 0.8);
    gr.addColorStop(0, "#fff1b8"); gr.addColorStop(0.5, "#f0c35a"); gr.addColorStop(1, "#b9832a");
    g.fillStyle = gr; g.fillText(text, w / 2, h / 2);
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(cv), transparent: true, depthWrite: false }));
    const k = 0.0042 * scale; sp.scale.set(w * k, h * k, 1);
    sp.renderOrder = 20;
    return sp;
  }

  async function create(container, apiChart, opts = {}) {
    const fonts = { brush: opts.brushFont || '"Masa", serif', serif: opts.serifFont || '"Noto Serif TC", serif' };
    await Promise.all([document.fonts.load(`64px ${fonts.brush}`, "命宮紫微"), document.fonts.load(`500 48px ${fonts.serif}`, "七殺廟"),
                       document.fonts.load(`700 48px ${fonts.serif}`, "七殺")]).catch(() => {});
    const c = apiChart.chart, cal = apiChart.calendar || {};
    const W = () => container.clientWidth, H = () => container.clientHeight;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(W(), H());
    container.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(38, W() / H(), 0.1, 200);
    const LOOK = new THREE.Vector3(0, 0, 0), DIR = new THREE.Vector3(0, -0.42, 0.91).normalize();   // 稍微俯視

    // 桌面、燭光、紙張陰影
    const desk = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.MeshBasicMaterial({ map: woodTexture() }));
    desk.position.z = -0.08; scene.add(desk);
    const candle = new THREE.Mesh(new THREE.PlaneGeometry(26, 26), new THREE.MeshBasicMaterial({
      map: radialTexture("rgba(255,170,80,.28)", "rgba(255,170,80,0)"), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
    candle.position.set(0, 1, -0.07); scene.add(candle);
    const vignette = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.MeshBasicMaterial({
      map: radialTexture("rgba(0,0,0,0)", "rgba(0,0,0,.85)"), transparent: true, depthWrite: false }));
    vignette.position.z = -0.075; scene.add(vignette);
    const shadow = new THREE.Mesh(new THREE.PlaneGeometry(SIZE * 1.18, SIZE * 1.18), new THREE.MeshBasicMaterial({
      map: radialTexture("rgba(0,0,0,.75)", "rgba(0,0,0,0)"), transparent: true, depthWrite: false }));
    shadow.position.set(0.25, -0.35, -0.06); scene.add(shadow);

    // 紙
    const { canvas, anchors } = drawPaper(c, cal, fonts);
    const tex = new THREE.CanvasTexture(canvas);
    tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    const paper = new THREE.Mesh(new THREE.BoxGeometry(SIZE, SIZE, 0.05), [
      new THREE.MeshBasicMaterial({ color: 0xcdb689 }), new THREE.MeshBasicMaterial({ color: 0xcdb689 }),
      new THREE.MeshBasicMaterial({ color: 0xcdb689 }), new THREE.MeshBasicMaterial({ color: 0xcdb689 }),
      new THREE.MeshBasicMaterial({ map: tex }), new THREE.MeshBasicMaterial({ color: 0xcdb689 })]);
    paper.position.z = -0.025; scene.add(paper);

    // ---------- 點亮用的物件 ----------
    const fx = new THREE.Group(); scene.add(fx);
    const glowTex = cellGlowTexture(), dotTex = radialTexture("rgba(255,230,160,1)", "rgba(255,190,90,0)");
    const anims = [], pulsing = [];
    const cellSize = (CELL / TEX) * SIZE;

    function addCellGlow(name) {
      const a = anchors.palaces[name]; if (!a) return;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(cellSize * 1.08, cellSize * 1.08), new THREE.MeshBasicMaterial({
        map: glowTex, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
      m.position.copy(toWorld(a.cx, a.cy, 0.012)); m.renderOrder = 5; fx.add(m);
      const label = floatText(name, { font: fonts.brush, size: 110, scale: 1.05 });
      const base = toWorld(a.cx, a.nameY, 0.05);
      label.position.copy(base); fx.add(label);
      anims.push({ kind: "rise", obj: label, from: base.z, to: 0.75, t: 0 });
    }
    function addStar(name) {
      const recs = anchors.stars[name]; if (!recs) return;
      for (const r of recs) {
        const dot = new THREE.Sprite(new THREE.SpriteMaterial({ map: dotTex, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
        dot.position.copy(toWorld(r.px, r.py, 0.05)); dot.scale.setScalar(0.85); dot.renderOrder = 6; fx.add(dot);
        pulsing.push(dot);
        const label = floatText(name, { font: fonts.serif, size: 84, scale: 0.9 });
        const base = toWorld(r.px, r.py, 0.05);
        label.position.copy(base); fx.add(label);
        anims.push({ kind: "rise", obj: label, from: base.z, to: 0.45, t: 0, dx: 0 });
      }
    }
    function tube(points, color, radius = 0.05) {
      const curve = points.length === 2 ? new THREE.LineCurve3(points[0], points[1])
        : new THREE.QuadraticBezierCurve3(points[0], points[1], points[2]);
      const geo = new THREE.TubeGeometry(curve, 48, radius, 8, false);
      // 紙是淺色：用一般混色（像墨線），不用加法發光，不然會變成白線
      const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.92, depthWrite: false }));
      mesh.renderOrder = 10;
      const spark = new THREE.Sprite(new THREE.SpriteMaterial({ map: dotTex, color, transparent: true,
        blending: THREE.AdditiveBlending, depthWrite: false }));
      spark.scale.setScalar(0.7); spark.renderOrder = 11;
      geo.setDrawRange(0, 0); fx.add(mesh, spark);
      anims.push({ kind: "draw", geo, total: geo.index.count, curve, spark, t: 0 });
    }
    function trine() {
      const pts = Object.fromEntries(["命宮", "財帛", "官祿", "遷移"].map((n) => {
        const a = anchors.palaces[n]; return [n, a && toWorld(a.cx, a.cy, 0.09)];
      }));
      if (!pts.命宮) return;
      for (const [a, b] of [["命宮", "財帛"], ["財帛", "官祿"], ["官祿", "命宮"], ["命宮", "遷移"]])
        if (pts[a] && pts[b]) tube([pts[a], pts[b]], 0xb8860b);   // 暗金色墨線
    }
    function sihuaArc(type, starName) {
      const recs = anchors.stars[starName]; if (!recs) return;
      const to = toWorld(recs[0].px, recs[0].py, 0.08), from = toWorld(TEX / 2, TEX / 2 + 310, 0.08);
      const mid = from.clone().lerp(to, 0.5); mid.z = 2.2;
      tube([from, mid, to], parseInt(((SIHUA[type] || {}).c || "#ffffff").slice(1), 16), 0.055);
    }

    function clear() {
      while (fx.children.length) { const o = fx.children.pop(); o.geometry?.dispose(); o.material?.map?.dispose?.(); o.material?.dispose(); }
      anims.length = 0; pulsing.length = 0;
    }
    function highlight(codes = []) {
      clear();
      const starNames = codes.filter((x) => x.startsWith("star:")).map((x) => x.slice(5));
      let floats = 0;
      for (const code of codes) {
        const i = code.indexOf(":"), kind = code.slice(0, i), val = code.slice(i + 1);
        if (kind === "palace") addCellGlow(val);
        else if (kind === "star" && floats < 4) { addStar(val); floats++; }
        else if (kind === "link" && val === "三方四正") trine();
        else if (kind === "sihua") {
          const named = starNames.find((n) => (anchors.stars[n] || []).some((r) => r.sihua === val))
            || starNames.find((n) => anchors.stars[n]);
          const natal = (c.year_sihua || []).find((x) => x.type === val);
          sihuaArc(val, named || (natal && natal.star));
        }
      }
    }

    // ---------- 動畫 ----------
    let raf = 0, last = performance.now(), clock = 0;
    function update(dt) {
      clock += dt;
      for (const a of anims) {
        a.t = Math.min(1, a.t + dt / (a.kind === "draw" ? 1.1 : 0.7));
        const e = 1 - Math.pow(1 - a.t, 3);
        if (a.kind === "rise") { a.obj.position.z = a.from + (a.to - a.from) * e; a.obj.material.opacity = e; }
        else {
          a.geo.setDrawRange(0, Math.floor(a.total * a.t / 6) * 6);
          a.spark.position.copy(a.curve.getPoint(a.t));
          a.spark.material.opacity = a.t < 1 ? 1 : Math.max(0, a.spark.material.opacity - dt * 2);
        }
      }
      const k = 0.85 * (1 + 0.3 * Math.sin(clock * 5));
      for (const d of pulsing) d.scale.setScalar(k);
      // 燭光微微晃動
      candle.material.opacity = 0.9 + 0.1 * Math.sin(clock * 7.3) * Math.sin(clock * 3.1);
    }
    function frame(now) {
      update(Math.min(0.05, (now - last) / 1000)); last = now;
      renderer.render(scene, camera);
      raf = requestAnimationFrame(frame);
    }
    raf = requestAnimationFrame(frame);

    const onResize = () => {
      renderer.setSize(W(), H()); camera.aspect = W() / H(); camera.updateProjectionMatrix();
      // 讓整張紙（半寬約 5.4）左右都放得下；紙放在畫面中間偏上，下方留給字幕
      const tanH = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.aspect;
      const dist = Math.max(15, 5.7 / tanH);
      camera.position.copy(LOOK).addScaledVector(DIR, dist);
      // 直式手機：鏡頭往下看一點，讓紙在畫面偏上，下方留給字幕
      const portrait = camera.aspect < 0.8;
      camera.position.y -= portrait ? 3.2 : 0;
      camera.lookAt(LOOK.x, LOOK.y - (portrait ? 3.2 : 0), LOOK.z);
    };
    window.addEventListener("resize", onResize); onResize();

    return {
      highlight, clear, idle: clear,
      _step(seconds) { const n = Math.ceil(seconds / 0.05); for (let i = 0; i < n; i++) update(0.05); renderer.render(scene, camera); },
      dispose() { cancelAnimationFrame(raf); window.removeEventListener("resize", onResize); clear(); renderer.dispose(); renderer.domElement.remove(); },
    };
  }

  window.ZiweiChart3D = { create };
})();
