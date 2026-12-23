"""Casco: madera roja con tracas, costados blancos, repisas y molduras, galería de ventanas, espejo de popa, quilla y módulos ventrales."""
from lines import *

PILLARS = [1054, 1113, 1182, 1250, 1318, 1381]           # pilastras de la galería (coinciden con las abrazaderas del pasillo)
WINDOWS = [1071, 1096, 1135, 1161, 1229, 1271, 1298, 1338, 1363]


# ------------------------------------------------------------------------------------------------ sección transversal por longitud de arco
RED_TOP = table([(821, -30), (836, -76), (853, -92), (866, -108), (875, -124), (884, -140), (1394, -140), (1416, -115)], smooth=False)

def section(a, n=90):
    hk = keel(a); pts = []
    for i in range(n + 1):
        t = i / n; h = lerp(H_RED, hk, sin(pi / 2 * t) if t < 1 else 1.0); pts.append(P(a, hull_s(a, h), h))
    pts[-1] = P(a, 0.0, hk); return pts

def skin_row(a, fr, seam):
    """Puntos de la sección a las fracciones de arco fr; los de «seam» van hundidos (junta entre tablas)."""
    pts = section(a); L = length(pts); out = []
    for f in fr:
        p, t = at_len(pts, f * L); n = V((-t.z, 0, t.x))
        if n.x < 0 and f < 0.6: n = -n
        if f >= 0.6 and n.z > 0: n = -n
        if f in seam: p = p - n * 1.0
        out.append(P(p.y, max(0.0, p.x), p.z))
    out[-1] = P(a, 0.0, out[-1].z); return out

def red_skin():
    N = 21; e = 0.0028; fr, seam = [0.0], set()
    for k in range(1, N): c = k / N; fr += [c - e, c, c + e]; seam.add(c)
    fr.append(1.0)
    aa = [440, 452, 466, 482, 500, 520, 542, 566] + frange(590, 780, 24) + frange(797, 900, 14.7) + frange(925, 1175, 31) + [1190, 1205, 1220, 1234, 1245, 1258] + frange(1285, 1560, 34) + [1580, 1600, 1620, 1645, 1670, 1695, 1720, 1745, 1768, 1790, 1810, 1826, 1838, 1846]
    rows = [skin_row(a, fr, seam) for a in aa]
    ring = [P(stern_a(p.z) + 13, p.x * 0.93, p.z + 3 if p.z < -60 else p.z) for p in rows[0]]; ring[-1] = P(stern_a(ring[-1].z) + 13, 0, ring[-1].z)
    g = grid([ring] + rows, m=0)                                            # las tracas corren enteras; se quitan las que tapa el costado blanco
    g.f = [f for f in g.f if any(g.v[i].z < (RED_TOP(g.v[i].y) if g.v[i].y > 821 else 0) for i in f)]; g.m = [0] * len(g.f); return g, ring


# ------------------------------------------------------------------------------------------------ popa
def stern_a(h): return 392 + (100 - h) * 0.25             # el espejo se inclina: arriba vuela hacia popa

def stern_plane(s, h, w):
    """Punto del espejo de popa: superficie algo abombada."""
    return P(stern_a(h) + 13 * (s / max(1.0, w)) ** 2, s, h)

def aft_side():
    """Costado blanco de popa por encima de la madera roja, hasta la brazola de cubierta, y su vuelta al espejo."""
    aa = [440, 455, 472, 488, 502, 514, 526, 538, 550, 562, 576, 594, 620] + frange(645, 850, 20.5); rows = []; n = 14; sm = {4, 8, 11}; ts = []
    for k in range(n + 1):
        t = k / n
        if k in sm: ts += [(t - .006, 0), (t, .7), (t + .006, 0)]
        else: ts.append((t, 0))
    def pt(a, t, d):
        h = lerp(H_RED, sheer(a) - 8, t); return P(a, W_DECK(a) + 3.0 * (1 - t) - d, h)
    for t, d in ts:
        r = [pt(a, t, d) for a in aa]; p = r[0]; q = P(stern_a(p.z) + 13, p.x * 0.93, p.z); rows.append([q] + r)
    return grid(rows, m=0), [r[0] for r in rows]

