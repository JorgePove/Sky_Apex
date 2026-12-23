"""Castillo de popa: media luna con las alas doradas y los dos ojos, cuerpo principal con la banda de luces, coronación con el ojo de lava y la
maquinaria oscura, y galería acristalada que vuela hacia popa."""
from lines import *
from hull import band, with_normals, diamond, window, gothic, stern_a
from decks import path3

AX = V((0, 1, 0))                                           # hacia proa


# ================================================================================================ piezas de adorno que se repiten
def on_surface(fn, pts, off=0.0):
    """Lleva una curva 2D a una superficie fn(x, y) -> (punto, normal)."""
    q = [fn(x, y) for x, y in pts]; return [p + n * off for p, n in q], [n for p, n in q]

def feather(fn, pts, w, th=3.0, sec='vane', off=-.6, per=5, k0=.45, tip=.42, m=0):
    c = catmull(pts, per); q, u = on_surface(fn, c, off); return blade(q, u, lambda t: w * taper(.16, tip, k0, .06)(t), lambda t: th * (1 - .45 * t), sec, m=m)

def horn(pts, up, w, th, per=5, sec='lens', k0=.8, t1=.85, m=0):
    """Cuerno o púa: se afila hasta la punta en anchura y en grosor."""
    f = taper(.08, t1, k0, .015); return blade(catmull(pts, per), V(up) if not isinstance(up, list) else up, lambda t: w * f(t), lambda t: th * (.25 + .75 * f(t)) * f(t) ** .35, sec, m=m)

def volute(fn, cx, cy, r, turns=1.25, a0=0.0, sg=1, w=1.6, th=2.0, lead=None, n=26, m=0, off=-.3):
    """Voluta (roleo) sobre una superficie; lead: puntos previos por los que entra el tallo."""
    s = [(cx + lerp(r, r * .16, (i / n) ** .85) * cos(a0 + sg * 2 * pi * turns * i / n), cy + lerp(r, r * .16, (i / n) ** .85) * sin(a0 + sg * 2 * pi * turns * i / n)) for i in range(n + 1)]
    if lead: s = catmull(list(lead) + [s[0], s[2]], 5)[:-6] + s
    q, u = on_surface(fn, s, off); g = blade(q, u, lambda t: w * (1 - .5 * t), lambda t: th * (1 - .3 * t), 'round', m=m); p, nn = fn(cx, cy); g.join(revolve([(w * 1.15, 0), (w * 1.05, th * .7), (w * .5, th * 1.1), (.01, th * 1.2)], 8, p + nn * off, nn, m=m)); return g


# ================================================================================================ T1: la media luna
B1 = catmull([(512, 97.5), (530, 98.6), (548, 100.2), (566, 102.6), (584, 105.0), (606, 107), (650, 104), (700, 88), (740, 60), (765, 32), (774, 14), (776, 0)], 8)
T1 = catmull([(512, 94.4), (530, 94.4), (548, 94.2), (564, 93.8), (582, 92), (608, 87), (655, 76), (700, 54), (722, 31), (734, 15), (739, 7), (740, 0)], 8)
def HB1(a): return max(23.0, lerp(H_QUARTER, H_UP, sstep(514, 602, a)) - 3.0)      # la pared muere dentro de la rampa lateral
R1 = 99.0                                                   # techo de la media luna

def t1_raw(i, h):
    t = (h - 23) / 72.0; b, c = B1[i], T1[i]; return P(lerp(b[0], c[0], t), lerp(b[1], c[1], t), h)

def t1(i, h, off=0.0):
    """Punto de la pared inclinada de la media luna en la columna i a la altura h."""
    p = t1_raw(i, h); a, b = max(0, i - 1), min(len(B1) - 1, i + 1); d = t1_raw(b, h) - t1_raw(a, h)
    if i == len(B1) - 1: d = V((-1, 0, 0))
    v = t1_raw(i, h + 2) - t1_raw(i, h - 2); n = d.cross(v).normalized(); n = n if n.dot(V((1, 1, 0))) > 0 else -n; return p + n * off, n

def t1_at(a, h, off=0.0):
    """Punto de la media luna cuya a (a la altura h) es la pedida."""
    lo, hi = 0, len(B1) - 1
    for i in range(len(B1) - 1):
        a0, a1 = t1_raw(i, h).y, t1_raw(i + 1, h).y
        if a0 <= a <= a1 or i == len(B1) - 2:
            f = clamp((a - a0) / max(1e-6, a1 - a0)); (p, n), (q, m) = t1(i, h), t1(i + 1, h); nn = n.lerp(m, f).normalized(); return p.lerp(q, f) + nn * off, nn

def crescent():
    prof = [(23, -12, 0), (23, 2, 2), (26.4, 2, 2), (27.4, 0, 0), (42, 0, 0), (42.4, 1.6, 2), (45.4, 1.6, 2), (46, -4.5, 3), (71.6, -4.5, 3), (72, 1.6, 2), (74.6, 1.6, 2), (75.2, 0, 0), (88.4, 0, 0), (89, 1.6, 2), (91.4, 1.6, 2),
            (92, 1.0, 1), (98, 2.0, 1), (100.6, .6, 1), (101.4, -1.4, 1), (101.4, -6.4, 1), (100.4, -8, 1), (R1 - 1, -8.6, 1)]
    rows, ms = [], [prof[k + 1][2] if prof[k + 1][1] != prof[k][1] or True else 0 for k in range(len(prof) - 1)]
    for h, off, m in prof:
        r = []
        for i in range(len(B1)):
            hb = HB1(B1[i][0]); hh = max(h, hb); p, n = t1(i, hh, 0); k = off if h >= hb else min(off, 1.0); p = p + V((n.x, n.y, 0)).normalized() * k; r.append(P(p.y, max(0.0, p.x) if i < len(B1) - 1 else 0.0, hh + (h - hb) * .001 if h < hb else h))
        rows.append(r)
    g = grid(rows, m=lambda i, j: prof[i + 1][2] if i not in (6, 8) else (3 if i == 6 else 3)); return g


