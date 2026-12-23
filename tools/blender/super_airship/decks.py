"""Cubiertas: alcázar, cubierta alta, cubierta media con las rosas de los vientos, foso de proa, rampas, pretiles y tracerías."""
from lines import *
from lines import _tower_arc
from hull import band, with_normals

H_FORE = -12.0                                             # cubierta oscura de proa, tras las placas dorsales


def flat(pts2, h, m=0, holes=()): return polygon([P(a, s, h) for a, s in pts2], [[P(a, s, h) for a, s in q] for q in holes], m)

def wall(pts2, h0, h1, m=0):
    """Pared vertical a lo largo de un camino en planta (a, s)."""
    return grid([[P(a, s, h0) for a, s in pts2], [P(a, s, h1) for a, s in pts2]], m=m)

def path3(pts2, h): return [P(a, s, h(a) if callable(h) else h) for a, s in pts2]

def platform_edge(off):
    """Borde exterior de la plataforma de la torre: de la brazola de popa al arranque de la rampa curva."""
    q = [p for p in _tower_arc(off)]; i = next(k for k, p in enumerate(q) if k > 25 and p[1] < 186); return q[:i] + [(q[i][0], 172.0), (q[i][0], 150.0), (q[i][0] - 3, 139.0)]

RAMP_IN = catmull([(987, 139), (999, 122), (1006, 104), (1010, 87)], 4)      # rampa curva: barandilla interior y exterior
RAMP_OUT = catmull([(1029, 139), (1039, 124), (1045, 105), (1048, 87)], 4)
A_TOP = table([(98, 914), (138, 930)], smooth=False); A_BOT = table([(98, 957), (110, 960), (120, 966), (130, 975), (138, 987)])


def ramp(rows, thick=3.0, m_top=1, m_side=1, m_rail=0, steps=9):
    """Rampa entre dos barandillas: tablero blanco con listones, faldones laterales y bordillos oscuros con pilaretes."""
    g = Geo(); L, R = [r[0] for r in rows], [r[-1] for r in rows]; g.join(grid(rows, m=m_top))
    for E in (L, R): g.join(grid([E, [V((p.x, p.y, min(p.z, -8.5))) for p in E]], m=m_side)); g.join(sweep([p + V((0, 0, .8)) for p in E], prect(-1.7, 1.7, -2.2, 2.4, .6), m=m_rail))
    for E in (L, R):
        for p in (E[0], E[-1]): g.join(cbox(Matrix.Translation(p + V((0, 0, 3.4))), 4.4, 4.4, 12, 1.0, m_rail)); g.join(revolve([(0, 6.2), (1.7, 4.6), (1.9, 3.0), (1.0, 1.6), (1.4, 0)], 8, p + V((0, 0, 9)), m=m_rail))
    for k in range(1, steps):                                              # listones
        t = k / steps; x = t * (len(rows) - 1); i = min(int(x), len(rows) - 2); f = x - i; q = [rows[i][j].lerp(rows[i + 1][j], f) + V((0, 0, .15)) for j in range(len(rows[0]))]; g.join(sweep(q, pbar(1.0, .9, .25), m=m_side))
    return g


def star(cx, n, ro, ri, z, h, ph=0.0, m=0):
    """Estrella de n puntas con facetas, tumbada sobre la cubierta: puntas en ro, valles en ri, cresta de altura h."""
    g = Geo(); c = P(cx, 0, z + h); pts = [P(cx + (ro if k % 2 == 0 else ri) * cos(ph + pi * k / n), (ro if k % 2 == 0 else ri) * sin(ph + pi * k / n), z) for k in range(2 * n)]
    g.add([c] + pts, [(0, k + 1, (k + 1) % (2 * n) + 1) for k in range(2 * n)], m); return g

def dart(cx, ang, r0, r1, w, z, h, k=0.35, m=0):
    """Punta de flecha en relieve, en dirección radial."""
    d, t = V((sin(ang), cos(ang), 0)), V((cos(ang), -sin(ang), 0)); o = P(cx, 0, z); up = V((0, 0, h)); rm = lerp(r0, r1, k)
    v = [o + d * r0, o + d * rm + t * w, o + d * r1, o + d * rm - t * w, o + d * rm + up]; g = Geo(); g.add(v, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], m); return g

def disc(cx, prof, n=64, m=0): return revolve(prof, n, P(cx, 0, 0), m=m)


