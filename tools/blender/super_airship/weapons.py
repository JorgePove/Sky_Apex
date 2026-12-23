"""Armas: cuatro cañones acodados por banda con su conducto encendido, y las cinco placas dorsales blancas con costillas doradas y fuelles al rojo."""
from lines import *
from hull import diamond
from castle import horn, volute, feather
from sails import coons
from stern import slit, flame, draped

GUNS = (1431.0, 1477.7, 1524.0, 1570.3)
PLATES = tuple(1391.0 + 46.5 * k for k in range(5))
OUT, DOWN = V((1, 0, 0)), V((0, 0, -1))


# ================================================================================================ cañones
def sh(a, q): return [P(a, s, h) for s, h in q]

def cannons():
    D, Go, St, Wh, Em, Cu = Geo(), Geo(), Geo(), Geo(), Geo(), Geo()
    for a in GUNS:
        c0 = P(a, 0, 3.5); X = (0, 1, 0)
        # tambor interior, aro encendido y rótula
        D.join(revolve([(5, 44), (9.6, 44), (10.6, 45.4), (10.6, 53.2), (9.4, 54)], 28, c0, OUT, X, m=0)); Em.join(revolve([(9.4, 54), (11, 54.6), (11.3, 56), (11, 57.4), (9.4, 58)], 28, c0, OUT, X))
        D.join(revolve([(9.4, 58), (10.8, 58.8), (10.8, 69), (9.6, 72), (8.3, 73), (8.3, 91), (9.6, 91.6), (10.6, 92.6), (10.6, 96.4), (9.9, 97.4)], 28, c0, OUT, X, m=0))
        # codo y bajante
        el = [(97.4, 3.5), (101.3, 3.4)] + [(101.3 + 15.7 * sin(rad(t)), -12.3 + 15.7 * cos(rad(t))) for t in range(10, 91, 10)]; D.join(tube(sh(a, el), 9.9, 28, X, m=0))
        D.join(revolve([(9.9, 0), (11, .8), (11, 4.2), (9.2, 5.2), (8.5, 6), (8.5, 24)], 28, P(a, 117, -12), DOWN, X, m=0))
        p = P(a, 101.3 + 15.7 * .60, -12.3 + 15.7 * .80); n = V((.60, 0, .80)); D.join(revolve([(6.6, 8.6), (6.6, 10.6), (5.2, 11.4), (4.6, 10.4), (.01, 10.4)], 20, p, n, X, m=1))
        for sg in (1, -1): D.join(sweep(sh(a + sg * 4.6, [(61, 13.4), (72, 12.6), (92, 12.2)]), pbar(1.8, 2.4, .5), (0, 0, 1), m=1))
        D.join(cbox(Matrix.Translation(P(a, 82, 11.8)), 15, 5.4, 2.6, .8, 1)); D.join(cbox(Matrix.Translation(P(a, 65, 14.2)), 6, 7, 2.4, .8, 1)); g = plate([(-4, -5), (4, -5), (0, 5)], 0, 1.6, .5); Go.join(g, Matrix.Translation(P(a, 100, 13.0)) @ Matrix.Rotation(rad(90), 4, 'Z') @ Matrix.Diagonal((.7, .7, 1, 1)))
        # emblema y filete del codo
        Go.join(revolve([(10.4, 0), (11.5, .5), (11.5, 2.0), (10.4, 2.5)], 28, P(a, 117, -12.4), DOWN, X)); f = lambda x, y, a=a: (P(a + x, 127.2, -4 + y), OUT)
        for sg in (1, -1): Go.join(feather(f, [(0, -1), (sg * 3.4, 1.6), (sg * 7.4, 1.2)], 1.5, 2.0, 'round', -.6, 4, .8, .7))
        Go.join(feather(f, [(0, 4.4), (0, 0), (0, -6.4)], 1.9, 2.8, 'roof', -.6, 4, .3, .6))
        # manguito blanco con pico
        nt = 24; rows = []
        for r, h0 in ((8.8, -33.4), (12.4, -33.4), (12.8, -34.2), (12.8, -36.4), (11.9, -37.2), (11.9, -41), (11.0, -41.4), (11.0, -42.6), (12.2, -43.2), (12.3, -52), (12.1, None), (10.4, 'in')):
            row = []
            for i in range(nt + 1):
                t = lerp(-125, 125, i / nt); lo = -56 - 20.5 * (1 - min(1, abs(sin(rad(t))) if abs(t) < 90 else 1)) ** 1.0; h = lo if h0 in (None, 'in') else h0; lean = max(0, -62 - h) * .28; row.append(P(a + r * sin(rad(t)), 117 + r * cos(rad(t)) - lean, h))
            rows.append(row)
        Wh.join(grid(rows)); Wh.join(cbox(Matrix.Translation(P(a, 100, -50)), 22, 13, 30, 3, 0)); Go.join(diamond(8.4, 14.5, 3.4, 0, 0, .5), wall_basis(P(a, 128.6, -52), OUT))
        # tubo inclinado, aros al rojo y boca con garras
        D.join(tube(catmull(sh(a, [(116.4, -58), (115.4, -70), (111, -84), (103, -101), (94.4, -119), (90, -129), (88.6, -136)]), 4), 8.4, 26, X, m=0)); g0 = P(a, 88, -126)
        Em.join(revolve([(8.6, 0), (10.8, 1), (11.5, 3.2), (11.2, 6.4), (9.8, 8.2)], 28, g0, DOWN, X)); Em.join(revolve([(9.8, 10), (11.6, 11.2), (12, 14.4), (11.4, 18.2), (9.8, 20)], 28, g0, DOWN, X))
        D.join(revolve([(9.0, 7), (9.2, 11)], 24, g0, DOWN, X, m=0)); D.join(revolve([(9.6, 19), (10.9, 20.6), (10.9, 31), (9.4, 34), (7.6, 35), (6.4, 33)], 28, g0, DOWN, X, m=0)); Em.join(revolve([(6.0, 32), (5.4, 50), (4.4, 53), (.01, 53)], 18, g0, DOWN, X))
        for k in range(6): t = 2 * pi * k / 6; d = V((sin(t), cos(t), 0)); St.join(sweep([g0 + d * r + DOWN * z for r, z in ((10.0, 29), (10.6, 33), (10.4, 45), (8.4, 55))], pbar(4.4, 1.9, .5), d))
        D.join(revolve([(6.0, 51), (7.6, 52), (8.4, 54), (8.2, 58), (6.8, 59.4), (5.6, 58)], 24, g0, DOWN, X, m=0))
        # mazo de tubos entre el fuelle y el tambor
        for j, da in enumerate((-9, -3, 3, 9)): q = catmull([P(a + da * 1.25, 36, 10 - abs(da) * .3), P(a + da * 1.15, 41, 9.4), P(a + da * .9, 46, 5 + (3 - abs(da) * .4))], 4); D.join(tube(q, 2.0, 7, m=0)); pp, tt = at_len(q, 6.0); Cu.join(revolve([(2.0, -1.4), (2.9, -.8), (2.9, .8), (2.0, 1.4)], 9, pp, tt))
    emit('Cannon_Barrels', D, ['dark', 'slate'], 'Weapons', mirror=True); emit('Cannon_Gold', Go, 'gold', 'Weapons', mirror=True); emit('Cannon_Claws', St, 'steel', 'Weapons', mirror=True); emit('Cannon_Collars', Wh, 'white', 'Weapons', mirror=True); emit('Cannon_Glow', Em, 'ember', 'Weapons', mirror=True); emit('Cannon_Couplings', Cu, 'bronze', 'Weapons', mirror=True)
    F, UV = Geo(), []
    for a in GUNS: g, uv = flame(P(a, 88, -181), 6.6, 34, (0, 0, -1), 14, 9); F.join(g); UV += uv
    emit('Cannon_Muzzle_Flames', F, 'flame', 'Weapons', mirror=True, uvs=UV, recalc=False, weld=0)
    # corchetes oscuros de proa: el quinto brazo, corto
    g = Geo(); a = 1611.0; g.join(tube(catmull(sh(a, [(34, 2), (48, 3), (60, 2.4), (68, -3), (70, -12), (70, -27)]), 5), 7.2, 20, (0, 1, 0), m=0)); g.join(cbox(Matrix.Translation(P(a, 43, 2)), 18, 18, 17, 2.4, 0)); g.join(cbox(Matrix.Translation(P(a, 43, 11.4)), 9, 9, 4, 1, 1))
    for s, h in ((36, 4), (53, 4)): g.join(revolve([(7.4, -2), (9.4, -1.2), (9.4, 1.2), (7.4, 2)], 20, P(a, s, 2.4), OUT, (0, 1, 0), m=1))
    for s in (39, 47): g.join(revolve([(2.4, 0), (2.4, 1.6), (1.6, 2.4), (.01, 2.4)], 10, P(a, s, 13.2), (0, 0, 1), m=2))
    emit('Cannon_Fifth_Bracket', g, ['dark', 'slate', 'bronze'], 'Weapons', mirror=True)