def build_t1():
    emit('Castle_Crescent', crescent(), ['white', 'slate', 'gold', 'dark'], 'Castle', mirror=True, outward=(620, 0, 60)); roof = [(b[0] - 1, b[1] - 6.5) for b in T1[32:] if b[1] > 7]
    emit('Castle_Crescent_Roof', flat_roof([(562, 0), (562, 84)] + roof + [(734, 0)], R1), 'terracotta', 'Castle', mirror=True, outward='up')
    sf = lambda a, h: t1_at(a, h)
    # nervios ojivales entrelazados del vano oscuro
    g = Geo()
    for k in range(9):
        a0 = 566 + 13.6 * k
        for sg in (1, -1):
            c = [(a0 + sg * -8, 46.5), (a0 + sg * -6.4, 55), (a0 + sg * -2, 63.5), (a0 + sg * 5, 71)]; c = [(a, max(h, HB1(a) + 1.5)) for a, h in catmull(c, 4)]
            if a0 > 672: continue
            q, u = on_surface(lambda a, h: t1_at(a, h, -4.6), c); g.join(sweep(q, pbar(1.7, 3.0, .5), u))
    emit('Castle_Crescent_Arches', g, 'gold', 'Castle', mirror=True)
    # ventanas triangulares encendidas
    g = Geo(); o = [(-6.2, 0), (6.2, 0), (0, 13)]
    for a in (616, 638, 660, 681, 701, 720):
        p, n = t1_at(a, 28.4); M = wall_basis(p, n); g.join(plate(o, -.4, .5, m=1), M); g.join(sweep([V((x, y, .4)) for x, y in inset2(o, -.4)], prect(-.9, .9, -.4, 1.8, .4), V((0, 0, 1)), closed=True, m=0), M); g.join(sweep([V((0, 0, .8)), V((0, 11.5, .8))], pbar(.8, 1.2, .2), V((0, 0, 1)), m=0), M)
    emit('Castle_Triangle_Windows', g, ['bronze', 'lamp'], 'Castle', mirror=True)

    # ala dorada: plumas que salen del ojo hacia popa, y otra fila corta encima
    g = Geo(); up_ = catmull([(646, 99), (668, 93), (704, 87), (740, 82)], 6); lo = catmull([(690, 51), (704, 47), (720, 46), (738, 50)], 6); n = len(up_); rows = []
    for k in range(9): rows.append([sf(lerp(p[0], q[0], k / 8), lerp(p[1], q[1], k / 8)) for p, q in zip(up_, lo)])          # fondo que cierra el vano detrás de las plumas
    g.join(grid([[p + nn * 1.0 for p, nn in r] for r in rows]))
    F = [((740, 82), (704, 88), (668, 94.5), (643, 104), 5.6), ((735, 76), (702, 81.6), (670, 88), (647, 96.5), 5.4), ((732, 70.5), (702, 75), (674, 80.4), (653, 87.5), 5.2), ((730, 65.5), (703, 68.4), (680, 72.6), (661, 78.6), 5.0),
         ((729.5, 60.6), (706, 62), (687, 65), (670, 69.8), 4.8), ((730, 56), (710, 56), (694, 58), (680, 61.6), 4.6), ((731.5, 51.8), (715, 50.8), (702, 51.8), (690, 54), 4.2), ((734, 48), (722, 46), (711, 45.8), (700, 47), 3.8)]
    for k, (a, b, c, d, w) in enumerate(F): g.join(feather(sf, [a, b, c, d], w, 4.6, 'vane', 1.0 + .25 * (k % 2), 6, k0=.75, tip=.34))
    for row, (u0, u1, k1) in enumerate(((.02, .52, 1.0), (.0, .30, 1.02))):                                                  # dos filas de coberteras cortas
        for k, (a, b, c, d, w) in enumerate(F[:-1]):
            q = lambda p, r, t: (lerp(p[0], r[0], t), lerp(p[1], r[1], t)); a2, b2 = q(a, F[k + 1][0], .5), q(b, F[k + 1][1], .5); g.join(feather(sf, [q(a2, b2, u0), q(a2, b2, (u0 + u1) * .75), q(a2, b2, u1 * 1.5)], w * .86 * k1, 3.6, 'vane', 4.2 + 2.0 * row, 5, k0=.8, tip=.4))
    e = catmull([(652, 107), (643, 104), (641, 98), (647, 94.5), (651, 98), (648, 101)], 5); q, u = on_surface(sf, e, 2.0); g.join(blade(q, u, lambda t: 2.6 * (1 - .45 * t), 4.4, 'round'))
    q, u = on_surface(sf, catmull([(649, 105), (668, 98.6), (704, 92), (738, 87.6), (748, 85)], 6), 2.4); g.join(blade(q, u, lambda t: 1.6 + 1.8 * t, 4.4, 'round'))
    for k in range(7):                                                      # rayos cortos alrededor del ojo
        t = rad(118 + 21 * k); c0 = (746, 66); d = (cos(t), sin(t)); g.join(feather(sf, [(c0[0] + d[0] * 13, c0[1] + d[1] * 17), (c0[0] + d[0] * 20, c0[1] + d[1] * 23), (c0[0] + d[0] * 27, c0[1] + d[1] * 27)], 3.4, 5.0, 'roof', 5.6, 4))
    # cola con roleos hasta la base
    g.join(feather(sf, [(745, 53), (750, 43), (756, 33), (764, 23.6)], 12.5, 3.6, 'round', .2, 6, .85, .95))
    for cx, cy, r, sg in ((740.5, 45.5, 4.4, 1), (748, 36.6, 3.9, 1), (755.5, 45, 4.0, -1), (755, 29.6, 3.0, 1)): g.join(volute(sf, cx, cy, r, 1.25, 0, sg, 1.3, 2.6, off=2.6))
    emit('Castle_Crescent_Wings', g, 'gold', 'Castle', mirror=True)
    # los dos ojos: aro dorado, aro blanco y cristal oscuro con perlas
    p, n = t1_at(747, 66, 0); M = wall_basis(p, n); g = Geo(); E = lambda rx, ry, z, k=32: [V((rx * cos(2 * pi * i / k), ry * sin(2 * pi * i / k), z)) for i in range(k)]
    g.join(sweep(E(12.6, 16.6, 1), prect(-2.6, 2.6, -2, 4.2, 1.2), V((0, 0, 1)), closed=True, m=0), M); g.join(sweep(E(9.6, 13.4, 2.4), prect(-1.1, 1.1, -2, 2.2, .5), V((0, 0, 1)), closed=True, m=1), M)
    g.join(grid([E(9.4, 13.2, 2.4), E(7, 10, 4.2), E(3, 4.4, 5.4), E(.01, .01, 5.7)], closed_u=True, m=2), M)
    for i in range(8): t = 2 * pi * (i + .5) / 8; g.join(revolve([(1.25, 0), (1.1, .8), (.5, 1.4), (.01, 1.5)], 8, m=1), M @ Matrix.Translation((8.0 * cos(t), 11.4 * sin(t), 2.9)))
    emit('Castle_Crescent_Eyes', g, ['gold', 'white', 'glass'], 'Castle', mirror=True)

    # cresta de proa: cuerno blanco central, púas blancas y pequeñas alas doradas
    g = Geo(); M = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))                 # local (x, y, z) -> (a, h, s)
    tall = catmull([(737, 96), (744, 104), (747, 116), (745, 128), (744, 139)], 5) + catmull([(744, 139), (752, 129), (757, 116), (756, 102), (755, 90), (757, 80)], 5)[1:] + [(748, 78)]
    g.join(plate(tall, -3.4, 3.4, 1.5, back=True), M, 0)
    half = Geo()
    for q, w in (([(720, 33, 100), (729, 20, 104), (739, 8, 107), (748, 0, 106)], 3.4), ([(749, 1, 100), (752, 6, 92), (757, 12, 83), (763, 17, 74)], 2.8)): half.join(blade(catmull([P(*x) for x in q], 5), V((.2, .3, 1)), lambda t, w=w: w * (1 - .3 * t), 3.6, 'round', m=0))
    for q, w in (([(726, 28, 99), (724, 26, 108), (717, 25, 116), (714, 25, 124)], 5.0), ([(735, 16, 101), (731, 14.6, 109), (725, 13.6, 115), (722, 13, 121)], 4.0)): half.join(horn([P(*x) for x in q], (.6, .8, 0), w, 2.8, m=0))
    for k in range(4): e = k / 3; half.join(blade(catmull([P(744, 3 + 1.5 * k, 99 - 3 * k), P(738, 12 + 2 * k, 104 - 3.5 * k), P(728 + 2 * k, 23 + 2.5 * k, 111 - 5.5 * k)], 5), V((.45, .8, .3)), lambda t: 3.8 * taper(.2, .5, .6, .02)(t), lambda t: 2.8 * (1 - .7 * t), 'vane', m=1))
    emit('Castle_Crest_Horn', g, 'white', 'Castle'); emit('Castle_Crest', half, ['white', 'gold'], 'Castle', mirror=True)
    # portal encendido en la base y pilastras doradas con cuernos
    n = V((0, 1, .5)).normalized(); g = Geo(); g.join(window(24, 25, 2, 3.0, 0, 1, 2.6), wall_basis(P(775.2, 0, 23.6), n)); emit('Castle_Crescent_Portal', g, ['gold', 'lamp'], 'Castle')
    g = Geo()
    for a, s in ((769.5, 15.5),):
        q = [P(a + 3, s, 23), P(a, s, 36), P(a - 5.4, s - .5, 52), P(a - 10, s - 1, 66), P(a - 9, s + 1, 73), P(a - 2, s + 4, 78)]; g.join(blade(catmull(q, 4), V((.3, 1, .3)), lambda t: 3.2 * (1 - .45 * t), 4.2, 'flat')); g.join(cbox(basis(P(a + 2.5, s, 25.5), (0, 0, 1)), 9, 9, 5, 1.0))
    emit('Castle_Crescent_Posts', g, 'gold', 'Castle', mirror=True)