def compasses():
    """Las dos rosas de los vientos, enteras (no llevan espejo). Materiales: 0 oro, 1 azul marino, 2 turquesa, 3 bronce."""
    g = Geo(); z = H_MID; c = 1135.0
    g.join(disc(c, [(73, z), (72.4, z + 2.2), (71, z + 3), (67.6, z + 3), (66.4, z + 2.2), (66, z + .8)], 96, 0)); g.join(disc(c, [(66, z + .8), (50, z + .8)], 96, 1))
    g.join(disc(c, [(50, z + .8), (49.6, z + 2.6), (48.6, z + 3.2), (47.2, z + 3.2), (46.4, z + 2.4), (46, z + 1.2)], 96, 3)); g.join(disc(c, [(46, z + 1.2), (36, z + 1.2)], 96, 2))
    g.join(disc(c, [(37.6, z + 1.2), (37.2, z + 3.8), (36.2, z + 4.6), (34.6, z + 4.6), (33.8, z + 3.8), (17, z + 3.8)], 96, 0))
    g.join(disc(c, [(18.6, z + 3.8), (18.2, z + 6.2), (17.2, z + 7), (15.2, z + 7), (14.4, z + 6), (0.01, z + 6)], 64, 0))
    for k in range(16):
        a = 2 * pi * k / 16; big = k % 4 == 0; mid = k % 2 == 0
        g.join(dart(c, a, 51 if big else 52, 66 if big else 65 if mid else 63, 3.6 if big else 3.0 if mid else 1.8, z + .8, 2.6, .3, 0))
        g.join(dart(c, a, 18, 47.5 if big else 38 if mid else 35, 3.4 if big else 2.4 if mid else 1.5, z + 3.8, 3.0, .12, 0))
        b = a + pi / 16; g.join(dart(c, b, 20.5, 32.6, 1.1, z + 3.8, 1.2, .5, 3))
        for r in (24.5, 30): p = P(c, 0, z + 3.9) + V((sin(b), cos(b), 0)) * r; t = V((cos(b), -sin(b), 0)); g.join(tube([p - t * (r * .12), p + V((sin(b), cos(b), 0)) * 1.6, p + t * (r * .12)], .55, 4, m=3))
    g.join(star(c, 8, 13.4, 5.2, z + 6, 2.4, m=0)); g.join(star(c, 8, 9, 3.6, z + 6.6, 2.6, pi / 8, m=3)); g.join(disc(c, [(4.2, z + 7.6), (3.8, z + 9.4), (2.2, z + 10.6), (.01, z + 11)], 20, 0))
    c = 1030.0
    g.join(disc(c, [(25.6, z), (25.2, z + 1.4), (24.2, z + 1.8), (19.4, z + 1.2)], 64, 1)); g.join(disc(c, [(19.6, z + 1.2), (19.2, z + 2.8), (18.4, z + 3.2), (17.2, z + 3.2), (16.4, z + 2.6), (16, z + 1.6)], 64, 0)); g.join(disc(c, [(16, z + 1.6), (.01, z + 1.6)], 64, 1))
    g.join(disc(c, [(10.8, z + 1.6), (10.5, z + 2.6), (9.6, z + 2.8), (9, z + 2.2)], 40, 3)); g.join(star(c, 8, 9.2, 3.4, z + 2.0, 1.8, m=2))
    for k in range(8): big = k % 2 == 0; g.join(dart(c, 2 * pi * k / 8, 19, 30.5 if big else 25, 2.6 if big else 1.2, z + 1.4, 2.6 if big else 1.4, .25, 0))
    return g


