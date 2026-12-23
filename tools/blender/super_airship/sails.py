"""Mástil, cubo dorado y las velas de energía: la grande con su corona de filigrana, la pequeña con el hueco circular y las dos laterales."""
from lines import *
from materials import SAIL_TILE
from castle import volute, feather, horn
from stern import HUB


# ================================================================================================ membranas
def coons(c0, c1, d0, d1, nu, nv, bulge=0.0, side=1.0):
    """Superficie entre cuatro curvas (c0, c1: v = 0 y 1; d0, d1: u = 0 y 1), algo hinchada. Devuelve filas de puntos."""
    C0, C1 = resample(c0, nu + 1), resample(c1, nu + 1); D0, D1 = resample(d0, nv + 1), resample(d1, nv + 1); rows = []
    for j in range(nv + 1):
        v = j / nv; r = []
        for i in range(nu + 1):
            u = i / nu; r.append(C0[i] * (1 - v) + C1[i] * v + D0[j] * (1 - u) + D1[j] * u - (C0[0] * (1 - u) * (1 - v) + C0[-1] * u * (1 - v) + C1[0] * (1 - u) * v + C1[-1] * u * v))
        rows.append(r)
    if bulge:
        out = [list(r) for r in rows]
        for j in range(1, nv):
            for i in range(1, nu):
                n = (rows[j][i + 1] - rows[j][i - 1]).cross(rows[j + 1][i] - rows[j - 1][i]).normalized() * side; u, v = i / nu, j / nv; out[j][i] = rows[j][i] + n * (bulge * (4 * u * (1 - u)) ** .7 * (4 * v * (1 - v)) ** .7)
        rows = out
    return rows