def transom(edge_red, edge_white):
    """Espejo de popa: cierra las dos franjas (madera roja abajo, blanco arriba)."""
    g = Geo(); K = 8
    def mono(ed):
        out = []
        for p in (q for q in ed if q.x > .5):
            if len(out) < 2 or (p.z - out[-1].z) * (out[1].z - out[0].z) > 1e-3: out.append(p)
        return out
    for m, ed in ((0, mono(edge_red)), (1, mono(edge_white))): g.join(grid([[stern_plane(p.x * k / K, p.z, p.x) if k < K else p for k in range(K + 1)] for p in ed], m=m))
    return g


# ------------------------------------------------------------------------------------------------ paredes que siguen el contorno de la repisa
def band(path, prof, m=0): return grid([[p + V((n.x * x, n.y * x, 0)) + V((0, 0, y)) for p, n in path] for (x, y) in prof], m=m, flip=True)

def with_normals(pts):
    return [(p, b * k) for p, (t, b, u, k) in zip(pts, frames(pts, V((0, 0, 1))))]

def cut(path, a0, a1):
    """Trozo de un camino (con normales) entre dos valores de a, contando solo el tramo recto de proa (a > 1040)."""
    return [q for q in path if a0 <= q[0].y <= a1]

def index_a(pts, a, start=0):
    for i in range(start, len(pts)):
        if pts[i].y >= a: return i
    return len(pts) - 1


def gothic(w, h, n=7):
    """Contorno de ventana ojival (antihorario, base en y = 0, ancho w, alto h)."""
    r = w * 0.92; c = r - w / 2; hs = h - sqrt(max(0.0, r * r - c * c)); a1 = math.acos(c / r)
    R = [(-c + r * cos(a1 * i / n), hs + r * sin(a1 * i / n)) for i in range(n + 1)]; L = [(-x, y) for x, y in reversed(R[:-1])]
    return [(-w / 2, 0), (w / 2, 0)] + R + L[:-1] if abs(L[-1][1] - 0) > 1e-6 else [(-w / 2, 0), (w / 2, 0)] + R + L

def window(w, h, lights=3, depth=2.0, m_frame=0, m_glass=1, frame=2.0, sill=True):
    """Ventana ojival con marco moldurado, parteluces y tracería. Local: x a la derecha, y arriba, z hacia fuera."""
    g = Geo(); o = gothic(w, h); pts = [V((x, y, 0)) for x, y in o]; r = frame / 2
    g.join(sweep(pts, [(-r, -.4), (r, -.4), (r, depth * .55), (r * .4, depth), (-r * .4, depth), (-r, depth * .55)], V((0, 0, 1)), closed=True, m=m_frame))
    g.join(plate(o, -.6, .15, m=m_glass)); y0 = h * .62; t = frame * .38; W = w - frame
    for k in range(1, lights):
        x = -W / 2 + W * k / lights; g.join(cbox(Matrix.Translation((x, y0 / 2, depth * .3)), t, y0, depth * .55, t * .2, m_frame))
    for k in range(lights):                                                # arquillos de cada luz
        x0 = -W / 2 + W * k / lights; ww = W / lights; q = [V((x0 + ww / 2 - ww / 2 * cos(pi * i / 6), y0 - ww * .25 + ww * .62 * sin(pi * i / 6), depth * .3)) for i in range(7)]
        g.join(sweep(q, pbar(t, depth * .5, t * .2), V((0, 0, 1)), m=m_frame))
    c = [V((h * .095 * cos(2 * pi * i / 12), h * .80 + h * .095 * sin(2 * pi * i / 12), depth * .3)) for i in range(12)]; g.join(sweep(c, pbar(t, depth * .5, t * .2), V((0, 0, 1)), closed=True, m=m_frame))
    if sill: g.join(cbox(Matrix.Translation((0, -frame * .7, depth * .5)), w + frame * 2.2, frame * 1.3, depth * 1.4, frame * .25, m_frame))
    return g

