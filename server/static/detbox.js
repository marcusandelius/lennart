/* Rutorna runt det igenkänningen ser, i Lennart Security Systems stil.
   Används av startsidan (ovanpå livevideon) och adminvyn (översikten).

   Stilen: tunn ram och en ifylld etikett ovanför, i Liberation Mono Bold med versaler,
   samma typsnitt som stationens skärm. Ekorren heter alltid LENNART.
     Ekorre:        grön (#5CFF8F)   "LENNART · EKORRE 98 %"
     Andra djur:    röd (#FF6B5C)    "OKÄND · SKATA 91 %"
     Människa:      blå (#8DB8FF)    "MÄNNISKA 88 %"   (bara i adminvyn)
   Under 50 % är modellen osäker, och ramen ritas streckad. */
(function () {
  const COLORS = {
    ekorre: { line: "#5CFF8F", ink: "#06120B" },
    other: { line: "#FF6B5C", ink: "#1A0806" },
    person: { line: "#8DB8FF", ink: "#0D1A2A" },
  };
  const SV = { squirrel: "EKORRE", unknown: "OKÄND", person: "MÄNNISKA", lang: "sv" };
  const FONT = '"Lennart Mono", "Liberation Mono", "Courier New", monospace';
  try {
    const face = new FontFace("Lennart Mono", "url(/static/fonts/liberation-mono-bold-latin.woff2)", { weight: "700" });
    face.load().then(f => document.fonts.add(f)).catch(() => {});
  } catch (e) { /* äldre webbläsare: reservtypsnittet används */ }

  function kind(d) {
    return d.group === "ekorre" ? "ekorre" : d.group === "människa" ? "person" : "other";
  }
  function pct(score, lang) {
    return lang === "en" ? `${Math.round(score * 100)}%` : `${Math.round(score * 100)} %`;
  }
  function label(d, words) {
    const w = words || SV, lang = w.lang || "sv";
    const name = String((lang === "en" ? (d.en || d.class) : d.label) || "").toUpperCase();
    const k = kind(d);
    if (k === "ekorre") return `LENNART · ${w.squirrel} ${pct(d.score, lang)}`;
    if (k === "person") return `${w.person} ${pct(d.score, lang)}`;
    // Ekorrens egen poäng när modellen gissade på något annat (adminvyn): "OKÄND · KATT 82 % · EKORRE 34 %".
    const note = d.class !== "Squirrel" && d.squirrel >= 0.1 ? ` · ${w.squirrel} ${pct(d.squirrel, lang)}` : "";
    return `${w.unknown} · ${name} ${pct(d.score, lang)}${note}`;
  }
  // rect: var bilden ligger i canvasen (CSS-pixlar). items: fynd med box i andelar (0–1).
  function draw(ctx, rect, items, words) {
    const size = Math.max(10, Math.min(15, rect.w / 52));
    const pad = Math.round(size * 0.45), lh = Math.round(size * 1.55);
    ctx.save();
    ctx.font = `700 ${size}px ${FONT}`;
    ctx.textBaseline = "middle";
    ctx.lineWidth = Math.max(2, Math.min(3, rect.w / 380));
    for (const d of items) {
      const c = COLORS[kind(d)];
      const x = rect.x + d.box[0] * rect.w, y = rect.y + d.box[1] * rect.h;
      const w = (d.box[2] - d.box[0]) * rect.w, h = (d.box[3] - d.box[1]) * rect.h;
      ctx.setLineDash(d.score < 0.5 ? [7, 5] : []);
      ctx.strokeStyle = c.line;
      ctx.strokeRect(x, y, w, h);
      ctx.setLineDash([]);
      const text = label(d, words), tw = ctx.measureText(text).width + pad * 2;
      const lx = Math.max(0, Math.min(x - ctx.lineWidth / 2, ctx.canvas.clientWidth - tw));
      const ly = y - lh >= 0 ? y - lh : y;
      ctx.fillStyle = c.line;
      ctx.fillRect(lx, ly, tw, lh);
      ctx.fillStyle = c.ink;
      ctx.fillText(text, lx + pad, ly + lh / 2 + 1);
    }
    ctx.restore();
  }
  // Var en bild med storleken vw × vh hamnar i en ruta med object-fit: cover (eller contain).
  function fit(cw, ch, vw, vh, contain) {
    if (!vw || !vh) return null;
    const scale = contain ? Math.min(cw / vw, ch / vh) : Math.max(cw / vw, ch / vh);
    return { x: (cw - vw * scale) / 2, y: (ch - vh * scale) / 2, w: vw * scale, h: vh * scale };
  }
  // Gör canvasen skarp på skärmar med hög pixeltäthet och töm den. Returnerar ritytan.
  function prepare(canvas) {
    const dpr = window.devicePixelRatio || 1, cw = canvas.clientWidth, ch = canvas.clientHeight;
    if (canvas.width !== Math.round(cw * dpr) || canvas.height !== Math.round(ch * dpr)) {
      canvas.width = Math.round(cw * dpr); canvas.height = Math.round(ch * dpr);
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, cw, ch);
    return { ctx, cw, ch };
  }
  window.Detbox = { draw, label, fit, prepare, colors: COLORS };
})();
