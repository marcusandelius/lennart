/* Lennart Security Systems: skripten för den publika webbplatsen lennart.cam.
   Texterna kommer från servern (webbplats.py) som JSON i sidan, på sidans språk.
   Varje sida har data-page på <body>: live, log, case, wanted eller about. */
(function () {
  "use strict";
  const L = JSON.parse(document.getElementById("L").textContent);
  const lang = L.lang, page = document.body.dataset.page;
  const $ = id => document.getElementById(id);
  const fmt = (s, v) => String(s).replace(/\{(\w+)\}/g, (_, k) => v[k] ?? "");
  const num = n => n == null ? "–" : Number(n).toLocaleString(lang === "sv" ? "sv-SE" : "en-GB");
  const esc = t => String(t).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const no4 = n => String(n).padStart(4, "0");
  const TZ = "Europe/Stockholm";
  const loc = lang === "sv" ? "sv-SE" : "en-GB";
  const fClock = new Intl.DateTimeFormat(loc, { timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: false });
  const fClockS = new Intl.DateTimeFormat(loc, { timeZone: TZ, hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
  const fDay = new Intl.DateTimeFormat("sv-SE", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit" });
  const fDate = new Intl.DateTimeFormat(loc, { timeZone: TZ, weekday: "long", day: "numeric", month: "long" });
  const fDateY = new Intl.DateTimeFormat(loc, { timeZone: TZ, day: "numeric", month: "long", year: "numeric" });
  const fShort = new Intl.DateTimeFormat(loc, { timeZone: TZ, day: "numeric", month: "short" });
  const shortStamp = t => `${fShort.format(new Date(t * 1000)).replace(".", "")} · ${clock(t)}`;  // "30 nov · 15.05"
  const clock = t => { const s = fClock.format(new Date(t * 1000)); return lang === "sv" ? s.replace(":", ".") : s; };
  const clockS = t => fClockS.format(new Date(t * 1000));
  const dayKey = t => fDay.format(new Date(t * 1000));
  const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  async function getJSON(url) {
    const r = await fetch(url, { cache: "no-store" });
    if (!r.ok) throw new Error(String(r.status));
    return r.json();
  }
  const caseUrl = id => L.caseurl + id;
  const chevron = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>';

  // En rad i loggen: tid, vad som hände, ärende- eller besöksnummer.
  const PAUSE_SVG = '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6 4h4v16H6zM14 4h4v16h-4z"/></svg>';
  const REPLAY_SVG = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/></svg>';
  const PLAY_SVG = '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M7 4v16l13-8z"/></svg>';
  const FS_SVG = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3"/></svg>';
  const ANGLE_SVG = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 7h13l-3-3"/><path d="M21 17H8l3 3"/></svg>';
  // Nöten på besöket: "5/18 NÖTTER" när stationen skickat dagens nötter (sedan 2026-12-24), annars som förut.
  function nutRef(e) {
    if (!e.nuts) return e.nut ? L.nut : L.nonut;
    const of = fmt(L.nuts_of, { n: e.nuts[0], max: e.nuts[1] });
    return e.nut || e.reason === "daylimit" ? of : `${L.nonut} · ${of}`;
  }
  const isTimeout = e => e.kind === "granted" && e.reason === "daylimit";
  function rowHtml(e, withThumb) {
    const denied = e.kind === "denied", to = isTimeout(e);
    const what = denied ? `${L.denied} · ${e.who[lang].toUpperCase()}` : `${to ? L.timeout : L.granted} · LENNART`;
    const ref = denied ? `${L.case} ${no4(e.no)}` : nutRef(e);
    const hasVideo = e.videos && Object.keys(e.videos).length > 0;
    const play = hasVideo ? `<span class="thumbplay" aria-hidden="true">${PLAY_SVG}</span>` : "";
    const thumb = !withThumb ? "" : e.img ? `<span class="thumbwrap"><img class="thumb" src="${esc(e.img)}" alt="" loading="lazy" width="60" height="44">${play}</span>`
      : `<span class="thumbwrap"><span class="thumb none">${e.blocked ? "■■■" : "—"}</span>${play}</span>`;
    return `<li><a class="evrow ${denied ? "denied" : to ? "timeout" : ""}${e.incident ? " incident" : ""}${e.hidden ? " hiddenev" : ""}" href="${esc(caseUrl(e.id))}"${withThumb ? previewAttrs(e) : ""}>${thumb}`
      + `<span class="time">${esc(clock(e.t))}</span>`
      + `<span class="what"><b>${esc(e.title || what)}</b><small>${e.hidden ? `<i class="hidetag">${esc(L.hidden_tag)}</i> ` : ""}${e.incident ? `<i class="inctag">${esc(L.incident)}</i> ` : ""}`
      + `${e.title ? `${esc(what)} · ` : ""}${esc(ref)}${e.via === "cam2" ? " · CAM 02" : ""}</small></span>${chevron}</a></li>`;
  }
  // Ett kort i loggen (bara loggsidan): stor bild med AI-rutan, stämpel, klockslag och om klipp finns.
  // hl: kortet visas bland Highlights, med en gul ★ i stället för stämpeln (2026-12-02).
  function cardHtml(e, hl = false) {
    const denied = e.kind === "denied";
    const who = denied ? e.who[lang].toUpperCase() : "LENNART";
    const ref = denied ? `${L.case} ${no4(e.no)}` : nutRef(e);
    const cams = e.videos ? Object.keys(e.videos).length : 0;
    const [x1, y1, x2, y2] = e.box || [0, 0, 0, 0];
    const box = e.img && x2 - x1 > 0.02 && y2 - y1 > 0.02
      ? `<span class="cardbox" style="left:${(x1 * 100).toFixed(1)}%;top:${(y1 * 100).toFixed(1)}%;width:${((x2 - x1) * 100).toFixed(1)}%;height:${((y2 - y1) * 100).toFixed(1)}%"></span>` : "";
    const img = e.img ? `<img src="${esc(e.img)}" alt="" loading="lazy" width="960" height="540">`
      : `<span class="cardnone">${esc(e.blocked ? L.img_blocked : L.img_none)}</span>`;
    const clip = cams ? `<span class="cardclip">${PLAY_SVG}${cams > 1 ? "CAM 01 + 02" : ""}</span>` : "";
    // Kamera 2:s bild i samma ögonblick, i hörnet som i livevyn.
    const pip = e.img2 ? `<span class="cardpip"><img src="${esc(e.img2)}" alt="" loading="lazy" width="480" height="270"><i>CAM 02</i></span>` : "";
    // Incidenten med luckan sticker ut: gul ram och märket INCIDENT (events.INCIDENT_EVENT).
    const inc = e.incident ? `<span class="cardinc">${esc(L.incident)}</span>` : "";
    const to = isTimeout(e);   // timeout: gult kort och stämpeln TIMEOUT (2026-12-24)
    const stamp = hl ? `<span class="cardstamp hlstar" aria-label="${esc(L.hl_title)}">★</span>` : `<span class="cardstamp">${esc(denied ? L.denied : to ? L.timeout : L.granted)}</span>`;
    // Dolda besök (2026-12-16) ser bara admin, med märket DOLT.
    const hid = e.hidden ? `<span class="cardhide">${esc(L.hidden_tag)}</span>` : "";
    return `<li><a class="evcard ${denied ? "denied" : to ? "timeout" : ""}${e.incident ? " incident" : ""}${hl ? " hl" : ""}${e.hidden ? " hiddenev" : ""}" href="${esc(caseUrl(e.id))}"${previewAttrs(e)}>`
      + `<span class="cardimg">${img}${box}${stamp}${inc}${hid}`
      + `<span class="cardtime">${esc(shortStamp(e.t))}</span>${pip}${clip}</span>`
      // Har besöket fått ett namn står det överst, och vem det var flyttar ner till raden under (2026-12-01).
      + `<span class="cardmeta"><b>${esc(e.title || who)}</b><small>${e.title ? `${esc(who)} · ` : ""}${esc(ref)}${e.via === "cam2" ? " · CAM 02" : ""}</small></span></a></li>`;
  }
  function eventText(e) {
    if (e.kind === "denied") return fmt(L.ev_denied, { who: e.who[lang], no: no4(e.no) });
    if (e.reason === "daylimit") return L.ev_timeout;
    return e.nut ? L.ev_nut : L.ev_nonut;
  }

  // ---------- förhandsvisning: klippet spelas när musen vilar på en bild i loggen (2026-12-16) ----------
  // Som på YouTube, bara på datorer med mus. Samma kamera som bilden (kamera 2 när den avgjorde), utan ljud, från
  // två sekunder före beslutet och om igen. Klippet hämtas först när musen stannat en stund på bilden.
  function previewAttrs(e) {
    const v = e.videos || {};
    const cam = e.via === "cam2" && v.cam2 ? "cam2" : v.cam1 ? "cam1" : v.cam2 ? "cam2" : null;
    if (!cam || e.blocked || !e.img) return "";
    const c = v[cam];
    // Korta klipp (de omgjorda kattbesöken, 6 s) visas från början, så att det hinner hända något.
    const at = Math.max(0, Math.min(e.t - c.start - 2, (c.dur || 0) - 5));
    return ` data-clip="${esc(cam === "cam2" && c.pip ? c.pip : c.url)}" data-at="${at.toFixed(1)}"`;
  }
  (function hoverPreview() {
    if (!window.matchMedia || !matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches || (navigator.connection && navigator.connection.saveData)) return;
    let cur = null, waiting = null, timer = null;
    const boxOf = el => el.querySelector(".cardimg, .thumbwrap") || el;
    function stop() {
      clearTimeout(timer); timer = null; waiting = null;
      if (!cur) return;
      cur.vid.pause(); cur.vid.removeAttribute("src"); cur.vid.load();
      cur.vid.remove(); cur.bar.remove(); cur.box.classList.remove("previewing");
      cur = null;
    }
    function start(el) {
      const box = boxOf(el), at = Number(el.dataset.at) || 0;
      const vid = document.createElement("video"), bar = document.createElement("span");
      vid.className = "hoverclip"; vid.muted = true; vid.playsInline = true; vid.preload = "auto";
      vid.setAttribute("aria-hidden", "true");
      bar.className = "hoverbar";
      const img = box.querySelector("img");
      box.insertBefore(vid, img ? img.nextSibling : box.firstChild);   // under tid, stämpel och märken
      box.append(bar);
      cur = { el, box, vid, bar };
      vid.addEventListener("loadedmetadata", () => { vid.currentTime = Math.min(at, Math.max(0, vid.duration - 1)); }, { once: true });
      vid.addEventListener("seeked", () => vid.play().catch(() => {}), { once: true });
      vid.addEventListener("playing", () => box.classList.add("previewing"));
      vid.addEventListener("timeupdate", () => { if (vid.duration) bar.style.width = `${(vid.currentTime / vid.duration) * 100}%`; });
      vid.addEventListener("ended", () => { vid.currentTime = Math.min(at, Math.max(0, vid.duration - 1)); vid.play().catch(() => {}); });
      vid.addEventListener("error", stop);
      vid.src = el.dataset.clip;
    }
    document.addEventListener("mouseover", ev => {
      const el = ev.target.closest && ev.target.closest("[data-clip]");
      if (!el || el === waiting || (cur && cur.el === el)) return;
      stop();
      waiting = el;
      timer = setTimeout(() => { waiting = null; start(el); }, 300);
    });
    document.addEventListener("mouseout", ev => {
      const el = ev.target.closest && ev.target.closest("[data-clip]");
      if (el && !el.contains(ev.relatedTarget) && (el === waiting || (cur && cur.el === el))) stop();
    });
    window.addEventListener("blur", stop);
    document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
  })();

  // ---------- highlights: valda klipp först, sedan de senaste besöken med klipp (repris och skärmen på huset) ----------
  let hlCache = null, hlCacheAt = 0;
  function getHighlights() {
    if (hlCache && Date.now() - hlCacheAt < 300000) return hlCache;
    hlCacheAt = Date.now();
    return hlCache = Promise.all([getJSON("/api/events?kind=featured&limit=20"), getJSON("/api/events?kind=granted&limit=40")]).then(([feat, recent]) => {
      const seen = new Set(), list = [];
      for (const e of [...feat.events, ...recent.events]) {
        if (seen.has(e.id) || !e.videos || !Object.keys(e.videos).length) continue;
        seen.add(e.id); list.push(e);
      }
      return list.slice(0, 12);
    }).catch(() => { hlCache = null; return []; });
  }
  // Unika besökare: varje sida säger hej en gång när den öppnas (server/stats.py, en gång per dygn).
  try { navigator.sendBeacon("/api/hello"); } catch (e) { /* räknas inte */ }
  // Klick på Rösta på Lennart räknas på servern (startsidan och händelsesidorna), utan id.
  document.addEventListener("click", ev => {
    if (ev.target.closest(".votelink")) { try { navigator.sendBeacon("/api/vote-click"); } catch (e) { /* räknas inte */ } }
  });
  const voteOpen = el => el && Date.now() < Number(el.dataset.end);
  // Så långt isär kamera 1 och 2 får glida innan den lilla bilden flyttas (repris och klippen i loggen).
  // Ungefär en bild hos kamera 2 (10 bilder/s) och under en bild hos kamera 1 (5 bilder/s). Var 0,4–0,5 s före 2026-12-01.
  const SYNC_TOL = 0.15;

  // ---------- trailern på Om Lennart: YouTube laddas först vid klick (webbplats.trailer_section) ----------
  document.querySelectorAll(".trailer.yt").forEach(box => box.querySelector(".ytplay").addEventListener("click", () => {
    const f = document.createElement("iframe");
    f.src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(box.dataset.yt)}?autoplay=1&rel=0&playsinline=1`;
    f.title = box.dataset.title;
    f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
    f.allowFullscreen = true;
    f.referrerPolicy = "strict-origin-when-cross-origin";  // YouTube vägrar spela utan avsändare
    box.replaceChildren(f);
    box.classList.add("playing");
  }));

  // ---------- sidhuvudet: LIVE och antal tittare ----------
  function header(info, online) {
    const on = !!(info && info.enabled && online);
    $("livedot").hidden = !on;
    const v = $("viewers");
    if (on && info.viewers > 0) {
      v.hidden = false;
      const n = info.online ?? info.viewers;
      v.textContent = n === 1 ? L.viewers_one : fmt(L.viewers, { n: num(n) });
    } else v.hidden = true;
  }
  async function headerOnly() {
    try {
      const [info, st] = await Promise.all([getJSON("/api/live/info"), getJSON("/api/status")]);
      header(info, st.online);
    } catch (e) { /* nästa gång */ }
  }

  // ---------- admin: syns bara för den som är inloggad ----------
  let adminCheck = null;
  // Besökare nu visas för alla från så många besökare. Admin ser den alltid.
  const NOW_MIN = 5;
  let adminSeen = false;
  // Visa sidan som besökare (2026-12-16): admin kan under ADMIN-knappen välja att se sidan som en besökare.
  // Valet sparas i kakan lss_vy, som servern också läser (dolda besök visas inte). Inloggningen ligger kvar.
  const VIEW_COOKIE = "lss_vy";
  const asVisitor = () => document.cookie.split(";").some(c => c.trim() === `${VIEW_COOKIE}=besokare`);
  function loggedIn() {
    return adminCheck ||= fetch("/api/admin/session", { cache: "no-store" }).then(r => r.json()).then(s => !!s.admin).catch(() => false);
  }
  // Admin som ser sidan som admin. Allt som bara admin ser på de publika sidorna frågar den här.
  function isAdmin() { return loggedIn().then(ok => ok && !asVisitor()); }
  // ?admin=1 på /api/events ger även dolda besök (server/app.py), bara för admin som ser sidan som admin.
  const adminQ = ok => ok ? "&admin=1" : "";
  function setView(vy) {
    const secure = location.protocol === "https:" ? "; Secure" : "";
    document.cookie = vy === "besokare" ? `${VIEW_COOKIE}=besokare; path=/; max-age=2592000; SameSite=Lax${secure}`
      : `${VIEW_COOKIE}=; path=/; max-age=0; SameSite=Lax${secure}`;
    location.reload();
  }
  // Inloggad admin får en tydlig väg tillbaka till kontrollrummet, och under den en meny. Andra ser bara låset i sidfoten.
  loggedIn().then(ok => {
    const chip = document.getElementById("adminchip");
    if (!ok || !chip) return;
    const visitor = asVisitor();
    adminSeen = !visitor;
    chip.hidden = false;
    chip.classList.toggle("visitor", visitor);
    if (visitor) $("admintext").textContent = L.admin_chip_visitor;
    const btn = $("adminbtn"), drop = $("admindrop");
    drop.querySelectorAll("[data-vy]").forEach(b => {
      b.setAttribute("aria-pressed", String((b.dataset.vy === "besokare") === visitor));
      b.addEventListener("click", () => { if ((b.dataset.vy === "besokare") !== visitor) setView(b.dataset.vy); else open(false); });
    });
    function open(on) { drop.hidden = !on; btn.setAttribute("aria-expanded", String(on)); }
    btn.addEventListener("click", ev => { ev.stopPropagation(); open(drop.hidden); });
    document.addEventListener("click", ev => { if (!chip.contains(ev.target)) open(false); });
    document.addEventListener("keydown", ev => { if (ev.key === "Escape" && !drop.hidden) { open(false); btn.focus(); } });
    const ver = document.getElementById("srvver"); if (ver) ver.hidden = visitor;   // versionen säger bara admin något
  });

  // =====================================================================
  // Live
  // =====================================================================
  // =====================================================================
  // Nyårsskärmen (2026-12-31), samma som på huset (pi/nyar.py): nedräkning från 23.00 svensk tid, sista minuten
  // sekunderna i en ring, sedan fyrverkerier och GOTT NYTT ÅR! till 03.00. Ritas på en canvas i
  // skärmen på startsidan, i stationens mått 320 × 240. Klockan är den riktiga (serverns tid), inte videons:
  // stämpeln slår om vid tolvslaget, skärmen i videon några sekunder senare.
  // ?nyar=prov på startsidan visar de sista 20 sekunderna och fyrverkerierna, för att prova.
  // =====================================================================
  const NewYear = (() => {
    const W = 320, H = 240, BEFORE = 3600, AFTER = 3 * 3600;   // en timme före (Marcus 2026-12-31)
    const GOLD = "#FFC454", GOLD_LIGHT = "#FFE8AA", LAVENDER = "#9696C8", TRACK = "#262446";
    const SANS = '"Lennart Nyår", "DejaVu Sans", Verdana, sans-serif', MONO = '"Lennart Mono", monospace';
    const T = lang === "en"
      ? { to: "COUNTDOWN TO", min: "MINUTES LEFT", min1: "MINUTE LEFT", om: "HAPPY NEW YEAR IN", a: "HAPPY NEW", b: "YEAR!", bs: 64 }
      : { to: "NEDRÄKNING TILL", min: "MINUTER KVAR", min1: "MINUT KVAR", om: "GOTT NYTT OM", a: "GOTT NYTT", b: "ÅR!", bs: 78 };
    const param = new URLSearchParams(location.search).get("nyar");
    // Provet: ?nyar=prov, eller när någon trycker på NYÅR (PROV) i adminvyn (remote nedan). Huset börjar 20 s
    // före ett låtsat tolvslag och visar provet i seconds sekunder.
    let test = param === "prov" ? { rel0: -20, t0: performance.now(), end: 30 } : null;
    function remote(info) {
      if (info && info.at !== (test && test.at)) {
        test = { rel0: -20 + info.ago, t0: performance.now(), end: -20 + info.seconds, at: info.at };
        fw = null;
      }
    }
    // Pseudoslump med fast frö, så att stjärnorna står på samma ställen varje gång
    const rand = seed => () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
    const r0 = rand(2027);
    const stars = Array.from({ length: 55 }, () => [Math.floor(r0() * W), Math.floor(r0() * (H - 40)), r0() * 6.28, r0()]);

    // Sekunder från tolvslaget (negativt före) och året som börjar. Nyårsdagen 00.00 i Sverige är 23.00 UTC dagen före.
    function clock(nowS) {
      if (test) return { rel: test.rel0 + (performance.now() - test.t0) / 1000, year: new Date().getFullYear() + 1 };
      const d = new Date(nowS * 1000), y = d.getUTCMonth() === 11 ? d.getUTCFullYear() + 1 : d.getUTCFullYear();
      return { rel: nowS - (Date.UTC(y, 0, 1) / 1000 - 3600), year: y };
    }
    function active(nowS) {
      const { rel } = clock(nowS);
      if (test && rel >= test.end && test.at) test = null;   // provet från adminvyn är slut
      return test ? rel < test.end : rel >= -BEFORE && rel < AFTER;
    }

    // ---------- ritning ----------
    function sky(ctx, t) {
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, "#040614"); g.addColorStop(1, "#120C2A");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      for (const [x, y, ph, big] of stars) {
        const v = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(t * 0.8 + ph));
        ctx.fillStyle = `rgb(${150 * v | 0},${150 * v | 0},${190 * v | 0})`;
        ctx.fillRect(x, y, 1, 1);
        if (big > 0.85) { ctx.globalAlpha = 0.45; ctx.fillRect(x - 1, y, 3, 1); ctx.fillRect(x, y - 1, 1, 3); ctx.globalAlpha = 1; }
      }
    }
    // Text centrerad på bläckets mitt (inte textrutans), med ett svagt sken bakom
    function text(ctx, str, font, size, color, cx, cy, glow = 6, spacing = 0) {
      ctx.font = `bold ${size}px ${font}`;
      if ("letterSpacing" in ctx) ctx.letterSpacing = `${spacing}px`;
      const m = ctx.measureText(str);
      let x, y;
      if (/^[0-9:]+$/.test(str)) {
        // Siffror står still när de byts: teckenbredden (lika för alla siffror) och höjden på en nolla
        const zero = ctx.measureText("0");
        x = cx - m.width / 2;
        y = cy + (zero.actualBoundingBoxAscent - zero.actualBoundingBoxDescent) / 2;
      } else {
        x = cx - (m.actualBoundingBoxRight - m.actualBoundingBoxLeft) / 2 + m.actualBoundingBoxLeft;
        y = cy + (m.actualBoundingBoxAscent - m.actualBoundingBoxDescent) / 2;
      }
      ctx.fillStyle = color;
      if (glow) { ctx.shadowColor = color; ctx.shadowBlur = glow; }
      ctx.fillText(str, x, y);
      ctx.shadowBlur = 0;
      if ("letterSpacing" in ctx) ctx.letterSpacing = "0px";
    }
    function header(ctx, year) {
      text(ctx, T.to, MONO, 10, LAVENDER, W / 2, 22, 3, 3.2);
      text(ctx, String(year), MONO, 22, GOLD_LIGHT, W / 2, 46, 5);
    }
    function countdown(ctx, left, year) {
      sky(ctx, BEFORE - left);
      const whole = Math.ceil(left);
      if (whole > 60) {
        header(ctx, year);
        const m = String(Math.floor(whole / 60)).padStart(2, "0"), s = String(whole % 60).padStart(2, "0");
        text(ctx, m, SANS, 66, GOLD, W / 2 - 66, 120, 7);
        text(ctx, ":", SANS, 66, whole % 2 === 0 ? GOLD : "#A57A38", W / 2, 120, whole % 2 === 0 ? 7 : 0);
        text(ctx, s, SANS, 66, GOLD, W / 2 + 66, 120, 7);
        text(ctx, whole > 120 ? T.min : T.min1, MONO, 9, LAVENDER, W / 2, 178, 2, 3);
        const lit = Math.ceil(whole / (BEFORE / 10));   // tio streck, 6 minuter vardera
        for (let i = 0; i < 10; i++) {
          ctx.fillStyle = i < lit ? GOLD : TRACK;
          ctx.beginPath(); ctx.roundRect ? ctx.roundRect(48 + i * 23, 200, 16, 5, 2) : ctx.rect(48 + i * 23, 200, 16, 5); ctx.fill();
        }
      } else {
        // Sista minuten: sekunderna mitt i en ring som töms under 60 sekunder (Marcus 2026-12-31)
        const n = Math.max(1, whole), since = whole - left, final = n <= 10;
        const pulse = Math.max(0, 1 - since / 0.35) * (final ? 1 : 0.5);
        const cx = W / 2, cy = 132, r = 78 - 3.5;
        ctx.lineWidth = 7; ctx.lineCap = "round";
        ctx.strokeStyle = TRACK; ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
        if (left > 0) {
          ctx.strokeStyle = GOLD; ctx.shadowColor = GOLD; ctx.shadowBlur = 6 + 6 * pulse;
          ctx.beginPath(); ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * left / 60); ctx.stroke();
          ctx.shadowBlur = 0;
        }
        text(ctx, T.om, MONO, 15, "#CDCDF5", W / 2, 27, 4, 4);   // större och ljusare (Marcus 2026-12-31)
        text(ctx, String(n), SANS, (n >= 10 ? 66 : 88) * (1 + 0.12 * pulse), final ? GOLD_LIGHT : GOLD, cx, cy, 8 + 6 * pulse);
      }
    }
    // Fyrverkerier: raketer med svans som smäller i gnistor, som på huset
    const COLORS = [[255, 90, 80], [255, 196, 84], [110, 190, 255], [200, 120, 255], [95, 224, 143], [255, 255, 255], [255, 140, 200]];
    let fw = null;
    function fireworks(ctx, t, dt) {
      if (!fw || t < fw.t) fw = { r: rand(Math.floor(t) + 7), rockets: [], sparks: [], next: t, t };
      fw.t = t;
      const r = fw.r;
      if (fw.next < t - 2) fw.next = t;
      while (t >= fw.next) {
        fw.next += 0.18 + r() * 0.32;
        fw.rockets.push({ x: 40 + r() * (W - 80), y: H + 2, vx: -14 + r() * 28, vy: -185 + r() * 35, fuse: 0.9 + r() * 0.4,
                          c: COLORS[Math.floor(r() * COLORS.length)], trail: [] });
      }
      for (const k of fw.rockets) {
        k.trail.unshift([k.x, k.y]); k.trail.length = Math.min(k.trail.length, 6);
        k.x += k.vx * dt; k.y += k.vy * dt; k.vy += 70 * dt; k.fuse -= dt;
        if (k.fuse <= 0) {
          k.dead = true;
          const n = 40 + Math.floor(r() * 20), ring = r() < 0.3, c2 = COLORS[Math.floor(r() * COLORS.length)];
          for (let i = 0; i < n; i++) {
            const a = 2 * Math.PI * i / n + (r() - 0.5) * 0.12, s = ring ? 80 : 40 + r() * 55;
            fw.sparks.push({ x: k.x, y: k.y, vx: Math.cos(a) * s, vy: Math.sin(a) * s, life: 1.4 + r() * 0.7, c: i % 3 ? k.c : c2, ph: r() });
          }
        }
      }
      fw.rockets = fw.rockets.filter(k => !k.dead);
      const drag = Math.pow(0.965, dt * 15);
      for (const s of fw.sparks) { s.x += s.vx * dt; s.y += s.vy * dt; s.vx *= drag; s.vy = s.vy * drag + 45 * dt; s.life -= dt; }
      fw.sparks = fw.sparks.filter(s => s.life > 0);

      sky(ctx, BEFORE + t);
      ctx.globalCompositeOperation = "lighter";
      for (const k of fw.rockets) {
        k.trail.forEach(([x, y], i) => { const v = 1 - i / 6; ctx.fillStyle = `rgba(255,220,160,${v * 0.85})`; ctx.fillRect(x, y, 1, 1); });
        ctx.fillStyle = "#FFF0D2"; ctx.fillRect(k.x - 1, k.y - 1, 2, 2);
      }
      for (const s of fw.sparks) {
        let f = Math.min(1, s.life / 0.9);
        if (s.life < 0.6) f *= 0.5 + 0.5 * Math.sin(t * 40 + s.ph * 10);   // gnistrar på slutet
        const [cr, cg, cb] = s.c;
        ctx.fillStyle = `rgba(${cr},${cg},${cb},${f * 0.22})`; ctx.fillRect(s.x - 3, s.y - 3, 6, 6);   // skenet
        ctx.fillStyle = `rgba(${cr},${cg},${cb},${f})`; ctx.fillRect(s.x - 1, s.y - 1, 2, 2);
      }
      ctx.globalCompositeOperation = "source-over";
      if (t < 0.25) { ctx.fillStyle = `rgba(255,250,235,${1 - t / 0.25})`; ctx.fillRect(0, 0, W, H); }   // blixten vid tolvslaget
      const fade = Math.min(1, Math.max(0, (t - 0.3) / 0.6));
      if (fade > 0) {
        ctx.globalAlpha = fade;
        const sh = 0.5 + 0.5 * Math.sin(t * 4), mix = (a, b) => Math.round(a + (b - a) * sh);
        const gold = `rgb(${mix(255, 255)},${mix(196, 232)},${mix(84, 170)})`;
        text(ctx, T.a, SANS, 40, "#FFFFFF", W / 2, 82, 6);
        text(ctx, T.b, SANS, T.bs, gold, W / 2, 150, 8);
        ctx.globalAlpha = 1;
      }
    }

    // ---------- start och stopp ----------
    let raf = 0, canvas = null, last = 0, nowFn = null;
    function frame(ts) {
      raf = requestAnimationFrame(frame);
      if (!canvas || !canvas.isConnected) { stop(); return; }
      if (ts - last < 33) return;                       // cirka 30 bilder i sekunden räcker
      const dt = last ? Math.min(0.1, (ts - last) / 1000) : 1 / 30;
      last = ts;
      const box = canvas.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1);
      const pw = Math.round(box.width * dpr), ph = Math.round(box.height * dpr);
      if (!pw || !ph) return;
      if (canvas.width !== pw || canvas.height !== ph) { canvas.width = pw; canvas.height = ph; }
      const ctx = canvas.getContext("2d");
      ctx.setTransform(pw / W, 0, 0, ph / H, 0, 0);
      const { rel, year } = clock(nowFn());
      if (rel < 0) countdown(ctx, -rel, year); else fireworks(ctx, rel, dt);
    }
    function start(el, now) { canvas = el; nowFn = now; last = 0; fw = null; if (!raf) raf = requestAnimationFrame(frame); }
    function stop() { cancelAnimationFrame(raf); raf = 0; canvas = null; }
    function sub(nowS) {
      const { rel, year } = clock(nowS);
      return rel < 0 ? fmt(L.ny_before, { y: year }) : fmt(L.ny_after, { y: year });
    }
    if (document.fonts && document.fonts.load) document.fonts.load('bold 20px "Lennart Nyår"').catch(() => {});
    return { active, start, stop, sub, remote };
  })();

  function livePage() {
    const sid = Array.from(crypto.getRandomValues(new Uint8Array(12)), b => b.toString(36).padStart(2, "0")).join("").slice(0, 20);
    let live = { enabled: false }, liveAt = 0, stationOnline = false, watching = false, startedAt = 0;
    // Reprisen väntar (2026-12-02): när livebilden nyss försvann, till exempel när stationen startar om, visas
    // pausen i REPLAY_WAIT_MS innan reprisen börjar. Annars kunde besökarna tro att klippen var Lennart live.
    const REPLAY_WAIT_MS = 90000;
    let pauseSince = 0, hadLive = false, seenAgo = null;
    let mode = null, player = null, hlsBroken = false, hlsTimer = null;
    const img = $("liveimg"), video = $("livevideo"), msg = $("livemsg"), monitor = $("monitor");

    function playing() { msg.hidden = true; $("osdrec").hidden = false; pauseSince = 0; hadLive = true; }
    function stopMedia() {
      if (player) { player.destroy(); player = null; }
      video.onplaying = video.onerror = null;
      video.removeAttribute("src"); video.load(); video.hidden = true;
      img.onload = img.onerror = null; img.removeAttribute("src"); img.hidden = true;
      mode = null;
    }
    function showMsg(title, text) {
      replayStop();
      stopMedia(); msg.hidden = false; $("osdrec").hidden = true; msg.classList.remove("pause"); monitor.classList.remove("paused");
      $("livemsgtitle").textContent = title; $("livemsgtext").textContent = text || ""; $("livemsgfoot").textContent = "";
    }
    function stopLive(title, text) { watching = false; showMsg(title, text); }
    // Paus i sändningen: när kamerorna inte går att visa (stationen hörs inte av, livebilden är av eller
    // bilden kan inte visas). Lugnt och vänligt, inget som ser ut som ett fel. Bakom texten syns den
    // senaste bilden från loggen, svagt, eller huset i 3D om loggen är tom.
    function showPause() {
      if (replayOn) return;          // reprisen rullar redan
      showMsg(L.pause_title, L.pause_text);
      $("livemsgfoot").textContent = L.pause_foot;
      const last = typeof today !== "undefined" && today && today.last && today.last.img;
      $("pausebg").style.backgroundImage = `url("${last || "/static/model/house-poster.jpg"}")`;
      msg.classList.add("pause"); monitor.classList.add("paused");
      if (!pauseSince) pauseSince = Date.now();
      // Direkt om livebilden är avstängd, eller om stationen varit borta länge när sidan öppnades.
      // Annars först när pausen har varat REPLAY_WAIT_MS (refreshLive anropar showPause var 10:e sekund).
      const longGone = !hadLive && (seenAgo == null || seenAgo > 300);
      if (!live.enabled || longGone || Date.now() - pauseSince >= REPLAY_WAIT_MS) replayStart();
    }
    function stopPause() { watching = false; showPause(); }

    // ---------- Rösta på Lennart (SweClockers-tävlingen, röstning 1–13 december 2026) ----------
    // Rutan syns tills röstningen stänger (data-end) eller tills besökaren stänger den. Att den är stängd
    // kommer bara fliken ihåg (sessionStorage). Klick på Rösta räknas på servern, utan id (stats.vote_click).
    (() => {
      const box = $("vote");
      if (!box) return;
      let closed = false;
      try { closed = sessionStorage.getItem("lennart-rosta") === "stangd"; } catch (e) { /* utan lagring: visa */ }
      box.hidden = closed || !voteOpen(box);
      $("voteclose").addEventListener("click", () => {
        box.hidden = true;
        try { sessionStorage.setItem("lennart-rosta", "stangd"); } catch (e) { /* bara den här gången */ }
      });
      // Nedräkning: dagar kvar till och med 13 december (data-end är midnatt efter sista dagen)
      const left = Math.ceil((Number(box.dataset.end) - Date.now()) / 86400000);
      // Nedräkningen syns först de sista fem dagarna (Marcus, 2026-12-01)
      $("voteleft").textContent = left <= 1 ? L.vote_last : left <= 5 ? fmt(L.vote_days, { n: left }) : "";
      // Dela: telefonens egen delningsmeny, annars kopieras länken
      const share = $("voteshare"), label = share.querySelector("span"), orig = label.textContent;
      share.addEventListener("click", async () => {
        const data = { title: L.share_title, text: L.share_text, url: location.origin + L.routes.live };
        if (navigator.share) { try { await navigator.share(data); } catch (e) { /* avbrutet */ } return; }
        try { await navigator.clipboard.writeText(data.url); label.textContent = L.link_copied; setTimeout(() => { label.textContent = orig; }, 2500); }
        catch (e) { prompt("", data.url); }
      });
    })();

    // ---------- repris: när stationen vilar spelas tidigare besök i livebilden (2026-11-30) ----------
    // Först klippen som valts till Highlights i loggen, annars de senaste besöken med klipp. Varje klipp
    // visas från några sekunder före beslutet, med kamera 2 i hörnet när den finns (bara på större skärmar,
    // så att mobilen inte laddar två videor). Pausrutan ligger kvar under, om inget klipp går att spela.
    let replayOn = false, replayList = [], replayIdx = 0, replayTimer = null, replayToken = 0, replaySync = null;
    let replayFails = 0, replayBlocked = false;
    const rp = { box: $("replay"), main: $("rpmain"), pipBox: $("rppip"), pip: $("rppipvideo"), angle: $("rpangle") };
    // Ändra kameravinkel i reprisen: rpSwap = kamera 2 stor. Valet gäller tills sidan laddas om.
    let rpSwap = false, rpCur = null, rpEnds = 0;
    const RP_BEFORE = 4, RP_LEN = 14;       // sekunder före beslutet, och hur länge varje klipp visas
    async function replayStart() {
      if (replayOn || replayBlocked || document.hidden) return;
      const calm = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (calm || (navigator.connection && navigator.connection.saveData)) return;
      replayOn = true;
      const token = ++replayToken;
      replayList = await getHighlights();
      if (token !== replayToken) return;
      if (!replayList.length || token !== replayToken) { replayOn = false; return; }
      replayIdx = 0; replayFails = 0;
      replayPlay(token);
    }
    // at och left används när besökaren byter vinkel mitt i ett klipp: fortsätt på samma ögonblick
    // (sekunder sedan 1970) och visa klippet så länge det hade kvar.
    function replayPlay(token, at = null, left = null) {
      if (token !== replayToken) return;
      const e = replayList[replayIdx % replayList.length];
      const v = e.videos, two = !!(v.cam1 && v.cam2);
      const mainCam = two ? (rpSwap ? "cam2" : "cam1") : (v.cam1 ? "cam1" : "cam2");
      // Den andra kameran i hörnet. Kamera 2 på mobilen bara med den lätta kopian (pip), så att telefonen inte
      // laddar 720p-originalet. Kamera 1 har ingen lätt kopia, så den visas i hörnet bara på större skärmar.
      const other = !two ? null : mainCam === "cam1" ? (innerWidth > 600 || v.cam2.pip ? "cam2" : null)
        : (innerWidth > 600 ? "cam1" : null);
      rpCur = { v, mainCam, started: false };
      rp.angle.hidden = !two;
      rp.angle.setAttribute("aria-pressed", String(mainCam === "cam2"));
      if (other) rp.pipBox.querySelector(".piplabel").textContent = other === "cam1" ? "CAM 01" : "CAM 02";
      const from = at != null ? Math.max(0, at - v[mainCam].start) : Math.max(0, e.t - v[mainCam].start - RP_BEFORE);
      const offset = other ? v[mainCam].start - v[other].start : 0;     // lilla = stora + offset
      let started = false, retried = false;
      // Texterna och rutan byts först när klippet faktiskt spelar, så att inget blinkar förbi om ett klipp
      // inte går att spela. Under tiden syns pausrutan.
      function begin() {
        if (started || token !== replayToken) return;
        started = true; replayFails = 0; rpCur.started = true;
        const camName = (L[mainCam] || mainCam).toUpperCase();
        $("rplabel").textContent = innerWidth > 600 ? camName : camName.split(" · ")[0];   // skylten nere säger REPRIS
        $("rptime").textContent = shortStamp(e.t).toUpperCase();
        const rpcap = $("rpcap");
        rpcap.href = caseUrl(e.id);
        // På mobilen utan "Se besöket", så att texten får plats bredvid knappen Byt vinkel. Hela texten är länken.
        const see = innerWidth > 600 ? ` · ${L.replay_see}` : "";
        rpcap.textContent = e.title ? `${e.title}${see} →` : `${e.kind === "denied" ? e.who[lang] : "Lennart"} · ${nutRef(e)}${see} →`;
        rp.box.hidden = false;
        // Texterna nere till vänster får inte gå in under knappen nere till höger (--rpbtn i lss.css).
        rp.box.style.setProperty("--rpbtn", two ? `${rp.angle.offsetWidth + 16}px` : "0px");
        if (other) { rp.pip.currentTime = rp.main.currentTime + offset; rp.pip.play().catch(() => {}); }
        const len = left ?? RP_LEN, bar = $("rpbar");
        bar.style.transition = "none"; bar.style.width = `${(1 - len / RP_LEN) * 100}%`; void bar.offsetWidth;
        bar.style.transition = `width ${len}s linear`; bar.style.width = "100%";
        clearTimeout(replayTimer);
        rpEnds = Date.now() + len * 1000;
        replayTimer = setTimeout(() => replayNext(token), len * 1000);
      }
      // Den stora startar direkt (Safari på iPhone laddar inte en video som inte ombetts spela) och ställs på
      // rätt ställe när den vet sin längd. Rutan visas när den spelar. Den lilla (bara på större skärmar)
      // ställs efter den stora och rättas om den glider mer än SYNC_TOL, så att de går i takt även vid första
      // besöket, när klippen inte finns i webbläsarens cache än.
      function startMain(url) {
        rp.main.onloadedmetadata = () => { if (from > 0.05) rp.main.currentTime = from; };
        rp.main.onplaying = begin;
        rp.main.src = url; rp.main.load();
        rp.main.play().catch(err => {
          // Webbläsaren låter inte videon spela av sig själv (till exempel energisparläge på iPhone): visa pausrutan.
          if (err && err.name === "NotAllowedError") replayGiveUp();
        });
      }
      rp.main.onerror = () => {
        if (token !== replayToken) return;
        if (!retried) { retried = true; startMain(`${v[mainCam].url}?f=1`); return; }   // förbi ett trasigt svar i cachen
        replayFail(token);
      };
      rp.main.onended = () => replayNext(token);
      rp.main.onwaiting = () => { if (!rp.pip.paused) rp.pip.pause(); };   // den lilla väntar när den stora buffrar
      startMain(v[mainCam].url);
      if (other) {
        rp.pipBox.hidden = true;                      // visas först när den spelar, i takt med den stora
        rp.pip.onplaying = () => {
          release();
          if (token !== replayToken || !rp.pipBox.hidden) return;
          const want = rp.main.currentTime + offset;
          if (Math.abs(rp.pip.currentTime - want) > SYNC_TOL) {
            rp.pip.addEventListener("seeked", () => { if (token === replayToken) rp.pipBox.hidden = false; }, { once: true });
            rp.pip.currentTime = want;
          } else rp.pipBox.hidden = false;
        };
        rp.pip.onloadedmetadata = () => { rp.pip.currentTime = Math.max(0, rp.main.currentTime + offset); if (started) rp.pip.play().catch(() => {}); };
        rp.pip.onerror = () => { rp.pipBox.hidden = true; rp.pip.removeAttribute("src"); };
        // Buffrar den lilla väntar den stora, högst 3 s (samma som i loggens spelare).
        // Högst två gånger per klipp, och inte när den lilla buffrar för att den just flyttats (samma slinga som i loggens
        // spelare kunde annars uppstå över ett segt nät, 2026-12-09).
        let held = false, holdTimer = null, holds = 0;
        const release = () => { if (!held) return; held = false; clearTimeout(holdTimer); if (token === replayToken) rp.main.play().catch(() => {}); };
        rp.pip.onwaiting = () => {
          if (token !== replayToken || rp.pipBox.hidden || rp.main.paused || rp.pip.seeking || holds >= 2 || Date.now() - lastSeek < 3000) return;
          holds++; held = true; rp.main.pause(); clearTimeout(holdTimer); holdTimer = setTimeout(release, 3000);
        };
        rp.pip.oncanplay = release;
        rp.pip.src = v[other].pip || v[other].url; rp.pip.load();   // den lätta kopian när den finns
      } else { rp.pipBox.hidden = true; rp.pip.onerror = null; rp.pip.pause(); rp.pip.removeAttribute("src"); rp.pip.load(); }
      // Spelar den stora inte inom 20 s: nästa klipp.
      clearTimeout(replayTimer);
      replayTimer = setTimeout(() => { if (!started) replayFail(token); }, 20000);
      let lastSeek = 0;
      clearInterval(replaySync);
      replaySync = other ? setInterval(() => {
        if (token !== replayToken || !started || !rp.pip.getAttribute("src") || rp.pip.readyState < 1 || rp.pip.seeking) return;
        const want = rp.main.currentTime + offset;
        if (Math.abs(rp.pip.currentTime - want) > SYNC_TOL && Date.now() - lastSeek > 2000) { rp.pip.currentTime = want; lastSeek = Date.now(); }
        const running = !rp.main.paused && rp.main.readyState >= 3;   // inte medan den stora buffrar
        if (running && rp.pip.paused) rp.pip.play().catch(() => {});
        else if (!running && !rp.pip.paused) rp.pip.pause();
      }, 500) : null;
    }
    // Ett klipp gick inte att spela: vänta lite och ta nästa. Går tre i rad (eller alla) inte att spela
    // ger reprisen upp, och pausrutan visas i stället (till nästa gång sidan laddas).
    function replayFail(token) {
      if (token !== replayToken || !replayOn) return;
      replayFails++;
      if (replayFails >= Math.min(3, replayList.length)) { replayGiveUp(); return; }
      clearTimeout(replayTimer);
      replayTimer = setTimeout(() => replayNext(token), 1500);
    }
    function replayGiveUp() { replayBlocked = true; replayStop(); }
    // Byt vinkel mitt i klippet: samma ögonblick, samma tid kvar, och sedan samma vinkel för resten av klippen.
    rp.angle.addEventListener("click", () => {
      if (!replayOn || !rpCur) return;
      rpSwap = !rpSwap;
      const c = rpCur, at = c.started ? c.v[c.mainCam].start + rp.main.currentTime : null;
      const left = c.started ? Math.max(2, (rpEnds - Date.now()) / 1000) : null;
      replayPlay(++replayToken, at, left);
    });
    function replayNext(token) {
      if (token !== replayToken || !replayOn) return;
      clearTimeout(replayTimer);
      replayIdx++;
      replayPlay(token);
    }
    function replayStop() {
      if (!replayOn) return;
      replayOn = false; replayToken++;
      clearTimeout(replayTimer); clearInterval(replaySync);
      rp.box.hidden = true;
      for (const el of [rp.main, rp.pip]) { el.onloadedmetadata = el.onerror = el.onended = el.onseeked = el.onplaying = el.onwaiting = el.oncanplay = null; el.pause(); el.removeAttribute("src"); el.load(); }
    }
    let hlsLoading = null;
    function loadHls() {
      if (window.Hls) return Promise.resolve();
      return hlsLoading ||= new Promise((ok, fail) => {
        const el = document.createElement("script"); el.src = "/static/hls.light.min.js";
        el.onload = ok; el.onerror = fail; document.head.append(el);
      });
    }
    function startMjpeg() {
      mode = "mjpeg";
      img.onload = () => { img.hidden = false; playing(); };
      img.onerror = () => { if (watching) stopPause(); };
      img.src = `/live.mjpg?s=${sid}&t=${Date.now()}`;
    }
    function fallback() {
      if (!watching) return;
      if (oneVideo && swapped) { setSwap(false); return; }   // kamera 2 slutade: tillbaka till kamera 1
      stopMedia(); startMjpeg();
    }
    async function startHls() {
      mode = "hls";
      // I envideoläget spelar huvudbilden kamera 2 när besökaren bytt vinkel (se nedan).
      const url = oneVideo && swapped ? "/cam2/live.m3u8" : `/hls/live.m3u8?s=${sid}`;
      video.onplaying = () => { video.hidden = false; playing(); };
      video.onerror = fallback;
      // hls.js i första hand: den vet vilken tid i videon som visas, så att rutorna hamnar rätt.
      try { await loadHls(); } catch (e) { /* prova webbläsarens egen */ }
      if (!watching || mode !== "hls") return;
      if (window.Hls && Hls.isSupported()) {
        player = new Hls({ liveSyncDurationCount: 2, liveMaxLatencyDurationCount: 5, maxBufferLength: 10, backBufferLength: 10 });
        player.on(Hls.Events.ERROR, (_e, d) => { if (d.fatal) fallback(); });
        player.loadSource(url);
        player.attachMedia(video);
      } else if (video.canPlayType("application/vnd.apple.mpegurl")) {
        video.src = url;
      } else { fallback(); return; }
      video.play().catch(() => {});
      // Har videon inte börjat inom 12 s (vissa TV-apparater klarar inte strömmen): visa bilder i stället.
      clearTimeout(hlsTimer);
      hlsTimer = setTimeout(() => {
        if (!watching || mode !== "hls" || video.currentTime > 0) return;
        if (oneVideo && swapped) { setSwap(false); return; }
        hlsBroken = true; fallback();
        setTimeout(() => { hlsBroken = false; }, 600000);   // prova videon igen om tio minuter
      }, 12000);
    }
    function startMain() {
      if (oneVideo && swapped) startHls();
      else if (live.hls && live.hls.available && !hlsBroken) startHls(); else startMjpeg();
    }
    // ---------- kamera 2: bild i bilden (PiP) ----------
    // Syns när kamera 2 sänder och admin har slagit på Visa kamera 2 publikt. Klick byter vinkel:
    // kamera 2 blir stor, och kamera 1 visas som en liten bild som ritas av från huvudbilden.
    //
    // Envideoläget: många TV-apparaters webbläsare kan bara avkoda en video åt gången. Där spelar
    // huvudbilden den valda kameran som video, och den lilla bilden visar en stillbild av den andra
    // kameran som byts varannan sekund (server/stills.py). Läget slås på av sig självt för kända
    // TV-webbläsare, eller när huvudbilden fryser så fort kamera 2 startar. ?envideo=1 / ?envideo=0 tvingar.
    const pip = $("pip"), pipVideo = $("pipvideo"), thumb = $("pipthumb");
    const pipLabel = pip.querySelector(".piplabel");
    // Minimerad kamera 2 (2026-12-16): den lilla bilden blir en knapp "CAM 02" i hörnet, som tar tillbaka den.
    // Förut tog krysset bort kamera 2 tills sidan laddades om. Valet sparas i webbläsaren.
    let pipPlayer = null, pipOn = false, swapped = false, pipClosed = false;
    try { pipClosed = localStorage.getItem("lss_pipmin") === "1"; } catch (e) { /* utan lagring: inte minimerad */ }
    let autoSwapped = false, userChose = false, cam2Quiet = 0, cam2Motion = false;
    const TV_UA = /SMART-?TV|SmartTV|Tizen|Web0S|webOS|NetCast|BRAVIA|HbbTV|AFT[A-Z]|Android TV|GoogleTV|Roku|VIDAA|NETTV|Viera|AQUOS|DTV/i;
    let oneVideo = TV_UA.test(navigator.userAgent);
    // Bara ett eget val med ?envideo= sparas (lennart-envideo2). Det gamla värdet (lennart-envideo) sattes också
    // av sig självt när livebilden frös, till exempel när stationens uppladdning låg efter, och tas bort (2026-12-03).
    try {
      localStorage.removeItem("lennart-envideo");
      const forced = new URLSearchParams(location.search).get("envideo");
      if (forced === "1" || forced === "0") localStorage.setItem("lennart-envideo2", forced);
      const saved = localStorage.getItem("lennart-envideo2");
      if (saved === "1" || saved === "0") oneVideo = saved === "1";
    } catch (e) { /* utan lagring: gissningen ovan gäller */ }
    let still = null, stillTimer = null, stillAt = 0;
    function setSwap(on, auto = false) {
      const changed = on !== swapped;
      swapped = on; autoSwapped = on && auto;
      monitor.classList.toggle(oneVideo ? "swapone" : "swapped", on);
      $("camlabel").textContent = on ? `${L.cam2}${auto ? ` · ${L.auto}` : ""}` : L.cam1;
      if (oneVideo) {
        pipLabel.textContent = on ? "CAM 01" : "CAM 02";
        // Den gamla stillbilden är från den andra kameran: göm den lilla bilden tills rätt kameras bild finns.
        if (changed) pip.hidden = true;
        if (changed && watching && mode) { showMsg(L.waking, ""); startMain(); }
        if (pipOn) stillLoad();
      }
    }
    function stillLoad() {
      // Den nya bilden laddas vid sidan av och byts in först när den är klar, så att det inte blinkar.
      const next = new Image();
      const forSwap = swapped;
      next.onload = () => { if (!pipOn || !oneVideo || forSwap !== swapped) return; still.src = next.src; stillAt = Date.now(); if (!pipClosed) pip.hidden = false; };
      // Ingen bild från den kameran just nu (till exempel 404 när kamera 1 inte sänder): göm hellre den lilla bilden
      // än visar en gammal bild från fel kamera.
      next.onerror = () => { if (forSwap === swapped && Date.now() - stillAt > 6000) pip.hidden = true; };
      next.src = `${forSwap ? "/hls/still.jpg" : "/cam2/still.jpg"}?t=${Date.now()}`;
    }
    function pipStop() {
      pipOn = false;
      if (pipPlayer) { pipPlayer.destroy(); pipPlayer = null; }
      pipVideo.onplaying = null; pipVideo.removeAttribute("src"); pipVideo.load();
      clearInterval(stillTimer); stillTimer = null;
      pip.hidden = true; setSwap(false);
    }
    async function pipStart() {
      pipOn = true;
      if (oneVideo) {
        if (!still) { still = document.createElement("img"); still.className = "pipstill"; still.alt = ""; pip.prepend(still); }
        pipVideo.hidden = true; still.hidden = false;
        stillLoad(); stillTimer = setInterval(stillLoad, 2000);
        return;
      }
      if (still) still.hidden = true;
      pipVideo.hidden = false;
      try { await loadHls(); } catch (e) { /* prova webbläsarens egen */ }
      if (!pipOn) return;
      pipVideo.onplaying = () => { if (pipOn && !pipClosed) pip.hidden = false; };
      if (window.Hls && Hls.isSupported()) {
        pipPlayer = new Hls({ liveSyncDurationCount: 2, maxBufferLength: 10, backBufferLength: 10 });
        pipPlayer.on(Hls.Events.ERROR, (_e, d) => { if (d.fatal) pipStop(); });
        pipPlayer.loadSource("/cam2/live.m3u8"); pipPlayer.attachMedia(pipVideo);
      } else if (pipVideo.canPlayType("application/vnd.apple.mpegurl")) pipVideo.src = "/cam2/live.m3u8";
      else { pipOn = false; return; }
      pipVideo.play().catch(() => {});
    }
    function pipUpdate() {
      const want = !!(live.cam2 && watching && !document.hidden && !pipClosed);
      if (want && !pipOn) pipStart(); else if (!want && pipOn) pipStop();
      $("piprestore").hidden = !(pipClosed && live.cam2 && watching);
    }
    // Ett eget klick vinner: då byter sidan inte vinkel automatiskt längre för den här besökaren.
    pip.addEventListener("click", e => {
      if (e.target.closest("#pipclose, #pipthumb")) return;
      if (oneVideo) { userChose = true; setSwap(!swapped); }   // den lilla bilden visar alltid den andra kameran
      else if (!swapped) { userChose = true; setSwap(true); }
    });
    // Ändra kameravinkel: syns bara när båda kamerorna spelar (den lilla bilden finns, eller kamera 2 är stor).
    const anglebtn = $("anglebtn");
    function angleUpdate() { anglebtn.hidden = !(pipOn && (!pip.hidden || swapped)); }
    anglebtn.addEventListener("click", () => { userChose = true; setSwap(!swapped); angleUpdate(); });
    setInterval(angleUpdate, 500);
    // Frågar huvudbilden när kamera 2 startar? Då kan webbläsaren bara spela en video: byt till envideoläget.
    let lastMain = -1, lastPip = -1, stuck = 0;
    setInterval(() => {
      if (oneVideo || !pipOn || !watching || mode !== "hls" || document.hidden || swapped) { stuck = 0; return; }
      const mainMoved = video.currentTime !== lastMain, pipMoved = pipVideo.currentTime !== lastPip;
      lastMain = video.currentTime; lastPip = pipVideo.currentTime;
      // Fryser huvudbilden medan kamera 2 rullar, och stationen samtidigt skickar färsk video, är det webbläsaren som
      // inte klarar två videor. Ligger stationens video efter (som 2026-12-03) är det inte webbläsarens fel.
      const fresh = live.hls && live.hls.available && live.hls.age_s != null && live.hls.age_s <= 6;
      stuck = !mainMoved && pipMoved && pipVideo.currentTime > 0 && fresh ? stuck + 1 : 0;
      if (stuck < 3) return;
      oneVideo = true; stuck = 0;          // bara den här sidvisningen, sparas inte (2026-12-03)
      pipStop(); showMsg(L.waking, ""); startMain(); pipUpdate();
    }, 2000);
    // ---------- kamera 1 och 2 i takt ----------
    // Båda strömmarna har klockslag (PROGRAM-DATE-TIME): kamera 1 stationens klocka när bilden togs,
    // kamera 2 serverns klocka när biten blev klar, ca 4,8 s efter bilden (CAM2_LAG_S, uppmätt 2026-11-30,
    // samma värde som i server/cam2.py). Den kamera som visar en senare stund saktas ner lite,
    // eller hoppar tillbaka om skillnaden är stor, så att båda visar samma ögonblick.
    const CAM2_LAG_S = 4.8;
    function wallOf(el, pl, lag) {
      if (pl && pl.playingDate) return pl.playingDate.getTime() / 1000 - lag;
      const s = el.getStartDate ? el.getStartDate().getTime() : NaN;
      return !isNaN(s) && s > 0 ? s / 1000 + el.currentTime - lag : NaN;
    }
    function inBuffer(el, t) {
      for (let i = 0; i < el.buffered.length; i++) if (t >= el.buffered.start(i) + 0.1 && t <= el.buffered.end(i) - 0.3) return true;
      return false;
    }
    let syncInfo = null;   // senaste skillnaden, för testerna
    setInterval(() => {
      const rates = () => { video.playbackRate = 1; pipVideo.playbackRate = 1; };
      if (oneVideo || !pipOn || !watching || mode !== "hls" || document.hidden || video.paused || pipVideo.paused) { rates(); return; }
      const a = wallOf(video, player, 0), b = wallOf(pipVideo, pipPlayer, CAM2_LAG_S);
      if (isNaN(a) || isNaN(b)) return;
      const d = b - a;                                     // över 0: kamera 2 visar en senare stund
      const ahead = d > 0 ? pipVideo : video, behind = d > 0 ? video : pipVideo, gap = Math.abs(d);
      syncInfo = { d: Math.round(d * 100) / 100, at: Date.now() };
      if (gap < 0.25) { rates(); return; }
      if (gap > 1.5) {
        rates();
        if (inBuffer(ahead, ahead.currentTime - gap)) ahead.currentTime -= gap;          // tillbaka i den som ligger före
        else if (inBuffer(behind, behind.currentTime + gap)) behind.currentTime += gap;  // eller fram i den som ligger efter
        return;
      }
      ahead.playbackRate = 0.9; behind.playbackRate = 1;
    }, 1000);
    window.__liveSync = () => syncInfo;
    thumb.addEventListener("click", e => { e.stopPropagation(); userChose = true; setSwap(false); });
    // Rörelse på kamera 2: hämtas ofta medan den lilla bilden syns.
    setInterval(async () => {
      if (!pipOn || document.hidden) return;
      try {
        const info = await getJSON("/api/live/info");
        cam2Motion = !!info.cam2_motion; live.cam2 = info.cam2;
        pip.classList.toggle("moving", cam2Motion);
        if (!info.cam2) { pipUpdate(); return; }
        // Byt till kamera 2 när den ser rörelse och kamera 1 inte ser något djur, och tillbaka när det lugnat sig.
        const mainBusy = looks.some(lk => lk.items.length && lk.t > Date.now() / 1000 + clockOffset - 8);
        cam2Quiet = cam2Motion ? 0 : cam2Quiet + 1;
        if (!userChose && !swapped && cam2Motion && !mainBusy) setSwap(true, true);
        else if (!userChose && autoSwapped && (cam2Quiet >= 3 || mainBusy)) setSwap(false);
      } catch (e) { /* nästa gång */ }
    }, 3000);
    function pipMinimize(on) {
      pipClosed = on;
      try { if (on) localStorage.setItem("lss_pipmin", "1"); else localStorage.removeItem("lss_pipmin"); } catch (e) { /* bara den här gången */ }
      if (on) pipStop();
      pipUpdate();
    }
    $("pipclose").addEventListener("click", e => { e.stopPropagation(); pipMinimize(true); });
    $("piprestore").addEventListener("click", e => { e.stopPropagation(); pipMinimize(false); });
    setInterval(() => {   // den lilla bilden av kamera 1 medan kamera 2 är stor
      if (!swapped || oneVideo) return;
      const el = mode === "hls" ? video : img;
      if (!(el.videoWidth || el.naturalWidth)) return;
      try {
        const tc = thumb.getContext("2d");
        tc.drawImage(el, 0, 0, thumb.width, thumb.height);
        tc.fillStyle = "rgba(0,0,0,.16)";             // samma ränder som på den stora bilden
        for (let y = 0; y < thumb.height; y += 3) tc.fillRect(0, y, thumb.width, 1);
      } catch (e) { /* nästa gång */ }
    }, 200);

    // Livetecknet: REC-pricken blinkar i takt med videon som syns och blir STÅR STILL när den fryser
    // (static/livetecken.js). MJPEG säger inget om varje bild, så där används serverns senaste bild.
    const mjpegAge = () => ({ age: live.last_frame_age_s == null ? null : live.last_frame_age_s + (Date.now() - liveAt) / 1000, limit: 16 });
    if (window.Livetecken) {
      Livetecken.watch($("osdrec"), () => {
        if (!watching || !mode || !msg.hidden) return null;
        if (swapped && !oneVideo) return pipVideo;            // kamera 2 täcker bilden
        return mode === "hls" ? video : mjpegAge();
      }, { live: "REC", still: L.still });
      Livetecken.watch(pip.querySelector(".pipdot"), () => {
        if (!pipOn || pip.hidden) return null;
        if (oneVideo) return { age: stillAt ? (Date.now() - stillAt) / 1000 : null };
        if (swapped) return mode === "hls" ? video : mjpegAge();   // den lilla bilden är kamera 1
        return pipVideo;
      });
    }

    function startLive() {
      if (watching || document.hidden || !live.enabled || !stationOnline) return;
      watching = true; startedAt = Date.now();
      showMsg(L.waking, "");
      startMain();
    }
    function note() {
      // Texten om enskilda bilder under livebilden togs bort 2026-12-03 (Marcus). Raden finns kvar, tom.
      $("livenote").textContent = "";
    }
    function showStats() {
      const st = live.stats || {};
      // Besökare nu syns för alla från NOW_MIN besökare, under det bara för inloggad admin (Marcus, 2026-12-02).
      const nowN = live.online ?? live.viewers ?? 0;
      $("st-now").textContent = num(nowN);
      const showNow = nowN >= NOW_MIN || adminSeen;
      $("st-nowbox").hidden = !showNow;
      $("st-nowbox").parentElement.classList.toggle("two", !showNow);
      $("st-total").textContent = num(st.visitors || 0);
      $("st-peak").textContent = num(st.peak);
      $("st-note").textContent = st.visitors_since ? fmt(L.st_note, { since: fDateY.format(new Date(st.visitors_since)) }) : "";
      $("viewerspanel").hidden = !(st.visitors > 0);   // nollor överallt ser tomt ut
      header(live, stationOnline);
    }
    let noPicAt = 0;
    const pictureHint = () => !!(live.hls && live.hls.available) || (live.last_frame_age_s != null && live.last_frame_age_s < 15);
    async function refreshLive() {
      try {
        const [info, st] = await Promise.all([getJSON(`/api/live/info?s=${sid}${document.hidden ? "&h=1" : ""}&t=${Date.now()}`), getJSON("/api/status")]);
        live = info; liveAt = Date.now(); stationOnline = st.online; seenAgo = st.seen_ago_s;
        NewYear.remote(info.nyar_test);
        if (watching && !live.enabled) stopPause();
        else if (watching && !stationOnline) stopPause();
        else if (watching && mode === "mjpeg" && live.hls && live.hls.available && !hlsBroken) { watching = false; stopMedia(); startLive(); }
        else if (watching && mode === "hls" && live.hls && !live.hls.available && !(oneVideo && swapped)) { watching = false; stopMedia(); startLive(); }
        else if (watching && mode === "mjpeg" && Date.now() - startedAt > 30000 && live.last_frame_age_s != null
                 && live.last_frame_age_s > 20 + 2 * (live.idle_s || 3)) { noPicAt = Date.now(); stopPause(); }
        // Stationen hörs av men ingen bild kommer (till exempel strax efter att strömmen dragits ur, då den
        // räknas som online i två minuter till): visa pausen och reprisen i stället för VÄCKER KAMERAN.
        else if (watching && !msg.hidden && Date.now() - startedAt > 20000) { noPicAt = Date.now(); stopPause(); }
        if (!watching && !document.hidden) {
          if (!live.enabled) showPause();
          else if (!stationOnline) showPause();
          // Nyss utan bild: vänta på tecken på bild (videoström eller färska bilder), men försök ändå var 5:e minut
          else if (noPicAt && !pictureHint() && Date.now() - noPicAt < 300000) showPause();
          else { noPicAt = 0; startLive(); }
        }
        note(); showStats(); pipUpdate();
      } catch (e) { /* försök igen */ }
    }

    // ---------- rutorna ----------
    // AI-rutorna visas alltid (knappen för att stänga av dem byttes mot Ändra kameravinkel 2026-11-30).
    let looks = [], lastLook = 0, clockOffset = 0;
    const showBoxes = true;
    async function pollLooks() {
      if (!watching || !showBoxes || document.hidden) return;
      try {
        const r = await getJSON(`/api/live/sightings?since=${lastLook}`);
        clockOffset = r.now - Date.now() / 1000;
        NewYear.remote(r.nyar_test);
        for (const lk of r.looks) {
          looks.push(lk); lastLook = Math.max(lastLook, lk.t);
        }
        looks = looks.filter(lk => lk.t > r.now - 30);
      } catch (e) { /* nästa gång */ }
    }
    setInterval(pollLooks, 1000);
    function shownTime() {
      // Stationens klocka för bilden som visas just nu. Videon ligger några sekunder efter.
      if (mode === "hls") {
        if (player && player.playingDate) return player.playingDate.getTime() / 1000;
        const start = video.getStartDate ? video.getStartDate().getTime() : NaN;
        if (!isNaN(start) && start > 0) return start / 1000 + video.currentTime;
        return Date.now() / 1000 + clockOffset - 6;
      }
      return Date.now() / 1000 + clockOffset - 0.7;
    }
    const words = { squirrel: L.squirrel, unknown: L.unknown, person: L.person, lang };
    let lastDraw = 0;
    function drawBoxes(ts) {
      requestAnimationFrame(drawBoxes);
      if (ts - lastDraw < 100) return;
      lastDraw = ts;
      const { ctx, cw, ch } = Detbox.prepare($("boxes"));
      const t = watching && mode && msg.hidden ? shownTime() : Date.now() / 1000 + clockOffset;
      $("osdclock").textContent = clockS(t);
      const ai = $("osdai");
      if (!watching || !showBoxes || !mode || !msg.hidden) { ai.hidden = true; return; }
      let look = null;
      for (const lk of looks) if (lk.t <= t + 0.2 && t - lk.t < 1.6 && (!look || lk.t > look.t)) look = lk;
      // Raden i bilden visar hur många djur AI:n ser just nu. Ser den inget syns raden inte alls
      // (Marcus 2026-11-30: "INGET I BILD" behövs inte).
      const n = look ? look.items.length : 0;
      ai.hidden = n === 0;
      if (n) ai.textContent = n === 1 ? L.ai_one : L.ai_many.replace("{n}", n);
      if (!look) return;
      const el = mode === "hls" ? video : img;
      const contain = document.fullscreenElement === monitor;
      const rect = Detbox.fit(cw, ch, el.videoWidth || el.naturalWidth, el.videoHeight || el.naturalHeight, contain);
      if (rect) Detbox.draw(ctx, rect, look.items, words);
    }
    requestAnimationFrame(drawBoxes);

    // ---------- helskärm ----------
    $("fsbtn").addEventListener("click", () => {
      if (document.fullscreenElement) { document.exitFullscreen(); return; }
      if (monitor.requestFullscreen) monitor.requestFullscreen().catch(() => {});
      else if (video.webkitEnterFullscreen && !video.hidden) video.webkitEnterFullscreen();
    });
    if (!monitor.requestFullscreen && !video.webkitEnterFullscreen) $("fsbtn").hidden = true;

    // ---------- första besöket ----------
    try { if (!localStorage.getItem("lennart-intro")) $("intro").hidden = false; } catch (e) { $("intro").hidden = false; }
    $("introclose").addEventListener("click", () => {
      $("intro").hidden = true;
      try { localStorage.setItem("lennart-intro", "sett"); } catch (e) {}
    });

    // ---------- stämpeln, briefingen och dagens läge ----------
    let today = null, stampKey = null;
    const SHOW_S = { granted: 20, denied: 15, timeout: 30 };   // som skärmen på stationen
    // Timeoutsidorna, som timeout_screen() i pi/main.py: tre sidor, fyra sekunder var, rubrikens rader lika breda
    // (bredden i tecken, Liberation Mono har samma bredd på alla tecken) och texten mitt på skärmen.
    function timeoutStamp(page) {
      const fed = today.nuts, max = Math.max(today.nuts, today.max || 0);
      const pages = [[[L.to_a, L.to_b], []], [[`${fed}/${max}`, L.to_nuts], [L.to_given]], [[L.to_bowl, L.to_empty], [L.to_see]]];
      const [big, sub] = pages[page];
      const shortest = Math.min(...big.map(t => t.length));
      const share = Math.min(236 / 320, 0.6 * 46 * shortest / 320);   // radernas bredd som andel av skärmen
      const rows = big.map(t => `<span style="font-size:${(share * 100 / (0.6 * t.length)).toFixed(2)}cqw">${esc(t)}</span>`)
        .concat(sub.map(t => `<span class="s">${esc(t)}</span>`));
      const dots = [0, 1, 2].map(k => `<i${k === page ? ' class="on"' : ""}></i>`).join("");
      return `<span class="rows">${rows.join("")}</span><span class="dots">${dots}</span>`;
    }
    function tick() {
      if (!today) return;
      const now = Date.now() / 1000 + clockOffset;
      // Med video väntar stämpeln tills händelsen syns i bilden.
      const seen = watching && mode === "hls" && msg.hidden ? shownTime() + 0.5 : now;
      const e = today.last;
      let key, cls, big, sub;
      if (e && e.reason === "daylimit" && e.kind === "granted" && e.t <= seen && seen - e.t < SHOW_S.timeout) {
        const page = Math.floor((seen - e.t) / 4) % 3;
        key = `timeout:${e.id}:${page}`; cls = "timeout";
        big = timeoutStamp(page);
        sub = `${clock(e.t)} · ${eventText(e)}`;
      } else if (e && e.t <= seen && seen - e.t < SHOW_S[e.kind]) {
        key = `${e.kind}:${e.id}`; cls = e.kind;
        big = `<span>ACCESS</span><span>${e.kind === "granted" ? "GRANTED" : "DENIED"}</span>`;
        sub = `${clock(e.t)} · ${eventText(e)}`;
      } else if (NewYear.active(now)) {
        // Nyårsnatten 23.00–03.00: nedräkningen och fyrverkerierna, som på huset (NewYear ovan, pi/nyar.py)
        key = "nyar"; cls = "nyar";
        big = '<canvas class="nycanvas" aria-hidden="true"></canvas>';
        sub = NewYear.sub(now);
      } else if (!stationOnline && liveAt) {
        // Stationen hörs inte av: skärmen på huset är avstängd på riktigt
        key = "off"; cls = "waiting off";
        big = `<span>${esc(L.off1)}</span><span>${esc(L.off2)}</span>`;
        sub = L.off_sub;
      } else {
        key = "waiting"; cls = "waiting";
        // Skanner-linjen under texten, som på stationen (2026-12-23). em och small, så att span-reglerna inte gäller.
        big = `<span>${esc(L.waiting1)}</span><em class="scan" aria-hidden="true"><b><i></i></b><s></s></em><small class="scanlabel">${esc(L.scanning)}</small><span>${esc(L.waiting2)}</span>`;
        // Senaste besöket, kort: utan nöten (Marcus, 2026-12-01). Nekade behåller ärendenumret.
        sub = e ? `${L.latest} ${ago(now - e.t, e.t)} · ${e.kind === "denied" ? eventText(e) : L.ev_seen}` : L.none_yet;
      }
      const stamp = $("stamp");
      if (key !== stampKey) {
        const glitch = stampKey !== null;
        stampKey = key;
        stamp.className = `stamp ${cls}`;
        $("stampbig").innerHTML = big;
        if (key === "nyar") NewYear.start(stamp.querySelector(".nycanvas"), () => Date.now() / 1000 + clockOffset);
        else NewYear.stop();
        if (glitch) { stamp.classList.remove("glitch"); void stamp.offsetWidth; stamp.classList.add("glitch"); }
      }
      if ($("stampsub").textContent !== sub) $("stampsub").textContent = sub;
    }
    setInterval(tick, 500);
    // Skärmen på huset visar alltid stationens skärm. Knappen ▶ HIGHLIGHTS ovanför leder till loggens
    // Highlights (2026-12-01). Highlights som spelades inne i skärmen provades samma dag men togs bort:
    // det hände för mycket på startsidan.
    // "för 12 min sedan" den första timmen, sedan klockslaget.
    // Äldre än idag: "igår kl. 11.43" eller "30 nov kl. 11.43" (2026-12-01).
    function ago(s, t) {
      if (s < 60) return L.rel_now;
      if (s < 3600) return fmt(L.rel_min, { n: Math.floor(s / 60) });
      const nowS = Date.now() / 1000;
      if (dayKey(t) === dayKey(nowS)) return fmt(L.rel_clock, { t: clock(t) });
      if (dayKey(t) === dayKey(nowS - 86400)) return fmt(L.rel_yesterday, { t: clock(t) });
      return fmt(L.rel_date, { d: fShort.format(new Date(t * 1000)).replace(".", ""), t: clock(t) });
    }

    // ---------- Lennart är här! ----------
    // När Lennart blir insläppt medan sidan är öppen: en prick i flikens titel i 30 sekunder (räknat från när
    // fliken syns). Raden överst på sidan togs bort 2026-12-01: den tryckte ner hela sidan.
    const baseTitle = document.title;
    let knownLast = undefined, arrivalTimer = 0, arrivalOn = false;
    function arrival() {
      arrivalOn = true;
      document.title = `${L.arrival_title} · ${baseTitle}`;
      clearTimeout(arrivalTimer);
      if (!document.hidden) arrivalTimer = setTimeout(endArrival, 30000);
    }
    function endArrival() { arrivalOn = false; document.title = baseTitle; }
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden && arrivalOn) { clearTimeout(arrivalTimer); arrivalTimer = setTimeout(endArrival, 30000); }
    });
    function checkArrival() {
      const e = today.last;
      const id = e ? e.id : null;
      if (knownLast !== undefined && id && id !== knownLast && e.kind === "granted"
          && Date.now() / 1000 + clockOffset - e.t < 120) arrival();
      knownLast = id;
    }
    // Ibland glitchar skärmen av sig själv medan den väntar på besökare, som en äldre skärm ute i kylan.
    const calm = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    function idleGlitch() {
      const stamp = $("stamp");
      if (stampKey === "waiting" && !document.hidden && !calm) {
        stamp.classList.remove("glitch"); void stamp.offsetWidth; stamp.classList.add("glitch");
      }
      setTimeout(idleGlitch, 6000 + Math.random() * 14000);
    }
    setTimeout(idleGlitch, 3000 + Math.random() * 4000);
    async function refreshToday() {
      try {
        today = await getJSON("/api/today");
        $("briefing").textContent = today.briefing[lang];
        $("s-nuts").textContent = num(today.nuts);
        $("noticetext").textContent = today.notice || "";
        $("notice").querySelector(".noticelink")?.remove();
        const kind = today.notice_kind || "meddelande";      // rubriken: MEDDELANDE, INCIDENT, NYHET …
        $("noticelabel").textContent = L["nk_" + kind] || L.nk_meddelande;
        $("notice").classList.toggle("alert", kind === "incident" || kind === "varning");
        // Valfri länk efter meddelandet, till en sida på lennart.cam. Loggens adresser byts till engelska på /en.
        // Länken är en egen knapp längst till höger i rutan, inte en del av texten (Marcus 2026-12-16: "så nära texten").
        if (today.notice_link) {
          let href = today.notice_link.replace(/^https:\/\/lennart\.cam/, "");
          if (lang === "en") href = href.replace(/^\/logg(\/|$)/, "/en/log$1").replace(/^\/om-lennart$/, "/en/about");
          const a = document.createElement("a");
          a.className = "noticelink"; a.href = href; a.textContent = `${L.notice_more} →`;
          $("notice").append(a);
        }
        $("noticewrap").hidden = !today.notice;
        $("s-denied").textContent = num(today.denied);
        $("s-threat").textContent = L["threat_" + today.threat];
        $("s-threatbox").classList.toggle("calm", today.threat === "lag");
        const list = $("todaylog");
        list.innerHTML = today.recent.length ? today.recent.map(e => rowHtml(e, true)).join("")
          : `<li><p class="empty">${esc(L.empty_today)}</p></li>`;
        checkArrival();
        tick();
      } catch (e) { /* nästa gång */ }
    }
    refreshToday();
    // Var 5:e sekund när fliken syns, var 30:e annars, så att titeln hinner säga till om Lennart.
    let hiddenPolls = 0;
    setInterval(() => { if (!document.hidden || ++hiddenPolls % 6 === 0) refreshToday(); }, 5000);

    // Besökare nu: säg till när sidan stängs, laddas om eller göms, så att den inte räknas två gånger
    // (en omladdning får ett nytt id, och det gamla skulle annars räknas kvar i 25 sekunder).
    const leave = () => { try { navigator.sendBeacon(`/api/live/leave?s=${sid}`); } catch (e) { /* räknas bort efter 25 s */ } };
    addEventListener("pagehide", leave);
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) leave();
      if (document.hidden && replayOn) replayStop();   // börjar om när fliken syns igen (refreshLive)
      if (document.hidden && watching) { stopLive(L.nosignal, L.paused); pipUpdate(); }
      else if (!document.hidden) { refreshLive(); refreshToday(); }
    });
    refreshLive();
    setInterval(refreshLive, 10000);
    setupTest();
  }

  async function setupTest() {
    if (!(await isAdmin())) return;
    $("test").hidden = false;
    const buttons = document.querySelectorAll("#test button");
    buttons.forEach(b => b.addEventListener("click", async () => {
      const name = b.querySelector("b").textContent;
      buttons.forEach(x => x.disabled = true);
      $("testresult").textContent = fmt(L.test_sending, { name });
      try {
        const r = await fetch("/api/admin/servo", { method: "POST", headers: { "Content-Type": "application/json" }, body: b.dataset.cmd });
        const reply = await r.json();
        $("testresult").textContent = !r.ok ? fmt(L.test_failed, { why: reply.fel || r.status })
          : reply.varning ? fmt(L.test_warn, { why: reply.varning }) : fmt(L.test_sent, { name });
        if (r.status === 401) $("test").hidden = true;
      } catch (e) { $("testresult").textContent = L.test_noserver; }
      setTimeout(() => buttons.forEach(x => x.disabled = false), parseInt(b.dataset.wait || "3500", 10));
    }));
  }

  // =====================================================================
  // Loggen
  // =====================================================================
  // ---------- Spela dagen (2026-12-02): alla dagens klipp efter varandra, äldst först ----------
  // Varje klipp visas PD_LEN sekunder från PD_BEFORE sekunder före beslutet, som reprisen på startsidan.
  // Kamera 2 i hörnet hålls i takt med den stora, och Ändra kameravinkel gäller resten av dagen.
  const PD_BEFORE = 4, PD_LEN = 14;
  async function dayEvents(k, newest) {
    const out = [];
    let before = newest + 0.001;
    for (let i = 0; i < 20; i++) {
      const r = await getJSON(`/api/events?limit=100&before=${before}${adminQ(await isAdmin())}`);
      for (const e of r.events) if (dayKey(e.t) === k) out.push(e);
      const last = r.events[r.events.length - 1];
      if (!r.more || !last || dayKey(last.t) !== k) break;
      before = last.t;
    }
    return out.filter(e => e.videos && Object.keys(e.videos).length && !e.blocked).reverse();
  }
  async function playDay(k, newest) {
    const box = document.createElement("div");
    box.className = "pdbox";
    box.setAttribute("role", "dialog"); box.setAttribute("aria-modal", "true"); box.setAttribute("aria-label", L.pd_title);
    box.innerHTML = `<div class="pdinner">
        <div class="pdhead"><b>${esc(L.pd_title)}</b><span class="pdday"></span><button type="button" class="pdx" aria-label="${esc(L.pd_close)}">×</button></div>
        <div class="pdplayer"><video class="pdmain" muted playsinline preload="auto"></video>
          <span class="osd tl pdlabel"></span>
          <div class="pdpip" hidden><video muted playsinline preload="auto"></video><span class="piplabel"></span>
            <button type="button" class="evangle">${ANGLE_SVG}<span class="long">${esc(L.angle_btn)}</span><span class="short">${esc(L.angle_short)}</span></button></div>
          <p class="pdmsg">${esc(L.pd_loading)}</p>
          <div class="rpbar" aria-hidden="true"><i class="pdbar"></i></div></div>
        <div class="pdctl"><button type="button" class="btn pdprev" aria-label="${esc(L.pd_prev)}">⏮</button>
          <button type="button" class="btn primary pdplay">${esc(L.pd_pause)}</button>
          <button type="button" class="btn pdnext" aria-label="${esc(L.pd_next)}">⏭</button>
          <span class="pdof"></span><a class="pdcase" href="#">${esc(L.replay_see)} →</a></div></div>`;
    document.body.append(box);
    document.body.classList.add("pdopen");
    const q = sel => box.querySelector(sel);
    const main = q(".pdmain"), pipBox = q(".pdpip"), pip = pipBox.querySelector("video"), bar = q(".pdbar"), msg = q(".pdmsg");
    let list = [], idx = 0, swap = false, paused = false, rem = PD_LEN, endsAt = 0, timer = null, sync = null, token = 0, closed = false;
    const label = c => L[c] || c.toUpperCase();
    function close() {
      closed = true; token++; clearTimeout(timer); clearInterval(sync);
      for (const v of [main, pip]) { v.pause(); v.removeAttribute("src"); v.load(); }
      box.remove(); document.body.classList.remove("pdopen"); removeEventListener("keydown", onKey);
    }
    function onKey(ev) {
      if (ev.key === "Escape") close();
      else if (ev.key === "ArrowRight") go(idx + 1);
      else if (ev.key === "ArrowLeft") go(idx - 1);
      else if (ev.key === " " && ev.target === document.body) { ev.preventDefault(); togglePause(); }
    }
    addEventListener("keydown", onKey);
    q(".pdx").addEventListener("click", close);
    box.addEventListener("click", ev => { if (ev.target === box) close(); });
    q(".pdprev").addEventListener("click", () => go(idx - 1));
    q(".pdnext").addEventListener("click", () => go(idx + 1));
    q(".pdplay").addEventListener("click", togglePause);
    let cur = { main: "cam1", other: null };
    // Tid kvar av det här klippet: sparad när pausat, annars räknad från när det tar slut.
    const remainingNow = () => paused ? rem : Math.max(1, (endsAt - Date.now()) / 1000);
    // Ändra kameravinkel (i den lilla bilden): samma ögonblick, samma tid kvar, och sedan samma vinkel resten av dagen.
    pipBox.addEventListener("click", () => { swap = !swap; play(idx, list[idx].videos[cur.main].start + main.currentTime, remainingNow()); });
    function bar_(remaining) {
      bar.style.transition = "none"; bar.style.width = `${(1 - remaining / PD_LEN) * 100}%`; void bar.offsetWidth;
      if (!paused) { bar.style.transition = `width ${remaining}s linear`; bar.style.width = "100%"; }
    }
    function arm(remaining) {
      clearTimeout(timer); rem = remaining; endsAt = Date.now() + remaining * 1000; bar_(remaining);
      if (!paused) timer = setTimeout(() => go(idx + 1), remaining * 1000);
    }
    function togglePause() {
      paused = !paused;
      q(".pdplay").textContent = paused ? L.pd_play : L.pd_pause;
      if (paused) { rem = Math.max(1, (endsAt - Date.now()) / 1000); clearTimeout(timer); main.pause(); pip.pause(); bar_(rem); }
      else { main.play().catch(() => {}); arm(rem); }
    }
    function go(i) {
      if (!list.length) return;
      if (i >= list.length) { // slut: visa en fråga om att börja om
        token++; clearTimeout(timer); main.pause(); pip.pause(); msg.hidden = false; msg.textContent = L.pd_end;
        msg.onclick = () => { msg.onclick = null; go(0); }; return;
      }
      play(Math.max(0, i), null, PD_LEN);
    }
    function play(i, at, remaining) {
      const t = ++token; idx = i; msg.hidden = true; msg.onclick = null;
      const e = list[i], v = e.videos, two = !!(v.cam1 && v.cam2);
      const mainCam = two ? (swap ? "cam2" : "cam1") : (v.cam1 ? "cam1" : "cam2");
      const other = !two ? null : mainCam === "cam1" ? (innerWidth > 600 || v.cam2.pip ? "cam2" : null) : (innerWidth > 600 ? "cam1" : null);
      cur = { main: mainCam, other };
      // Klockslaget står bredvid kameran uppe till vänster, eftersom den lilla bilden ligger uppe till höger.
      q(".pdlabel").textContent = `${label(mainCam).split(" · ")[0]} · ${shortStamp(e.t).toUpperCase()}`;
      q(".pdof").textContent = fmt(L.pd_of, { i: i + 1, n: list.length });
      q(".pdcase").href = caseUrl(e.id);
      q(".pdprev").disabled = i === 0;
      pipBox.hidden = true;
      const from = at != null ? Math.max(0, at - v[mainCam].start) : Math.max(0, e.t - v[mainCam].start - PD_BEFORE);
      const offset = other ? v[mainCam].start - v[other].start : 0;
      main.onloadedmetadata = () => { if (t === token && from > 0.05) main.currentTime = from; };
      main.onplaying = () => { if (t === token) arm(remaining); main.onplaying = null; };
      main.onended = () => { if (t === token) go(idx + 1); };
      main.onerror = () => { if (t === token) setTimeout(() => { if (t === token) go(idx + 1); }, 800); };
      main.src = v[mainCam].url; main.load();
      if (!paused) main.play().catch(() => {});
      // En flytt av den lilla bilden tar en stund medan den stora spelar vidare. Därför siktar den så långt
      // framåt som förra flytten tog (som på händelsesidan), annars hamnar den en bit efter (0,1–0,15 s, 2026-12-16).
      let lastSeek = 0, lead = 0, seekAt = 0;
      const seekPip = want => {
        seekAt = performance.now(); lastSeek = Date.now();
        pip.currentTime = Math.max(0, Math.min(want + (main.paused ? 0 : lead), (pip.duration || v[other].dur) - 0.1));
      };
      pip.onseeked = () => { if (t === token && seekAt) { lead = Math.min(1, (performance.now() - seekAt) / 1000); seekAt = 0; } };
      // Utanför den lilla bildens klipp (den kameran startade senare eller slutade tidigare) göms den, i stället
      // för att stå still eller visa fel ögonblick. Den visas igen när den spelar i takt (pip.onplaying).
      const outside = want => want < 0 || want > (pip.duration || v[other].dur);
      if (other) {
        pipBox.querySelector(".piplabel").textContent = label(other).split(" · ")[0];
        pip.onplaying = () => {
          if (t !== token || !pipBox.hidden) return;
          const want = main.currentTime + offset;
          if (outside(want)) { pip.pause(); return; }
          if (Math.abs(pip.currentTime - want) > SYNC_TOL) {
            pip.addEventListener("seeked", () => { if (t === token) pipBox.hidden = false; }, { once: true });
            seekPip(want);
          } else pipBox.hidden = false;
        };
        pip.onerror = () => { pipBox.hidden = true; };
        pip.src = v[other].pip || v[other].url; pip.load();
      } else { pip.pause(); pip.removeAttribute("src"); pip.load(); }
      clearInterval(sync);
      sync = other ? setInterval(() => {
        if (t !== token || pip.readyState < 1 || pip.seeking) return;
        const want = main.currentTime + offset;
        if (outside(want)) { if (!pip.paused) pip.pause(); pipBox.hidden = true; return; }
        if (Math.abs(pip.currentTime - want) > SYNC_TOL && Date.now() - lastSeek > 2000) seekPip(want);
        const running = !main.paused && main.readyState >= 3;
        if (running && pip.paused) pip.play().catch(() => {});
        else if (!running && !pip.paused) pip.pause();
      }, 500) : null;
    }
    try { list = await dayEvents(k, newest); } catch (err) { list = []; }
    if (closed) return;
    if (!list.length) { msg.textContent = L.empty; return; }
    q(".pdday").textContent = cap(fDate.format(new Date(list[0].t * 1000)));
    go(0);
  }

  function logPage() {
    let kind = "", oldest = null, loading = false, more = false;
    const list = $("loglist"), moreBtn = $("logmore"), moreBox = moreBtn.parentElement;
    const days = new Map();      // dag -> dagskortet
    // Loggen i dagskort (variant A, 2026-12-09): varje dag är ett kort med datum, klockslag, summering och en remsa
    // med bilder, där nekade besök kommer först. Den senaste dagen är öppen som en lista med en rad per besök, de
    // äldre öppnas med ett klick. Äldre dagar hämtas när man scrollar ner, utan knappar som Visa alla eller Visa äldre.
    const STRIP = 8;
    function dayTitle(t) {
      const k = dayKey(t), now = Date.now() / 1000;
      if (k === dayKey(now)) return L.today;
      if (k === dayKey(now - 86400)) return L.yesterday;
      return cap(fDate.format(new Date(t * 1000)));
    }
    function stripScore(e) { return (e.kind === "denied" ? 4 : 0) + (e.incident ? 3 : 0) + (e.featured || e.title ? 2 : 0) + (e.videos && Object.keys(e.videos).length ? 1 : 0); }
    function render(d) {
      const evs = d.evs, first = evs[evs.length - 1].t, last = evs[0].t;
      const v = evs.filter(e => e.kind !== "denied").length, n = evs.filter(e => e.nut).length, no = evs.length - v;
      d.range.textContent = clock(first) === clock(last) ? fmt(L.pass_one, { from: clock(first) }) : fmt(L.pass, { from: clock(first), to: clock(last) });
      d.sum.innerHTML = [v === 1 ? L.sum_visit_one : fmt(L.sum_visits, { n: v }), n === 1 ? L.sum_nut_one : fmt(L.sum_nuts, { n }),
        no ? `<b>${esc(fmt(L.sum_denied, { n: no }))}</b>` : ""].filter(Boolean).map(x => x.startsWith("<b>") ? x : esc(x)).join(" · ");
      d.sec.classList.toggle("hasdenied", no > 0);
      // Remsan: de viktigaste först (nekade, incidenter, namngivna och utvalda, med klipp), annars de senaste.
      const pick = evs.filter(e => e.img).map((e, i) => [e, i]).sort((a, b) => stripScore(b[0]) - stripScore(a[0]) || a[1] - b[1]).slice(0, STRIP).map(x => x[0]);
      const rest = evs.length - pick.length;
      d.strip.innerHTML = pick.map(e => `<a class="dcthumb${e.kind === "denied" ? " denied" : isTimeout(e) ? " timeout" : ""}${e.incident ? " incident" : ""}${e.hidden ? " hiddenev" : ""}" href="${esc(caseUrl(e.id))}" title="${esc(clock(e.t))}"${previewAttrs(e)}>`
        + `<img src="${esc(e.img)}" alt="" loading="lazy" width="160" height="90"><span>${esc(clock(e.t))}</span></a>`).join("")
        + (rest > 0 ? `<button type="button" class="dcmore">+${rest}</button>` : "");
      const m = d.strip.querySelector(".dcmore");
      if (m) m.addEventListener("click", () => toggle(d, true));
      d.sec.querySelector(".playday").hidden = !evs.some(e => e.videos && Object.keys(e.videos).length);
    }
    function toggle(d, open) {
      d.open = open ?? !d.open;
      d.sec.classList.toggle("open", d.open);
      d.btn.setAttribute("aria-expanded", String(d.open));
      // Raderna byggs första gången dagen öppnas, och sedan läggs nya besök till allt eftersom de hämtas.
      if (d.open && !d.built) { d.rows.innerHTML = d.evs.map(e => rowHtml(e, true)).join(""); d.built = true; }
    }
    function addEvent(e) {
      const k = dayKey(e.t);
      let d = days.get(k);
      if (!d) {
        const sec = document.createElement("section");
        sec.className = "daycard";
        const rel = [L.today, L.yesterday].includes(dayTitle(e.t));
        sec.innerHTML = `<div class="dchead"><button type="button" class="dctoggle" aria-expanded="false">`
          + `<span class="dcname"><b>${esc(dayTitle(e.t))}</b>${rel ? `<small>${esc(fDate.format(new Date(e.t * 1000)))}</small>` : ""}</span>`
          + `<span class="dcrange"></span><span class="dcsumw"><span class="dcsum"></span><span class="dcchev" aria-hidden="true">${chevron}</span></span></button>`
          + `<button type="button" class="playday" hidden>${PLAY_SVG}<span>${esc(L.pd_btn)}</span></button></div>`
          + `<div class="dcstrip"></div><ul class="dcrows"></ul>`;
        list.append(sec);
        d = { sec, evs: [], open: false, btn: sec.querySelector(".dctoggle"), range: sec.querySelector(".dcrange"), sum: sec.querySelector(".dcsum"),
          strip: sec.querySelector(".dcstrip"), rows: sec.querySelector(".dcrows"), built: false, newest: e.t };
        days.set(k, d);
        const dd = d;
        d.btn.addEventListener("click", () => toggle(dd));
        sec.querySelector(".playday").addEventListener("click", () => playDay(k, dd.newest));
        // Alla dagar är stängda från början, även idag (Marcus 2026-12-16). Under Nekade och Fel beslut är alla
        // dagar öppna, eftersom de är få.
        if (kind === "denied" || kind === "wrong") toggle(d, true);
      }
      d.evs.push(e);
      if (d.built) d.rows.insertAdjacentHTML("beforeend", rowHtml(e, true));
      return d;
    }
    async function load(reset) {
      if (loading) return;
      loading = true;
      const myKind = kind;
      if (reset) { list.innerHTML = `<p class="empty">${esc(L.loading)}</p>`; days.clear(); oldest = null; more = false; }
      try {
        const adm = adminQ(await isAdmin());
        const r = kind === "wrong" ? { ...(await getJSON("/api/admin/wrong")), more: false }
          : await getJSON(`/api/events?limit=${kind === "featured" ? 100 : 60}${kind ? `&kind=${kind}` : ""}${oldest ? `&before=${oldest}` : ""}${adm}`);
        if (myKind !== kind) return;
        if (reset) list.innerHTML = "";
        // Highlights överst under Alla: de klipp som valts i adminvyn, högst fyra, med länk till fliken
        if (reset && kind === "") {
          const hl = await getJSON(`/api/events?kind=featured&limit=4${adm}`).catch(() => ({ events: [] }));
          if (hl.events.length && kind === "") {
            const sec = document.createElement("section");
            sec.className = "daygroup hlstrip";
            sec.innerHTML = `<h2 class="hlhead"><span>★ ${esc(L.hl_title)}</span><a class="hlall" href="#">${esc(L.hl_all)} →</a></h2>`
              + `<ul class="cards hlcards">${hl.events.map(e => cardHtml(e, true)).join("")}</ul>`;
            sec.querySelector(".hlall").addEventListener("click", ev => { ev.preventDefault(); $("filterfeatured").click(); });
            list.prepend(sec);
          }
        }
        if (reset && !r.events.length) list.innerHTML = `<p class="empty">${esc(kind === "wrong" ? L.wrong_empty : kind === "featured" ? L.featured_empty : L.empty)}</p>`;
        if (kind === "featured") {
          // Highlights: en lista med senaste besöket först, inte grupperad per dag
          if (r.events.length) list.innerHTML = `<ul class="cards featured">${r.events.map(e => cardHtml(e, true)).join("")}</ul>`;
          more = false;
        } else {
          const touched = new Set();
          for (const e of r.events) { touched.add(addEvent(e)); oldest = e.t; }
          touched.forEach(render);
          more = !!r.more;
        }
      } catch (e) {
        if (reset) list.innerHTML = `<p class="empty">${esc(L.test_noserver)}</p>`;
      } finally {
        loading = false;
      }
      moreBtn.hidden = !more || !!io;
      moreBox.classList.toggle("loadingmore", more && !!io);
      // Syns slutet av listan redan (en kort dag på en stor skärm): hämta nästa omgång direkt.
      if (more && io && moreBox.getBoundingClientRect().top < innerHeight + 800) load(false);
    }
    // Äldre dagar hämtas när slutet av listan närmar sig. Knappen finns kvar för webbläsare utan IntersectionObserver.
    const io = "IntersectionObserver" in window
      ? new IntersectionObserver(es => { if (es[0].isIntersecting && more) load(false); }, { rootMargin: "0px 0px 800px 0px" }) : null;
    if (io) { io.observe(moreBox); moreBtn.hidden = true; }
    if (!io) moreBtn.addEventListener("click", () => load(false));
    document.querySelectorAll(".filters button").forEach(b => b.addEventListener("click", () => {
      document.querySelectorAll(".filters button").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      kind = b.dataset.kind; loading = false; load(true);
    }));
    isAdmin().then(ok => { if (ok) $("filterwrong").hidden = false; });
    // Fliken Highlights syns när minst ett klipp är valt. /logg#highlights (knappen på startsidan) öppnar den direkt.
    getJSON("/api/events?kind=featured&limit=1").then(r => { if (r.events.length) $("filterfeatured").hidden = false; }).catch(() => {});
    if (location.hash === "#highlights") $("filterfeatured").click();
    else load(true);
    headerOnly();
  }

  // =====================================================================
  // Rapporten
  // =====================================================================
  function casePage() {
    const btn = $("share"), box = document.querySelector(".case");
    btn.addEventListener("click", async () => {
      const data = { title: btn.dataset.title, text: btn.dataset.text, url: location.href };
      if (navigator.share) {
        try { await navigator.share(data); } catch (e) { /* avbrutet */ }
        return;
      }
      try { await navigator.clipboard.writeText(location.href); $("sharemsg").textContent = L.copied; }
      catch (e) { prompt("", location.href); }
    });
    eventVideo(box.dataset.id);
    if (voteOpen($("casevote"))) $("casevote").hidden = false;
    // Piltangenterna bläddrar i loggen (← äldre, → nyare), utom när man skriver eller spolar i videon.
    document.addEventListener("keydown", ev => {
      if (ev.altKey || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.target.closest("input, textarea, select, video")) return;
      const link = document.querySelector(`.casenav [data-nav="${ev.key === "ArrowLeft" ? "prev" : ev.key === "ArrowRight" ? "next" : ""}"]`);
      if (link) { ev.preventDefault(); location.href = link.href; }
    });
    isAdmin().then(ok => {
      if (!ok || !box.dataset.id) return;
      wrongMark(box.dataset.id);
      featuredMark(box.dataset.id);
      hiddenMark(box.dataset.id);
      titleForm(box.dataset.id);
      const del = $("delete");
      del.hidden = false;
      del.addEventListener("click", async () => {
        if (!confirm(L.confirm_delete)) return;
        const r = await fetch(`/api/admin/events/${box.dataset.id}/delete`, { method: "POST" });
        if (r.ok) { $("sharemsg").textContent = L.deleted; setTimeout(() => location.href = L.routes.log, 800); }
      });
    });
    headerOnly();
  }

  // ---------- admin: markera fel beslut (testmaterial för igenkänningen) ----------
  // Admin namnger besöket (2026-12-01). Namnet syns i loggen, på rapporten, i reprisen och när länken delas.
  async function titleForm(id) {
    const input = $("titlein"), btn = $("titlebtn");
    try { input.value = (await getJSON(`/api/event/${id}`)).title || ""; } catch (e) {}
    const save = async () => {
      const r = await fetch(`/api/admin/events/${id}/title`, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: input.value.trim() }) });
      if (!r.ok) return;
      $("sharemsg").textContent = L.admin_title_saved;
      setTimeout(() => location.reload(), 700);
    };
    btn.addEventListener("click", save);
    input.addEventListener("keydown", ev => { if (ev.key === "Enter") { ev.preventDefault(); save(); } });
  }
  // Admin väljer om händelsen ska ligga i loggens Highlights
  async function featuredMark(id) {
    const btn = $("featbtn"), state = $("featstate");
    let on = false;
    try { on = !!(await getJSON(`/api/event/${id}`)).featured; } catch (e) {}
    function show() { btn.textContent = on ? L.admin_feat_undo : L.admin_feat; state.textContent = on ? L.admin_feat_on : ""; }
    btn.addEventListener("click", async () => {
      const r = await fetch(`/api/admin/events/${id}/featured`, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ featured: !on }) });
      if (!r.ok) return;
      on = !on;
      show();
    });
    show();
  }
  // Admin döljer besöket för besökare en tid (2026-12-16). Det ligger kvar i loggen för admin, med märket DOLT.
  async function hiddenMark(id) {
    const btn = $("hidebtn"), state = $("hidestate");
    let on = false;
    try { on = !!(await getJSON(`/api/event/${id}`)).hidden; } catch (e) {}
    function show() {
      btn.textContent = on ? L.admin_unhide : L.admin_hide;
      state.textContent = on ? L.admin_hidden_on : "";
      $("hiddenbanner").hidden = !on;
    }
    btn.addEventListener("click", async () => {
      const r = await fetch(`/api/admin/events/${id}/hidden`, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ hidden: !on }) });
      if (!r.ok) return;
      on = !on;
      show();
    });
    show();
  }
  async function wrongMark(id) {
    $("adminbox").hidden = false;
    const btn = $("wrongbtn"), state = $("wrongstate"), note = $("wrongnote");
    let wrong = null;
    try { wrong = ((await getJSON("/api/admin/wrong")).events.find(e => e.id === id) || {}).wrong || null; } catch (e) {}
    function show() {
      btn.textContent = wrong ? L.admin_wrong_undo : L.admin_wrong;
      state.textContent = wrong ? fmt(L.admin_wrong_marked, { date: `${fDateY.format(new Date(wrong.t * 1000))}, ${clock(wrong.t)}` })
        + (wrong.note ? ` ”${wrong.note}”` : "") : "";
      note.hidden = !!wrong;
    }
    btn.addEventListener("click", async () => {
      const want = !wrong;
      const r = await fetch(`/api/admin/events/${id}/wrong`, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ wrong: want, note: note.value.trim() }) });
      if (!r.ok) return;
      wrong = want ? { t: Date.now() / 1000, note: note.value.trim() } : null;
      show();
    });
    show();
  }

  // ---------- incidentens rapport: svävande knapp ner till avsnittet om luckan (2026-12-02) ----------
  // Syns så länge avsnittet inte är i bild, och rullar mjukt dit vid klick.
  (() => {
    const btn = document.getElementById("luckamore"), sec = document.getElementById("luckan");
    if (!btn || !sec || !("IntersectionObserver" in window)) return;
    // Räknas som i bild först när avsnittet når upp till den översta tredjedelen av skärmen, så att knappen syns
    // även när bara rubriken skymtar längst ner.
    new IntersectionObserver(es => { btn.hidden = es[0].isIntersecting || es[0].boundingClientRect.top < 0; },
      { rootMargin: "0px 0px -65% 0px" }).observe(sec);
    btn.addEventListener("click", ev => {
      ev.preventDefault();
      const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
      sec.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
    });
  })();

  // ---------- videoklippen till händelsen (server/eventvideo.py) ----------
  // En knapp ovanpå bilden startar klippet. Fanns båda kamerorna visas den andra som en liten bild
  // i hörnet, som i livevyn: klick byter plats. Klippen hålls i takt med hjälp av deras starttider.
  async function eventVideo(id, tries = 0) {
    const photo = document.querySelector(".case .photo");
    if (!id || !photo) return;
    let e;
    try { e = await getJSON(`/api/event/${id}`); } catch (err) { return; }
    const v = e.videos || {};
    const cams = ["cam1", "cam2"].filter(c => v[c]);
    let note = photo.querySelector(".clipnote");
    if (!cams.length) {
      // Klippet görs en stund efter händelsen. Är händelsen ny: visa det och fråga igen.
      if (Date.now() / 1000 - e.t < 120 && tries < 30) {
        if (!note) { note = document.createElement("span"); note.className = "clipnote"; photo.append(note); }
        note.textContent = L.clip_preparing;
        setTimeout(() => eventVideo(id, tries + 1), 5000);
      }
      return;
    }
    if (note) note.remove();
    isAdmin().then(ok => {
      if (!ok) return;
      $("cliplinks").innerHTML = cams.map(c => `<a class="btn" href="${esc(v[c].url)}" download="lennart-${esc(id)}-${c}.mp4">`
        + `${esc(fmt(L.admin_download, { cam: (L[c] || c).split(" · ")[0] }))}</a>`).join("");
    });
    const still = (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches)
      || (navigator.connection && navigator.connection.saveData);
    if (!still) { startPlayer(photo, v, cams); return; }
    const btn = document.createElement("button");
    btn.type = "button"; btn.className = "playclip";
    btn.innerHTML = `${PLAY_SVG}<span>${esc(L.play_clip)}</span>`;
    photo.append(btn);
    btn.addEventListener("click", () => startPlayer(photo, v, cams));
  }
  function startPlayer(photo, v, cams) {
    photo.classList.add("playing");
    photo.innerHTML = `<div class="evplayer">
        <video class="evmain" playsinline muted autoplay disablepictureinpicture></video>
        <span class="osd tl evlabel"></span>
        <div class="evbar">
          <button type="button" class="evplay" aria-label="${esc(L.clip_pause)}">${PAUSE_SVG}</button>
          <span class="evtime">0:00 / 0:00</span>
          <input type="range" class="evseek" min="0" max="1" step="0.1" value="0" aria-label="${esc(L.clip_seek)}">
          <button type="button" class="evfs" aria-label="${esc(L.clip_fullscreen)}" title="${esc(L.clip_fullscreen)}">${FS_SVG}</button>
        </div>
        <div class="evpip" hidden><video playsinline muted preload="auto"></video><span class="piplabel"></span>
          ${cams.length > 1 ? `<button type="button" class="evangle" aria-label="${esc(L.angle_btn)}">${ANGLE_SVG}<span class="long">${esc(L.angle_btn)}</span><span class="short">${esc(L.angle_short)}</span></button>` : ""}</div>
      </div>`;
    const main = photo.querySelector(".evmain"), pipBox = photo.querySelector(".evpip"), pip = pipBox.querySelector("video");
    const label = c => L[c] || c.toUpperCase();
    let order = cams.slice();                       // order[0] är den stora bilden
    // Incidenten med luckan börjar med kamera 2, som ser luckan från sidan (data-firstcam, 2026-12-01).
    if (document.querySelector(".case")?.dataset.firstcam === "cam2" && cams.length > 1) order = ["cam2", "cam1"];
    function load(time) {
      const big = v[order[0]];
      main.src = big.url;
      // På mobilen syns bara "CAM 01", så att texten inte krockar med helskärmsknappen.
      const [cam, ...rest] = label(order[0]).split(" · ");
      photo.querySelector(".evlabel").innerHTML = esc(cam) + (rest.length ? `<span class="evlong"> · ${esc(rest.join(" · "))}</span>` : "");
      main.addEventListener("loadedmetadata", () => { if (time != null) main.currentTime = Math.max(0, time - big.start); main.play().catch(() => {}); }, { once: true });
      if (order[1]) {
        pipBox.hidden = true;           // visas först när den spelar i takt med den stora (pip playing nedan)
        pip.src = v[order[1]].pip || v[order[1]].url;     // den lätta kopian i hörnet, originalet när den är stor
        pip.load();                    // Safari på iPhone förladdar inte själv
        pipBox.querySelector(".piplabel").textContent = label(order[1]).split(" · ")[0];
      }
    }
    // Den lilla bilden följer den stora: samma ögonblick enligt klippens starttider.
    // Den flyttas bara när den är redo och inte redan håller på att flytta sig, och högst varannan
    // sekund. Annars avbryter varje ny flytt den förra innan den hunnit ladda, och den lilla bilden
    // står still (så blev det på lennart.cam 2026-11-30, där klippen laddas över nätet).
    // Över ett segt nät (2026-12-09): varje flytt av den lilla bilden startar en ny hämtning, och medan den hämtar
    // går den stora vidare. Därför siktar flytten så långt framåt som förra flytten tog, och tiden mellan flyttarna
    // fördubblas (2, 4, 8 s). Annars jagar den lilla bilden den stora i all evighet.
    let lastSeek = 0, seekGap = 2000, seekLead = 0, seekAt = 0;
    function seekPip(want) {
      const lead = main.paused ? 0 : seekLead;
      seekAt = performance.now();
      pip.currentTime = Math.max(0, Math.min(want + lead, (pip.duration || v[order[1]].dur) - 0.1));
      lastSeek = Date.now();
    }
    pip.addEventListener("seeked", () => {
      if (seekAt) { seekLead = Math.min(1.5, (performance.now() - seekAt) / 1000); seekAt = 0; }
    });
    function sync() {
      if (!order[1] || !pip.getAttribute("src")) return;
      // Inte laddad än: starta den om den stora spelar, så att den laddas och kommer igång av sig själv
      // (på iPhone laddas den annars aldrig). Den flyttas till rätt ställe när den vet sin längd.
      if (pip.readyState < 1) { if (!main.paused && pip.paused) pip.play().catch(() => {}); return; }
      const wall = v[order[0]].start + main.currentTime, want = wall - v[order[1]].start;
      if (want < 0 || want > (pip.duration || v[order[1]].dur)) { pip.pause(); return; }
      // Flyttas inte medan den fortfarande hämtar sin första bild: då avbryts hämtningen och den kommer aldrig i gång.
      if (!pip.seeking && pip.readyState >= 2 && Math.abs(pip.currentTime - want) > SYNC_TOL && Date.now() - lastSeek > seekGap) {
        seekPip(want);
        seekGap = Math.min(seekGap * 2, 8000);
      }
      // Den lilla spelar bara när den stora verkligen spelar, inte medan den buffrar.
      const running = !main.paused && main.readyState >= 3;
      if (running && pip.paused) pip.play().catch(() => {});
      else if (!running && !pip.paused) pip.pause();
    }
    // Gick klippet inte att hämta (nätet, eller ett svar som Safari inte godtar): försök igen två gånger
    // med en ny adress. Går den stora ändå inte visas en förklaring i stället för en överstruken knapp.
    const tries = new Map();
    function retry(el, url) {
      const n = (tries.get(el) || 0) + 1;
      tries.set(el, n);
      if (n <= 2) { setTimeout(() => { el.src = `${url}?f=${n}`; el.load(); if (el === main) main.play().catch(() => {}); }, 1200 * n); return; }
      if (el === pip) { pipBox.hidden = true; return; }
      let msg = photo.querySelector(".clipnote");
      if (!msg) { msg = document.createElement("span"); msg.className = "clipnote"; photo.querySelector(".evplayer").append(msg); }
      msg.textContent = L.clip_failed;
    }
    main.addEventListener("error", () => retry(main, v[order[0]].url));
    pip.addEventListener("error", () => { if (pip.getAttribute("src")) retry(pip, v[order[1]].url); });   // originalet om kopian inte går
    pip.addEventListener("loadedmetadata", () => { lastSeek = 0; sync(); });
    // När den lilla bilden kommer i gång (eller igen efter att ha buffrat) rättas den direkt, inte först efter 2 s,
    // och den syns först när den går i takt med den stora. Då kan den aldrig synas osynkad.
    let firstPlay = true;
    pip.addEventListener("playing", () => {
      if (!firstPlay || !order[1]) return;
      firstPlay = false;
      const want = v[order[0]].start + main.currentTime - v[order[1]].start;
      if (Math.abs(pip.currentTime - want) > SYNC_TOL) {
        pip.addEventListener("seeked", () => { pipBox.hidden = false; }, { once: true });
        seekPip(want);
      } else pipBox.hidden = false;
    });
    // Bara en ny källa gör att den lilla bilden döljs och rättas på nytt. Förut gjorde även varje paus för
    // buffring det, och då kunde de två bilderna hamna i en slinga (2026-12-09, se nedan).
    pip.addEventListener("emptied", () => { firstPlay = true; seekGap = 2000; seekLead = 0; holds = 0; });
    // De två bilderna väntar på varandra (2026-12-01). Buffrar den stora pausas den lilla direkt, i stället
    // för att fortsätta och hamna före (så blev det vid första besöket, när kamera 1 laddades segt). Buffrar den
    // lilla väntar den stora, men högst 3 s, så att en seg liten bild aldrig håller upp klippet.
    // Den stora väntar högst två gånger per klipp, och aldrig när den lilla buffrar för att den just flyttats.
    // Förut kunde den lilla bilden flyttas, buffra, pausa den stora, flyttas igen när den stora startade, och så
    // vidare tusentals gånger: klippet hackade fram och paus- och playknapparna blinkade (2026-12-09).
    let heldByPip = false, holdTimer = null, holds = 0;
    const release = () => { if (!heldByPip) return; heldByPip = false; clearTimeout(holdTimer); main.play().catch(() => {}); };
    main.addEventListener("waiting", () => { if (order[1] && !pip.paused) pip.pause(); });
    main.addEventListener("playing", sync);
    pip.addEventListener("waiting", () => {
      if (pipBox.hidden || main.paused || main.seeking || pip.seeking || holds >= 2 || Date.now() - lastSeek < 3000) return;
      holds++;
      heldByPip = true; main.pause();
      clearTimeout(holdTimer); holdTimer = setTimeout(release, 3000);
    });
    pip.addEventListener("canplay", release);
    pip.addEventListener("playing", release);
    main.addEventListener("timeupdate", sync);
    main.addEventListener("play", sync);
    main.addEventListener("pause", sync);
    main.addEventListener("seeked", sync);
    // ---- Egen kontrollrad (2026-12-16) ----
    // Webbläsarens egna knappar visade ljud och helskärm utgråade (klippen har inget ljud, och helskärmen ska gälla
    // hela spelaren). Raden styr bara den stora videon. Den lilla följer den genom sync() ovan, också när man spolar.
    const player = photo.querySelector(".evplayer"), playBtn = photo.querySelector(".evplay");
    const seek = photo.querySelector(".evseek"), timeEl = photo.querySelector(".evtime");
    const clock = t => { t = Math.max(0, Math.floor(t || 0)); return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`; };
    let dragging = false;
    function showTime() {
      const d = isFinite(main.duration) ? main.duration : (v[order[0]].dur || 0);
      seek.max = String(d || 1);
      if (!dragging) seek.value = String(main.currentTime);
      seek.style.setProperty("--p", `${d ? Math.min(100, (Number(seek.value) / d) * 100) : 0}%`);
      timeEl.textContent = `${clock(seek.value)} / ${clock(d)}`;
    }
    function showPlay() {
      const playing = (!main.paused || heldByPip) && !main.ended;     // väntar den stora på den lilla spelar den ändå
      playBtn.innerHTML = playing ? PAUSE_SVG : (main.ended ? REPLAY_SVG : PLAY_SVG);
      playBtn.setAttribute("aria-label", playing ? L.clip_pause : L.clip_play);
      player.classList.toggle("evpaused", !playing);
      if (playing) idle(); else player.classList.remove("evidle");
    }
    // Spelar klippet göms raden efter en stund utan att musen rör sig, och visas igen vid rörelse eller tryck.
    let idleTimer = null;
    function idle() {
      player.classList.remove("evidle");
      clearTimeout(idleTimer);
      idleTimer = setTimeout(() => { if (!main.paused && !dragging) player.classList.add("evidle"); }, 2500);
    }
    const toggle = () => {
      if (heldByPip) { release(); return; }     // väntar den stora på den lilla räknas klicket som spela
      if (main.paused || main.ended) main.play().catch(() => {}); else main.pause();
    };
    playBtn.addEventListener("click", ev => { ev.stopPropagation(); toggle(); });
    main.addEventListener("click", () => {
      // Första trycket på en mobil när raden är gömd visar bara raden, som i andra spelare.
      if (player.classList.contains("evidle") && matchMedia("(hover: none)").matches) { idle(); return; }
      toggle();
    });
    player.addEventListener("pointermove", idle);
    player.addEventListener("pointerdown", idle);
    // Spola: den stora flyttas direkt medan man drar. Den lilla pausas och flyttas till samma ögonblick när man
    // släpper, utan att vänta på de två sekunderna mellan flyttarna som gäller under uppspelning.
    let wasPlaying = false;
    seek.addEventListener("pointerdown", () => { dragging = true; wasPlaying = !main.paused; });
    seek.addEventListener("input", () => {
      dragging = true;
      if (order[1] && !pip.paused) pip.pause();
      main.currentTime = Number(seek.value);
      showTime();
    });
    seek.addEventListener("change", () => {
      dragging = false;
      main.currentTime = Number(seek.value);
      lastSeek = 0; seekGap = 2000; seekLead = 0;
      if (wasPlaying && main.paused) main.play().catch(() => {});
      wasPlaying = false;
      showTime();
    });
    seek.addEventListener("keydown", ev => ev.stopPropagation());
    main.addEventListener("seeking", () => { if (order[1] && !pip.paused) pip.pause(); });
    ["timeupdate", "durationchange", "loadedmetadata", "seeked"].forEach(t => main.addEventListener(t, showTime));
    ["play", "pause", "ended", "playing"].forEach(t => main.addEventListener(t, showPlay));
    // Mjuk tidslinje medan klippet spelar (timeupdate kommer bara några gånger per sekund).
    (function frame() {
      if (!photo.isConnected) return;
      if (!main.paused) showTime();
      requestAnimationFrame(frame);
    })();
    function swapAngle() {
      const wall = v[order[0]].start + main.currentTime;
      tries.clear();
      order = [order[1], order[0]];
      load(wall);
    }
    // Knappen Ändra kameravinkel ligger i den lilla bilden (2026-12-02), så ett klick på den räknas som ett klick på
    // den lilla bilden och byter vinkel en gång.
    pipBox.addEventListener("click", ev => { ev.stopPropagation(); swapAngle(); });
    if (cams.length < 2) photo.querySelector(".evplayer").classList.add("solo");
    fullscreen(photo.querySelector(".evplayer"), main);
    load(null);
  }
  // Helskärm för hela spelaren, inte bara den stora videon, så att den andra kameravinkeln finns kvar i hörnet
  // (Marcus 2026-12-10). Knappen sitter i spelarens egen kontrollrad (2026-12-16), och videon har inga egna knappar.
  // iPhone kan bara visa en ensam video i helskärm, så där fyller spelaren i stället hela fönstret.
  function fullscreen(player, video) {
    const btn = player.querySelector(".evfs");
    const fsEl = () => document.fullscreenElement || document.webkitFullscreenElement;
    const real = player.requestFullscreen || player.webkitRequestFullscreen;
    function fake(on) {
      player.classList.toggle("evfull", on);
      document.documentElement.classList.toggle("evfullopen", on);
    }
    const isOn = () => fsEl() === player || player.classList.contains("evfull");
    function mark() {
      const on = isOn();
      btn.classList.toggle("on", on);
      btn.setAttribute("aria-label", on ? L.clip_fs_exit : L.clip_fullscreen);
      btn.title = on ? L.clip_fs_exit : L.clip_fullscreen;
    }
    btn.addEventListener("click", ev => {
      ev.stopPropagation();
      if (player.classList.contains("evfull")) { fake(false); mark(); return; }
      if (fsEl()) { (document.exitFullscreen || document.webkitExitFullscreen).call(document); return; }
      if (real) {
        Promise.resolve(real.call(player)).then(() => {
          // På mobilen vänds bilden till liggande om det går (Android). Annars inget.
          try { screen.orientation.lock("landscape").catch(() => {}); } catch (e) {}
        }).catch(() => { fake(true); mark(); });
      } else { fake(true); mark(); }
    });
    // Dubbelklick på videon ger också helskärm för hela spelaren, i stället för bara videon.
    video.addEventListener("dblclick", ev => { ev.preventDefault(); btn.click(); });
    document.addEventListener("keydown", ev => { if (ev.key === "Escape" && player.classList.contains("evfull")) { fake(false); mark(); } });
    document.addEventListener("fullscreenchange", mark);
    document.addEventListener("webkitfullscreenchange", mark);
    // Startar någon ändå videons egen helskärm (Firefox och Safari har kvar sin knapp) byts den till spelarens,
    // om webbläsaren går med på det. Annars blir det som förut: bara den stora bilden.
    const swap = () => { if (fsEl() === video && real) Promise.resolve(real.call(player)).catch(() => {}); };
    document.addEventListener("fullscreenchange", swap);
    document.addEventListener("webkitfullscreenchange", swap);
  }

  // =====================================================================
  // Efterlysta
  // =====================================================================
  // Affischen zoomar mot rutan där djuret hittades, så att fågeln inte blir en prick i hörnet. Bara när rutan är
  // rimlig: kamera 2:s nekade besök har ingen riktig ruta (en prick i hörnet) och visas därför hela.
  function posterZoom(box) {
    if (!Array.isArray(box) || box.length !== 4) return "";
    const [x1, y1, x2, y2] = box, w = x2 - x1, h = y2 - y1;
    if (!(w > 0.04 && h > 0.04) || w * h > 0.6) return "";
    // Högst 2 gånger, och hela rutan ska synas i affischen även efter zoomen (rutan kan vara lite fel).
    const cx = (x1 + x2) / 2, cy = (y1 + y2) / 2;
    const z = Math.min(2, 0.7 / Math.max(w, h * 0.75), cx / (w / 2 + 0.05), (1 - cx) / (w / 2 + 0.05),
      cy / (h / 2 + 0.05), (1 - cy) / (h / 2 + 0.05));
    if (z <= 1.05) return "";
    return ` style="transform-origin:${(cx * 100).toFixed(1)}% ${(cy * 100).toFixed(1)}%;transform:scale(${z.toFixed(2)})"`;
  }
  async function wantedPage() {
    headerOnly();
    try {
      const [w, today] = await Promise.all([getJSON("/api/wanted"), getJSON("/api/today")]);
      $("vip-visits").textContent = num(today.totals.visits);
      $("vip-nuts").textContent = num(today.totals.nuts);
      $("vip-first").textContent = today.totals.since ? fDateY.format(new Date(today.totals.since * 1000)) : "–";
      // En affisch per nekat besök, senaste först, med antalet per art överst (2026-12-14).
      $("wantedsum").innerHTML = w.species.map(c => `<span><b>${num(c.count)}</b> ${esc(c.species[lang])}</span>`).join("");
      $("posters").innerHTML = !w.wanted.length ? `<p class="empty">${esc(L.wanted_empty)}</p>`
        : w.wanted.map(p => `<a class="poster" href="${esc(caseUrl(p.id))}">
            <span class="head">${esc(L.poster)}</span>
            <span class="pic">${p.img ? `<img src="${esc(p.img)}" alt="" loading="lazy"${posterZoom(p.box)}>` : "?"}${p.video ? `<span class="thumbplay" aria-hidden="true">${PLAY_SVG}</span>` : ""}</span>
            <h2>${esc(p.species[lang])}</h2>${p.title ? `<p class="ptitle">”${esc(p.title)}”</p>` : ""}
            <dl>
              <dt>${esc(L.case_word)}</dt><dd>${no4(p.no)}</dd>
              <dt>${esc(L.seen)}</dt><dd>${esc(fDateY.format(new Date(p.t * 1000)))}, ${esc(clock(p.t))}</dd>
              <dt>${esc(L.threat_word || "")}</dt><dd>${esc(L["threat_" + p.threat])}</dd>
            </dl></a>`).join("");
    } catch (e) {
      $("posters").innerHTML = `<p class="empty">${esc(L.test_noserver)}</p>`;
    }
  }

  // =====================================================================
  // Dossiern
  // =====================================================================
  async function aboutPage() {
    const yesNo = v => v === true ? L.works : v === false ? L.broken : "–";
    const ago = s => s == null ? L.never : s < 60 ? fmt(L.ago_s, { n: s }) : s < 3600 ? fmt(L.ago_m, { n: Math.round(s / 60) }) : fmt(L.ago_h, { n: Math.round(s / 3600) });
    const duration = s => {
      if (s == null) return "–";
      const d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
      return d ? `${d} d ${h} h` : h ? `${h} h ${m} min` : `${m} min`;
    };
    async function status() {
      try {
        const s = await getJSON("/api/status"), rep = s.report || {};
        $("statusline").className = "statusline " + (s.online ? "online" : "offline");
        $("state").textContent = s.online ? L.online : s.report ? L.offline_state : L.no_contact;
        $("seen").textContent = ago(s.seen_ago_s);
        $("camera").textContent = yesNo(rep.camera_ok);
        $("display").textContent = yesNo(rep.display_ok);
        $("fps").textContent = rep.fps != null ? rep.fps.toFixed(1) : "–";
        $("temp").textContent = rep.cpu_temp_c != null ? `${rep.cpu_temp_c.toFixed(1)} °C` : "–";
        $("net").textContent = rep.network || "–";
        $("uptime").textContent = duration(rep.uptime_s);
        $("version").textContent = rep.version || "–";
        $("msg").textContent = rep.message || "";
        $("msg").hidden = $("msg-label").hidden = !rep.message;
      } catch (e) { $("state").textContent = L.test_noserver; }
    }
    status(); setInterval(status, 15000);
    headerOnly();
    contactForm();
    try {
      const today = await getJSON("/api/today");
      $("d-visits").textContent = num(today.totals.visits);
      $("d-nuts").textContent = num(today.totals.nuts);
      $("d-since").textContent = today.totals.since ? fDateY.format(new Date(today.totals.since * 1000)) : "–";
      habits(today.habits);
    } catch (e) { /* lämna strecken */ }
  }

  // Kontaktformuläret längst ner (2026-12-31). Meddelandet sparas och visas i adminvyn (server/kontakt.py).
  // ms: hur länge formuläret varit öppet. Robotar som skickar direkt stoppas på servern.
  function contactForm() {
    const form = $("contactform");
    if (!form) return;
    const opened = Date.now(), btn = $("cf-btn"), state = $("cf-state");
    const say = (text, cls) => { state.textContent = text; state.className = "cfstate" + (cls ? " " + cls : ""); };
    form.addEventListener("submit", async ev => {
      ev.preventDefault();
      const text = $("cf-text").value.trim();
      if (text.length < 3) { say(L.c_empty, "bad"); $("cf-text").focus(); return; }
      btn.disabled = true; say(L.c_sending);
      try {
        const res = await fetch("/api/kontakt", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: $("cf-name").value, reply: $("cf-reply").value, text, webbplats: $("cf-web").value,
            ms: Date.now() - opened, lang }) });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { say(data.fel || L.c_err, "bad"); return; }
        form.reset(); say(L.c_ok, "good");
      } catch (e) { say(L.c_err, "bad"); }
      finally { btn.disabled = false; }
    });
  }

  // Lennarts vanor: dagar i rad, vanligaste timmen och ett stapeldiagram per timme (events.habits).
  function habits(h) {
    if (!h || !h.days) return;
    const hh = n => String(n).padStart(2, "0");
    $("d-streak").textContent = h.streak === 1 ? L.days_one : fmt(L.days, { n: num(h.streak) });
    $("d-usual").textContent = h.best_hour != null ? fmt(L.usual, { h: hh(h.best_hour) }) : "–";
    const max = Math.max(...h.hours);
    const bars = $("hourbars");
    bars.setAttribute("aria-label", fmt(L.hours_aria, { h: hh(h.best_hour) }));
    bars.innerHTML = h.hours.map((n, i) => {
      const tip = esc(fmt(L.hour_tip, { h: hh(i), n: num(n) }));
      return `<span class="hb" title="${tip}" data-tip="${tip}"><i style="height:${n ? Math.max(4, Math.round(n / max * 100)) : 0}%"></i></span>`;
    }).join("");
    $("d-hours").hidden = false;
  }

  ({ live: livePage, log: logPage, case: casePage, wanted: wantedPage, about: aboutPage, missing: headerOnly }[page] || headerOnly)();
})();