def diamond(w, h, t, m_rim=0, m_core=1, inner=0.62):
    """Rombo ornamental: marco biselado y pirámide central. Local en el plano xy, z hacia fuera."""
    g = Geo(); o = [V((0, -h / 2, 0)), V((w / 2, 0, 0)), V((0, h / 2, 0)), V((-w / 2, 0, 0))]; k = inner
    a = [p + V((0, 0, t * .55)) for p in o]; b = [p * lerp(1, k, .3) + V((0, 0, t)) for p in o]; c = [p * k + V((0, 0, t * .85)) for p in o]; d = [p * k + V((0, 0, t * .5)) for p in o]
    g.join(grid([o, a, b, c, d], closed_u=True, m=m_rim)); base = len(g.v); g.add(d + [V((0, 0, t * 1.5))], [(i, (i + 1) % 4, 4) for i in range(4)], m_core); return g


def build():
    # ---------------------------------------------------------------- madera roja y espejo
    skin, er = red_skin(); emit('Hull_Red_Planks', skin, 'red', 'Hull', mirror=True, outward='axis', sharp=28)
    side, ew = aft_side(); emit('Hull_Aft_White', side, 'white', 'Hull', mirror=True, outward='axis', sharp=28)
    emit('Hull_Transom', transom(er, ew), ['red', 'white'], 'Hull', mirror=True, outward=(700, 0, 0))

    # franja dorada de popa, entre dos filetes blancos
    aa = [594, 606, 622] + frange(645, 846, 25); g = Geo(); q = [P(a, W_DECK(a) + .6, 7.6) for a in aa]
    g.join(sweep(q, prect(-1, 1.6, -6.4, -4.6, .5), m=1)); g.join(sweep(q, pmould(2.8, 7.4, -.6), m=0)); g.join(sweep(q, prect(-1, 2.0, 4.2, 6.0, .5), m=1)); emit('Hull_Aft_Gold_Strip', g, ['gold', 'white'], 'Hull', mirror=True)
    g = sweep([P(a, W_DECK(a) + 3.2, H_RED + .5) for a in [440, 455, 472, 490, 508, 526, 540, 552, 564, 576, 588, 602, 620] + frange(645, 850, 25.6)], pmould(2.6, 4.6, -1.2)); emit('Hull_Aft_Lower_Trim', g, 'white', 'Hull', mirror=True)

    # brazola oscura que sube al alcázar y da la vuelta por popa
    rim = [P(a, W_DECK(a), sheer(a)) for a in [440, 455, 470, 485, 498, 508, 517, 525, 533, 541, 549, 557, 565, 573, 582, 594, 610] + frange(640, 852, 26.5)]
    w = rim[0].x * .93; back = [P(stern_a(100) + 13 * (k / 6) ** 2, w * k / 6, 103) for k in range(7)]
    prof = [(1.8, -9), (2.6, -7.5), (2.6, 1.2), (1.2, 2.8), (-14.5, 2.8), (-16.5, 1.4), (-17.5, 1.4), (-18.5, .2), (-18.5, -9)]
    emit('Hull_Aft_Coaming', sweep(back + rim, prof, m=0), 'slate', 'Hull', mirror=True)

    # ---------------------------------------------------------------- carena blanca que abraza la madera en la popa
    top = table([(789, -63), (797, -55), (808, -46), (821, -38.5), (830, -37), (884, -36)]); bot = table([(789, -65), (800, -71), (816, -80), (836, -93), (853, -109), (866, -128), (875, -148), (884, -176)])
    ck = frange(789, 884, 5.6); g = strip(ck, top, bot, 4.2, n=9); g.join(strip(ck, top, bot, 0.0, n=1), m=0); emit('Hull_Cheek', g, 'white', 'Hull', mirror=True, outward='axis')
    tp = [hull_p(a, top(a), 3.4) for a in ck]; bt = [hull_p(a, bot(a), 3.4) for a in ck]; g = Geo()
    g.join(sweep(tp, pmould(3.2, 6.5, -2.2), V((0, 0, 1)), m=0))
    g.join(tube(bt, 2.3, 6, m=1)); emit('Hull_Cheek_Trim', g, ['gold', 'white'], 'Hull', mirror=True)

    # ---------------------------------------------------------------- repisa, moldura dorada y faja blanca (popa -> proa, rodeando la torre)
    led = with_normals(ledge_path()); fore = led
    emit('Hull_Ledge', band(fore, [(-26, -24), (-2, -24), (-.4, -24.8), (.6, -26.4), (.6, -28.6), (-.4, -30.2), (-2, -31), (-8, -31)]), 'ledge', 'Hull', mirror=True, outward='axis')
    emit('Hull_Gold_Band', band(fore, [(-8, -31), (-2.6, -31), (-2.0, -32.2), (-2.6, -33.4), (-3.4, -34), (-3.2, -36), (-2.4, -36.8), (-2.4, -38), (-3.4, -39), (-8, -39)]), 'gold', 'Hull', mirror=True, outward='axis')
    i1 = index_a([p for p, n in led], 1376, 60)
    emit('Hull_White_Band', band(led[:i1 + 1], [(-6, -39), (-6, -47), (-6.6, -48), (-26, -48)]), 'white', 'Hull', mirror=True, outward='axis')

    # ---------------------------------------------------------------- paredes que unen el casco con la torre, con su ménsula hacia la quilla
    ia = next(i for i, (p, n) in enumerate(led) if p.y > 905 and p.x > 200); path = led[:ia + 1]; hs = [-47, -62, -78, -90]
    def corbel(path, flip=False):
        rows = [[V((p.x + n.x * -6.4, p.y + n.y * -6.4, h)) for p, n in path] for h in hs]     # 0,4 por dentro del tambor de la torre: no se pisan
        for k in range(1, 9):
            t = k / 8; h = lerp(-90, -153, t); r = []
            for p, n in path: a = p.y + n.y * -6.4; s0 = p.x + n.x * -6.4; s1 = hull_s(a, h) + 3.8; r.append(P(a, lerp(s0, s1, sin(pi / 2 * t) ** .8), h))
            rows.append(r)
        return grid(rows)
    j0 = next(i for i, (p, n) in enumerate(led) if i > 20 and p.y > 1030); j1 = next(i for i, (p, n) in enumerate(led) if i > 30 and p.y > 1052)
    g = corbel(path); g.join(corbel(led[j0:j1 + 1])); emit('Hull_Tower_Corbels', g, 'white', 'Hull', mirror=True, outward='axis')

    # ---------------------------------------------------------------- galería: fondo hundido, antepecho y pilastras
    i0 = index_a([p for p, n in led], 1041, 40); gal = led[i0:i1 + 1]
    emit('Gallery_Recess', band(gal, [(-23, -47.5), (-23, -87.5)]), 'interior', 'Hull', mirror=True, outward='axis')
    ends = Geo()
    for (p, n), sg in ((gal[0], 1), (gal[-1], -1)):
        a, b = p + n * -5.5, p + n * -24; ends.add([V((q.x, q.y, z)) for q in (a, b) for z in (-47.5, -88)], [(0, 1, 3, 2)], 0)
    emit('Gallery_Ends', ends, 'white', 'Hull', mirror=True, recalc=False)
    i2 = index_a([p for p, n in led], 1032, 34); sill = led[max(0, i0 - 2):i1 + 1]
    emit('Gallery_Sill', band(sill, [(-24, -87), (1.4, -87), (2.6, -88.2), (2.6, -91), (.6, -92.2), (.2, -95.4), (-1.4, -97), (-10, -97)]), 'ledge', 'Hull', mirror=True, outward='axis')
    pi_, dia = Geo(), Geo()
    pp = [p for p, n in led]
    def at_a(a):
        i = index_a(pp, a, 40); p0, p1 = led[i - 1], led[i]; t = clamp((a - p0[0].y) / max(1e-6, p1[0].y - p0[0].y)); n = (p0[1] * (1 - t) + p1[1] * t).normalized(); return p0[0].lerp(p1[0], t), n
    for a in PILLARS:
        p, n = at_a(a); M = wall_basis(p + n * -9.0 + V((0, 0, -67.8)), n)
        pi_.join(cbox(M, 9.4, 40.5, 8.5, 1.0)); pi_.join(cbox(M @ Matrix.Translation((0, 17.6, .8)), 12.5, 4.6, 10, .9)); pi_.join(cbox(M @ Matrix.Translation((0, -17.8, .8)), 12, 4.0, 10, .9)); pi_.join(cbox(M @ Matrix.Translation((0, -.4, 4.4)), 4.6, 27, 1.8, .6))
        dia.join(diamond(9.4, 23, 3.4), wall_basis(p + n * -2.6 + V((0, 0, -37)), n))
    emit('Gallery_Pillars', pi_, 'white', 'Hull', mirror=True, bevel=None); emit('Gallery_Diamonds', dia, ['gold', 'ember'], 'Hull', mirror=True, sharp=20)
    win = Geo()
    for a in WINDOWS: p, n = at_a(a); win.join(window(19.5, 29, 3, 2.4), wall_basis(p + n * -22.6 + V((0, 0, -83.5)), n))
    p, n = at_a(1204); win.join(window(20, 34, 2, 2.4, sill=False), wall_basis(p + n * -22.6 + V((0, 0, -87)), n))
    emit('Gallery_Windows', win, ['bronze', 'window'], 'Hull', mirror=True, sharp=30)
    rl = Geo()                                                             # barandilla de la galería
    for (a0, a1) in zip(PILLARS[:-1], PILLARS[1:]):
        m0 = [at_a(x) for x in frange(a0 + 5, a1 - 5, 9)]; q = [p + n * -4.6 + V((0, 0, -77.5)) for p, n in m0]; rl.join(sweep(q, pbar(1.5, 1.3, .35)))
        for p, n in [at_a(x) for x in frange(a0 + 9, a1 - 9, 8.2)]: rl.join(cbox(Matrix.Translation(p + n * -4.6 + V((0, 0, -82.4))), .9, .9, 9.4, .2))
    emit('Gallery_Railing', rl, 'bronze', 'Hull', mirror=True)

    # ---------------------------------------------------------------- costado blanco inferior: paneles con junta, pilastras y remate dorado
    LB = table([(884, -153), (1394, -153), (1416, -128)], smooth=False); aa = frange(878, 1034, 26) + frange(1046, 1180, 16.7) + [1190, 1200, 1210, 1220, 1230, 1239, 1246, 1254] + frange(1275, 1392, 23.4) + [1400, 1408, 1416]
    g = strip(aa, lambda a: -96.0, LB, 4.15, n=5, seams=(.30, .54)); g.join(grid([[hull_p(a, LB(a), 4.15) for a in aa], [hull_p(a, LB(a) - 1.2, -2) for a in aa]])); emit('Hull_Lower_White', g, 'white', 'Hull', mirror=True, outward='axis', sharp=28)
    tr = Geo(); tr.join(sweep([hull_p(a, LB(a) - 1.6, 3.6) for a in aa], pmould(2.8, 5.0, -2.0))); emit('Hull_Lower_Gold_Trim', tr, 'gold', 'Hull', mirror=True)
    pl = Geo()
    for a in PILLARS:
        q = [hull_p(a, h, 4.0) for h in (-96.5, -104, -118, -132, -146, -154.5)]; n = [hull_n(a, h) for h in (-96.5, -104, -118, -132, -146, -154.5)]
        pl.join(sweep(q, pbar(8.6, 5.0, 1.1), n)); pl.join(sweep(q[1:5], pbar(3.4, 7.6, .8), n[1:5]))
    emit('Hull_Lower_Pilasters', pl, 'white', 'Hull', mirror=True)
    pn = Geo()                                                             # cuarterones entre pilastras
    for (a0, a1) in zip([1000] + PILLARS[:-1], PILLARS):
        if a0 == 1000: continue
        for (h0, h1) in ((-99.5, -110.5), (-113.5, -123.5), (-127.5, -149.5)):
            b0, b1 = a0 + 8.5, a1 - 8.5; xs = frange(b0, b1, 11); rim = [hull_p(x, h0, 4.4) for x in xs] + [hull_p(b1, lerp(h0, h1, .5), 4.4)] + [hull_p(x, h1, 4.4) for x in reversed(xs)] + [hull_p(b0, lerp(h0, h1, .5), 4.4)]
            nn = [hull_n(p.y, p.z) for p in rim]; pn.join(sweep(rim, [(-.7, -.4), (.7, -.4), (.7, .5), (.25, 1.0), (-.25, 1.0), (-.7, .5)], nn, closed=True))
    emit('Hull_Lower_Panel_Mouldings', pn, 'white', 'Hull', mirror=True)

    # ---------------------------------------------------------------- costado blanco de proa (bajo los cañones)
    aa = [1376, 1384, 1394, 1402, 1410, 1418, 1428] + frange(1452, 1580, 25.6) + [1592, 1604, 1618, 1632, 1650, 1670, 1690, 1710, 1730, 1748, 1766, 1784, 1800, 1813]
    FB = table([(1376, -96), (1384, -103), (1416, -128), (1846, -128)], smooth=False); g = strip(aa, lambda a: -38.0, FB, 4.4, n=7, seams=(.42, .70)); g.join(grid([[hull_p(a, FB(a), 4.4) for a in aa], [hull_p(a, FB(a) - 1.2, -2) for a in aa]]))
    emit('Hull_Fore_White', g, 'white', 'Hull', mirror=True, outward='axis', sharp=28)
    tr = Geo(); a2 = [a for a in aa if a >= 1416]; tr.join(sweep([hull_p(a, -129.6, 3.6) for a in a2], pmould(2.8, 5.0, -2.0))); tr.join(sweep([hull_p(a, FB(a) - .5, 4.6) for a in (1378, 1388, 1398, 1408, 1417)], pbar(4.6, 5.2, 1)))
    emit('Hull_Fore_Gold_Trim', tr, ['gold'], 'Hull', mirror=True)

    # costillas doradas sobre la madera roja (centro y proa)
    rb = Geo()
    for a, h0, h1, lean in [(888, -150, -188, 6), (1036, -156, -186, 7), (1182, -156, -184, 5), (1262, -156, -180, 6), (1340, -156, -180, 5), (1396, -153, -180, 5)] + [(1598 + 31.5 * k, -131, -182, 10) for k in range(5)]:
        hs = [lerp(h0, h1, i / 9) for i in range(10)]; q = [hull_p(a + lean * (i / 9) ** 1.6, h, .4) for i, h in enumerate(hs)]; n = [hull_n(p.y, p.z) for p in q]; rb.join(sweep(q, pbar(4.0, 3.4, .9), n))
    emit('Hull_Gold_Ribs', rb, 'gold', 'Hull', mirror=True)

    # ---------------------------------------------------------------- quilla: módulos ventrales
    g = Geo()
    def keel_box(a0, a1, w0, w1, h0, h1, ca, m=0, n=5):
        """Módulo de sección trapezoidal bajo la quilla, con los extremos en rampa (ca)."""
        rows = []
        for (a, k) in ((a0, 0.0), (a0 + ca * .5, .55), (a0 + ca, 1.0), (a1 - ca, 1.0), (a1 - ca * .5, .55), (a1, 0.0)):
            z = lerp(h0, h1, k); w = lerp(w0, w1, k); rows.append([P(a, w0, h0 + 8), P(a, w0, lerp(h0, z, .3)), P(a, w, z + 3 * k), P(a, w - 3.5, z), P(a, 0, z)])
        g.join(grid(rows, m=m))
    keel_box(1283, 1402, 36, 29, -188, -206.5, 22); keel_box(1398, 1540, 33, 24, -187, -200.5, 14); emit('Keel_Modules', g, 'red', 'Hull', mirror=True, outward='axis', sharp=25)
    g = Geo()
    for a in (1306, 1342, 1378): g.join(sweep([P(a, 35.6, -186), P(a, 34.6, -194), P(a, 30.0, -204.6), P(a, 25.6, -207.2), P(a, 0, -207.2)], pbar(4, 2.4, .6), [V((1, 0, .2)), V((1, 0, 0)), V((.8, 0, -.6)), V((0, 0, -1)), V((0, 0, -1))]))
    for a in (1424, 1466, 1508): g.join(sweep([P(a, 32.8, -186), P(a, 29.4, -196), P(a, 25.0, -200.8), P(a, 0, -201.0)], pbar(3.4, 2.2, .5), [V((1, 0, 0)), V((.8, 0, -.4)), V((.3, 0, -1)), V((0, 0, -1))]))
    emit('Keel_Module_Ribs', g, 'gold', 'Hull', mirror=True)