def conduit():
    """Conducto encendido que alimenta los cañones, su repisa blanca y la rejilla de proa."""
    aa = [1399, 1404] + frange(1412, 1596, 11.5) + [1602, 1607]; at = lambda h, off=0: [hull_p(a, h, off) for a in aa]
    g = Geo(); g.join(sweep(at(-64, 4.4), prect(-3, 4.4, -7.8, 7.8, 1.3), (0, 0, 1), m=0)); g.join(sweep(at(-64, 4.4)[1:-1], prect(3.6, 5.4, -4.2, 4.2, .9), (0, 0, 1), m=1))
    for a in (1454.5, 1501, 1547.5): M = wall_basis(hull_p(a, -64, 8.4), hull_n(a, -64)); g.join(cbox(M, 5.4, 27, 8, 1.4, 2)); g.join(cbox(M @ Matrix.Translation((0, 0, 3.4)), 2.4, 20, 3.4, .8, 3))
    emit('Cannon_Conduit', g, ['ledge', 'ember', 'dark', 'steel'], 'Weapons', mirror=True)
    sc = lambda t: (clamp(min(t, 1 - t) * 9) * .8 + .2, 1); emit('Cannon_Shelf', sweep(at(-84, 3.4), [(-4, 7.4), (8.4, 7.4), (9.4, 6), (9.4, 3.4), (1.6, -8.6), (-4, -8.6)], (0, 0, 1), scale=sc), 'white', 'Weapons', mirror=True)
    f = lambda x, y: (hull_p(x, y, 4.4), hull_n(x, y)); g = Geo(); g.join(draped([(1610, -69.6), (1637, -69.6), (1641, -66), (1641, -57.4), (1610, -57.4)], f, -1, 2.2, .7, 0))
    for k in range(4): x = 1615 + 6.6 * k; g.join(volute(f, x, -63.4 + (1.6 if k % 2 else -1.6), 3.4, 1.2, pi * (k % 2), 1 if k % 2 else -1, .9, 1.4, n=14, m=1, off=2.0))
    q = [f(a, h)[0] + f(a, h)[1] * 1.2 for a, h in ((1608, -71), (1639, -71), (1643, -67), (1643, -56), (1608, -56))]; g.join(sweep(q, pbar(2, 2.6, .5), [f(1625, -63)[1]] * 5, closed=True, m=1)); emit('Bow_Vent', g, ['dark', 'slate'], 'Weapons', mirror=True)


