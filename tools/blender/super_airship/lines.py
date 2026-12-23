"""Líneas maestras del superdirigible, medidas en las láminas: alturas de cubierta, contornos en planta y superficie del casco.
Todas las piezas se apoyan en estas funciones, así que cambiar una medida aquí mueve todo lo que cuelga de ella."""
from kit import *

# ------------------------------------------------------------------------------------------------ alturas
H_UP = 22.0                                              # cubierta alta (popa y torres)
H_MID = -8.0                                             # cubierta media (rosa de los vientos y cuello)
H_PIT = -21.0                                            # foso de maquinaria de proa
H_WALK = -24.0                                           # pasillo exterior (repisa)
H_QUARTER = 100.0                                        # alcázar: piso del castillo
A_STEP = 915.0                                           # borde de proa de la cubierta alta

# el borde de la cubierta sube del combés de popa al alcázar siguiendo la rampa
sheer = table([(400, 106), (440, 103), (500, 101), (518, 99), (536, 86), (553, 63), (570, 41), (590, 28), (614, 22), (900, 22)])

# ------------------------------------------------------------------------------------------------ popa: media manga y quilla
W_DECK = table([(405, 118), (430, 134), (460, 149), (500, 160), (560, 165), (620, 166), (900, 166)])
W_RED = table([(405, 112), (430, 128), (455, 143), (485, 156), (525, 167), (580, 175), (650, 179), (750, 180), (830, 178), (900, 172)])
W_BULGE = table([(405, 110), (430, 127), (455, 144), (485, 159), (525, 172), (580, 180), (640, 184), (760, 184), (830, 180), (900, 170)])
KEEL_AFT = table([(405, -74), (430, -88), (450, -100), (500, -126), (550, -143), (600, -155), (650, -164), (700, -170), (740, -174), (800, -177), (840, -183), (870, -192), (900, -198)])
H_RED = -31.0                                            # donde empieza la madera roja (bajo la traca blanca)

def aft_s(a, h):
    """Media manga del casco de popa a la altura h (<= H_RED)."""
    hk = KEEL_AFT(a); hb = lerp(H_RED, hk, 0.24); w0, wb = W_RED(a), W_BULGE(a)
    if h >= hb: return lerp(wb, w0, sstep(hb, H_RED, h)) if h < H_RED else w0
    t = clamp((hb - h) / (hb - hk)); return wb * max(0.0, 1 - t ** 2.1) ** 0.62

# ------------------------------------------------------------------------------------------------ centro y proa: media manga por alturas
_HL = [-31, -48, -97, -128, -156, -176, -188]
_ST = {860: (166, 166, 163, 152, 134, 108, 80), 960: (154, 154, 151, 142, 127, 102, 74), 1060: (145, 145, 142, 134, 121, 97, 70), 1150: (143, 143, 140, 132, 119, 95, 68),
       1200: (126, 126, 123, 115, 104, 83, 60), 1245: (90, 90, 87, 81, 74, 60, 42), 1300: (87, 87, 84, 78, 71, 58, 41), 1400: (87, 87, 83, 76, 67, 55, 40), 1430: (92, 92, 84, 75, 66, 54, 40),
       1580: (92, 92, 82, 72, 62, 51, 38), 1620: (81, 81, 73, 64, 55, 46, 35), 1680: (74, 73, 65, 56, 48, 41, 31), 1740: (61, 60, 52, 45, 38, 33, 25), 1800: (40, 39, 33, 28, 23, 20, 15), 1846: (7, 7, 6, 5, 4, 3, 2)}
_W = [table([(a, v[k]) for a, v in sorted(_ST.items())]) for k in range(len(_HL))]
KEEL_MID = table([(860, -197), (900, -199), (1060, -200), (1190, -200), (1225, -194), (1245, -190), (1300, -189), (1580, -188), (1750, -188), (1800, -184), (1846, -168)])

def mid_s(a, h):
    hk = KEEL_MID(a); f = (hk + 190) / 1.0
    if h >= _HL[0]: return _W[0](a)
    k = 0
    while k < len(_HL) - 2 and h < _HL[k + 1]: k += 1
    if h >= _HL[-1]:
        t = (h - _HL[k]) / (_HL[k + 1] - _HL[k]); return lerp(_W[k](a), _W[k + 1](a), t)
    t = clamp((_HL[-1] - h) / max(0.5, _HL[-1] - min(hk, _HL[-1] - 0.5))); return _W[-1](a) * sqrt(max(0.0, 1 - t * t))

def keel(a): return lerp(KEEL_AFT(a), KEEL_MID(a), sstep(800, 885, a)) if 800 < a < 885 else (KEEL_AFT(a) if a <= 800 else KEEL_MID(a))

def hull_s(a, h):
    """Media manga de la piel del casco (sin torres) en cualquier punto bajo la repisa."""
    if a <= 790: return aft_s(a, h)
    if a >= 895: return mid_s(a, h)
    t = sstep(790, 895, a); hk = keel(a); f = lambda k: H_RED + (h - H_RED) * (k - H_RED) / (hk - H_RED)
    return lerp(aft_s(a, f(KEEL_AFT(a))), mid_s(a, f(KEEL_MID(a))), t)

def hull_p(a, h, off=0.0):
    """Punto de la piel (estribor), separado «off» según la normal."""
    p = P(a, hull_s(a, h), h)
    return p + hull_n(a, h) * off if off else p

