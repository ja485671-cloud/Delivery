// 命理館主流程：入口 → 大廳 → 老師房間（問資料 → 推算 → 盤面＋語音解盤 → 報告）
// 素材位置：後端把 content/ 的圖片影片聲音放在 /assets；發佈的示範頁也把素材放在同資料夾的 assets/
(function () {
  const BASE = "assets/";
  const A = (p) => BASE + p;
  const $ = (id) => document.getElementById(id);
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const API = "";                                    // 和網頁同一個網址；連不到就用示範資料

  // ---------------------------------------------------------------- 老師
  const HOURS = [["子時 23–01", "00:30"], ["丑時 01–03", "02:00"], ["寅時 03–05", "04:00"], ["卯時 05–07", "06:00"],
                 ["辰時 07–09", "08:00"], ["巳時 09–11", "10:00"], ["午時 11–13", "12:00"], ["未時 13–15", "14:00"],
                 ["申時 15–17", "16:00"], ["酉時 17–19", "18:00"], ["戌時 19–21", "20:00"], ["亥時 21–23", "22:00"]];
  const UNKNOWN_HOUR = "不知道";
  const hourOf = (label) => (HOURS.find((h) => h[0] === label) || [])[1] || null;

  const TEACHERS = [
    { id: "ziwei", name: "天璣老人", short: "天璣", subject: "紫微斗數", place: "觀星閣", seal: "紫", color: "#4B2E83", left: 10.7, top: 34.6,
      intro: "觀星七十載，一張命盤，看盡你一生起落。", tags: ["一生格局", "十年大運", "流年吉凶"], need: "姓名、性別、生日、出生時辰",
      greet: ["你來了。老夫等你……有一陣子了。", "報上你的名字，還有你來到這世上的那一刻。"],
      thinking: ["嗯……星，不會說謊。", "莫急，讓老夫再看一眼。", "天上的星，正一顆一顆歸位……", "你這張盤……有幾處，很有意思。"],
      working: "老夫正在推算你的命盤", looking: "老夫正在看：", fail: "老夫今日……有些看不清。請稍後再來。",
      badInput: "嗯……這個生辰，老夫排不出來：" },
    { id: "bazi", name: "沈墨蘭先生", short: "墨蘭", subject: "八字", place: "墨蘭書齋", seal: "墨", color: "#2F5D50", left: 30.0, top: 38.6,
      intro: "一筆一畫，寫下你命中的五行；命是棋盤，運看你怎麼下。", tags: ["五行喜忌", "性格天賦", "大運流年"], need: "姓名、性別、生日、出生地",
      zoom: [0.1, 0.27, 0.4],
      greet: ["請坐。茶剛泡好。", "把你的生辰告訴我，我替你把這一生的五行，寫在紙上。"],
      thinking: ["我先把四柱寫下來。", "嗯……這個日主，有意思。", "讓我看看你的大運怎麼走。", "第一，先看月令……"],
      working: "沈先生正在寫你的四柱", looking: "沈先生正在看：", fail: "抱歉，今天筆有些不順。請稍後再來。",
      badInput: "這個生辰我排不出來：" },
    { id: "qimen", name: "司南先生", short: "司南", subject: "奇門遁甲", place: "九宮軍帳", seal: "奇", color: "#8A6A1F", left: 49.3, top: 39.4,
      intro: "不問生辰，只問此刻。替你看清局勢、算準出手的時機。", tags: ["抉擇", "時機", "方位"], need: "一個具體的問題、所在城市",
      greet: ["奇門不問你生在何時，只問你此刻心中何事。", "說吧，你要我替你破哪一局？"],
      thinking: ["你開口的這一刻，就是局。", "八門歸位……九星就位。", "有意思，值符落在這裡。", "天時、地利、人和……"],
      working: "司南正在起局", looking: "司南正在看：", fail: "此刻局勢不明，晚點再來。", badInput: "這局起不了：" },
    { id: "tarot", name: "露娜 Luna", short: "露娜", subject: "塔羅", place: "月影帳篷", seal: "塔", color: "#3A3F8F", left: 69.3, top: 38.6,
      intro: "不需要生辰，只要一個問題和一顆誠實的心。牌，會告訴你答案。", tags: ["感情", "抉擇", "當下指引"], need: "一個問題，不用生辰",
      zoom: [0.493, 0.27, 0.4],
      greet: ["歡迎來到月影帳篷，親愛的。", "你不需要告訴我你的生辰……只要帶著你的問題，和一顆誠實的心。"],
      thinking: ["Shh……牌在說話。", "嗯……這張牌，很有意思。", "讓牌告訴我們……", "別急，親愛的。"],
      working: "露娜正在讀牌", looking: "露娜正在看：", fail: "牌今天有點害羞……晚點再來好嗎？", badInput: "這次的牌沒抽成：" },
    { id: "yinyuan", name: "紅線婆婆", short: "婆婆", subject: "姻緣合盤", place: "月老庭院", seal: "緣", color: "#B23A3A", left: 88.4, top: 34.6,
      intro: "哎唷～紅線早就綁好了啦！來，婆婆幫你看看你們合不合。", tags: ["合盤配對", "正緣桃花", "婚期"], need: "兩人的生日（單身也可以）",
      zoom: [0.6, 0.27, 0.4],
      greet: ["來來來，坐坐坐！", "哎唷，一看就是為了感情來的厚？跟婆婆說，你是跟誰？還是……還在等那個人？"],
      thinking: ["等一下喔，婆婆把紅線拉出來……", "哎唷，這條線有點纏，婆婆解一下。", "緣分啦……", "婆婆再看一眼喔。"],
      working: "婆婆正在拉紅線", looking: "婆婆正在看：", fail: "哎唷，婆婆今天眼睛有點花，晚點再來喔。", badInput: "這個生日婆婆排不出來：" },
  ];
  const byId = Object.fromEntries(TEACHERS.map((t) => [t.id, t]));
  const TV = (t, name) => `teachers/${t.id}/videos/${name}.mp4`;

  // ---------------------------------------------------------------- 聲音（Web Audio：循環無接縫、手機也能調音量）
  const Sound = {
    ctx: null, on: false, buffers: {}, loops: {},
    async start() {
      if (!this.ctx) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        this.ctx = new AC(); this.master = this.ctx.createGain(); this.master.connect(this.ctx.destination);
      }
      if (this.ctx.state === "suspended") await this.ctx.resume().catch(() => {});
      this.on = true; this.master.gain.value = 1; updateSoundBtn();
    },
    mute(m) {
      this.on = !m;
      if (this.ctx) this.master.gain.setTargetAtTime(m ? 0 : 1, this.ctx.currentTime, 0.15);
      for (const v of vids) if (v.dataset.sound) v.muted = m;
      updateSoundBtn();
    },
    async load(path) {
      if (!this.ctx) return null;
      if (!this.buffers[path]) this.buffers[path] = fetch(A(path)).then((r) => r.arrayBuffer())
        .then((b) => new Promise((ok, no) => this.ctx.decodeAudioData(b, ok, no))).catch(() => null);
      return this.buffers[path];
    },
    async sfx(name, vol = 0.7) {
      if (!this.on) return;
      const buf = await this.load(`scenes/audio/${name}.mp3`); if (!buf) return;
      const s = this.ctx.createBufferSource(), g = this.ctx.createGain();
      s.buffer = buf; g.gain.value = vol; s.connect(g).connect(this.master); s.start();
    },
    // 循環聲：每個頻道（channel）同時只有一個聲音，換聲音時交叉淡化
    async loop(channel, path, vol = 0.5, fade = 1.5) {
      if (!this.ctx) return;
      const old = this.loops[channel];
      if (old && old.path === path) { this.level(channel, vol, fade); return; }
      if (old) this.stop(channel, fade);
      if (!path) return;
      const me = { path, gain: this.ctx.createGain() }; this.loops[channel] = me;
      const buf = await this.load(path); if (!buf || this.loops[channel] !== me) return;
      const s = this.ctx.createBufferSource(); s.buffer = buf; s.loop = true;
      me.gain.gain.value = 0; s.connect(me.gain).connect(this.master); s.start(); me.src = s;
      me.gain.gain.setTargetAtTime(vol, this.ctx.currentTime, fade / 3);
    },
    level(channel, vol, fade = 1) {
      const l = this.loops[channel]; if (l && this.ctx) l.gain.gain.setTargetAtTime(vol, this.ctx.currentTime, fade / 3);
    },
    stop(channel, fade = 1.5) {
      const l = this.loops[channel]; if (!l) return;
      delete this.loops[channel];
      if (!this.ctx) return;
      l.gain.gain.setTargetAtTime(0, this.ctx.currentTime, fade / 3);
      setTimeout(() => { try { l.src && l.src.stop(); } catch {} }, fade * 1000 + 600);
    },
  };
  function updateSoundBtn() {
    const b = $("btn-sound");
    b.classList.toggle("off", !Sound.on);
    b.setAttribute("aria-label", Sound.on ? "關閉聲音" : "開啟聲音");
    b.querySelector("span").textContent = Sound.on ? "聲音開" : "開啟聲音";
  }
  $("btn-sound").onclick = async () => {
    if (!Sound.ctx || !Sound.on) {
      await Sound.start(); Sound.mute(false);
      if (!$("L-entrance").hidden) Sound.loop("amb", "scenes/audio/amb_entrance.mp3", 0.6);
    } else Sound.mute(true);
  };

  // ---------------------------------------------------------------- 影片
  const vids = [$("vA"), $("vB")];
  let cur = 0, token = 0;
  // 在「另一個」video 元素載入並播放，準備好才淡入，避免黑畫面。sound=true：影片本身有聲音（推門、開場白…）
  // 正在播的非循環影片可以按「跳過」
  let skipVideo = null;
  function setSkip(fn) { skipVideo = fn; $("btn-skip").hidden = !fn; }
  $("btn-skip").onclick = () => skipVideo && skipVideo();
  function play(src, { loop = false, sound = false, onStart, skippable = true } = {}) {
    const my = ++token;
    setSkip(null);
    const next = vids[1 - cur], prev = vids[cur];
    next.loop = loop; next.muted = !(sound && Sound.on); next.dataset.sound = sound ? "1" : ""; next.src = A(src);
    return new Promise((resolve) => {
      const go = async () => {
        next.removeEventListener("canplay", go);
        if (my !== token) return;
        try { await next.play(); } catch (e) {
          // 有聲影片被瀏覽器擋下：顯示「點一下繼續」
          $("tap").hidden = false;
          await new Promise((r) => ($("btn-tap").onclick = () => { $("tap").hidden = true; r(); }));
          await Sound.start(); await next.play().catch(() => {});
        }
        next.classList.add("on"); prev.classList.remove("on"); $("still").classList.remove("on");
        setTimeout(() => { if (my === token) { prev.pause(); prev.style.transition = prev.style.transform = ""; } }, 400);
        cur = 1 - cur;
        onStart && onStart(next);
        if (loop) return resolve();
        const end = () => { if (my === token) { setSkip(null); resolve(); } };
        next.onended = end;
        if (skippable) setSkip(() => { next.pause(); end(); });
      };
      next.addEventListener("canplay", go);
      next.onerror = () => { if (my === token) resolve(); };   // 影片載不到就跳過，流程不要卡住
      next.load();
    });
  }
  function preload(src) { const v = document.createElement("video"); v.preload = "auto"; v.muted = true; v.src = A(src); }
  // 大廳畫面推近到某扇門（zoom = [左, 上, 寬]，是那扇門特寫在大廳圖裡的範圍，比例 0–1）
  // 走進房間的影片就是從這個特寫開始，推近之後接上影片看起來是連續的
  async function zoomTo([x0, y0, f]) {
    const v = vids[cur];
    v.style.transformOrigin = `${(x0 / (1 - f)) * 100}% ${(y0 / (1 - f)) * 100}%`;
    v.style.transition = "transform 1.2s cubic-bezier(.45,0,.2,1)";
    v.getBoundingClientRect();                          // 先讓瀏覽器套用起點，下一行的變化才會有轉場
    v.style.transform = `scale(${1 / f})`;
    await wait(1250);
  }
  function show(layerId) { for (const id of ["L-entrance", "L-lobby", "L-room"]) $(id).hidden = id !== layerId; }
  const backdrop = (img) => { $("backdrop").style.backgroundImage = img ? `url("${A(img)}")` : "none"; };

  // ---------------------------------------------------------------- 入口
  $("still").src = A("scenes/entrance_closed.jpg");
  backdrop("scenes/entrance_closed.jpg");
  preload("scenes/videos/enter_hall.mp4");
  $("btn-start").onclick = async () => {
    await Sound.start();
    Sound.stop("amb", 2.5);
    show(null);
    await play("scenes/videos/enter_hall.mp4", { sound: true });   // 腳步、推門聲在影片裡
    toLobby();
  };

  // ---------------------------------------------------------------- 大廳
  const lobby = $("L-lobby");
  for (const t of TEACHERS) {
    const b = document.createElement("button");
    b.className = "plaque"; b.style.left = t.left + "%"; b.style.top = t.top + "%";
    b.innerHTML = `<span class="gold">${t.subject}</span>`; b.dataset.id = t.id;
    b.setAttribute("aria-label", `${t.subject}・${t.name}`);
    b.onclick = () => openCard(t, b);
    lobby.insertBefore(b, $("hint"));
  }
  async function toLobby() {
    show("L-lobby"); backdrop("scenes/lobby_portrait.jpg");
    Sound.stop("room"); Sound.loop("amb", "scenes/audio/amb_lobby.mp3", 0.55);
    Sound.loop("music", "scenes/audio/music_lobby.mp3", 0.38, 3);
    play("scenes/videos/lobby_loop.mp4", { loop: true });
    const ps = [...lobby.querySelectorAll(".plaque")];
    ps.forEach((p) => p.classList.remove("show", "sel"));
    $("card").classList.remove("show"); $("hint").classList.remove("show");
    await wait(700);                                  // 先讓畫面站穩
    for (const p of ps) { p.classList.add("show"); Sound.sfx("sfx_plaque", 0.35); await wait(260); }   // 牌匾由左到右浮現
    await wait(500); $("hint").classList.add("show");
  }
  let teacher = null;
  function openCard(t, el) {
    teacher = t; Sound.sfx("sfx_select", 0.6);
    preload(TV(t, "enter"));
    lobby.querySelectorAll(".plaque").forEach((p) => p.classList.toggle("sel", p === el));
    $("hint").classList.remove("show");
    const c = $("card"); c.style.setProperty("--theme", t.color);
    $("c-eyebrow").textContent = `${t.subject}　·　${t.place}`;
    $("c-name").textContent = t.name; $("c-seal").textContent = t.seal;
    $("c-intro").textContent = t.intro; $("c-need").textContent = t.need;
    $("c-tags").innerHTML = t.tags.map((x) => `<span>${x}</span>`).join("");
    c.classList.add("show");
  }
  $("card-close").onclick = () => { $("card").classList.remove("show");
    lobby.querySelectorAll(".plaque").forEach((p) => p.classList.remove("sel")); $("hint").classList.add("show"); };
  $("btn-enter").onclick = () => { Sound.sfx("sfx_enter", 0.55); toRoom(teacher); };

  // ---------------------------------------------------------------- 後端
  async function api(path, body) {
    const r = await fetch(API + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(errText(data, r.status));
    return data;
  }
  const errText = (d, status) => d.error || (typeof d.detail === "string" ? d.detail : d.detail?.[0]?.msg) || `伺服器回應 ${status}`;
  let apiOK = null;
  async function hasApi() {
    if (apiOK !== null) return apiOK;
    try { const r = await fetch(API + "/api/health", { signal: AbortSignal.timeout(2500) });
          apiOK = r.ok && !!(await r.json().catch(() => ({}))).ok; }
    catch { apiOK = false; }
    return apiOK;
  }

  // ---------------------------------------------------------------- 房間
  const sub = $("sub");
  const say = (text) => { sub.textContent = text; sub.classList.add("show"); };
  const unsay = () => sub.classList.remove("show");
  let session = null;   // {teacher, profile, chart, answers, reading, demo}
  let nav = 0;          // 每次離開房間就加一；進行中的流程發現號碼變了就停下
  const left = (me) => me !== nav;

  // 開場白字幕：依每句字數，平均分配在影片長度裡（句與句之間停約 0.6 秒）
  function subtitles(video, lines) {
    const start = () => {
      const d = video.duration || 8, pause = 0.6, chars = lines.reduce((s, l) => s + l.length, 0);
      const per = Math.max(0.12, (d - 0.4 - pause * (lines.length - 1)) / chars);
      let t = 0.2; const my = token;
      lines.forEach((l) => { const at = t; setTimeout(() => { if (my === token) say(l); }, at * 1000); t += l.length * per + pause; });
    };
    if (video.readyState >= 1) start(); else video.addEventListener("loadedmetadata", start, { once: true });
  }

  async function toRoom(t) {
    const me = ++nav;
    teacher = t; session = { teacher: t };
    $("btn-lobby").hidden = false;
    const fromLobby = !$("L-lobby").hidden && vids[cur].classList.contains("on");
    show("L-room"); backdrop(`teachers/${t.id}/images/scene.jpg`);
    $("chat").style.setProperty("--theme", t.color); $("report").style.setProperty("--theme", t.color);
    $("chat").classList.remove("show"); $("log").innerHTML = ""; $("answer").innerHTML = ""; status("");
    hasApi();
    Sound.stop("music", 2); Sound.stop("amb", 2);
    preload(TV(t, "greeting"));
    if (t.zoom && fromLobby) await zoomTo(t.zoom);
    await play(TV(t, "enter"), { sound: true });
    if (left(me)) return;
    Sound.loop("room", `teachers/${t.id}/audio/ambience.mp3`, 0.4, 2);
    const p = play(TV(t, "greeting"), { sound: true, onStart: (v) => subtitles(v, t.greet) });
    preload(TV(t, "listening"));
    await p; unsay();
    if (left(me)) return;
    collect();
  }

  // ---------- 對話式收資料 ----------
  function addMsg(who, html) {
    const d = document.createElement("div"); d.className = "msg " + who;
    d.innerHTML = who === "t" ? `<b>${teacher.short}</b>${html}` : escapeHtml(html);
    $("log").appendChild(d); $("log").scrollTop = 1e6;
  }
  function escapeHtml(s) { return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }
  // q: {type: text|textarea|choice|select|date, options, ph, value, optional, skip}
  function askOne(q) {
    const box = $("answer"); box.innerHTML = "";
    return new Promise((resolve) => {
      const done = (v) => { if (v || q.optional) { unlockAudio(); box.innerHTML = ""; resolve(v); } };
      if (q.type === "choice") {
        for (const o of q.options) { const b = document.createElement("button"); b.className = "opt"; b.textContent = o; b.onclick = () => done(o); box.appendChild(b); }
        return;
      }
      let input;
      if (q.type === "select") {
        input = document.createElement("select");
        input.innerHTML = q.options.map((o) => `<option>${o}</option>`).join("");
        if (q.value) input.value = q.value;
      } else if (q.type === "textarea") {
        input = document.createElement("textarea"); input.rows = 2; input.maxLength = 200;
      } else {
        input = document.createElement("input"); input.type = q.type === "date" ? "date" : "text";
        if (q.type === "date") { input.value = q.value || "1990-06-15"; input.max = new Date().toISOString().slice(0, 10); input.min = "1900-01-01"; }
        else if (q.value) input.value = q.value;
        input.maxLength = 40;
      }
      if (q.ph) input.placeholder = q.ph;
      const send = document.createElement("button"); send.className = "send"; send.textContent = "回答";
      send.onclick = () => done(input.value.trim());
      input.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); done(input.value.trim()); } };
      box.append(input, send);
      if (q.optional) { const s = document.createElement("button"); s.className = "opt"; s.textContent = q.skip || "略過"; s.onclick = () => { unlockAudio(); box.innerHTML = ""; resolve(""); }; box.append(s); }
      input.focus({ preventScroll: true });
    });
  }
  async function ask(text, q, ans) {
    addMsg("t", text.replace("{name}", escapeHtml(ans.name || "")));
    const v = await askOne(q);
    addMsg("u", v || q.skip || "略過");
    return v;
  }
  const hourQ = (allowUnknown) => ({ type: "select", options: allowUnknown ? [...HOURS.map((h) => h[0]), UNKNOWN_HOUR] : HOURS.map((h) => h[0]), value: "辰時 07–09" });

  // 每位老師要問的事 → {profile（給 AI）, chartReq: [路徑, 內容], answers}
  const FLOWS = {
    async ziwei(a) {
      a.name = await ask("先告訴老夫，該怎麼稱呼你？", { type: "text", ph: "例如：小明" }, a);
      const g = await ask("{name}……是乾造，還是坤造？", { type: "choice", options: ["乾造（男）", "坤造（女）"] }, a);
      const d = await ask("你是哪一年、哪一月、哪一日生的？（國曆）", { type: "date" }, a);
      const h = await ask("是什麼時辰落地的？越準越好。", hourQ(false), a);
      const gender = g.includes("男") ? "男" : "女", time = hourOf(h);
      return { profile: { name: a.name, gender, birth: `${d} ${time}` },
               chartReq: ["/api/chart/ziwei", { calendar: "solar", birth_date: d, birth_time: time, gender }] };
    },
    async bazi(a) {
      a.name = await ask("怎麼稱呼你呢？", { type: "text", ph: "例如：小明" }, a);
      const gender = await ask("{name}，請問是男生還是女生？大運的順逆要看這個。", { type: "choice", options: ["男", "女"] }, a);
      const d = await ask("你的生日是？（國曆）", { type: "date" }, a);
      const h = await ask("出生的時辰呢？不知道也沒關係。", hourQ(true), a);
      if (h === UNKNOWN_HOUR) addMsg("t", "不要緊，我們就看三柱，只是晚年與子女的部分會比較粗略。");
      const place = await ask("最後，你是在哪個城市出生的？", { type: "text", value: "台北市", ph: "例如：台北市" }, a);
      const time = hourOf(h);
      return { profile: { name: a.name, gender, birth: `${d} ${time || "時辰不詳"}`, place },
               chartReq: ["/api/chart/bazi", { name: a.name, calendar: "solar", birth_date: d, birth_time: time, gender, place }] };
    },
    async qimen(a) {
      a.name = await ask("先報上名號。", { type: "text", ph: "例如：小明" }, a);
      const question = await ask("{name}，把你要問的事說清楚。越具體，局越準。", { type: "textarea", ph: "例如：該不該在年底前換工作？" }, a);
      const type = await ask("這是哪一類的事？", { type: "choice", options: ["事業", "感情", "財運", "健康", "考試", "出行", "其他"] }, a);
      const city = await ask("你現在人在哪個城市？", { type: "text", value: "台北", ph: "例如：台北" }, a);
      const options = await ask("你眼前有哪幾條路？（沒有可以略過）", { type: "textarea", optional: true, ph: "例如：留下、離職、轉產業" }, a);
      addMsg("t", "好。你開口的這一刻，就是局。");
      return { profile: { name: a.name, question, question_type: type, city },
               answers: options ? [{ id: "options", question: "眼前有哪幾條路", answer: options }] : [],
               chartReq: ["/api/chart/qimen", { question, question_type: type, city }] };
    },
    async tarot(a) {
      a.name = await ask("我該怎麼叫你呢？", { type: "text", ph: "例如：小明" }, a);
      const question = await ask("{name}，閉上眼，想著你的問題……然後告訴我。", { type: "textarea", ph: "例如：他還會回來嗎？" }, a);
      const SPREADS = { "單張指引": ["single", 1], "過去・現在・未來": ["three", 3], "五張牌深入看": ["diamond", 5], "凱爾特十字": ["celtic", 10] };
      const s = await ask("要用什麼牌陣呢？", { type: "choice", options: Object.keys(SPREADS) }, a);
      const [spread, count] = SPREADS[s];
      addMsg("t", `用你的直覺……選出 ${count} 張牌。`);
      const picks = await pickCards(count);
      addMsg("u", `選好了 ${count} 張牌`);
      return { profile: { name: a.name, question, spread: s },
               chartReq: ["/api/chart/tarot", { question, spread, picks }] };
    },
    async yinyuan(a) {
      const mode = await ask("你現在是……", { type: "choice", options: ["有對象了，想看合不合", "還單身，想看桃花和正緣"] }, a);
      const couple = mode.startsWith("有對象");
      a.name = await ask("先說你叫什麼名字？", { type: "text", ph: "例如：小明" }, a);
      const g1 = await ask("{name}，男生還是女生？", { type: "choice", options: ["男", "女"] }, a);
      const d1 = await ask("你是哪天生的？（國曆）", { type: "date" }, a);
      const h1 = await ask("幾點生的知道嗎？", hourQ(true), a);
      const me = { name: a.name, calendar: "solar", birth_date: d1, birth_time: hourOf(h1), gender: g1 };
      const profile = { name: a.name, gender: g1, birth: `${d1} ${hourOf(h1) || "時辰不詳"}`, mode: couple ? "合盤" : "單身" };
      let partner = null; const answers = [];
      if (couple) {
        const pn = await ask("那對方呢？叫什麼名字？", { type: "text", ph: "例如：小美" }, a);
        const g2 = await ask("對方是男生還是女生？", { type: "choice", options: ["男", "女"] }, a);
        const d2 = await ask("對方生日是？（國曆）", { type: "date", value: "1992-03-10" }, a);
        const h2 = await ask("對方幾點生的？不知道也沒關係啦！", hourQ(true), a);
        partner = { name: pn, calendar: "solar", birth_date: d2, birth_time: hourOf(h2), gender: g2 };
        profile.partner = { name: pn, gender: g2, birth: `${d2} ${hourOf(h2) || "時辰不詳"}` };
        const st = await ask("你們現在是什麼關係？", { type: "choice", options: ["曖昧中", "交往中", "論及婚嫁", "已婚"] }, a);
        answers.push({ id: "status", question: "兩人現在的關係", answer: st });
      }
      addMsg("t", "好好好，婆婆來看看喔！");
      return { profile, answers, chartReq: ["/api/chart/yinyuan", { a: me, b: partner }] };
    },
  };

  async function collect() {
    const t = teacher, me = nav;
    play(TV(t, "listening"), { loop: true });
    preload(TV(t, "thinking"));
    $("chat").classList.add("show");
    const got = await FLOWS[t.id]({});
    if (left(me)) return;
    session.profile = got.profile; session.answers = got.answers || [];
    if (await hasApi()) {
      try { session.chart = await api(...got.chartReq); }
      catch (e) {
        addMsg("t", `<span class="err">${t.badInput}${escapeHtml(e.message)}</span>`);
        await wait(2400); $("log").innerHTML = ""; return collect();
      }
    }
    await wait(600); $("chat").classList.remove("show");
    if (left(me)) return;
    thinking();
  }

  // ---------- 塔羅選牌 ----------
  function pickCards(count) {
    const box = $("picker"), fan = $("fan"); fan.innerHTML = ""; box.hidden = false;
    $("chat").classList.remove("show");                 // 選牌時先收起對話框
    $("pick-left").textContent = count;
    return new Promise((resolve) => {
      const chosen = [];
      for (let i = 0; i < 78; i++) {
        // 一排可以左右滑動的牌（2026-11-29：原本兩排交錯的扇形，大小不一又很難點）
        const c = document.createElement("button"); c.className = "tcard"; c.setAttribute("aria-label", `第 ${i + 1} 張牌`);
        const k = (i - 38.5) / 38.5;
        c.style.setProperty("--y", `${(k * k * 14).toFixed(1)}px`);
        c.style.setProperty("--r", `${(k * 6).toFixed(2)}deg`);
        c.style.animationDelay = `${i * 6}ms`;
        c.onclick = () => {
          if (c.classList.contains("picked") || chosen.length >= count) return;
          c.classList.add("picked"); c.style.zIndex = 100 + chosen.length; chosen.push(i); Sound.sfx("sfx_card", 0.6);
          $("pick-left").textContent = count - chosen.length;
          if (chosen.length === count) setTimeout(() => { box.hidden = true; $("chat").classList.add("show"); resolve(chosen); }, 700);
        };
        fan.appendChild(c);
      }
      requestAnimationFrame(() => (fan.scrollLeft = (fan.scrollWidth - fan.clientWidth) / 2));   // 從中間開始
    });
  }

  // ---------------------------------------------------------------- 逐段解盤（串流）
  function deferred() { let r; const p = new Promise((res) => (r = res)); p.resolve = r; return p; }
  function readingSource({ lines = [], audio = [], report = "", done = false } = {}) {
    const st = { lines: [...lines], audio: [...audio], report, done, count: done ? lines.length : null,
                 error: null, onStage: null, _l: [], _a: [] };
    const ready = (v) => Object.assign(Promise.resolve(v), { resolve() {} });
    st.line = (i) => st._l[i] || (st._l[i] = i < st.lines.length && st.lines[i] ? ready(st.lines[i])
                                              : st.done ? ready(null) : deferred());
    st.voice = (i) => st._a[i] || (st._a[i] = st.audio[i] !== undefined ? ready(st.audio[i] || null)
                                               : st.done ? ready(null) : deferred());
    st.handle = (ev) => {
      if (ev.type === "stage") st.onStage?.(ev.text);
      else if (ev.type === "line") { st.lines[ev.i] = ev; st.line(ev.i).resolve(ev); }
      else if (ev.type === "audio") { st.audio[ev.i] = ev.url || null; st.voice(ev.i).resolve(ev.url || null); }
      else if (ev.type === "report") st.report = ev.markdown;
      else if (ev.type === "done") st.finish(null, ev.lines);
      else if (ev.type === "error") st.finish(new Error(ev.error));
    };
    st.finish = (err, count) => {
      if (st.done) return;
      st.done = true; st.error = err; st.count = count ?? st.lines.length;
      st._l.forEach((p) => p.resolve(null)); st._a.forEach((p) => p.resolve(null));   // 沒等到的就不等了
    };
    return st;
  }
  function streamReading(id, body) {
    const st = readingSource(), ctrl = new AbortController();
    st.abort = () => { ctrl.abort(); st.finish(new Error("已離開")); };
    (async () => {
      const r = await fetch(`${API}/api/reading/${id}/stream`, { method: "POST", signal: ctrl.signal,
        headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      if (!r.ok) throw new Error(errText(await r.json().catch(() => ({})), r.status));
      const reader = r.body.getReader(), dec = new TextDecoder();
      let buf = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        let k;
        while ((k = buf.indexOf("\n\n")) >= 0) {
          const chunk = buf.slice(0, k); buf = buf.slice(k + 2);
          for (const ln of chunk.split("\n")) if (ln.startsWith("data: ")) st.handle(JSON.parse(ln.slice(6)));
        }
      }
      if (!st.done) throw new Error("和老師的連線中斷了");
    })().catch((e) => st.finish(e));
    return st;
  }
  async function demoSource(id) {
    const demo = await (await fetch(`demo/${id}.json`)).json();
    return { chart: demo.chart, profile: demo.profile || { name: "示範" },
             reading: readingSource({ lines: demo.reading.lines, audio: demo.audio || [], report: demo.reading.report_markdown, done: true }) };
  }

  const status = (t) => { $("status").textContent = t || ""; $("status").classList.toggle("show", !!t); $("status").classList.remove("err-note"); };
  async function thinking() {
    const t = teacher, me = nav;
    play(TV(t, "thinking"), { loop: true });
    preload(TV(t, "chart_intro"));
    let i = 0, waiting = true;
    (async () => { while (waiting && !left(me)) { say(t.thinking[i++ % t.thinking.length]); await wait(4200); } })();
    status(t.working);
    let first = null;
    if (session.chart) {
      session.reading = streamReading(t.id, { chart: session.chart, profile: session.profile, answers: session.answers });
      session.reading.onStage = (s) => status(t.looking + s.split(" › ").pop().split(/[（(｜|:：]/)[0].trim());
      first = await session.reading.line(0);
      if (first) await Promise.race([session.reading.voice(0), wait(20000)]);
    } else {
      try { Object.assign(session, await demoSource(t.id), { demo: true }); first = session.reading.lines[0]; }
      catch { session.reading = readingSource({ done: true }); session.reading.error = new Error("這位老師還沒有示範資料"); }
      await wait(3000);
    }
    waiting = false; status("");
    if (left(me)) return;
    if (!first) {
      // 老師說一句客氣話；原因用小字放在下面（英文原始錯誤不顯示）
      say(t.fail);
      status(session.reading.error?.message || "沒有產生解盤");
      $("status").classList.add("err-note");
      return;
    }
    unsay();
    await play(TV(t, "chart_intro"), { sound: true });
    if (left(me)) return;
    reading();
  }

  // ---------------------------------------------------------------- 解盤：盤面＋字幕＋語音（老師不出現）
  let board = null, playing = 0, skip = null;
  const rsub = $("rsub"), voice = $("voice");
  async function makeBoard(t, chart) {
    const el = $("chart3d");
    el.setAttribute("aria-label", `${t.subject}盤面`);
    if (t.id === "ziwei") return ZiweiChart3D.create(el, chart);
    return Boards.create(t.id, el, chart);
  }
  async function reading() {
    const my = ++playing, t = session.teacher;
    for (const v of vids) { v.classList.remove("on"); v.pause(); }
    show(null); $("btn-restart").hidden = true;
    Sound.level("room", 0.16, 2);                       // 解盤時環境音壓低，讓老師的聲音清楚
    if (board) board.dispose();
    board = await makeBoard(t, session.chart);
    $("chart3d").classList.add("show"); Sound.sfx("sfx_reveal", 0.45);
    await wait(t.id === "tarot" ? 0.6 * 1000 + (session.chart.cards || []).length * 450 + 600 : 1400);
    const st = session.reading;
    for (let i = 0; my === playing; i++) {
      let line = st.lines[i];
      if (!line && !st.done) { rsub.textContent = "……"; rsub.classList.add("show"); }   // 下一段還在寫（很少見）
      line = line || await st.line(i);
      if (!line || my !== playing) break;
      board.highlight(line.highlight);
      rsub.textContent = line.say; rsub.classList.add("show");
      $("progress").textContent = `${i + 1} / ${st.done ? st.count : "…"}`;
      const url = await Promise.race([st.voice(i), wait(15000).then(() => null)]);
      await speak(url, line.say);
      if (my !== playing) return;
      rsub.classList.remove("show"); await wait(250);
    }
    if (my !== playing) return;
    board.idle(); rsub.classList.remove("show"); $("progress").textContent = "";
    Sound.level("room", 0.3, 2);
    const note = st.error ? `<p class="err">解盤中途斷了（${escapeHtml(st.error.message)}），以下是已經寫好的部分。</p>` : "";
    $("report-body").innerHTML = note + markdown(st.report || "");
    $("report-eyebrow").textContent = `${t.subject} · ${session.profile.name || ""} 的完整報告` + (session.demo ? "（示範）" : "");
    $("report").classList.add("show");
  }
  // 手機瀏覽器要「使用者點過」才肯播聲音：回答問題時先用一段無聲音檔解鎖
  const SILENT = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";
  function unlockAudio() { Sound.start(); if (voice.paused) { voice.src = SILENT; voice.play().catch(() => {}); } }
  // 念一句：有音檔就播完為止，沒有就依字數停留；點一下畫面可跳下一句
  function speak(url, text) {
    return new Promise((resolve) => {
      let done = false;
      const finish = () => { if (!done) { done = true; voice.onended = null; skip = null; resolve(); } };
      const silent = () => setTimeout(finish, Math.max(3200, text.length * 230));
      skip = () => { voice.pause(); $("tap2").hidden = true; finish(); };
      if (!url || !Sound.on && Sound.ctx) return silent();
      voice.src = url; voice.onended = finish;
      voice.play().catch(async (e) => {
        if (e.name !== "NotAllowedError") return silent();
        $("tap2").hidden = false;                       // 被瀏覽器擋下：請客人點一下
        await new Promise((r) => ($("btn-tap2").onclick = r));
        $("tap2").hidden = true;
        if (!done) voice.play().catch(silent);
      });
    });
  }
  $("chart3d").addEventListener("click", () => skip && skip());

  // 報告：簡單的 Markdown（標題、粗體、條列、表格、段落）
  function markdown(md) {
    const inline = (s) => escapeHtml(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    const out = []; let list = false, table = [];
    const flushTable = () => { if (!table.length) return;
      const rows = table.filter((r) => !/^\|?\s*:?-{2,}/.test(r)).map((r) => r.replace(/^\||\|$/g, "").split("|").map((c) => c.trim()));
      out.push("<table>" + rows.map((r, i) => "<tr>" + r.map((c) => i ? `<td>${inline(c)}</td>` : `<th>${inline(c)}</th>`).join("") + "</tr>").join("") + "</table>");
      table = []; };
    for (const raw of md.split(/\r?\n/)) {
      const l = raw.trim();
      if (l.startsWith("|")) { table.push(l); continue; } else flushTable();
      if (/^[-*] /.test(l)) { if (!list) { out.push("<ul>"); list = true; } out.push(`<li>${inline(l.slice(2))}</li>`); continue; }
      if (list) { out.push("</ul>"); list = false; }
      const h = l.match(/^(#{1,3})\s+(.*)$/);
      if (h) out.push(`<h${h[1].length}>${inline(h[2])}</h${h[1].length}>`);
      else if (/^(-{3,}|\*{3,})$/.test(l)) out.push("<hr>");
      else if (l.startsWith(">")) out.push(`<p class="quote">${inline(l.replace(/^>\s?/, ""))}</p>`);
      else if (l) out.push(`<p>${inline(l)}</p>`);
    }
    flushTable(); if (list) out.push("</ul>");
    return out.join("");
  }

  function closeReading() {
    playing++; voice.pause(); skip = null;
    $("report").classList.remove("show"); $("chart3d").classList.remove("show"); rsub.classList.remove("show");
    $("progress").textContent = "";
    setTimeout(() => { if (board) { board.dispose(); board = null; } }, 1300);
  }
  $("btn-replay").onclick = () => { $("report").classList.remove("show"); reading(); };
  $("btn-again").onclick = () => leaveRoom();
  // 房間裡任何時候都可以回大廳重選老師
  function leaveRoom() {
    nav++; token++; setSkip(null);
    session?.reading?.abort?.();
    closeReading();
    for (const id of ["chat", "card"]) $(id).classList.remove("show");
    $("picker").hidden = true; $("tap").hidden = true; $("tap2").hidden = true;
    unsay(); status(""); $("btn-lobby").hidden = true; $("btn-restart").hidden = true;
    for (const v of vids) v.style.transition = v.style.transform = "";
    toLobby();
  }
  $("btn-lobby").onclick = leaveRoom;

  // 從頭開始
  $("btn-restart").onclick = () => {
    nav++; token++; setSkip(null); session?.reading?.abort?.(); closeReading();
    for (const v of vids) { v.pause(); v.classList.remove("on"); }
    $("btn-lobby").hidden = true;
    $("still").classList.add("on"); unsay(); status(""); $("btn-restart").hidden = true; $("chat").classList.remove("show");
    $("picker").hidden = true;
    Sound.stop("room"); Sound.stop("music"); Sound.loop("amb", "scenes/audio/amb_entrance.mp3", 0.6);
    show("L-entrance"); backdrop("scenes/entrance_closed.jpg");
  };

  // 測試時可直接跳段：#lobby、#room-八字代號（例如 #room-bazi）、#reading-代號（示範資料直接看解盤）
  const h = location.hash.slice(1);
  if (h === "lobby") toLobby();
  else if (h.startsWith("room")) toRoom(byId[h.split("-")[1]] || byId.ziwei);
  else if (h.startsWith("reading")) (async () => {
    teacher = byId[h.split("-")[1]] || byId.ziwei;
    session = { teacher, ...(await demoSource(teacher.id)), demo: true };
    reading();
  })();
  if (h) $("btn-restart").hidden = false;

  window.__app = { get session() { return session; }, get board() { return board; }, Sound, toRoom: (id) => toRoom(byId[id]) };   // 除錯用
})();