def flat_roof(pts2, h, m=0): return polygon([P(a, s, h) for a, s in pts2], (), m)


# ================================================================================================ cuerpos con planta quebrada
class Tier:
    """Cuerpo de paredes inclinadas: contornos a varias alturas, con las mismas esquinas."""
    def __init__(self, levels): self.L = levels; self.n = len(levels[0][1])
    def corners(self, h):
        L = self.L; k = 0
        while k < len(L) - 2 and h > L[k + 1][0]: k += 1
        t = (h - L[k][0]) / (L[k + 1][0] - L[k][0]); return [P(lerp(p[0], q[0], t), lerp(p[1], q[1], t), h) for p, q in zip(L[k][1], L[k + 1][1])]
    def path(self, h, off=0.0):
        c = self.corners(h)
        if not off: return c
        p = offset_path(c, off)                                             # en el eje, la esquina se cierra con el inglete de la otra mitad
        for i, j in ((0, 1), (-1, -2)):
            if abs(c[i].x) > .5: continue
            d = (c[1] - c[0]).normalized() if i == 0 else (c[-1] - c[-2]).normalized(); nn = V((d.y, -d.x, 0)); p[i] = c[i] + V((0, off / (max(.35, nn.y) if nn.y > 0 else min(-.35, nn.y)), 0))
        return p
    def at(self, seg, f, h, off=0.0):
        c = self.corners(h); u = self.corners(h + 3); p = c[seg].lerp(c[seg + 1], f); q = u[seg].lerp(u[seg + 1], f); d = c[seg + 1] - c[seg]; n = d.cross(q - p).normalized(); return p + n * off, n
    def surf(self, seg):
        """fn(x, h): x en px a lo largo de la pared desde su esquina de popa."""
        L = (self.corners(self.L[0][0])[seg + 1] - self.corners(self.L[0][0])[seg]).length; return lambda x, h: self.at(seg, x / L, h)
    def seglen(self, seg, h): c = self.corners(h); return (c[seg + 1] - c[seg]).length

T2 = Tier([(100, [(440, 106), (515, 106), (556, 57), (640, 52), (672, 30), (692, 0)]), (155, [(440, 100), (513, 100), (550, 52), (635, 47), (664, 27), (682, 0)]), (176, [(440, 97), (510, 97), (546, 50), (629, 43), (652, 24), (664, 0)])])
T3 = Tier([(174, [(384, 0), (388, 42), (402, 64), (440, 80), (500, 78), (544, 40), (567, 0)]), (201, [(387, 0), (391, 40), (404, 61), (440, 77), (497, 75), (541, 38), (561, 0)])])

def tier_wall(T, prof, mats, i0=0, i1=None):
    """Pared con perfil [(h, saliente)], material por (tramo de perfil, pared)."""
    rows = [T.path(h, off)[i0:i1] for h, off in prof]; return grid(rows, m=mats)

