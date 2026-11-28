/* Huset i 3D på sidan Om Lennart.

   Modellen (version 9, se tools/house_model.py) och three.js r128 hämtas först när besökaren trycker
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
      const [, manifest, data] = await Promise.all([
        loadScript("/static/vendor/three.r128.min.js"),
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

  function start(man, buf) {
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#0A1A10");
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
    // Ett svagt grönt golv under huset
    const floor = new THREE.Mesh(new THREE.CircleGeometry(300, 64), new THREE.MeshStandardMaterial({ color: "#0C2014", roughness: 1 }));
    floor.rotation.x = -Math.PI / 2; floor.position.y = man.min[2] - 0.5; scene.add(floor);

    const camera = new THREE.PerspectiveCamera(32, 1.5, 10, 6000);
    const target = new THREE.Vector3(0, 115, 0);
    const START = { th: 0.55, ph: 1.12, r: 880 };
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

    // ---------- styrning: dra, scrolla och nyp ----------
    const pointers = new Map();
    let pinch = 0;
    const stop = () => { auto = false; };
    canvas.addEventListener("pointerdown", e => { canvas.setPointerCapture(e.pointerId); pointers.set(e.pointerId, [e.clientX, e.clientY]); stop(); });
    canvas.addEventListener("pointerup", e => { pointers.delete(e.pointerId); pinch = 0; });
    canvas.addEventListener("pointercancel", e => { pointers.delete(e.pointerId); pinch = 0; });
    canvas.addEventListener("pointermove", e => {
      if (!pointers.has(e.pointerId)) return;
      const [x0, y0] = pointers.get(e.pointerId);
      pointers.set(e.pointerId, [e.clientX, e.clientY]);
      if (pointers.size === 2) {
        const [a, b] = [...pointers.values()];
        const d = Math.hypot(a[0] - b[0], a[1] - b[1]);
        if (pinch) view.r = Math.min(2200, Math.max(380, view.r * pinch / d));
        pinch = d;
      } else {
        view.th -= (e.clientX - x0) * 0.008;
        view.ph = Math.min(1.5, Math.max(0.25, view.ph - (e.clientY - y0) * 0.006));
      }
      dirty = true;
    });
    canvas.addEventListener("wheel", e => {
      e.preventDefault(); stop();
      view.r = Math.min(2200, Math.max(380, view.r * Math.pow(1.0015, e.deltaY))); dirty = true;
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
    resetBtn.addEventListener("click", () => { Object.assign(view, START); auto = !calm; roofGoal = 0; roofBtn.setAttribute("aria-pressed", "false"); dirty = true; });

    // ---------- ritningen: bara när något ändras och när huset syns ----------
    let visible = true;
    new IntersectionObserver(es => { visible = es[0].isIntersecting; }).observe(canvas);
    function frame() {
      requestAnimationFrame(frame);
      if (!visible || document.hidden) return;
      if (auto) { view.th += 0.0035; dirty = true; }
      if (Math.abs(roofUp - roofGoal) > 0.001) {
        roofUp += (roofGoal - roofUp) * (calm ? 1 : 0.12);
        for (const m of roof) m.position.z = roofUp * 130;     // i modellens mm, Z uppåt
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
    window.__houseReady = true;   // för testerna
  }
}
// Sidans texter (#L) ligger efter innehållet, så vänta tills hela sidan är inläst.
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", house3d); else house3d();
