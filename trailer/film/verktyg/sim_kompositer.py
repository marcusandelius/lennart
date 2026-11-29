# Projekt Lennart - 0.3, forslag SIM: satter ihop linjeritningen och den fotorealistiska renderingen till ett ritningsblad som blir verklighet.
# Kor:  python3 film/verktyg/sim_kompositer.py <linjepass-mapp (jpg + json)> <fotopass-mapp> <ut-mapp>
# Tider i sekunder in i 0.3 (u, ur json). Bladet: ram och ritningshuvud (0-0,5), ritningen ritas fram fran skivans mitt med ett svagt sken (0,3-1,1),
# centrumlinje, mattlinje for skivan, lutningen, delnamn, DETALJ A (skivan sedd langs axeln med fickan, noten och slaget 0-114 grader),
# rannans lutningar, svepet till fotorealistiskt langs skivans axel och hjaltenotens orange spaar.
# Matten ar tagna ur konstruktionen (cad/plockskiva: skivan 85,2 mm, fickan 25 mm, lutning 45, slag 114, rannan 38/12 grader). Typsnitt: DejaVu Sans Mono (fri licens).
import sys, os, json, math, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
LIN, FOT, UT = sys.argv[1:4]; os.makedirs(UT, exist_ok=True)
def sm(t, a, b): x = min(1, max(0, (t - a) / (b - a))); return x * x * (3 - 2 * x)
GRON, LJUS, ORANGE, MORK = (97, 214, 150), (160, 242, 196), (255, 150, 60), (70, 150, 110)
FONTS = ['/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf', 'C:/Windows/Fonts/DejaVuSansMono-Bold.ttf', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'typsnitt', 'DejaVuSansMono-Bold.ttf')]
FONT = next((f for f in FONTS if os.path.exists(f)), None)
SVEP = (3.0, 3.8); BORT = (4.5, 4.9)   # svepet, och nar mattangivelserna forsvinner (fore kamerans fard ner mot skalen)

def font(px, S): return ImageFont.truetype(FONT, max(8, round(px * S))) if FONT else ImageFont.load_default()
def linje(d, a, b, fill, w, k=1.0):   # linjen ritas fram till andelen k
    d.line([a, (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)], fill=fill, width=w)
def streck(d, a, b, fill, w, monster=(7, 5), k=1.0):   # streckad (monster med tva tal) eller streck-punkt (fyra tal)
    L = math.dist(a, b) * k; ux, uy = ((b[0] - a[0]) / (math.dist(a, b) or 1), (b[1] - a[1]) / (math.dist(a, b) or 1)); p = 0.0; i = 0
    while p < L:
        q = min(L, p + monster[i % len(monster)])
        if i % 2 == 0: d.line([(a[0] + ux * p, a[1] + uy * p), (a[0] + ux * q, a[1] + uy * q)], fill=fill, width=w)
        p = q; i += 1
def pil(d, spets, fran, fill, S):   # pilspets i spets, riktad fran fran
    ang = math.atan2(spets[1] - fran[1], spets[0] - fran[0]); l = 9 * S; b = 0.38
    d.polygon([spets, (spets[0] - l * math.cos(ang - b), spets[1] - l * math.sin(ang - b)), (spets[0] - l * math.cos(ang + b), spets[1] - l * math.sin(ang + b))], fill=fill)
def text(d, xy, s, f, fill, ankare='mm'): d.text(xy, s, font=f, fill=fill, anchor=ankare)
def a_(c, k): return tuple(c[:3]) + (max(0, min(255, int(255 * k))),)