def scrolls(fn, x0, x1, h, H, m=0, w=1.15):
    """Friso de roleos simétrico entre x0 y x1, centrado a la altura h, de alto H."""
    g = Geo(); c = (x0 + x1) / 2; L = (x1 - x0) / 2; r = H * .30
    for sg in (1, -1):
        X = lambda x, sg=sg: c + sg * x
        f = lambda x, y, sg=sg: fn(c + sg * x, y)
        g.join(volute(f, L * .30, h - H * .02, r, 1.2, pi * .5, -1, w, 1.7, [(L * .02, h - H * .46), (L * .12, h - H * .1)], m=m)); g.join(volute(f, L * .66, h + H * .04, r * .86, 1.2, -pi * .5, 1, w, 1.6, [(L * .34, h + H * .30), (L * .5, h + H * .02)], m=m))
        g.join(feather(f, [(L * .72, h - H * .24), (L * .86, h + H * .05), (L * .98, h + H * .34)], w * 1.5, 1.8, 'round', -.2, 5, .4, .6, m)); g.join(feather(f, [(L * .44, h + H * .2), (L * .52, h + H * .38), (L * .64, h + H * .48)], w * 1.2, 1.6, 'round', -.2, 4, .4, .6, m)); g.join(feather(f, [(L * .16, h - H * .1), (L * .10, h + H * .16), (L * .02, h + H * .42)], w * 1.4, 1.8, 'round', -.2, 4, .5, .6, m))
    return g


