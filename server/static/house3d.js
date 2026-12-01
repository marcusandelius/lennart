/* Huset i 3D på sidan Om Lennart.

   Modellen (version 9 med luckan i version 12 och sargen, se tools/house_model.py och tools/house_model_lucka.py) och three.js r128 hämtas först när besökaren trycker
   på knappen, så att sidan förblir lätt. Båda ligger på vår egen server och skickas gzip-komprimerade.
   Dra för att snurra, scrolla eller nyp för att zooma. Huset snurrar sakta av sig självt tills man
   rör det (inte om webbläsaren ber om mindre rörelse). */
function house3d() {
  "use strict";
  const box = document.getElementById("house3d");
  if (!box) return;
  const L = JSON.parse(document.getElementById("L").textContent);
  const $ = id => document.getElementById(id);
  const canvas = $("housecanvas"), poster = $("houseposter"), btn = $("houseload"), msg = $("housemsg");
  const roofBtn = $("houseroof"), resetBtn = $("housereset");
  const calm = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  function loadScript(src) {
    return new Promise((ok, fail) => {
      if (window.THREE) return ok();
      const el = document.createElement("script"); el.src = src; el.onload = ok; el.onerror = fail; document.head.append(el);
    });
  }

  btn.addEventListener("click", async () => {
    btn.disabled = true;
    msg.textContent = L.house_loading;
    try {
      const [, , manifest, data] = await Promise.all([
        loadScript("/static/vendor/three.r128.min.js"),
        // Skärmens text ritas med stationens typsnitt, så det måste vara inläst först.
        document.fonts ? Promise.all([document.fonts.load('700 40px "Lennart Mono"'), document.fonts.load('400 20px "Lennart Mono"')]).catch(() => {}) : null,
        fetch("/static/model/house.json").then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }),
        fetch("/static/model/house.bin").then(r => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }),
      ]);
      start(manifest, data);
      msg.textContent = "";
      btn.hidden = true;
    } catch (e) {
      msg.textContent = L.house_error;
      btn.disabled = false;
    }
  });

  // ---------- skärmen, kameran, hålen och kabeln (ritade här, inte i 3D-modellen) ----------
  // Skärmen ritas som stationen ritar den (access_screen i pi/main.py): texten centrerad på en yta
  // på 336 × 248 som skalas till skärmens 320 × 240.
  const SCREENS = {
    granted: ["#0d3a1f", "#5CFF8F", 700, 46, [["ACCESS", 100], ["GRANTED", 152]]],
    denied: ["#3a0d0d", "#FF6B5C", 700, 46, [["ACCESS", 100], ["DENIED", 152]]],
    waiting: ["#06120b", "#3f8f5f", 400, 24, [["VÄNTAR PÅ", 104], ["BESÖKARE…", 138]]],
  };
  const screenCanvas = document.createElement("canvas");
  screenCanvas.width = 640; screenCanvas.height = 480;
  let screenTex = null;
  function drawScreen(mode) {
    const [bg, fg, weight, size, lines] = SCREENS[mode], k = 2 * 240 / 248;
    const ctx = screenCanvas.getContext("2d");
    ctx.fillStyle = bg; ctx.fillRect(0, 0, 640, 480);
    ctx.fillStyle = fg; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.font = `${weight} ${Math.round(size * k)}px "Lennart Mono", "Liberation Mono", monospace`;
    for (const [text, y] of lines) ctx.fillText(text, 320, (y - 1) * k);
    if (screenTex) screenTex.needsUpdate = true;
  }

  function extras(house, man) {
    const wall = (man.parts.find(p => p.name === "kropp") || {}).color || "#A23A2C";
    const mat = (color, more) => new THREE.MeshStandardMaterial({ color, roughness: 0.85, metalness: 0, ...more });

    // Skärmen bakom glaset på framsidan (2″, 320 × 240, ca 40,8 × 30,6 mm). Modellen: Z uppåt, framsidan mot −Y.
    drawScreen("waiting");
    screenTex = new THREE.CanvasTexture(screenCanvas);
    const screen = new THREE.Mesh(new THREE.PlaneGeometry(40.8, 30.6), new THREE.MeshBasicMaterial({ map: screenTex, fog: false }));
    screen.rotation.x = Math.PI / 2;            // planets framsida mot −Y, uppåt mot +Z
    screen.position.set(0, 2.3, 108);
    house.add(screen);

    // Kameran bakom det runda fönstret i gaveln: kretskort, linsfattning och glas.
    const cam = new THREE.Group(); cam.position.set(0, 0, 165.5); house.add(cam);
    const board = new THREE.Mesh(new THREE.BoxGeometry(25, 1, 24), mat("#1F5E3B")); board.position.y = 9.5; cam.add(board);
    const barrel = new THREE.Mesh(new THREE.CylinderGeometry(4.6, 4.6, 4.5, 32), mat("#121314"));
    barrel.position.y = 6.8; cam.add(barrel);                      // cylinderns axel ligger längs Y
    const glass = new THREE.Mesh(new THREE.CylinderGeometry(3.2, 3.2, 0.6, 32), mat("#0B1C30", { roughness: 0.12, metalness: 0.6 }));
    glass.position.y = 4.4; cam.add(glass);

    // Bakväggen: bara ett hål. Proppar i väggens färg över de andra (de finns i den riktiga modellen).
    const plugs = [[-42, 92, 8.1], [0, 205, 6.1], [-59.1, 81.2, 2.8], [-59.1, 162.9, 2.8], [60, 80, 1.7], [60, 164, 1.7]];
    for (const [x, z, r] of plugs) {
      const m = new THREE.Mesh(new THREE.CylinderGeometry(r + 1.2, r + 1.2, 1.2, 32), mat(wall));
      m.position.set(x, 150.6, z); house.add(m);
    }
    const slot = new THREE.Mesh(new THREE.BoxGeometry(14.5, 1.2, 18.5), mat(wall)); slot.position.set(-30, 150.6, 151.9); house.add(slot);

    // Kabeln: ut ur hålet till höger på baksidan, ner till marken, ringlar iväg och försvinner ned i mörkret.
    const pts = [
      [42, 136, 92], [42, 152, 92], [43, 166, 87], [46, 176, 68], [48, 183, 40], [50, 187, 8], [53, 193, -26],
      [62, 212, -34], [112, 236, -34], [132, 266, -34], [96, 288, -34], [46, 268, -34], [12, 286, -34],
      [-14, 302, -40], [-24, 316, -90], [-34, 332, -260], [-44, 348, -700], [-50, 362, -1700],
    ].map(([x, y, z]) => new THREE.Vector3(x, y, z));
    const cable = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, false, "catmullrom", 0.5), 600, 3, 12, false),
                                 mat("#141515", { roughness: 0.55 }));
    house.add(cable);
  }

  function start(man, buf) {
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#0A1A10");
    // Dimma långt bort: kabeln försvinner ner i mörkret under golvskivan.
    scene.fog = new THREE.Fog(0x0A1A10, 1500, 2700);
    scene.add(new THREE.HemisphereLight(0xeafff0, 0x0a1a10, 0.75));
    const sun = new THREE.DirectionalLight(0xffffff, 0.85); sun.position.set(400, 700, 600); scene.add(sun);
    const fill = new THREE.DirectionalLight(0xbfe8ff, 0.3); fill.position.set(-500, 300, -400); scene.add(fill);

    // Modellen har Z uppåt och framsidan mot −Y. Vrid så att Y är uppåt och framsidan mot kameran (+Z).
    const house = new THREE.Group(); house.rotation.x = -Math.PI / 2; scene.add(house);
    const roof = [];
    for (const p of man.parts) {
      const q = new Int16Array(buf, p.offset, p.vertices * 3);
      const pos = new Float32Array(q.length);
      for (let i = 0; i < q.length; i++) {
        const a = i % 3;
        pos[i] = (q[i] + 32768) / 65535 * man.span[a] + man.min[a];
      }
      let g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
      g.setIndex(new THREE.BufferAttribute(new Uint16Array(buf, p.indexOffset, p.indices), 1));
      g = g.toNonIndexed(); g.computeVertexNormals();
      const mesh = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: p.color, roughness: 0.85, metalness: 0 }));
      house.add(mesh);
      if (p.group === "Tak") roof.push(mesh);
    }
    extras(house, man);
    // Ett svagt grönt golv under huset
    const floor = new THREE.Mesh(new THREE.CircleGeometry(300, 64), new THREE.MeshStandardMaterial({ color: "#0C2014", roughness: 1 }));
    floor.rotation.x = -Math.PI / 2; floor.position.y = man.min[2] - 0.5; scene.add(floor);

    const camera = new THREE.PerspectiveCamera(32, 1.5, 10, 6000);
    // Startvinkeln: framifrån, lite ovanifrån, så att skärmen, kameran och luckan syns direkt.
    const TARGET0 = new THREE.Vector3(0, 100, 0);
    const target = TARGET0.clone();
    const START = { th: 0.12, ph: 1.3, r: 800 };
    const view = { ...START };
    let auto = !calm, dirty = true, roofUp = 0, roofGoal = 0;
    function place() {
      camera.position.set(target.x + view.r * Math.sin(view.ph) * Math.sin(view.th),
                          target.y + view.r * Math.cos(view.ph),
                          target.z + view.r * Math.sin(view.ph) * Math.cos(view.th));
      camera.lookAt(target);
    }
    function resize() {
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (!w || !h) return;
      renderer.setSize(w, h, false);
      camera.aspect = w / h; camera.updateProjectionMatrix(); dirty = true;
    }
    new ResizeObserver(resize).observe(canvas);

    // ---------- styrning: dra, scrolla och nyp. Högerklick (eller Shift) och dra, eller två fingrar, flyttar ----------
    const pointers = new Map();
    let pinch = 0, mid = null, panning = false;
    const stop = () => { auto = false; };
    // Flytta det kameran tittar på, i bildens plan: dx och dy i skärmpixlar, så att huset följer musen.
    const right = new THREE.Vector3(), up = new THREE.Vector3();
    function pan(dx, dy) {
      camera.updateMatrixWorld();
      right.setFromMatrixColumn(camera.matrixWorld, 0); up.setFromMatrixColumn(camera.matrixWorld, 1);
      const k = 2 * view.r * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) / (canvas.clientHeight || 1);
      target.addScaledVector(right, -dx * k).addScaledVector(up, dy * k);
      target.set(Math.min(400, Math.max(-400, target.x)), Math.min(500, Math.max(-100, target.y)), Math.min(400, Math.max(-400, target.z)));
    }
    canvas.addEventListener("contextmenu", e => e.preventDefault());   // högerklick flyttar i stället för att visa en meny
    canvas.addEventListener("pointerdown", e => {
      canvas.setPointerCapture(e.pointerId); pointers.set(e.pointerId, [e.clientX, e.clientY]); stop();
      panning = e.button === 2 || e.shiftKey;
    });
    const up_ = e => { pointers.delete(e.pointerId); pinch = 0; mid = null; panning = false; };
    canvas.addEventListener("pointerup", up_);
    canvas.addEventListener("pointercancel", up_);
    canvas.addEventListener("pointermove", e => {
      if (!pointers.has(e.pointerId)) return;
      const [x0, y0] = pointers.get(e.pointerId);
      pointers.set(e.pointerId, [e.clientX, e.clientY]);
      if (pointers.size === 2) {
        // Två fingrar: nyp för att zooma, och flytta båda för att flytta huset.
        const [a, b] = [...pointers.values()];
        const d = Math.hypot(a[0] - b[0], a[1] - b[1]), m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
        if (pinch) view.r = Math.min(1500, Math.max(380, view.r * pinch / d));
        if (mid) pan(m[0] - mid[0], m[1] - mid[1]);
        pinch = d; mid = m;
      } else if (panning) {
        pan(e.clientX - x0, e.clientY - y0);
      } else {
        view.th -= (e.clientX - x0) * 0.008;
        view.ph = Math.min(1.5, Math.max(0.25, view.ph - (e.clientY - y0) * 0.006));
      }
      dirty = true;
    });
    canvas.addEventListener("wheel", e => {
      e.preventDefault(); stop();
      view.r = Math.min(1500, Math.max(380, view.r * Math.pow(1.0015, e.deltaY))); dirty = true;
    }, { passive: false });
    canvas.addEventListener("keydown", e => {
      const k = { ArrowLeft: [0.12, 0], ArrowRight: [-0.12, 0], ArrowUp: [0, -0.08], ArrowDown: [0, 0.08] }[e.key];
      if (!k) return;
      e.preventDefault(); stop();
      view.th += k[0]; view.ph = Math.min(1.5, Math.max(0.25, view.ph + k[1])); dirty = true;
    });
    roofBtn.addEventListener("click", () => {
      roofGoal = roofGoal ? 0 : 1;
      roofBtn.setAttribute("aria-pressed", String(!!roofGoal)); dirty = true;
    });
    resetBtn.addEventListener("click", () => { Object.assign(view, START); target.copy(TARGET0); auto = !calm; roofGoal = 0; roofBtn.setAttribute("aria-pressed", "false"); dirty = true; });

    // ---------- ritningen: bara när något ändras och när huset syns ----------
    let visible = true;
    new IntersectionObserver(es => { visible = es[0].isIntersecting; }).observe(canvas);
    function frame() {
      requestAnimationFrame(frame);
      if (!visible || document.hidden) return;
      if (auto) { view.th += 0.0035; dirty = true; }
      if (Math.abs(roofUp - roofGoal) > 0.001) {
        const step = (roofGoal - roofUp) * (calm ? 1 : 0.12);
        roofUp += step;
        for (const m of roof) m.position.z = roofUp * 260;     // i modellens mm, Z uppåt (130 före 2026-12-02)
        // Taket lyfts högt, så vyn följer med: lite uppåt och lite längre bort, så att både taket och huset syns.
        target.y += step * 170; view.r = Math.min(1500, Math.max(380, view.r + step * 300));
        dirty = true;
      }
      if (!dirty) return;
      dirty = false; place(); renderer.render(scene, camera);
    }
    poster.hidden = true;
    canvas.hidden = false;
    roofBtn.hidden = resetBtn.hidden = false;
    resize(); place();
    requestAnimationFrame(frame);
    // Skärmen växlar som på riktigt: väntar, ACCESS GRANTED, väntar, ACCESS DENIED.
    const cycle = [["waiting", 7000], ["granted", 3000], ["waiting", 7000], ["denied", 3000]];
    let step = 0;
    (function next() {
      drawScreen(cycle[step][0]); dirty = true;
      setTimeout(next, cycle[step][1]); step = (step + 1) % cycle.length;
    })();
    window.__house = { view, target, redraw() { dirty = true; }, still() { auto = false; } };   // för testerna
    window.__houseReady = true;
  }
}
// Sidans texter (#L) ligger efter innehållet, så vänta tills hela sidan är inläst.
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", house3d); else house3d();