for fn in sorted(f for f in os.listdir(LIN) if f.endswith('.jpg')):
    a = Image.open(os.path.join(LIN, fn)).convert('RGB'); W, H = a.size; S = W / 1280; lw = max(1, round(1.4 * S)); lw2 = max(1, round(2.0 * S))
    b = Image.open(os.path.join(FOT, fn)).convert('RGB') if os.path.exists(os.path.join(FOT, fn)) else a
    jp = os.path.join(LIN, fn[:4] + '.json'); sp = json.load(open(jp)) if os.path.exists(jp) else None
    u = sp['u'] if sp else (int(fn[:4]) / 25 - 6.92); kv = 1 - sm(u, *BORT)
    P = lambda q: (q[0] * W, (1 - q[1]) * H)
    f1, f2, f3 = font(15, S), font(22, S), font(12, S)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # 1. ritningen: linjerna med ett svagt sken, rutnat bakom, framritade i en vaxande cirkel fran skivans mitt
    A = np.asarray(a, np.float32); A = A + np.asarray(a.filter(ImageFilter.GaussianBlur(3 * S)), np.float32) * 0.9
    rut = ((np.mod(xx, 16 * S) < 1.0) | (np.mod(yy, 16 * S) < 1.0)) * 0.045 + ((np.mod(xx, 80 * S) < 1.2) | (np.mod(yy, 80 * S) < 1.2)) * 0.07
    if sp:
        cx, cy = P(sp['bild']['skivmitt']); r = np.hypot(xx - cx, yy - cy); R = 1.2 * math.hypot(W, H) * sm(u, 0.3, 1.1) ** 1.4
        fram = np.clip((R - r) / (8 * S), 0, 1); A = A * fram[..., None] + (np.exp(-((r - R) / (5 * S)) ** 2) * (0.3 < u < 1.1))[..., None] * np.array(LJUS, np.float32) * 0.5
        rut = rut * np.clip((R * 1.3 - r) / (40 * S), 0, 1)
    A = np.maximum(A, rut[..., None] * np.array(GRON, np.float32))
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    if sp:   # noternas korta grona spaar (bara i ritningen)
        for tr in sp['noter']:
            pts = [P(q) for q in tr]
            for k in range(len(pts) - 1): d.line([pts[k], pts[k + 1]], fill=GRON + (int(140 * (1 - k / len(pts)) * kv),), width=max(1, round(1.4 * S)))
    A = np.asarray(Image.alpha_composite(Image.fromarray(np.clip(A, 0, 255).astype(np.uint8)).convert('RGBA'), ov).convert('RGB'), np.float32)
    # 2. svepet: foto dar u_bild < fronten, langs skivans axel i bilden (nedifran vanster upp at hoger)
    p = sm(u, *SVEP); ub = (xx - (H - yy)) / math.sqrt(2); u0, u1 = ub.min() - 20, ub.max() + 20; front = u0 + (u1 - u0) * p
    mask = np.clip((front - ub) / (14 * S), 0, 1)
    ut = A * (1 - mask[..., None]) + np.asarray(b, np.float32) * mask[..., None] + (np.exp(-((ub - front) / (3.0 * S)) ** 2) * (0 < p < 1))[..., None] * np.array(LJUS, np.float32) * 0.9
    img = Image.fromarray(np.clip(ut, 0, 255).astype(np.uint8)).convert('RGBA')
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    # 3. bladets ram och ritningshuvudet (forst pa bladet, borta efter svepet)
    kb = sm(u, 0.0, 0.5) * (1 - sm(u, SVEP[0] + 0.2, SVEP[1]))
    if kb > 0:
        m = 18 * S; c = a_(MORK, 0.9 * kb)
        for p0, p1 in (((m, m), (W - m, m)), ((W - m, m), (W - m, H - m)), ((W - m, H - m), (m, H - m)), ((m, H - m), (m, m))): linje(d, p0, p1, c, lw, kb)
        bw, bh = 330 * S, 78 * S; x0, y0 = W - m - bw, H - m - bh
        d.rectangle([x0, y0, W - m, H - m], outline=c, width=lw); d.line([(x0, y0 + bh * 0.42), (W - m, y0 + bh * 0.42)], fill=c, width=lw); d.line([(x0 + bw * 0.62, y0 + bh * 0.42), (x0 + bw * 0.62, H - m)], fill=c, width=lw)
        text(d, (x0 + 10 * S, y0 + bh * 0.21), 'LENNARTS MATSTATION', f1, a_(LJUS, kb), 'lm')
        text(d, (x0 + 10 * S, y0 + bh * 0.71), 'DOSERING – PLOCKSKIVA', f3, a_(GRON, kb), 'lm')
        text(d, (x0 + bw * 0.62 + 10 * S, y0 + bh * 0.71), '2026-11-25', f3, a_(GRON, kb), 'lm')
    if sp:
        sk = sp['skiva']; c0, v, hz, ax, ax0, ka, kb_, upp = (P(sk[k]) for k in ('c', 'v', 'h', 'axel', 'axel0', 'kant_a', 'kant_b', 'uppat'))
        # 4. centrumlinje genom skivans axel (streck-punkt) och vy-pilen A
        k = sm(u, 0.7, 1.1) * kv
        if k > 0:
            streck(d, ax0, ax, a_(GRON, 0.8 * k), lw, (16 * S, 4 * S, 3 * S, 4 * S), k)
            if k > 0.95: pil(d, (ax[0] + (c0[0] - ax[0]) * 0.18, ax[1] + (c0[1] - ax[1]) * 0.18), ax, a_(LJUS, k), S); text(d, (ax[0] + 12 * S, ax[1] - 8 * S), 'A', f2, a_(LJUS, k))
        # 5. mattlinje for skivans diameter, pa servots sida av skivan
        k = sm(u, 0.9, 1.3) * kv
        if k > 0:
            wx, wy = upp[0] - c0[0], upp[1] - c0[1]; wl = math.hypot(wx, wy) or 1; ox, oy = -wx / wl * 46 * S, -wy / wl * 46 * S
            pa, pb = (ka[0] + ox, ka[1] + oy), (kb_[0] + ox, kb_[1] + oy); col = a_(LJUS, k)
            linje(d, ka, (ka[0] + ox * 1.15, ka[1] + oy * 1.15), a_(GRON, k), lw); linje(d, kb_, (kb_[0] + ox * 1.15, kb_[1] + oy * 1.15), a_(GRON, k), lw)
            linje(d, pa, pb, col, lw, k)
            if k > 0.95: pil(d, pa, pb, col, S); pil(d, pb, pa, col, S)
            mid = ((pa[0] + pb[0]) / 2 + ox * 0.45, (pa[1] + pb[1]) / 2 + oy * 0.45); text(d, mid, 'Ø85', f1, col)
        # 6. lutningen: vagratt referens, skivans plan och bagen mellan dem
        k = sm(u, 1.1, 1.5) * kv
        if k > 0:
            ref = (c0[0] + (hz[0] - c0[0]) * k, c0[1] + (hz[1] - c0[1]) * k); streck(d, c0, ref, a_(LJUS, 0.9 * k), lw); linje(d, c0, v, a_(LJUS, 0.9 * k), lw, k)
            rr = 0.55 * math.dist(c0, hz); a0 = math.degrees(math.atan2(hz[1] - c0[1], hz[0] - c0[0])); a1 = math.degrees(math.atan2(v[1] - c0[1], v[0] - c0[0]))
            lo, hi = sorted((a0, a1)); hi = lo + (hi - lo) * k
            d.arc([c0[0] - rr, c0[1] - rr, c0[0] + rr, c0[1] + rr], lo, hi, fill=a_(LJUS, k), width=lw)
            mm_ = math.radians((lo + hi) / 2); text(d, (c0[0] + 1.4 * rr * math.cos(mm_), c0[1] + 1.4 * rr * math.sin(mm_)), '45°', f1, a_(LJUS, k))
        # 7. delnamn med hanvisningslinjer, i tva kolumner
        DELAR = [('forrad', 'FÖRRÅD', 1), ('skiva', 'PLOCKSKIVA', 1), ('servo', 'SERVO MG996R', -1), ('utfall', 'UTFALL', -1), ('ranna', 'RÄNNA', -1)]
        for i, (nyckel, namn, sida) in enumerate(DELAR):
            k = sm(u, 1.2 + 0.13 * i, 1.45 + 0.13 * i) * kv
            if k <= 0: continue
            pt = P(sp['delar'][nyckel]); col = a_(LJUS, k); lx = W * (0.705 if sida > 0 else 0.215)
            ly = {'forrad': 0.10, 'skiva': 0.66, 'servo': 0.36, 'utfall': 0.52, 'ranna': 0.70}[nyckel] * H
            kn = (lx - sida * 28 * S, ly); d.ellipse([pt[0] - 3 * S, pt[1] - 3 * S, pt[0] + 3 * S, pt[1] + 3 * S], fill=col)
            linje(d, pt, kn, a_(GRON, k), lw, min(1, k * 1.6)); linje(d, kn, (lx + sida * 4 * S, ly), a_(GRON, k), lw)
            text(d, (lx + sida * 10 * S, ly), namn, f1, col, 'lm' if sida > 0 else 'rm')
        # 8. DETALJ A: skivan sedd langs axeln. Fickan foljer skivans vinkel q (0 hogst upp, plockar vid 180, slapper vid 66), noten ritas nar den ligger i fickan
        k = sm(u, 1.5, 1.9) * kv
        if k > 0:
            mx, my, rD = W * 0.845, H * 0.36, 66 * S; kr = rD / 42.6; col = a_(GRON, k); q = sp['q']; slag = max(0.0, 180 - q)
            text(d, (mx, my - rD - 22 * S), 'DETALJ A', f1, a_(LJUS, k))
            d.ellipse([mx - rD, my - rD, mx + rD, my + rD], outline=col, width=lw2); d.ellipse([mx - 4.2 * kr, my - 4.2 * kr, mx + 4.2 * kr, my + 4.2 * kr], outline=col, width=lw)
            streck(d, (mx - rD * 1.15, my), (mx + rD * 1.15, my), a_(GRON, 0.6 * k), lw, (10 * S, 3 * S, 2 * S, 3 * S)); streck(d, (mx, my - rD * 1.15), (mx, my + rD * 1.15), a_(GRON, 0.6 * k), lw, (10 * S, 3 * S, 2 * S, 3 * S))
            fx, fy = mx - 28 * kr * math.sin(math.radians(q)), my - 28 * kr * math.cos(math.radians(q)); fr = 12.5 * kr
            d.ellipse([fx - fr, fy - fr, fx + fr, fy + fr], outline=a_(LJUS, k), width=lw2)
            ang = lambda qq: 270 - qq
            if slag > 0.5: d.arc([mx - 28 * kr, my - 28 * kr, mx + 28 * kr, my + 28 * kr], ang(180), ang(180) + slag, fill=a_(ORANGE, k), width=max(2, round(3 * S)))
            hu, hv, hw = sp['hjalte_lokal']
            if hw < 14 and math.hypot(hu, hv) < 42: d.ellipse([mx + hu * kr - 8.5 * kr, my - hv * kr - 8.5 * kr, mx + hu * kr + 8.5 * kr, my - hv * kr + 8.5 * kr], fill=a_(ORANGE, 0.85 * k))
            sx = mx - 66 * kr * math.sin(math.radians(66)); sy = my - 66 * kr * math.cos(math.radians(66))   # slapplaget (66 grader)
            linje(d, (mx - 44 * kr * math.sin(math.radians(66)), my - 44 * kr * math.cos(math.radians(66))), (sx, sy), a_(GRON, k), lw); text(d, (sx - 6 * S, sy - 8 * S), 'UTFALL', f3, a_(GRON, k), 'rm')
            # mattlinjerna i detaljen: Ø25 vid fickan och slaget
            text(d, (fx + fr + 6 * S, fy + 2 * S), 'Ø25', f3, a_(LJUS, k), 'lm')
            vick = 0.7 < u < 1.85
            text(d, (mx, my + rD + 26 * S), ('VICKAR' if vick else 'SLAG') + '  %d°' % round(slag), f2, a_(ORANGE if slag > 0.5 else LJUS, k))
        # 9. rannans tva lutningar
        k = sm(u, 3.4, 3.8) * kv
        if k > 0:
            rn = sp['ranna']; ra, rb, rc = P(rn['a']), P(rn['b']), P(rn['c'])
            for p0, p1, s_, (ex, ey) in ((ra, rb, '38°', (-50, -34)), (rb, rc, '12°', (-64, -14))):
                mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2); lbl = (mid[0] + ex * S, mid[1] + ey * S)
                d.ellipse([mid[0] - 3 * S, mid[1] - 3 * S, mid[0] + 3 * S, mid[1] + 3 * S], fill=a_(LJUS, k)); linje(d, mid, (mid[0] + ex * 0.62 * S, mid[1] + ey * 0.62 * S), a_(LJUS, k), lw)
                text(d, lbl, s_, f1, a_(LJUS, k))
    img = Image.alpha_composite(img, ov)
    # 10. hjaltenotens spaar, orange med sken (pa bada, borta nar kameran ar pa vag ner)
    if sp:
        k_ = 1 - sm(u, 4.9, 5.3)
        if k_ > 0 and len(sp['hjalte']) > 1:
            l2 = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d2 = ImageDraw.Draw(l2); pts = [P(q) for q in sp['hjalte']]
            d2.line(pts, fill=ORANGE + (int(230 * k_),), width=max(2, round(3 * S)), joint='curve')
            img = Image.alpha_composite(Image.alpha_composite(img, l2.filter(ImageFilter.GaussianBlur(4 * S))), l2)
    img.convert('RGB').save(os.path.join(UT, fn), quality=95)
print('klart', len(os.listdir(UT)))