def hull_n(a, h):
    e = 1.5; du = P(a + e, hull_s(a + e, h), h) - P(a - e, hull_s(a - e, h), h); dv = P(a, hull_s(a, h + e), h + e) - P(a, hull_s(a, h - e), h - e)
    n = du.cross(dv); n = n.normalized() if n.length > 1e-9 else V((1, 0, 0)); return n if n.x >= 0 else -n

# ------------------------------------------------------------------------------------------------ contornos en planta (estribor, de popa a proa)
TC = (962.0, 201.0)                                      # eje de la torre
R_LEDGE = 78.0                                           # radio de la repisa de la torre

W_LEDGE = table([(1070, 148.5), (1110, 149.5), (1140, 149), (1160, 146.5), (1180, 140.5), (1198, 131.5), (1215, 119), (1229, 106), (1241, 94)])
W_NECK = table([(1241, 94), (1250, 91), (1395, 91), (1408, 96), (1418, 101.5), (1430, 104), (1580, 104), (1592, 101), (1605, 93), (1618, 86.5), (1632, 84), (1660, 82), (1700, 76), (1740, 67), (1780, 54.5), (1815, 38), (1838, 19), (1846, 6)])
W_PAR1 = table([(1056, 132), (1110, 131.5), (1145, 130.5), (1165, 126.5), (1185, 118.5), (1202, 107.5), (1216, 94.5), (1228, 80), (1237, 68.5)])
W_PAR2 = table([(1237, 68.5), (1243, 66.5), (1600, 66), (1640, 63.5), (1680, 57), (1720, 48), (1755, 38.5)])

def _tower_arc(off):
    """Tramo del contorno que rodea la torre: diagonal desde el casco, arco y vuelta al casco."""
    cx, cy = TC; r = R_LEDGE + off; q = V((856.0, 168.0 + off, 0)); d = V((cx, cy, 0)) - q; L = d.length; base = atan2(d.y, d.x); be = math.acos(clamp(r / L)) if L > r else 0
    t0 = (base + pi) - be                                 # ángulo (desde el eje de la torre) del punto de tangencia exterior
    pts = [(844.0, 167.0 + off), (850.0, 167.4 + off), (q.x, q.y)]; tx, ty = cx + r * cos(t0), cy + r * sin(t0)
    pts += [(lerp(q.x, tx, k / 4), lerp(q.y, ty, k / 4)) for k in range(1, 4)]
    n = 30; pts += [(cx + r * cos(lerp(t0, 0.0, i / n)), cy + r * sin(lerp(t0, 0.0, i / n))) for i in range(n + 1)]
    x = cx + r; e = 148.5 + off
    pts += [(x, 190), (x, 180 - off * .3)] + [(x + 27 - 27 * cos(k * pi / 12), e + 26 - 26 * sin(k * pi / 12)) for k in range(1, 6)]
    return pts

def ledge_path(off=0.0, a_end=1640.0, tower=True, step=11.0):
    """Contorno exterior de la repisa, desplazado off, como lista de P(a, s, 0)."""
    pts = _tower_arc(off) if tower else [(844.0, 167.0 + off)]
    a = 1070.0 + max(0.0, off)
    while a < 1236: pts.append((a, W_LEDGE(a) + off)); a += step if a < 1140 else step * .62
    k = off * 0.42; pts.append((1241.0 + k, 94.0 + off)); a = 1250.0
    while a < min(a_end, 1392): pts.append((a, W_NECK(a) + off)); a += 24
    for a in (1395, 1402, 1410, 1418, 1428, 1450, 1475, 1500, 1525, 1550, 1580, 1588, 1596, 1604, 1612, 1622, 1632, 1646, 1660, 1680, 1700, 1720, 1740, 1760, 1780, 1798, 1815, 1828, 1838, 1846):
        if a <= a_end: pts.append((a, W_NECK(a) + off))
    return [P(a, max(0.0, s), 0) for a, s in pts]

def parapet_path(off=0.0, a_end=1640.0, step=9.0):
    """Contorno del pretil interior (de la cubierta media a la proa)."""
    pts = []; a = 1056.0
    while a < 1232: pts.append((a, W_PAR1(a) + off)); a += step if a < 1140 else step * .7
    pts.append((1238.5 + off * .4, 67.5 + off)); a = 1248.0
    while a < 1600: pts.append((a, W_PAR2(a) + off)); a += 25.2
    for a in (1600, 1615, 1630, 1645, 1660, 1680, 1700, 1720, 1740, 1755):
        if a <= a_end: pts.append((a, W_PAR2(a) + off))
    return [P(a, s, 0) for a, s in pts]

def lift(pts, h):
    """Sube un camino en planta a la altura h (número o función de a)."""
    return [V((p.x, p.y, h(p.y) if callable(h) else h)) for p in pts]

def strip(aa, h_top, h_bot, off=0.0, n=6, m=0, surf=None, seams=(), depth=0.9):
    """Franja de la piel del casco entre dos líneas h(a); seams: fracciones de altura con junta hundida (tablas)."""
    surf = surf or hull_p; vs = [i / n for i in range(n + 1)]
    for s in seams: vs += [s - 0.004, s, s + 0.004]
    vs = sorted(set(round(v, 5) for v in vs if 0 <= v <= 1)); sm = set(round(s, 5) for s in seams); rows = []
    for v in vs: rows.append([surf(a, lerp(h_top(a), h_bot(a), v), off - (depth if v in sm else 0.0)) for a in aa])
    return grid(rows, m=m)

def frange(a, b, step):
    n = max(1, int(round((b - a) / step))); return [lerp(a, b, i / n) for i in range(n + 1)]