# ================================================================================================ placas dorsales
def plate_curves(a0, last):
    G = catmull([(a0 + 3, .6, 77), (a0 + 2, 12, 66.5), (a0 + .6, 25, 53), (a0 - 1, 37, 40)], 5)
    if last:
        F = catmull([(a0 + 11, 0, 74), (a0 + 22, 0, 68), (a0 + 34, 0, 59), (a0 + 46, 0, 48.5), (a0 + 58, 0, 37.6), (a0 + 70, 0, 26.4), (a0 + 78, 0, 18.4), (a0 + 82, 0, 13)], 4); top = catmull([(a0 - 1, 37, 40), (a0 + 7, 41.5, 36.5), (a0 + 14, 44.6, 34), (a0 + 25, 42, 33.5), (a0 + 36, 33.5, 32.5), (a0 + 48, 25, 29.6), (a0 + 60, 19.6, 25.4), (a0 + 70, 13.6, 20.4), (a0 + 78, 7, 15.4), (a0 + 82, 0, 13)], 3)
        low = catmull([(a0 - 5, 38, 38.4), (a0 + 5, 44.6, 31), (a0 + 13.5, 51, 24), (a0 + 25, 45, 27.5), (a0 + 36, 35, 28.0), (a0 + 48, 26.6, 23.4), (a0 + 60, 21, 18.6), (a0 + 70, 14.8, 13.6), (a0 + 78.4, 7.8, 9.4), (a0 + 83, 0, 7.6)], 3)
    else:
        F = catmull([(a0 + 11, .8, 74), (a0 + 20, 3.6, 69), (a0 + 30, 11, 59), (a0 + 38, 19.5, 47.5), (a0 + 43.5, 28.5, 37.5), (a0 + 47, 37, 30.5)], 4); top = [(a0 - 1, 37, 40), (a0 + 7, 41.5, 36.5), (a0 + 14, 44.6, 34), (a0 + 26, 43, 33.6), (a0 + 37, 40, 32.4), (a0 + 47, 37, 30.5)]
        low = [(a0 - 5, 38, 38.4), (a0 + 5, 44.6, 31), (a0 + 13.5, 51, 24), (a0 + 26, 46, 28), (a0 + 37, 41.4, 29.4), (a0 + 47, 37.6, 26.6)]
    c = lambda q: [P(*p) for p in q]; return c(G), c(F), c(top), c(low)