def tracery():
    """Celosía gótica oscura que cubre el rincón entre el castillo y las torres. Local: x = a, y = s."""
    o = [(853, 146), (853, 84), (836, 63)] + catmull([(830, 63.5), (816, 82), (800, 104), (776, 122), (748, 133), (728, 146)], 5); g = Geo(); z = H_UP
    def bar(pts, w=3.0, h=4.0, up=(0, 0, 1), closed=False): return sweep([P(a, s, z + h / 2) for a, s in pts], pbar(w, h, .7), up, closed=closed)
    g.join(sweep([P(a, s, z + 2.6) for a, s in o], pbar(6.4, 5.6, 1.3), closed=True)); c = (829, 116); g.join(bar(arc(*c, 17.5, 0, 2 * pi, 36)[:-1], 4.2, 5.0, closed=True)); g.join(bar(arc(*c, 12.5, 0, 2 * pi, 30)[:-1], 1.8, 3.6, closed=True))
    for q in ([(833, 68), (833, 98)], [(833, 134), (833, 146)], [(853, 92), (842.5, 104.5)], [(822, 76), (825.5, 99)], [(853, 140), (842, 128.5)], [(812, 88), (815, 105.5)], [(806, 146), (815.5, 127.5)], [(819, 146), (824, 133)]): g.join(bar(q, 2.6, 3.4))
    for a0, s0, a1 in ((806, 98, 800), (793, 108, 786), (780, 117, 772), (766, 124, 758), (752, 130, 744)): g.join(bar(catmull([(a0, s0), (lerp(a0, a1, .1) + 3, lerp(s0, 146, .5)), (a1, 146)], 5), 2.2, 3.2))
    g.join(bar([(833, 102), (833, 130)], 2.4, 3.2)); g.join(bar(arc(829, 116, 7.5, 0, 2 * pi, 20)[:-1], 1.8, 3.2, closed=True))
    g.join(polygon([P(a, s, z + .5) for a, s in o])); return g