def build_t2():
    # paredes: rojo ladrillo en los paños de proa, blanco en los de popa
    prof = [(99, 3), (103.6, 3), (105, 0), (137.5, 0), (138, 2.2), (144, 2.2), (145, 3), (147, 3), (147.4, -1.6), (159.4, -1.6), (159.8, 2.2), (161.6, 2.2), (162, .4), (166.4, .6), (167, 3.4), (173.4, 4.4), (175.6, 3), (176, 0), (176, -5), (172, -6)]
    def mat(i, j):
        if i in (0, 1): return 1
        if i == 2: return 2 if j >= 2 else 0
        if i in (5, 6, 7, 9, 10, 11): return 3
        if i == 8: return 4
        if i >= 14: return (3 if i in (14, 15) else 0) if j < 2 else 1
        return 0
    emit('Castle_Keep_Walls', tier_wall(T2, prof, mat), ['white', 'slate', 'brick', 'gold', 'interior'], 'Castle', mirror=True, outward=(560, 0, 130)); emit('Castle_Keep_Roof', polygon([P(440, 0, 173)] + T2.path(173, -4)), 'terracotta', 'Castle', mirror=True, outward='up')
    lo, hi = T2.path(176, -1)[:3], T3.path(182, 1.0)[3:6]; g = grid([lo, [p.lerp(q, .5) + V((0, 0, .6)) for p, q in zip(lo, hi)], hi])          # faldón blanco entre los dos cuerpos, con aristas doradas
    for f in (0.0, .5):
        for s_ in (0, 1): q = [lo[s_].lerp(lo[s_ + 1], f), hi[s_].lerp(hi[s_ + 1], f)]; g.join(sweep([p + V((0, 0, .7)) for p in q], pbar(3.0, 2.4, .7), m=1))
    g.join(sweep([p + V((0, 0, .7)) for p in (lo[2], hi[2])], pbar(3.0, 2.4, .7), m=1)); emit('Castle_Keep_Shoulder', g, ['white', 'gold'], 'Castle', mirror=True, outward='up')
    # banda de luces
    g = Geo()
    for seg in range(5):
        L = T2.seglen(seg, 153); n = max(2, int(round((L - 4) / 10.6))); d = (L - 3) / n
        for k in range(n + 1):
            p, nn = T2.at(seg, (1.5 + d * k) / L, 153.4, .2); g.join(cbox(wall_basis(p, nn), 2.2, 12.4, 3.6, .5, 0))
            if k < n: p, nn = T2.at(seg, (1.5 + d * (k + .5)) / L, 153.4, -1.2); g.join(cbox(wall_basis(p, nn), d - 2.0, 8.6, 1.8, .5, 1)); g.join(cbox(wall_basis(p, nn) @ Matrix.Translation((0, 0, .9)), d - 1.6, .8, .8, .2, 0))
        for h in (148.2, 158.6): g.join(sweep([T2.at(seg, f, h, .2)[0] for f in (0.0, 1.0)], pbar(2.6, 1.7, .5), T2.at(seg, .5, h)[1], m=0))
    emit('Castle_Keep_Light_Band', g, ['gold', 'lamp'], 'Castle', mirror=True)
    # galería de cuatro arcos en el costado largo
    fn = T2.surf(2); g = Geo(); x0, x1, y0, y1 = 5.0, 79.0, 107.0, 134.5; mid = (x0 + x1) / 2
    big = [(x0, y0), (x1, y0)] + [(x1 + .0 - 9 + 9 * cos(t), y1 - 11 + 11 * sin(t)) for t in [pi / 2 * i / 6 for i in range(7)]] + [(x0 + 9 - 9 * sin(t), y1 - 11 + 11 * cos(t)) for t in [pi / 2 * i / 6 for i in range(7)]]
    def on_wall(outline, z0, z1, bev, m):                                    # placa pegada a la pared (coordenadas x, h)
        c = [fn(x, y) for x, y in outline]; o, n = fn(mid, 120); M = wall_basis(o, n); Mi = M.inverted(); L2 = [(Mi @ p) for p, nn in c]; return plate([(q.x, q.y) for q in L2], z0, z1, bev, m=m), M
    pl, M = on_wall(big, -.5, .7, 0, 1); g.join(pl, M); q, u = on_surface(fn, big, .4); g.join(sweep(q, prect(-1.8, 1.8, -.6, 3.0, .8), u, closed=True, m=0)); g.join(sweep(q, prect(-3.4, -1.8, -.6, 2.0, .5), u, closed=True, m=2))
    for k in range(4):
        cx = lerp(x0 + 10.4, x1 - 10.4, k / 3); o = [(cx - 7.6, y0 + 2)] + [(cx - 7.6 * cos(t), y1 - 11.5 + 7.8 * sin(t)) for t in [pi * i / 10 for i in range(11)]] + [(cx + 7.6, y0 + 2)]; q, u = on_surface(fn, o, .8); g.join(sweep(q, pbar(1.9, 2.6, .6), u, m=0))
        for dx in (-2.6, 2.6): q, u = on_surface(fn, [(cx + dx, y0 + 2), (cx + dx, y1 - 5.4)], .8); g.join(sweep(q, pbar(.8, 1.4, .2), u, m=0))
        for hh in (114.5, 122.5): q, u = on_surface(fn, [(cx - 7.6, hh), (cx + 7.6, hh)], .8); g.join(sweep(q, pbar(.8, 1.4, .2), u, m=0))
        if k < 3: cx2 = cx + (x1 - x0 - 20.8) / 6; q, u = on_surface(fn, [(cx2, y0 + 1), (cx2, y1 - 8), (cx2, y1 - 1)], 1.0); g.join(blade(q, u, lambda t: 1.5 + 2.2 * t * t, 2.4, 'flat', m=0))
    q, u = on_surface(fn, [(x0 - 3, y0 - 1.4), (x1 + 3, y0 - 1.4)], 0); g.join(sweep(q, pbar(3.4, 7, 1.0), u, m=0))
    emit('Castle_Keep_Arcade', g, ['white', 'window', 'gold'], 'Castle', mirror=True)
    # puerta doble en el chaflán y puerta roja en el costado de popa, con sus frisos
    g = Geo(); fn1 = T2.surf(1); L1 = T2.seglen(1, 100); p, n = T2.at(1, .5, 104.6, .2); M = wall_basis(p, n); w, h = 29.0, 28.0; o = [(-w / 2, 0), (w / 2, 0)] + [(w / 2 * cos(t), 11 + (h - 11) * sin(t)) for t in [pi * i / 16 for i in range(17)]]
    g.join(plate(o, -.4, .6, m=1), M)
    for k, wd in ((1.0, 1.5), (1.17, 1.3)): g.join(sweep([V((x * k, y * k, .6)) for x, y in o[1:]] + [V((o[0][0] * k, 0, .6))], prect(-wd, wd, -.8, 3.4 - (k - 1) * 8, .7), V((0, 0, 1)), m=0 if k == 1 else 2), M)
    g.join(cbox(M @ Matrix.Translation((0, h / 2, 1.0)), 5.4, h, 2.6, .8, 3))
    for sx in (1, -1):
        g.join(sweep([V((sx * 8.6, 0, .8)), V((sx * 8.6, h * .80, .8))], pbar(1.0, 1.8, .3), V((0, 0, 1)), m=0), M)
        for yy in (8, 15, 21): g.join(sweep([V((sx * 2.8, yy, .8)), V((sx * (14 if yy < 12 else 13 if yy < 18 else 10), yy, .8))], pbar(.9, 1.6, .25), V((0, 0, 1)), m=0), M)
        g.join(sweep([V((sx * (8.4 + 3.2 * cos(t)), 14 + 5 * sin(t), .9)) for t in [2 * pi * i / 14 for i in range(14)]], pbar(.8, 1.6, .2), V((0, 0, 1)), closed=True, m=0), M)
    g.join(scrolls(fn1, 5, L1 - 5, 141.6, 8.5, 0, .95))
    for hh in (136.6,): q, u = on_surface(fn1, [(0, hh), (L1, hh)], 0); g.join(sweep(q, pbar(1.8, 3.4, .5), u, m=0))
    p, n = T2.at(0, .19, 104, .2); M = wall_basis(p, n); g.join(window(16.5, 29, 1, 3.4, 0, 4, 2.4), M); g.join(sweep([V((x * 1.34, y * 1.12, .2)) for x, y in gothic(16.5, 29)[1:]] + [V((-8.25 * 1.34, 0, .2))], prect(-1.7, 1.7, -.4, 2.8, .7), V((0, 0, 1)), m=2), M); g.join(cbox(M @ Matrix.Translation((0, 9, 1.2)), 6.4, 17, 1.6, .5, 3))
    emit('Castle_Keep_Doors', g, ['gold', 'lamp', 'white', 'brick', 'ember'], 'Castle', mirror=True)
    # herrajes dorados de los paños de popa: montantes, travesaños y roleos
    g = Geo(); f0 = T2.surf(0)
    for c in (0, 1, 2): g.join(sweep([T2.corners(h)[c] + V((.6, .3, 0)) * (1 if c else .4) for h in (100, 118, 138, 156, 175)], pbar(4.0, 4.0, 1.1), V((1, .8, 0))))
    for f in (.36, .68): g.join(sweep([T2.at(0, f + .10 * (h - 100) / 75, h, .4)[0] for h in (104, 125, 146, 166)], pbar(3.0, 2.6, .7), T2.at(0, .5, 130)[1]))
    for hh in (118, 131): g.join(sweep([T2.at(0, f, hh, .2)[0] for f in (.36, 1.0)], pbar(2.4, 1.8, .5), T2.at(0, .5, 130)[1]))
    g.join(volute(f0, 34, 141.5, 4.2, 1.2, pi, -1, 1.2, 2.2, [(20, 138.8), (26, 142)])); g.join(scrolls(f0, 44, 72, 124.6, 8.4, 0, .9))
    emit('Castle_Keep_Gold_Frames', g, 'gold', 'Castle', mirror=True)
    # aletas blancas: dos contrafuertes en las esquinas y la quilla central
    g = Geo(); d = V((52, 22, 0)).normalized(); base = P(640, 52, 0); M = Matrix(((d.x, 0, d.y, base.x), (d.y, 0, -d.x, base.y), (0, 1, 0, 0), (0, 0, 0, 1))); r = lambda h: -11.5 * (h - 100) / 76
    out = [(r(h) + o, h) for h, o in ((99, 14.5), (103, 14.5), (109, 11), (118, 8.6), (132, 8), (150, 8.4), (166, 8.6), (174, 9), (181, 6.4), (190, 2.6), (202, .4))]; inn = [(r(h) + o, h) for h, o in ((202, .4), (190, -1.6), (180, -3.0), (172, -3.6), (140, -3.2), (99, -3.2))]
    g.join(plate(catmull(out, 3) + catmull(inn, 2)[1:], -2.7, 2.7, 1.5, back=True), M, 0)
    for z in (2.6, -2.6): g.join(volute(lambda x, y, z=z: (M @ V((x, y, z)), M.to_3x3() @ V((0, 0, 1 if z > 0 else -1))), 6.6, 105, 4.6, 1.2, 0, 1, 1.4, 1.8, m=1)); g.join(volute(lambda x, y, z=z: (M @ V((x, y, z)), M.to_3x3() @ V((0, 0, 1 if z > 0 else -1))), r(172) + 4.6, 171, 3.4, 1.2, 0, 1, 1.2, 1.6, m=1))
    emit('Castle_Buttresses', g, ['white', 'gold'], 'Castle', mirror=True)
    g = Geo(); M = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    c = catmull([(655, 224), (660, 207), (668, 190), (679, 170), (690, 152), (696, 132), (702, 112), (709, 101)], 5) + [(708, 98), (686, 98)] + catmull([(686, 98), (684, 120), (676, 150), (664, 168), (652, 178), (648, 190), (651, 206), (655, 224)], 4)[1:-1]
    g.join(plate(c, -3.2, 3.2, 1.7, back=True), M, 0); q = [P(x, 0, y) for x, y in catmull([(661, 205), (669, 189), (680, 169.4), (691, 151), (697, 131), (703, 112)], 5)]; g.join(sweep([p + V((0, .6, .3)) for p in q], pbar(3.4, 2.0, .6), V((0, 1, .4)), m=1))
    for sg in (3.0, -3.0): g.join(volute(lambda x, y, sg=sg: (P(x, sg, y), V((1 if sg > 0 else -1, 0, 0))), 686.5, 146, 5.0, 1.3, 0, 1, 1.5, 2.0, [(670, 176), (679, 162)], m=1)); g.join(volute(lambda x, y, sg=sg: (P(x, sg, y), V((1 if sg > 0 else -1, 0, 0))), 698.6, 106, 4.4, 1.2, 0, 1, 1.4, 1.8, m=1))
    emit('Castle_Prow_Fin', g, ['white', 'gold'], 'Castle')
    # cuernos dorados que salen de las esquinas de popa
    g = Geo()
    for a in (443, 452): g.join(horn([P(a, 98, 144), P(a, 103, 160), P(a - 1, 111, 171), P(a - 2, 122, 179), P(a - 4, 129, 190), P(a - 5, 130, 201)], (0, 1, .4), 6.4, 5.4, 6)); g.join(horn([P(a, 96, 176), P(a, 106, 176), P(a, 118, 177)], (0, 1, 0), 4.0, 3.2, 5))
    g.join(cbox(Matrix.Translation(P(447, 104, 164)), 9, 13, 5, 1.4)); emit('Castle_Corner_Horns', g, 'gold', 'Castle', mirror=True)
    # terracota y repisa delante de la puerta del chaflán
    g = Geo()
    for f in (.24, .76): p, n = T2.at(1, f, 101, 3.5); g.join(cbox(basis(p + V((0, 0, 7)), (0, 0, 1), n), 3.4, 3.4, 15, .8, 0)); g.join(revolve([(2.2, 0), (4.0, 2.4), (3.6, 6), (1.2, 9), (.01, 10)], 10, p + V((0, 0, 14.6)), m=1))
    emit('Castle_Door_Lamps', g, ['gold', 'lamp'], 'Castle', mirror=True)