def plates():
    W, Sk, Go, Be, Dk, Pi = Geo(), Geo(), Geo(), Geo(), Geo(), Geo()
    for k, a0 in enumerate(PLATES):
        last = k == 4; G, F, top, low = plate_curves(a0, last); W.join(grid(coons([G[0], G[0].lerp(F[0], .5) + V((0, 0, .6)), F[0]], top, G, F, 14, 12, 4.0, 1)))
        tp, lw = resample(top, 26), resample(low, 26)
        Sk.join(grid([[p for p in tp], [p.lerp(q, .5) + V((.6, 0, .2)) for p, q in zip(tp, lw)], list(lw), [q + V((-3.4, 0, -1.6)) for q in lw], [p + V((-3.6, 0, -4.6)) for p in tp]]))
        # costilla en Λ con tres filetes, uña en el pie, vara de cumbrera, hojas y roleo colgante
        rib = catmull([P(a0 - 2, 0, 85.4), P(a0 - 2, 9, 80), P(a0 - 2, 20, 69.4), P(a0 - 2, 30, 55.8), P(a0 - 2, 37.4, 40)], 5); pr = [(-6.4, -2.4), (6.4, -2.4), (6.4, .8), (5, 2.6), (3.2, 1.0), (1.8, 2.8), (0, 3.8), (-1.8, 2.8), (-3.2, 1.0), (-5, 2.6), (-6.4, .8)]
        ups = [V((p.x * .012 + .28, 0, 1 - p.x * .012)).normalized() for p in rib]; Go.join(sweep(rib, pr, ups, scale=lambda t: (1.05 - .22 * t, 1.1 - .3 * t)))
        Go.join(horn([P(a0 - 8, 37.6, 39.4), P(a0 + 1, 39.4, 38.4), P(a0 + 9, 41.6, 39.2), P(a0 + 14.4, 43.6, 42.4)], (.4, 0, 1), 3.4, 3.4, 5, 'lens', .9, .8)); Go.join(cbox(Matrix.Translation(P(a0 - 2, 37.4, 39.4)), 6, 14.5, 4.6, 1.2))
        rod = [P(a0 - 8.4, 0, 86.6), P(a0 + 2, 0, 87.2), P(a0 + 18, 0, 84.6), P(a0 + 36, 0, 81.2)]; Go.join(horn(rod, (0, 0, 1), 3.2, 3.4, 6, 'lens', .9, .5))
        for d in (6, 10.5, 15): Go.join(revolve([(2.6, -1.4), (4.0, -.6), (4.0, .6), (2.6, 1.4)], 10, P(a0 + d, 0, 86.4 - .16 * d), (0, 1, -.16)))
        for i in range(3): Go.join(horn([P(a0 + 3.5 + i, .6, 83 - 3.4 * i), P(a0 + 6 + i, 7, 79 - 4.2 * i), P(a0 + 8.6 + i, 13 + i, 75.4 - 5.4 * i), P(a0 + 11 + i, 19.4 + 1.4 * i, 74.4 - 6.4 * i)], (.35, .3, 1), 3.0, 3.0, 4, 'roof', .9, .8))
        q = [P(a0 + 7, .8, 85), P(a0 + 12, 4, 83.6), P(a0 + 17, 9, 79.4), P(a0 + 16.4, 13.6, 74.6), P(a0 + 12, 13.8, 72.4), P(a0 + 10, 10.6, 73.6)]; c = catmull(q, 5); Go.join(blade(c, V((.3, 0, 1)), lambda t: 2.2 * (1 - .45 * t), 3.2, 'round')); Go.join(horn([P(a0 + 12, 5, 82), P(a0 + 13.4, 6, 76), P(a0 + 14.6, 6.4, 68)], (0, 1, .2), 2.4, 2.2, 4, 'roof', .9, .8))
        if not last: Go.join(horn([P(a0 + 34, 14.6, 54), P(a0 + 39, 17, 53), P(a0 + 45, 23.6, 55)], (.2, .4, 1), 2.0, 2.4, 4, 'round', .8, .5))
        Dk.join(sweep([p + V((.2, 0, .5)) for p in (P(a0 + 19, 33, 44.6), P(a0 + 26, 35.6, 40.6))], pbar(1.4, 1.4, .3), (1, 0, .7)))
        # lomo de acero entre los pétalos y testero oscuro con rejilla encendida
        aa = [a0 + 7, a0 + 16, a0 + 26, a0 + 36, a0 + 46] if not last else [a0 + 7, a0 + 18, a0 + 32, a0 + 46]; Dk.join(grid([[P(a, s, (66 if not last else 65) - (a - a0) * (.26 if not last else .56) - s * .62) for s in (0, 6, 13, 20)] for a in aa], m=1))
        Dk.join(polygon([P(a0 + 1.5, 0, 80), P(a0 + .5, 20, 63.5), P(a0 - .4, 35, 41), P(a0 + 8, 36, 20), P(a0 + 8, 0, 20)], (), 0, (0, -1, 0)))
        for h, w in ((62, 13), (54, 20), (46, 26)): Dk.join(sweep([P(a0 - .6, 0, h), P(a0 - .6, w, h)], pbar(1.4, 2.6, .4), (0, 0, 1), m=2))
        # fuelle
        n = 36; rows = []; NF = 9
        for i in range(NF * 2 + 1):
            t = i / (NF * 2); amin, amax = lerp(a0 + 8, a0 + 17, t), lerp(a0 + 38, a0 + 60, t); sm = lerp(33, 42.5, t) - (4 if last else 0) * t; o = 1.9 if i % 2 else -.6; ca, ra = (amin + amax) / 2, (amax - amin) / 2; h = lerp(29, -3, t); r = []
            for j in range(n // 2 + 1): th = -pi / 2 + pi * j / (n // 2); cs, sn = cos(th), sin(th); r.append(P(ca + (ra + o) * abs(sn) ** .55 * (1 if sn > 0 else -1), (sm + o) * max(0, cs) ** .55, h))
            rows.append(r)
        Be.join(grid(rows)); Dk.join(sweep([p + V((0, 0, -3)) for p in rows[-1]], prect(-3, 2.4, -14, 2, .8), (0, 0, 1), m=0)); Pi.join(polygon([P(a0 - 5, 0, 39), P(a0 - 5, 37, 38), P(a0 + 15.5, 41, 1), P(a0 + 15.5, 0, 1)], (), 0, (0, -1, -.5)))
    # nariz de la última placa, rombo rojo y pasarela hasta el reactor
    a0 = PLATES[4]; q = [p + V((0, .4, .5)) for p in plate_curves(a0, True)[1][14:-1]]; W2 = sweep(q, [(-2.0, -1.6), (2.0, -1.6), (2.0, .5), (.7, 1.5), (-.7, 1.5), (-2.0, .5)], (0, .6, 1), scale=lambda t: 1.0 - .55 * t); emit('Dorsal_Nose_Spine', W2, 'white', 'Weapons')
    Go.join(diamond(19, 27, 4.4, 0, 0, .7), basis(P(1613, 0, 57.6), (0, .72, .72), (1, 0, 0)));
    g = Geo(); M = basis(P(1613, 0, 58.6), (0, .72, .72), (1, 0, 0)); o = [M @ V(p) for p in ((6.6, 0, 0), (0, 9.6, 0), (-6.6, 0, 0), (0, -9.6, 0))]; tpt = M @ V((0, 0, 6)); g.add(o + [tpt], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]); emit('Dorsal_Gem', g, 'ember', 'Weapons', sharp=5, outward=(1613, 0, 40))
    Wk = Geo(); Wk.join(sweep([P(1650, 0, 9), P(1661, 0, 7), P(1668, 0, 6)], prect(-3.4, 3.4, -14, 1.6, .8), (0, 0, 1)))
    emit('Dorsal_Hoods', W, 'white', 'Weapons', mirror=True, solid=1.8, outward=(1500, 0, 10)); emit('Dorsal_Skirts', Sk, 'white', 'Weapons', mirror=True); emit('Dorsal_Ribs', Go, 'gold', 'Weapons', mirror=True); emit('Dorsal_Bellows', Be, 'bellows', 'Weapons', mirror=True, sharp=20, outward=(1500, 0, 10)); emit('Dorsal_Core', Dk, ['dark', 'steel', 'ember'], 'Weapons', mirror=True, outward=(1900, 0, -300)); emit('Dorsal_Back_Plates', Pi, 'ledge', 'Weapons', mirror=True, solid=2.0); emit('Dorsal_Bridge', Wk, 'white', 'Weapons')
    # pilotos rojos junto al reactor
    g = Geo()
    for a, s in ((1652, 9), (1660, 20)): c = P(a, s, -12); g.join(revolve([(5, 0), (5, 4), (3.8, 5), (3.8, 9)], 14, c, m=0)); g.join(revolve([(3.4, 9), (3.4, 23)], 14, c, m=1)); g.join(revolve([(3.8, 22.6), (4.8, 23.4), (4.8, 27), (3.6, 29), (.01, 29)], 14, c, m=0)); [g.join(sweep([c + V((3.7 * cos(t), 3.7 * sin(t), z)) for z in (8, 24)], pbar(1, 1, .2), V((cos(t), sin(t), 0)), m=0)) for t in (pi / 4 + pi / 2 * i for i in range(4))]
    emit('Reactor_Lamps', g, ['dark', 'ember'], 'Weapons', mirror=True)


def build():
    cannons(); conduit(); plates()
