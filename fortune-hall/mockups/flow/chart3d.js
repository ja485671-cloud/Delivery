/* 紫微 3D 命盤（three.js r128，全域 THREE）。
 *
 * 用法：
 *   const chart = await ZiweiChart3D.create(containerEl, apiChart, { brushFont, serifFont });
 *   chart.highlight(["palace:命宮", "star:七殺", "link:三方四正", "sihua:化祿", ...]);
 *   chart.clear();  chart.dispose();
 *
 * apiChart：後端 POST /api/chart/ziwei 的回傳（原封不動）。
 * 代號規則見 server/app/reading/highlights.py。
 */
(function () {
  "use strict";

  const BRANCHES = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"];
  const SIHUA_COLOR = { 化祿: 0x3ddc84, 化權: 0xff4d4d, 化科: 0x4da3ff, 化忌: 0x9b59ff };
  const BRIGHT = { 廟: 1.0, 旺: 0.9, 得地: 0.8, 得: 0.8, 利: 0.75, 平: 0.65, 不: 0.55, 不得地: 0.55, 落陷: 0.5, 陷: 0.5 };
  const GOLD = 0xf0c35a;
  const R_IN = 3.0, R_OUT = 6.2;         // 宮位環的內外半徑
  const TILT = -0.78;                    // 盤面往觀眾傾斜

  // 子在正下方（最靠近觀眾），依序順時針；角度用數學座標（0 = 右，逆時針為正）
  const branchAngle = (b) => -Math.PI / 2 - BRANCHES.indexOf(b) * (Math.PI / 6);

  // ---------- 文字貼圖 ----------
  function textSprite(lines, { font, size = 64, color = "#f3e6c4", gold = false, pad = 12, scale = 1 }) {
    const cv = document.createElement("canvas");
    const ctx = cv.getContext("2d");
    ctx.font = `${size}px ${font}`;
    const widths = lines.map((l) => ctx.measureText(l.text).width * (l.k || 1));
    const w = Math.ceil(Math.max(...widths) + pad * 2);
    const h = Math.ceil(lines.reduce((s, l) => s + size * (l.k || 1) * 1.25, 0) + pad * 2);
    cv.width = w; cv.height = h;
    let y = pad;
    for (const l of lines) {
      const k = l.k || 1;
      ctx.font = `${size * k}px ${l.font || font}`;
      ctx.textBaseline = "top"; ctx.textAlign = "center";
      if (gold && !l.color) {
        const g = ctx.createLinearGradient(0, y, 0, y + size * k);
        g.addColorStop(0, "#fff1b8"); g.addColorStop(0.5, "#f0c35a"); g.addColorStop(1, "#b9832a");
        ctx.fillStyle = g;
      } else ctx.fillStyle = l.color || color;
      ctx.shadowColor = "rgba(0,0,0,.9)"; ctx.shadowBlur = 8;
      ctx.fillText(l.text, w / 2, y);
      y += size * k * 1.25;
    }
    const tex = new THREE.CanvasTexture(cv);
    tex.anisotropy = 4;
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false }));
    const unit = 0.0105 * scale;
    sp.scale.set(w * unit, h * unit, 1);
    return sp;
  }

  // 柔光圓點（星星）
  let glowTex = null;
  function glowTexture() {
    if (glowTex) return glowTex;
    const cv = document.createElement("canvas"); cv.width = cv.height = 128;
    const ctx = cv.getContext("2d");
    const g = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
    g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(0.18, "rgba(255,240,200,.95)");
    g.addColorStop(0.45, "rgba(255,200,120,.35)"); g.addColorStop(1, "rgba(255,180,90,0)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, 128, 128);
    return (glowTex = new THREE.CanvasTexture(cv));
  }
  let ringTex = null;
  function ringTexture() {
    if (ringTex) return ringTex;
    const cv = document.createElement("canvas"); cv.width = cv.height = 128;
    const ctx = cv.getContext("2d");
    ctx.strokeStyle = "white"; ctx.lineWidth = 7; ctx.shadowColor = "white"; ctx.shadowBlur = 10;
    ctx.beginPath(); ctx.arc(64, 64, 44, 0, Math.PI * 2); ctx.stroke();
    return (ringTex = new THREE.CanvasTexture(cv));
  }

  async function create(container, apiChart, opts = {}) {
    const brush = opts.brushFont || '"Masa", serif';
    const serif = opts.serifFont || '"Noto Serif TC", serif';
    await Promise.all([document.fonts.load(`48px ${brush}`, "命宮紫微"), document.fonts.load(`48px ${serif}`, "命宮紫微")]).catch(() => {});

    const c = apiChart.chart;
    const W = () => container.clientWidth, H = () => container.clientHeight;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(W(), H());
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, W() / H(), 0.1, 200);
    camera.position.set(0, 0, 19);

    // 背景星塵
    {
      const n = 900, pos = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) {
        // 都放在盤面後方，避免太靠近鏡頭變成大方塊
        pos.set([(Math.random() - 0.5) * 120, (Math.random() - 0.5) * 160, -15 - Math.random() * 45], i * 3);
      }
      const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
      scene.add(new THREE.Points(g, new THREE.PointsMaterial({ color: 0xbfc8ff, size: 0.09, transparent: true, opacity: 0.7 })));
    }

    const tilt = new THREE.Group(); tilt.rotation.x = TILT; scene.add(tilt);
    const disc = new THREE.Group(); tilt.add(disc);        // 整個盤面（會旋轉）

    // 中央：標題與基本資料（永遠面向觀眾，不跟著盤轉）
    const center = textSprite([
      { text: "紫微命盤", k: 1 },
      { text: `命宮 ${c.ming_gong.ganzhi}　${c.wuxing_ju.name}`, k: 0.42, font: serif, color: "#d9c08a" },
      { text: `命主 ${c.ming_zhu}　身主 ${c.shen_zhu}`, k: 0.42, font: serif, color: "#d9c08a" },
    ], { font: brush, size: 84, gold: true, scale: 0.85 });
    center.position.set(0, 0, 0.4); tilt.add(center);
    // 繪製順序：底盤（-2）→ 宮位扇形（-1）→ 星與文字（0）→ 連線（10）
    const hub = new THREE.Mesh(new THREE.CircleGeometry(R_IN - 0.15, 64),
      new THREE.MeshBasicMaterial({ color: 0x0b0716, transparent: true, opacity: 0.75, depthWrite: false }));
    hub.renderOrder = -2;
    disc.add(hub);
    const hubRing = new THREE.Mesh(new THREE.RingGeometry(R_IN - 0.18, R_IN - 0.1, 96),
      new THREE.MeshBasicMaterial({ color: GOLD, transparent: true, opacity: 0.5, side: THREE.DoubleSide }));
    disc.add(hubRing);

    // ---------- 十二宮 ----------
    const palaces = {};    // 宮名 → {sector, edge, label, angle, center, stars:[]}
    const stars = {};      // 星名 → [{glow, halo, label, base}]
    const gap = 0.012;
    for (const p of c.palaces) {
      const a = branchAngle(p.branch);
      const a0 = a - Math.PI / 12 + gap, len = Math.PI / 6 - gap * 2;
      const sector = new THREE.Mesh(new THREE.RingGeometry(R_IN, R_OUT, 24, 1, a0, len),
        new THREE.MeshBasicMaterial({ color: 0x1a1030, transparent: true, opacity: 0.62, side: THREE.DoubleSide, depthWrite: false }));
      const edge = new THREE.LineSegments(new THREE.EdgesGeometry(sector.geometry),
        new THREE.LineBasicMaterial({ color: GOLD, transparent: true, opacity: 0.38 }));
      sector.renderOrder = -1; edge.renderOrder = -1;
      disc.add(sector, edge);

      const lr = R_OUT + 0.62;
      const isMing = p.name === "命宮", isShen = !!p.is_shen_gong;
      const label = textSprite([
        { text: p.name, k: 1 },
        { text: p.branch + (isShen ? "　身" : ""), k: 0.5, font: serif, color: "#c8b48a" },
      ], { font: brush, size: 64, gold: true, scale: isMing ? 1.08 : 0.9 });
      label.position.set(Math.cos(a) * lr, Math.sin(a) * lr, 0.25);
      disc.add(label);

      const info = { sector, edge, label, angle: a, stars: [],
        center: new THREE.Vector3(Math.cos(a) * (R_IN + R_OUT) / 2, Math.sin(a) * (R_IN + R_OUT) / 2, 0.15),
        baseLabel: label.scale.clone() };
      palaces[p.name] = info;

      // 星：主星外圈、輔星中圈、乙級星內圈，沿著扇形的弧排開
      const rows = [
        { list: p.major_stars || [], r: 5.45, size: 1.0, font: 46 },
        { list: p.minor_stars || [], r: 4.45, size: 0.55, font: 34 },
        { list: (p.adjective_stars || []).map((n) => ({ name: n })), r: 3.55, size: 0.32, font: 28 },
      ];
      for (const row of rows) {
        const n = row.list.length;
        row.list.forEach((s, i) => {
          const name = typeof s === "string" ? s : s.name;
          const t = n === 1 ? 0.5 : (i + 0.5) / n;
          const sa = a0 + len * (1 - t);               // 由右到左排
          const pos = new THREE.Vector3(Math.cos(sa) * row.r, Math.sin(sa) * row.r, 0.35);
          const k = row.size * (BRIGHT[s.brightness] || 0.75);
          const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTexture(), color: 0xffe2a8,
            transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
          glow.scale.setScalar(0.9 * k + 0.25); glow.position.copy(pos);
          disc.add(glow);
          let halo = null;
          if (s.sihua && SIHUA_COLOR[s.sihua]) {
            halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: ringTexture(), color: SIHUA_COLOR[s.sihua],
              transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
            halo.scale.setScalar(1.25 * k + 0.5); halo.position.copy(pos); disc.add(halo);
          }
          const tag = [{ text: name, k: 1 }];
          if (s.brightness) tag.push({ text: s.brightness, k: 0.55, color: "#a89878", font: serif });
          if (s.sihua) tag.push({ text: s.sihua, k: 0.6, color: "#" + SIHUA_COLOR[s.sihua].toString(16).padStart(6, "0"), font: serif });
          const label = textSprite(tag, { font: serif, size: row.font, color: row.size > 0.9 ? "#fff3d6" : "#d8ccb4", scale: 0.9 });
          label.position.set(pos.x, pos.y - (0.42 * k + 0.35), 0.4);
          // 乙級星平常只顯示光點，講到它時才浮出名字，避免擠在一起
          const quiet = row.size < 0.4;
          label.visible = !quiet;
          disc.add(label);
          const rec = { glow, halo, label, pos, baseGlow: glow.scale.x, palace: p.name, quiet };
          (stars[name] = stars[name] || []).push(rec);
          info.stars.push(rec);
        });
      }
    }

    // ---------- 連線 ----------
    const linkGroup = new THREE.Group(); disc.add(linkGroup);
    const anims = [];   // 正在畫出的線
    function tube(points, color, radius = 0.045) {
      const curve = points.length === 2 ? new THREE.LineCurve3(points[0], points[1])
        : new THREE.QuadraticBezierCurve3(points[0], points[1], points[2]);
      const geo = new THREE.TubeGeometry(curve, 48, radius, 8, false);
      const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.95,
        blending: THREE.AdditiveBlending, depthWrite: false }));
      const total = geo.index.count;
      geo.setDrawRange(0, 0);
      const spark = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTexture(), color, transparent: true,
        blending: THREE.AdditiveBlending, depthWrite: false }));
      spark.scale.setScalar(0.9);
      mesh.renderOrder = 10; spark.renderOrder = 11;
      linkGroup.add(mesh, spark);
      anims.push({ geo, total, curve, spark, t: 0 });
    }
    function trine() {
      const names = ["命宮", "財帛", "官祿", "遷移"];
      const pt = Object.fromEntries(names.map((n) => [n, palaces[n] && palaces[n].center.clone().setZ(0.5)]));
      if (!pt.命宮) return;
      const pairs = [["命宮", "財帛"], ["財帛", "官祿"], ["官祿", "命宮"], ["命宮", "遷移"]];
      for (const [a, b] of pairs) if (pt[a] && pt[b]) tube([pt[a], pt[b]], GOLD);
    }
    function sihuaArc(type, starName) {
      const recs = stars[starName];
      if (!recs) return;
      const to = recs[0].pos.clone().setZ(0.45);
      const from = new THREE.Vector3(0, 0, 0.6);
      const mid = from.clone().lerp(to, 0.5).setZ(2.6);
      tube([from, mid, to], SIHUA_COLOR[type] || 0xffffff, 0.05);
    }

    // ---------- 點亮 ----------
    let targetRot = 0, spinIdle = true;
    const lit = new Set(), pulsing = new Set();
    function clear() {
      for (const p of Object.values(palaces)) { p.sector.material.color.set(0x1a1030); p.sector.material.opacity = 0.62;
        p.edge.material.opacity = 0.38; p.label.scale.copy(p.baseLabel); }
      for (const recs of Object.values(stars)) for (const s of recs) { s.glow.scale.setScalar(s.baseGlow); if (s.quiet) s.label.visible = false; }
      lit.clear(); pulsing.clear();
      while (linkGroup.children.length) { const o = linkGroup.children.pop(); o.geometry?.dispose(); o.material?.dispose(); }
      anims.length = 0;
    }
    function highlight(codes = []) {
      clear();
      const starNames = codes.filter((x) => x.startsWith("star:")).map((x) => x.slice(5));
      let first = null;
      for (const code of codes) {
        const [kind, val] = code.split(":");
        if (kind === "palace" && palaces[val]) {
          const p = palaces[val]; first = first || p;
          p.sector.material.color.set(0x6b4a12); p.sector.material.opacity = 0.85; p.edge.material.opacity = 1;
          p.label.scale.copy(p.baseLabel).multiplyScalar(1.22); lit.add(val);
        } else if (kind === "star" && stars[val]) {
          for (const s of stars[val]) { pulsing.add(s); s.label.visible = true; if (!first) first = palaces[s.palace]; }
        } else if (kind === "link" && val === "三方四正") {
          trine();
        } else if (kind === "sihua") {
          // 有一起點名的星就連那顆；否則連本命四化的那顆星
          const named = starNames.find((n) => (stars[n] || []).length);
          const natal = (c.year_sihua || []).find((x) => x.type === val);
          sihuaArc(val, named || (natal && natal.star));
        }
      }
      if (first) { spinIdle = false; targetRot = -Math.PI / 2 - first.angle; }   // 轉到正前方（最靠近觀眾）
    }

    // ---------- 動畫 ----------
    let raf = 0, last = performance.now();
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    function frame(now) {
      update(Math.min(0.05, (now - last) / 1000), now); last = now;
      renderer.render(scene, camera);
      raf = requestAnimationFrame(frame);
    }
    function update(dt, now) {
      if (spinIdle && !reduce) targetRot += dt * 0.08;
      // 走最短的角度轉過去
      let d = targetRot - disc.rotation.z;
      d = Math.atan2(Math.sin(d), Math.cos(d));
      disc.rotation.z += d * Math.min(1, dt * 2.2);
      const pulse = 1 + 0.35 * (0.5 + 0.5 * Math.sin(now / 220));
      for (const s of pulsing) s.glow.scale.setScalar(s.baseGlow * 1.6 * pulse);
      for (const a of anims) {
        a.t = Math.min(1, a.t + dt / 1.1);
        a.geo.setDrawRange(0, Math.floor(a.total * a.t / 6) * 6);
        a.spark.position.copy(a.curve.getPoint(a.t));
        a.spark.material.opacity = a.t < 1 ? 1 : Math.max(0, a.spark.material.opacity - dt * 2);
      }
    }
    raf = requestAnimationFrame(frame);

    const onResize = () => { renderer.setSize(W(), H()); camera.aspect = W() / H(); camera.updateProjectionMatrix();
      // 依螢幕寬度算鏡頭距離：讓整個盤面（含外圈宮名，半寬約 7.4）左右都放得下
      const halfW = 7.4, tanH = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.aspect;
      camera.position.z = Math.max(16, halfW / tanH); };
    window.addEventListener("resize", onResize); onResize();

    return {
      // 測試用：背景分頁不會跑動畫時，手動快轉 seconds 秒再畫一張
      _step(seconds) { const n = Math.ceil(seconds / 0.05); for (let i = 0; i < n; i++) update(0.05, performance.now() + i * 50);
        renderer.render(scene, camera); },
      highlight, clear,
      idle() { clear(); spinIdle = true; },
      dispose() { cancelAnimationFrame(raf); window.removeEventListener("resize", onResize); renderer.dispose();
        renderer.domElement.remove(); },
    };
  }

  window.ZiweiChart3D = { create };
})();