def build_t3():
    prof = [(173, 2.2), (176.6, 2.2), (177.4, .4), (195.6, .2), (196.4, 2.4), (200.6, 2.8), (201.6, 1.0), (201.6, -3)]; emit('Castle_Crown_Walls', tier_wall(T3, prof, lambda i, j: 1 if i in (0, 1, 3, 4, 5, 6) else 0), ['white', 'gold'], 'Castle', mirror=True, outward=(480, 0, 186))
    g = Geo()
    for c in range(1, 7): e_ = V((.55, -.8, 0)) if c < 3 else V((1, .1, 0)) if c == 3 else V((.7, .7, 0)) if c < 6 else V((0, 1, 0)); g.join(sweep([T3.corners(h)[c] + e_ * .5 for h in (174, 200)], pbar(4.2, 4.0, 1.0), e_))
    f1, f2, f0 = T3.surf(4), T3.surf(5), T3.surf(3); g.join(scrolls(f2, 3, T3.seglen(5, 174) - 3, 187, 12, 0, 1.2)); g.join(scrolls(f0, 6, 54, 187, 11, 0, 1.1))
    for sg_ in (0, 1, 2): g.join(scrolls(T3.surf(sg_), 3, T3.seglen(sg_, 174) - 3, 187, 10, 0, 1.0))
    for y in (183, 190): q, u = on_surface(f1, [(3, y), (T3.seglen(4, 174) - 3, y)], .1); g.join(sweep(q, pbar(1.0, 1.2, .3), u))
    for a, s, h in ((404, 62, 200), (440, 78, 200), (497, 76, 200), (541, 38.5, 200)): g.join(horn([P(a, s, h - 6), P(a, s + 2.0, h + 4), P(a, s + 3.0, h + 11), P(a, s + 6, h + 22)], (.3, 1, 0), 4.2, 3.4))
    emit('Castle_Crown_Gold', g, 'gold', 'Castle', mirror=True)
    # tejado oscuro: faldones con costillas y meseta para la maquinaria
    o = T3.path(201, -2); inn = [P(396, 0, 212), P(400, 30, 212), P(410, 48, 212), P(442, 57, 212), P(488, 54, 212), P(520, 27, 211), P(533, 0, 210)]; g = grid([o, [p.lerp(q, .5) + V((0, 0, 1.4)) for p, q in zip(o, inn)], inn])
    eye = [(497 + 34 * .9 * sin(t) * k, 31 * cos(t) * k) for t, k in ((pi / 2 - pi * i / 14, 1 / (abs(cos(pi / 2 - pi * i / 14)) ** 1.28 + abs(sin(pi / 2 - pi * i / 14)) ** 1.28) ** (1 / 1.28)) for i in range(15))]      # hueco del ojo de lava
    g.join(polygon(inn + [P(a, max(0.0, s), 211.4) for a, s in eye]))
    for seg in range(6):
        n = (4, 3, 4, 6, 5, 4)[seg]
        for k in range(n + 1): f = (k + .15) / (n + .3); q = [o[seg].lerp(o[seg + 1], f), o[seg].lerp(o[seg + 1], f).lerp(inn[seg].lerp(inn[seg + 1], f), .5) + V((0, 0, 1.4)), inn[seg].lerp(inn[seg + 1], f)]; g.join(sweep([p + V((0, 0, .6)) for p in q], pbar(2.6, 2.4, .7), V((0, 0, 1)), m=1))
    g.join(sweep([p + V((0, 0, .8)) for p in inn], pbar(4.0, 3.4, .9), V((0, 0, 1)), m=1)); emit('Castle_Crown_Roof', g, ['slate', 'dark'], 'Castle', mirror=True)
    machinery()