class Sail:
    """Reúne membranas con sus UV en px (la textura de panal se repite cada SAIL_TILE px)."""
    def __init__(self): self.g, self.uv = Geo(), []
    def add(self, rows, u0=0.0, v0=0.0):
        nv, nu = len(rows) - 1, len(rows[0]) - 1; mid = rows[nv * 2 // 3]; us = [0.0]; vs = [0.0]
        for i in range(nu): us.append(us[-1] + (mid[i + 1] - mid[i]).length)
        for j in range(nv): vs.append(vs[-1] + (rows[j + 1][nu // 2] - rows[j][nu // 2]).length)
        self.g.join(grid(rows)); self.uv += [((u0 + us[i]) / SAIL_TILE, (v0 + vs[j]) / SAIL_TILE) for j in range(nv + 1) for i in range(nu + 1)]
    def emit(self, name): emit(name, self.g, 'sail', 'Sails', mirror=True, uvs=self.uv, recalc=False, weld=0, sharp=None)

def rim(pts, r=1.0): return tube(pts, r, 5)


# ================================================================================================ varas
def spar(pts, r0, r1, step=27.0, knots=True, m=0, m_k=0, first=14.0, sec=None, kn=1.0, up=(0, 0, 1), spike=0.0):
    """Vara que se afila de r0 a r1, con anillas cada «step» px; spike: largo de las dos puntas del huso (0 = anilla lisa). sec: None (redonda) o (ancho, alto) relativos para viga plana."""
    pts = [V(p) for p in pts]; L = length(pts); f = lambda t: lerp(r0, r1, t) / r0; g = Geo()
    if sec is None: g.join(tube(pts, r0, 9, scale=f, m=m))
    else: g.join(sweep(pts, pbar(2 * r0 * sec[0], 2 * r0 * sec[1], r0 * .42), transport(pts, V(up)), scale=f, m=m))
    d = first
    while knots and d < L - 8:
        p, t = at_len(pts, d); r = lerp(r0, r1, d / L) * kn; B = basis(p, t, up); a, b = (sec if sec else (1, 1))
        if spike: g.join(loft([[B @ V((x * k * r, y * k * r, z * r)) for x, y in pcirc(1, 8, pi / 8)] for k, z in ((1.0, -1.1), (1.5, -.5), (1.5, .5), (1.0, 1.1))], True, True, True, m=m_k))
        else: g.join(loft([[B @ V((q[0] * r * b * k, q[1] * r * a * k, z)) for q in pcirc(1.08, 8, pi / 8)] for k, z in ((1.05, -r * .8), (1.32, -r * .5), (1.32, r * .5), (1.05, r * .8))], True, True, True, m=m_k))
        if spike:
            for sg in (1, -1): e = B.to_3x3() @ V((sg, 0, 0)); q = p + e * r; T = basis(q, e, t); g.join(loft([[T @ V((x * r * 1.0, y * r * .7, 0)) for x, y in pcirc(1, 4)], [T @ V((x * .05, y * .05, spike)) for x, y in pcirc(1, 4)]], True, False, True, m=m_k))
        d += step
    return g

def spear(p, d, up, L, w, m=0, barbs=True):
    """Remate en punta de lanza con dos garfios."""
    d = V(d).normalized(); u = V(up); u = (u - d * u.dot(d)).normalized(); b = d.cross(u); p = V(p); g = Geo()
    g.join(horn([p - d * w * 1.2, p, p + d * L * .4, p + d * L * .72 + u * L * .04, p + d * L + u * L * .16], b, w, w * .8, 5, 'lens', .7, .92, m=m)); g.join(loft([[basis(p, d, u) @ V((x * k, y * k, z)) for x, y in pcirc(1, 8)] for k, z in ((w * .7, -w * 1.7), (w * 1.15, -w * .9), (w * 1.15, -w * .1), (w * .7, w * .6))], True, True, True, m=m))
    if barbs:
        for s in (1, -1): g.join(horn([p - d * w * .2, p + u * (s * L * .20) + d * L * .02, p + u * (s * L * .42) - d * L * .05, p + u * (s * L * .60) - d * L * .20], b, w * .74, w * .6, 5, 'lens', .8, .9, m=m))
    return g


# ================================================================================================ trazado (a, s, h) de las tres velas
def C(pts, per=8): return catmull([P(*p) for p in pts], per)
MAST = [(424, 0, 286), (418, 0, 300), (407, 0, 320), (397, 0, 338), (390, 0, 349)]
CENTRE = [(384, 0, 353), (352, 0, 374), (308, 0, 403), (262, 0, 432), (205, 0, 463), (145, 0, 489), (82, 0, 508)]
S_RIM1 = [(262, 0, 432), (259, 46, 427), (260, 88, 413), (265, 127, 394), (276, 165, 369), (292, 200, 339), (312, 232, 305)]
S_LAT1 = [(389, 48, 331), (376, 92, 338), (356, 142, 334), (334, 188, 322), (312, 232, 305)]
S_LAT2 = [(397, 60, 313), (385, 100, 319), (366, 150, 316), (344, 196, 304), (322, 239, 287)]
S_RIM2 = [(322, 239, 287), (336, 244, 266), (358, 242, 240), (386, 235, 212), (416, 222, 183), (448, 204, 153), (482, 182, 121)]
S_LOW = [(441, 64, 261), (452, 95, 226), (463, 125, 189), (473, 154, 154), (482, 182, 121)]
B_RIM1 = [(82, 0, 508), (81, 55, 501), (82, 110, 481), (86, 162, 452), (91, 208, 421), (98, 250, 381), (108, 287, 323)]
B_LAT1 = [(368, 26, 361), (322, 74, 362), (271, 125, 354), (214, 184, 345), (158, 240, 335), (108, 287, 323)]
B_LAT2 = [(376, 42, 345), (330, 90, 345), (280, 139, 337), (222, 198, 327), (164, 254, 317), (113, 301, 305)]
B_RIM2 = [(113, 301, 305), (129, 327, 242), (157, 344, 174), (194, 352, 109), (240, 359, 57), (294, 357, 30), (348, 342, 42), (390, 323, 84)]
B_LOW = [(430, 86, 213), (419, 158, 206), (405, 230, 178), (395, 286, 132), (390, 323, 84)]
RIM_U = [(290, 333, 238), (286, 391, 162), (285, 442, 84), (290, 480, 7)]
RIM_D = [(290, 480, 7), (313, 480, -72), (350, 454, -152), (398, 402, -226)]
U_SP = [HUB, (498, 254, 39), (456, 280, 67), (413, 300, 98), (370, 314, 143), (328, 325, 192), (290, 333, 238)]
L_SP = [(514, 274, -10), (485, 312, -8), (436, 361, -4), (385, 405, 0), (335, 446, 4), (290, 480, 7)]
D_SP = [HUB, (522, 250, -18), (504, 284, -55), (468, 324, -112), (430, 368, -166), (398, 402, -226)]


def mast():
    m = C(MAST, 5); g = Geo(); g.join(tube(m, 7.4, 16, scale=lambda t: 1 - .22 * t, m=0))
    for k, (r, h) in enumerate(((9.6, 5), (9.0, 26), (8.6, 47))): p, t = at_len(m, h); B = basis(p, t); g.join(loft([[B @ V((x * q, y * q, z)) for x, y in pcirc(1, 18)] for q, z in ((r * .82, -3.4), (r, -2.4), (r * 1.1, 0), (r, 2.4), (r * .82, 3.4))], True, True, True, m=1))
    p, t = at_len(m, 36); B = basis(p, t, (1, 0, 0)); g.join(loft([[B @ V((x * q, y * q, z)) for x, y in pcirc(1, 12)] for q, z in ((8, -7), (12, -5), (13, 0), (12, 5), (8, 7))], True, True, True, m=2))
    emit('Mast', g, ['ledge', 'bronze', 'dark'], 'Sails')
    # cubo del tope: collar dorado con bolas de acero, pico hacia proa y brazos hacia las varas
    h = P(388, 0, 351); g = Geo(); g.join(revolve([(.01, -13), (8, -12), (13, -7), (14.6, 0), (13, 7), (8, 12), (.01, 13)], 24, h, (1, 0, 0), m=0))
    for sg in (1, -1): g.join(revolve([(6.6, 0), (6.4, 2.6), (4.4, 5.4), (.01, 6.6)], 16, h + V((13 * sg, 0, 0)), (sg, 0, 0), m=1)); g.join(revolve([(5, 0), (4.8, 2), (3, 4), (.01, 4.8)], 14, P(409, 4 * sg, 347), (sg, 0, 0), m=1))
    g.join(horn([P(384, 0, 352), P(404, 0, 350), P(424, 0, 352), P(440, 0, 356), P(452, 0, 361)], (0, 0, 1), 9.0, 9, 6, 'lens', .95, .9)); g.join(horn([P(414, 0, 346), P(428, 0, 344), P(440, 0, 345), P(449, 0, 349)], (0, 0, 1), 5, 6, 5, 'lens', .8, .9))
    g.join(loft([[basis(p, t, (1, 0, 0)) @ V((x * r * 1.4, y * r, 0)) for x, y in pcirc(1, 14)] for r, (p, t) in ((r, at_len(C(CENTRE), d)) for r, d in ((13.5, 0), (10.6, 12), (7.4, 26), (5.2, 42), (4.4, 52)))], True, True, True, m=0))
    p = P(396, 0, 362); g.join(diamond3(p, (0, .7, .7), 9, 14, 5, 2))
    emit('Mast_Head', g, ['gold', 'steel', 'ember'], 'Sails')
    g = Geo()
    for q, w in (([(386, 10, 354), (384, 26, 349), (386, 42, 336), (390, 52, 330)], 6.4), ([(380, 8, 360), (372, 18, 364), (367, 28, 361)], 4.6)): c = C(q, 6); g.join(blade(c, V((0, .4, 1)), lambda t, w=w: w * (1 - .35 * t), 5, 'lens'))
    g.join(volute(lambda x, y: (P(377 + .3 * x, x, 351 + y), V((0, 1, .2)).normalized()), 28, -9, 5.5, 1.3, pi / 2, -1, 1.8, 3)); emit('Mast_Head_Arms', g, 'gold', 'Sails', mirror=True)
    # brazos oscuros: del mástil a la segunda vara y de la base a la vara baja
    g = Geo(); a = P(406, 6, 319)
    for q, r in (([(405, 8, 317), (408, 26, 301), (405, 46, 303), (398, 60, 312)], 3.4), ([(427, 12, 247), (438, 32, 241), (446, 52, 247), (443, 66, 256)], 4.4), ([(424, 20, 238), (432, 46, 214), (432, 70, 208), (430, 88, 212)], 4.0)): c = C(q, 6); g.join(tube(c, r, 9, scale=lambda t: 1.25 - .35 * t, m=0)); p, t = at_len(c, 6); B = basis(p, t); g.join(loft([[B @ V((x * k, y * k, z)) for x, y in pcirc(r, 12)] for k, z in ((1.1, -4), (1.7, -3), (1.8, 0), (1.7, 3), (1.1, 4))], True, True, True, m=1))
    emit('Mast_Arms', g, ['ledge', 'bronze'], 'Sails', mirror=True)

def diamond3(p, n, w, h, t, m_core):
    from hull import diamond
    r = Geo(); r.join(diamond(w, h, t, 0, m_core), wall_basis(p, V(n))); return r


def sails():
    ce = C(CENTRE); I = lambda q, a, b: [p for p in q if a <= p.y <= b]
    s = Sail()                                                              # vela grande
    ci = [p for p in ce if p.y <= 330]; top = [V((p.x, p.y, p.z - 2.4)) for p in ci]; l1 = C(B_LAT1); l1i = [p for p in l1 if p.y <= 338]
    s.add(coons([top[0], P(338, 28, 378), l1i[0]], C(B_RIM1), top, l1i, 26, 22, 9, -1)); l2 = [p for p in C(B_LAT2) if p.y <= 346]
    s.add(coons(C([tuple((l2[0].y, l2[0].x, l2[0].z)), (394, 104, 300), (420, 104, 256), (430, 86, 213)], 8), C(B_RIM2), l2, C(B_LOW), 30, 22, 14, -1), 310, 130); s.emit('Sail_Main')
    s = Sail()                                                              # vela pequeña
    ci = [V((p.x, p.y, p.z + 1.4)) for p in ce if 261.5 <= p.y <= 356]; ci[-1] = P(262, 0, 433); l1 = C(S_LAT1); s.add(coons(C([(ci[0].y, 0, ci[0].z), (364, 22, 366), (380, 38, 348), (389, 48, 331)], 6), C(S_RIM1), ci, l1, 26, 16, 8, -1), 90, 40)
    s.add(coons(C([(397, 60, 313), (409, 78, 297), (424, 82, 279), (441, 64, 261)], 6), C(S_RIM2), C(S_LAT2), C(S_LOW), 26, 18, 10, -1), 30, 250); s.emit('Sail_Upper')
    s = Sail()                                                              # velas laterales
    u, l, d = C(U_SP), C(L_SP), C(D_SP); u = [p for p in u if p.y < 492]; d = [p for p in d if p.z < -50]
    s.add(coons(C([(u[0].y, u[0].x, u[0].z), (492, 272, 18), (506, 282, -9)], 6), C(RIM_U, 6), u, [p for p in l if p.y < 508], 22, 20, 9, 1), 60, 60)
    s.add(coons(C([(506, 282, -9), (500, 286, -32), (d[0].y, d[0].x, d[0].z)], 6), C(RIM_D, 6), [p for p in l if p.y < 508], d, 22, 20, 9, 1), 260, 300); s.emit('Sail_Side')
    # cantos luminosos de las membranas
    g = Geo()
    for q in (B_RIM1, B_RIM2, S_RIM1, S_RIM2): g.join(rim(C(q), .8))
    for q in ([(397, 60, 313), (409, 78, 297), (424, 82, 279), (441, 64, 261)], RIM_U, RIM_D, [(494, 256, 41), (492, 272, 18), (506, 282, -9), (500, 286, -32), (505, 283, -53)]): g.join(rim(C(q, 6), .8))
    emit('Sail_Glow_Edges', g, 'energy', 'Sails', mirror=True)


def spars():
    N = V((-.5, 0, .85)); g = Geo(); g.join(spar(C(CENTRE), 3.6, 2.8, 46, True, first=62)); emit('Spar_Centre', g, 'bronze', 'Sails')
    g = Geo()
    for q, r0, r1, st in ((B_LAT1, 4.0, 3.4, 44), (B_LAT2, 4.0, 3.4, 44), (S_LAT1, 3.7, 2.9, 38), (S_LAT2, 3.7, 2.9, 38)):
        c = C(q)
        if q is B_LAT2: c = C([(391, 7, 350), (391, 20, 347), (386, 33, 345.4), (376, 42, 345), (365, 52.6, 345)], 6)[:18] + c      # la segunda vara nace del cubo, no en el aire
        g.join(spar(c, r0, r1, st, True, sec=(.72, 1.15), first=20 if q is not B_LAT2 else 62, kn=.86, up=N)); d = (c[-1] - c[-3]).normalized(); g.join(horn([c[-1] - d * 4, c[-1] + d * 8, c[-1] + d * 19, c[-1] + d * 30], N, r1 * 1.7, r1 * 1.2, 4, 'lens', .8, .95))
    for q, r0, r1, st in ((B_LOW, 3.8, 3.2, 44), (S_LOW, 3.4, 2.8, 34)):
        c = C(q); g.join(spar(c, r0, r1, st, True, sec=(.8, 1.05), first=26, kn=.86, up=N)); d = (c[-1] - c[-3]).normalized(); g.join(horn([c[-1] - d * 4, c[-1] + d * 8, c[-1] + d * 24], N, r1 * 1.6, r1 * 1.2, 4, 'lens', .8, .95)); d = (c[0] - c[2]).normalized(); g.join(horn([c[0] - d * 4, c[0] + d * 6, c[0] + d * 20], N, r0 * 1.5, r0 * 1.1, 4, 'lens', .8, .95))
    for q, r in (([(384, 8, 356), (346, 46, 388), (306, 88, 400), (265, 127, 394), (252, 139, 390)], 1.9), ): g.join(tube(C(q), r, 7, scale=lambda t: 1.2 - .55 * t))
    emit('Spars_Upper', g, 'gold', 'Sails', mirror=True)
    g = Geo()                                                               # varas de las velas laterales, con garfios en las puntas
    for q, r0, r1, L, up in ((U_SP, 4.4, 2.9, 38, (.3, .2, 1)), (L_SP, 3.1, 2.7, 34, (0, 0, 1)), (D_SP, 4.4, 2.8, 46, (1, 0, .2))): c = C(q); g.join(spar(c, r0, r1, 27, True, first=40 if q is not L_SP else 18, spike=5.0 if q is L_SP else 3.2, up=(0, 0, 1) if q is L_SP else (1, 0, 0))); d = (c[-1] - c[-4]).normalized(); g.join(spear(c[-1] + d * 3, d, up, L, 5.6))
    p, t = at_len(C(L_SP), 3); g.join(diamond_node(p, t, 7, 15)); emit('Spars_Side', g, 'bronze', 'Sails', mirror=True)

def diamond_node(p, t, r, L):
    g = Geo(); B = basis(p, t)
    for k in range(4): a = pi / 2 * k; e = B.to_3x3() @ V((cos(a), sin(a), 0)); g.join(horn([p - e * 1, p + e * L * .4, p + e * L], B.to_3x3() @ V((0, 0, 1)), r * .62, r * .5, 4, 'lens', .9, .9))
    g.join(horn([p + V(t) * 2, p - V(t) * L * .5, p - V(t) * L], e, r * .62, r * .5, 4, 'lens', .9, .9)); return g


def crown():
    """Corona de filigrana de la vela grande: viga con espinas sobre el canto, ojiva en lo alto y roleos que cuelgan por la vara central."""
    r = C(B_RIM1, 10); n = [i for i, p in enumerate(r) if p.x <= 168]; q = r[:n[-1] + 1]; out = V((-.72, 0, .69)); g = Geo()
    ups = [(V((p.x * .0022, -.62, .55))).normalized() for p in q]; g.join(sweep(q, pbar(5.4, 11, 2), ups, scale=lambda t: 1.12 - .55 * t ** 2)); g.join(sweep([p + u * 3.4 for p, u in zip(q, ups)], pbar(8.4, 4, 1.2), ups, scale=lambda t: 1.1 - .6 * t ** 2)); L = length(q)
    for d, k, sg in ((24, 15, 1), (42, 12, -1), (58, 17, 1), (76, 12, -1), (92, 16, 1), (108, 11, 1), (124, 15, -1), (140, 13, 1), (156, 10, 1), (168, 12, 1)):
        p, t = at_len(q, d); i = min(range(len(q)), key=lambda j: (q[j] - p).length); u = ups[i] if sg > 0 else -ups[i]; b = t.cross(u).normalized(); g.join(horn([p, p + u * k * .5 + t * k * .10, p + u * k * .86 + t * k * .44, p + u * k + t * k * .95], b, 3.6, 3.4, 5, 'lens', 1, .92))
    e = q[-1]; t = (q[-1] - q[-3]).normalized(); g.join(horn([e - t * 4, e + t * 7, e + t * 20], ups[-1], 4.2, 4, 4, 'lens', .9, .95))
    # ojiva: dos eses que se juntan en punta
    o = P(82, 0, 508); u = V((0, -.75, .66)).normalized(); nu_ = V((0, .66, .75)); f = lambda x, y: (o + V((x, 0, 0)) + u * y, nu_); c = catmull([(30, 1), (23, 6), (17.5, 13), (15, 21), (11.5, 26), (5.5, 31.5), (1.8, 36.5), (0, 42)], 6); p, nn = zip(*[f(x, y) for x, y in c]); g.join(blade(list(p), list(nn), lambda t: 3.0 * (1 - .35 * t), 3.4, 'lens'))
    c = catmull([(24, 5), (33, 9), (40, 6), (38, 0), (33, 1.5)], 5); p, nn = zip(*[f(x, y) for x, y in c]); g.join(blade(list(p), list(nn), lambda t: 2.4 * (1 - .5 * t), 3, 'round'))
    # filigrana colgante, apoyada sobre la membrana a los lados de la vara
    sp = C(CENTRE, 10); sp = list(reversed(sp))
    def fn(x, y): p, t = at_len(sp, y); n = V((1, 0, 0)).cross(t).normalized(); n = n if n.z > 0 else -n; return p + V((x, 0, -abs(x) * .15)) + n * 3.2, n
    for pts, w in (([(47, 2), (41, 13), (31, 20), (24, 30), (16, 39), (11, 52), (5, 64), (2, 84)], 3.0), ([(24, 30), (30, 37), (38, 34), (39, 26), (33.5, 25)], 2.2), ([(11, 52), (19, 57), (27, 53), (27, 45), (21, 45)], 2.1), ([(16, 39), (11, 30), (13, 19), (21, 12), (27, 3)], 2.4),
                   ([(5, 64), (10, 72), (17, 71), (18, 65)], 1.8), ([(2.5, 40), (6, 28), (4, 16), (9, 5)], 2.2), ([(31, 20), (36, 12), (32, 4)], 1.9), ([(38, 34), (45, 38), (51, 35)], 1.7), ([(27, 53), (33, 58), (39, 56)], 1.6), ([(41, 13), (49, 16), (55, 12)], 1.8)):
        p, nn = zip(*[fn(x, y) for x, y in catmull(pts, 5)]); g.join(blade(list(p), list(nn), lambda t, w=w: w * taper(.05, .5, .95, .12)(t), 3.4, 'round'))
    emit('Sail_Crown', g, 'gold', 'Sails', mirror=True)
    g = Geo(); u = V((0, -.75, .66)).normalized(); g.join(horn([P(84, 0, 507) + u * k for k in (0, 5, 12, 20)], (1, 0, 0), 4.6, 4.2, 5, 'lens', .9, .9)); g.join(diamond3(P(80, 0, 510), (0, .66, .75), 11, 18, 5, 1)); emit('Sail_Crown_Centre', g, ['gold', 'ember'], 'Sails')


def build():
    mast(); sails(); spars(); crown()