def build():
    # ------------------------------------------------------------------------------- alcázar, cubierta alta y rampas laterales
    inb = 15.0; q = [(394, 0), (394, 92)] + [(a, W_DECK(a) - inb) for a in (405, 418, 430, 445, 460, 480, 500, 516)] + [(516, 90), (566, 90), (566, 0)]
    g = flat(q, H_QUARTER); aa = [516, 522, 528, 534, 540, 546, 552, 558, 564, 570, 576, 582, 590, 600, 612, 624]
    hr = lambda a: lerp(H_QUARTER, H_UP, sstep(514, 602, a)); g.join(grid([[P(a, lerp(94, W_DECK(a) - inb, k / 5), hr(a)) for k in range(6)] for a in aa], m=0)); emit('Deck_Quarter', g, 'deck', 'Decks', mirror=True, outward='up')
    st = Geo()                                                             # listones de agarre de las rampas laterales
    for k in range(9): a = lerp(524, 594, k / 8); st.join(sweep([P(a, 97, hr(a) + .3), P(a, W_DECK(a) - inb, hr(a) + .3)], prect(-.8, .8, -.6, .5, .25)))
    emit('Deck_Quarter_Steps', st, 'deck', 'Decks', mirror=True)
    edge = platform_edge(-5.0); outer = [(a, s) for a, s in edge]
    up = [(560, 0), (904.6, 0), (904.6, 14), (915, 14), (915, 98), (931, 138.5), (987, 139)] + [(1026, 139)] + list(reversed(outer[3:])) + [(850, 152), (835, 151)] + [(a, W_DECK(a) - inb) for a in (820, 780, 740, 700, 660, 624)] + [(624, 94), (560, 94)]
    emit('Deck_Upper', flat(up, H_UP), 'deck', 'Decks', mirror=True, outward='up')

    # frente de la cubierta alta: tablas oscuras, cornisa y filete dorado
    fr = [(915, 17), (915, 98), (931, 139), (987, 139.5)]; g = wall(fr, H_MID - 1, H_UP, m=0)
    f3 = path3(fr, H_UP); g.join(sweep(f3, prect(-6, 1.6, -3.2, .9, .7), m=1)); g.join(sweep([p + V((0, 0, -5)) for p in f3], prect(-1, 1.0, -1.2, 1.2, .4), m=2)); g.join(sweep(path3(fr, H_MID), prect(-1, 1.8, -1, 3, .6), m=1))
    for s in (60, 68, 76, 84, 92): g.join(cbox(Matrix.Translation(P(915.8, s, 6)), 1.6, 1.6, 22, .4, 1))
    emit('Deck_Step_Riser', g, ['interior', 'slate', 'gold'], 'Decks', mirror=True, outward=(700, 60, 0))

    # rampas: central, exterior (cortada en curva) y la que baja en curva de la torre
    def straight(s0, s1, n=8): return [[P(lerp(915, 958, t / n), s, lerp(H_UP, H_MID, t / n) + .4) for s in (s0, s1)] for t in range(n + 1)]
    g = ramp(straight(22, 53)); ss = [98, 104, 111, 118, 125, 132, 138]; g.join(ramp([[P(lerp(A_TOP(s), A_BOT(s), t / 9), s, lerp(H_UP, H_MID, t / 9) + .4) for s in ss] for t in range(10)]))
    n = len(RAMP_IN); hz = lambda t: lerp(H_UP, H_MID, sstep(-.05, 1.0, t)) + .4
    g.join(ramp([[P(lerp(RAMP_IN[i][0], RAMP_OUT[i][0], k / 4), lerp(RAMP_IN[i][1], RAMP_OUT[i][1], k / 4), hz(i / (n - 1))) for k in range(5)] for i in range(n)], steps=1)); emit('Deck_Ramps', g, ['slate', 'white'], 'Decks', mirror=True)

    # ------------------------------------------------------------------------------- cubierta media y foso
    pit = [(1234, 11), (1284, 12.5), (1303, 31), (1348, 31), (1359, 50), (1604, 50)]
    par = [(p.y, p.x) for p in parapet_path(-7.5)]; mid = [(905, 0), (1234, 0)] + pit + [(1604, 58)] + list(reversed([q for q in par if q[0] < 1604])) + [(1050, 124), (1040, 139), (905, 139)]
    emit('Deck_Mid', flat(mid, H_MID), 'deck', 'Decks', mirror=True, outward='up')
    g = Geo(); p3 = path3(pit, 0); g.join(wall(pit, H_PIT - 1, H_MID, m=0)); g.join(sweep(path3(pit, H_MID), prect(-.6, 2.6, -1.4, 1.2, .5), m=1))
    grate = [(1324, 0), (1345, 19), (1600, 19)]; fl = [(1272, 0), (1324, 0), (1345, 19), (1600, 19), (1604, 19), (1604, 50.5)] + list(reversed(pit[1:5])) + [(1272, 12)]
    g.join(flat(fl, H_PIT, 0)); g.join(sweep(path3(grate, H_PIT), prect(-1.4, 1.4, -4, 1.4, .5), m=1)); g.join(wall(grate, H_PIT - 11, H_PIT, m=2)); g.join(flat([(1324, 0), (1345, 19), (1600, 19), (1600, 0)], H_PIT - 11, 2))
    for q in ([(1284, 1.5), (1322, 1.5)], [(1304, 30), (1318, 9)], [(1349, 30), (1356, 21)], [(1384, 49), (1402, 20)], [(1436, 49), (1436, 20)], [(1470, 49), (1488, 20)], [(1530, 49), (1530, 20)]): g.join(sweep(path3(q, H_PIT + .1), pbar(1.3, 1.0, .3), m=1))
    emit('Deck_Pit', g, ['slate', 'steel', 'interior'], 'Decks', mirror=True, outward='pit')
    lat = Geo(); z = H_PIT - 1.5                                             # reja romboidal
    for k in range(-4, 30):
        for sg in (1, -1):
            x0 = 1324 + 10.5 * k; a0, a1 = x0, x0 + 38; s0, s1 = (-19, 19) if sg > 0 else (19, -19); q = []
            for t in (i / 12 for i in range(13)):
                a, s = lerp(a0, a1, t), lerp(s0, s1, t)
                if a >= 1324 + abs(s) * 21 / 19 and a <= 1600: q.append(P(a, s, z + (0.5 if sg > 0 else 0)))
            if len(q) > 1: lat.join(sweep([q[0], q[-1]], pbar(1.5, 1.5, .35)))
    emit('Deck_Grate', lat, 'slate', 'Decks')
    g = Geo(); ns = 9                                                        # escalera del foso
    for k in range(ns): a0 = lerp(1234, 1272, k / ns); a1 = lerp(1234, 1272, (k + 1) / ns); z0 = lerp(H_MID, H_PIT, (k + 1) / ns); g.join(cbox(Matrix.Translation(P((a0 + a1) / 2, 0, z0 - 3)), 23, a1 - a0 + 1.4, 6, .6, 0))
    emit('Deck_Pit_Stair', g, 'slate', 'Decks')
    prof = [(1238, H_PIT + 1), (1238, 10)] + [(1240, 12.5), (1268, 12.5)] + catmull([(1268, 12.5), (1280, 10), (1292, 3), (1301, -6)], 4)[1:] + [(1304, -10), (1304, H_PIT + 1)]
    M = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))); g = Geo()                # local (x, y, z) -> (a, h, s)
    g.join(plate(prof, 11.2, 15.4, .7, back=True), M); top = [P(a, 13.3, h) for a, h in prof[1:-1]]; g.join(sweep(top, prect(-2.9, 2.9, -.4, 2.0, .7), [V((0, 0, 1))] * len(top), m=1))
    for a, h0, h1 in ((1240.5, -9, 11), (1268, -9, 11.4), (1254, -9, 11.4)): g.join(cbox(Matrix.Translation(P(a, 13.3, (h0 + h1) / 2)), 5.8, 2.4, h1 - h0, .5, 2))
    emit('Deck_Pit_Walls', g, ['white', 'slate', 'gold'], 'Decks', mirror=True)
    k = [(1231, 60), (1229, 50), (1231.5, 36), (1236, 38), (1240, 46), (1246, 53), (1256, 58), (1270, 60)]; g = Geo(); g.join(plate(k, H_MID, H_MID + 4.5, 1.2), Matrix(((0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))))
    g.join(cbox(Matrix.Translation(P(1236, 50, H_MID + 5)), 8, 7, 3, .8)); emit('Deck_Corner_Brackets', g, 'slate', 'Decks', mirror=True)
    emit('Deck_Compasses', compasses(), ['gold', 'navy', 'teal', 'bronze'], 'Decks', sharp=24)
    emit('Deck_Tracery', tracery(), 'slate', 'Decks', mirror=True); emit('Deck_Seam', sweep([P(833, 0, H_UP + .6), P(833, 63, H_UP + .6)], pbar(3.2, 2.0, .6)), 'slate', 'Decks', mirror=True)

    # ------------------------------------------------------------------------------- pretil interior con tapa oscura, y bordillo de la repisa
    pp = with_normals(parapet_path()); st = with_normals([P(1041, 143, 0), P(1049, 134, 0)] + parapet_path()); g = band(st, [(-3, -25), (0, -25), (0, -8)], 0); g.join(band(st, [(.2, -8.4), (1.8, -8.2), (2.2, -6.8), (1.4, -5), (-6.8, -5), (-8, -6), (-8, -9)], 1))
    g.join(band(st, [(0, -23), (1.4, -23), (1.4, -21), (0, -20.4)], 0)); emit('Deck_Parapet', g, ['white', 'slate'], 'Decks', mirror=True, outward='axis')
    dv = Geo(); L = [p for p, n in pp]; tot = length(L); d = 6.0
    while d < tot - 4: p, t = at_len(L, d); nn = V((t.y, -t.x, 0)); dv.join(cbox(wall_basis(p + nn * .5 + V((0, 0, -16)), nn), 2.0, 16, 2.4, .5)); d += 25.0
    emit('Deck_Parapet_Dividers', dv, 'white', 'Decks', mirror=True)
    led = with_normals(ledge_path()); g = band(led[30:], [(-5.2, -24.6), (-5.2, -22.2), (-4.4, -21.4), (-2.4, -21.4), (-1.6, -22.2), (-1.6, -24.6)], 0); emit('Deck_Walkway_Curb', g, 'steel', 'Decks', mirror=True, outward='axis')
    walk = [(p.y, p.x) for p, n in led if p.y > 1040 and p.y <= 1640]; wi = [(p.y, p.x) for p, n in st if p.y <= 1640]                    # pasillo entre el pretil y la repisa
    emit('Deck_Walkway', polygon([P(a, s - 3, H_WALK) for a, s in walk] + [P(a, s - 1, H_WALK) for a, s in reversed(wi)]), 'deck', 'Decks', mirror=True, outward='up')

    # ------------------------------------------------------------------------------- cubierta oscura de proa
    ins = [(1604, 0), (1755, 0), (1755, 36.5)] + [(a, W_PAR2(a) - 2) for a in (1740, 1720, 1700, 1680, 1660, 1640, 1620, 1604)]; g = flat(ins, H_FORE, 0)
    for k in range(6):
        s = 8 + 9.5 * k; q = [(a, s) for a in frange(1606, 1752, 12) if W_PAR2(a) - 3 > s]
        if len(q) > 1: g.join(sweep(path3(q, H_FORE + .1), pbar(1.0, .8, .25), m=1))
    emit('Deck_Fore', g, ['slate', 'dark'], 'Decks', mirror=True, outward='up')