def machinery():
    """Máquina oscura de la coronación, ojo de lava y su canal."""
    g = Geo(); M = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    def drum(c, r, L, ribs, n=28, squash=1.0, m=0):                          # caldera tumbada con aros
        prof = [(.01, 0), (r * .55, .6), (r * .86, 3.4), (r, 7)]
        for k in range(ribs): x = lerp(9, L - 9, k / max(1, ribs - 1)); prof += [(r, x - 2.4), (r * 1.09, x - 1.8), (r * 1.09, x + 1.8), (r, x + 2.4)]
        prof += [(r, L - 7), (r * .86, L - 3.4), (r * .55, L - .6), (.01, L)]; return revolve(prof, n, c, (0, 1, 0), (1, 0, 0), m=m, squash=squash)
    ctr = Geo(); ctr.join(drum(P(392, 0, 219), 22, 74, 5, 32)); ctr.join(drum(P(404, 0, 240), 8.5, 50, 4, 18, m=1))
    for x in (400, 419, 438, 456): ctr.join(cbox(Matrix.Translation(P(x, 0, 213)), 54, 7, 12, 1.6, 0))
    emit('Castle_Engine_Core', ctr, ['dark', 'slate'], 'Castle')
    g.join(drum(P(398, 38, 217), 13.5, 84, 5, 24)); g.join(drum(P(404, 61, 212), 8.5, 70, 6, 18, m=1))
    for k, (a, s, h, sx, sy, sz) in enumerate(((412, 50, 226, 12, 18, 7), (446, 50, 227, 13, 16, 8), (474, 46, 224, 14, 15, 9), (484, 26, 220, 16, 14, 12), (492, 40, 214, 16, 16, 7), (505, 26, 214, 12, 14, 7))): g.join(cbox(Matrix.Translation(P(a, s, h)) @ Matrix.Rotation(rad((-7, 5, -12, 14, 24, 32)[k]), 4, 'Z'), sx, sy, sz, 1.4, k % 2))
    for q, r in (([(400, 24, 234), (415, 34, 238), (434, 40, 234), (446, 50, 230)], 2.6), ([(452, 18, 238), (466, 30, 238), (474, 46, 230)], 3.0), ([(404, 46, 230), (398, 60, 222), (404, 70, 212)], 2.4), ([(462, 12, 242), (478, 18, 236), (492, 30, 224), (500, 42, 214)], 2.8), ([(420, 14, 242), (424, 30, 246), (432, 46, 236), (438, 62, 222)], 2.2)): g.join(tube(catmull([P(*x) for x in q], 6), r, 9, m=2))
    for q in ((446, 50, 231), (474, 46, 229), (412, 50, 230)): g.join(revolve([(5.4, 0), (5.4, 2.2), (4.2, 3.2), (2.6, 3.2), (2.2, 5.6), (.01, 6)], 14, P(*q), m=2))
    emit('Castle_Engine_Sides', g, ['dark', 'slate', 'bronze'], 'Castle', mirror=True)
    # carcasa del ojo: rombo curvo en un plano inclinado, con marcos escalonados
    o = P(497, 0, 219); sl = V((0, 57, -28)).normalized(); nn = V((0, 28, 57)).normalized(); fr = Matrix(((1, 0, 0, o.x), (0, sl.y, nn.y, o.y), (0, sl.z, nn.z, o.z), (0, 0, 0, 1)))
    def lens(rx, ry, z, k=10):                                               # cuatro puntas con lados convexos
        out = []
        for q in range(4):
            for i in range(k): t = pi / 2 * (q + i / k); c, s = cos(t), sin(t); r = 1 / (abs(c) ** 1.28 + abs(s) ** 1.28) ** (1 / 1.28); out.append(V((rx * r * c, ry * r * s, z)))
        return out
    g = Geo(); g.join(grid([lens(40, 46, -26), lens(37, 43, -7), lens(33, 39, -1), lens(29.5, 35.5, 1), lens(27, 33, -1.4)], closed_u=True, m=0), fr); g.join(grid([lens(28, 34, -2), lens(27.4, 33.4, 4.2), lens(24.4, 30.4, 5.4), lens(22.6, 28.4, 3.2), lens(21.8, 27.6, -4)], closed_u=True, m=1), fr)
    g.join(grid([lens(22, 27.8, -3.4), lens(17, 22.4, -8.4), lens(13, 18, -9.4)], closed_u=True, m=2), fr); g.join(grid([lens(13.4, 18.4, -9), lens(9, 13, -7.4), lens(4, 6, -6.4), lens(.01, .01, -6)], closed_u=True, m=3), fr)
    for sg in (1, -1):
        for x0, y0, x1, y1 in ((23, -6, 13, -4), (23, 7, 13, 5), (12, 22, 8, 13), (13, -21, 8, -12)): g.join(sweep([fr @ V((sg * x0, y0, 3.2)), fr @ V((sg * (x0 + x1) / 2, (y0 + y1) / 2, -.6)), fr @ V((sg * x1, y1, -7.6))], pbar(3.0, 3.0, .8), nn, m=0))
        g.join(horn([fr @ V((sg * a, b, c)) for a, b, c in ((5, 36, 1), (15, 30, 5), (24, 18, 7), (33, 3, 8), (42, -10, 11))], nn, 4.2, 4.0, 5, 'round', .5, .5, m=1)); g.join(horn([fr @ V((sg * a, b, c)) for a, b, c in ((2, -40, 3), (11, -33, 6), (22, -20, 8), (32, -9, 9))], nn, 4.0, 4.4, 5, 'round', .8, .5, m=0))
    emit('Castle_Lava_Eye', g, ['dark', 'white', 'brick', 'ember'], 'Castle', outward=(365, 0, -51))
    q = [P(*x) for x in catmull([(512, 0, 210.5), (524, 0, 209.5), (540, 0, 209), (556, 0, 206), (565, 0, 200), (570, 0, 187), (575, 0, 174.8), (584, 0, 174.2)], 5)]; ups = transport(q, V((0, 0, 1)))
    g = blade(q, ups, lambda t: 3.4 + 1.8 * t + .7 * sin(t * 19), 2.2, 'round', m=0); emit('Castle_Lava_Flow', g, 'ember', 'Castle')
    g = Geo()
    for sg in (4.6, -4.6): g.join(sweep([p + V((sg * (1 + .25 * i / len(q)), 0, 0)) for i, p in enumerate(q[:-5])], pbar(2.4, 4.4, .7), ups[:-5], m=0))
    emit('Castle_Lava_Channel', g, 'steel', 'Castle')
    g = Geo()                                                               # base piramidal del mástil
    sq = lambda w, d, h, a=425: [P(a - d, -w, h), P(a + d, -w, h), P(a + d, w, h), P(a - d, w, h)]
    g.join(loft([sq(23, 21, 230), sq(23, 21, 240), sq(20, 18.6, 243), sq(17, 16, 250), sq(14.6, 14, 252), sq(11.6, 11.4, 283), sq(13.4, 13, 285), sq(13.4, 13, 289), sq(9.6, 9.4, 291)], True, True, True)); g.join(loft([sq(26, 24, 232), sq(26, 24, 237)], True, True, True, m=1))
    for sg in (1, -1):
        g.join(sweep([P(425 + 12 * sg * .0 + 22, 0, 236), P(445, 11, 243), P(441, 21 * sg, 240)] if False else [P(446.6, 23 * sg, 235), P(446.6, 0, 249), P(446.6, -23 * sg, 235)], pbar(3.4, 3.2, .9), V((0, 1, 0)), m=1))
        for h, w in ((262, 13.8), (273, 12.9)): g.join(sweep([p for p in sq(w, w * .98, h)], pbar(1.8, 1.8, .5), closed=True, m=1)) if sg > 0 else None
    emit('Castle_Mast_Base', g, ['dark', 'slate'], 'Castle')


# ================================================================================================ galería de popa
G_LEV = [(74, [(390, 0), (393, 26), (404, 46), (424, 58), (440, 60)]), (84, [(376, 0), (380, 32), (394, 62), (418, 84), (440, 92)]), (100, [(364, 0), (369, 34), (386, 66), (414, 92), (440, 103)]), (176, [(361, 0), (367, 31), (383, 60), (412, 84), (440, 95)])]
def build_gallery():
    T = Tier(G_LEV); fl = lambda g: g
    prof = [(74, 0), (78, 1), (84, 0), (92, 1.5), (99, 1.5), (99.1, 3.6)]; g = tier_wall(T, prof, 0)
    pr2 = [(99, 3.6), (104, 3.6), (105, 0), (116, 0), (116.4, 2.2), (119.4, 2.2), (120, -2.4), (142, -2.4), (142.4, 2.2), (145.4, 2.2), (146, -2.4), (166, -2.4), (166.4, 2.4), (170, 3), (175, 4.4), (177, 3), (177.4, -.5)]
    g.join(tier_wall(T, pr2, lambda i, j: 1 if i in (0, 1, 3, 4, 5, 7, 8, 9, 11, 12, 13, 14, 15) else 2 if i == 6 else 3 if i == 10 else 0)); emit('Castle_Stern_Gallery', g, ['white', 'gold', 'glass', 'window'], 'Castle', mirror=True, outward=(440, 0, 130)); emit('Castle_Stern_Roof', polygon([P(441, 0, 177)] + T.path(177, 0)), 'slate', 'Castle', mirror=True, outward='up')
    emit('Castle_Stern_Floor', polygon([P(441, 0, 74)] + T.path(74, 0)), 'white', 'Castle', mirror=True, outward=(420, 0, 200))
    g = Geo()
    for seg in range(4):
        L = T.seglen(seg, 130); n = (3, 3, 3, 2)[seg]
        for k in range(n + (1 if seg == 3 else 0)):
            f = k / n
            for h0, h1 in ((119.6, 142.4), (145.6, 166.4)): g.join(sweep([T.at(seg, f, h, -.4)[0] for h in (h0, h1)], pbar(2.4, 3.6, .7), T.at(seg, min(.98, f + .02), 130)[1]))
        for h0, h1 in ((119.6, 142.4), (145.6, 166.4)):
            for k in range(n):
                fn = T.surf(seg); L0 = T.seglen(seg, 74); xa, xb = L0 * k / n, L0 * (k + 1) / n; q = [(lerp(xa, xb, .5 - .5 * cos(pi * i / 8)), lerp(h0, h1, .60) + (h1 - h0) * .36 * sin(pi * i / 8)) for i in range(9)]; pt, u = on_surface(fn, q, -1.0); g.join(sweep(pt, pbar(1.4, 2.4, .4), u))
    for c in range(1, 5): g.join(sweep([T.corners(h)[c] + (T.corners(h)[c] - P(440, 0, h)).normalized() * 1.0 for h in (100, 120, 145, 175)], pbar(4.4, 4.0, 1.1), [(T.corners(h)[c] - P(440, 0, h)).normalized() for h in (100, 120, 145, 175)]))
    for c in range(1, 5):                                                   # ménsulas en S bajo el vuelo
        d = (T.corners(100)[c] - P(440, 0, 100)).normalized(); a, b = T.corners(100)[c], T.corners(74)[c]; q = [a + d * 3 + V((0, 0, 3)), a + d * 4.4 + V((0, 0, -6)), a.lerp(b, .45) + d * 3.4 + V((0, 0, -4)), b + d * 3 + V((0, 0, -2)), b - d * 1 + V((0, 0, -14))]; q = catmull(q, 5); g.join(blade(q, transport(q, d), lambda t: 3.8 * (1 - .4 * t), 4.4, 'round'))
    for seg in range(4): fn = T.surf(seg); L0 = T.seglen(seg, 74); g.join(scrolls(fn, 3, L0 - 3, 110, 8.6, 0, .9))
    emit('Castle_Stern_Gold', g, 'gold', 'Castle', mirror=True)


def build():
    build_t1(); build_t2(); build_t3(); build_gallery()
