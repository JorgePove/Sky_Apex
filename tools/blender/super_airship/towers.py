"""Torres laterales: cúpula de energía, tambor blanco con arquerías, faja de ladrillo, copa dorada y cristal; pasarela con farol y banderola."""
from lines import *
from lines import _tower_arc
from decks import platform_edge, path3
from hull import band, with_normals, diamond, window

C = P(TC[0], TC[1], 0)
def ring(prof, n=72, m=0): return revolve(prof, n, C, m=m)
def on(ang, r, h):
    """Punto y normal a la torre: ang = 0 hacia proa, 90° hacia fuera."""
    n = V((sin(ang), cos(ang), 0)); return C + n * r + V((0, 0, h)), n


def dome():
    n = 72; prof = [(55 * cos(pi / 2 * k / 16), 29 + 48 * sin(pi / 2 * k / 16)) for k in range(15)] + [(15, 76.4)]; return ring(prof, n)

def dpt(ang, el, off=0.0):
    """Punto de la cúpula (ángulo en planta, elevación 0-1) y su normal."""
    e = pi / 2 * el; n = V((sin(ang) * cos(e) / 55, cos(ang) * cos(e) / 55, sin(e) / 48)).normalized(); p = C + V((55 * cos(e) * sin(ang), 55 * cos(e) * cos(ang), 29 + 48 * sin(e))); return p + n * off, n

def dome_iron():
    """Herrajes de la cúpula: cuatro nervios que se abren en volutas junto al aro y tapa central."""
    g = Geo()
    for k in range(4):
        a = pi / 2 * k; q, u = zip(*[dpt(a, e, .2) for e in [i / 12 * .82 for i in range(2, 13)]]); g.join(sweep(list(q), prect(-2.3, 2.3, -.8, 2.2, .7), list(u)))
        for sg in (1, -1):                                                 # los dos brazos que caen a los lados, con su voluta
            c2 = catmull([(0, .17), (3.5 * sg, .10), (9 * sg, .045), (17 * sg, .035), (25 * sg, .06), (30 * sg, .13), (28 * sg, .20), (23.5 * sg, .20), (22.5 * sg, .155), (25 * sg, .13)], 5)
            q, u = zip(*[dpt(a + rad(x), e, .2) for x, e in c2]); g.join(blade(list(q), list(u), lambda t: 1.9 * (1 - .55 * t), 2.0, 'round'))
        for sg in (1, -1):
            c2 = catmull([(45 * sg - 13 * sg, .03), (45 * sg - 10 * sg, .10), (45 * sg - 6 * sg, .15), (45 * sg - 4 * sg, .10), (45 * sg - 6.5 * sg, .08)], 4); q, u = zip(*[dpt(a + rad(x), e, .2) for x, e in c2]); g.join(blade(list(q), list(u), lambda t: 1.4 * (1 - .5 * t), 1.6, 'round'))
    g.join(ring([(55.4, 27), (57.4, 27.6), (57.8, 30), (56.4, 31.8), (54.4, 32)])); g.join(ring([(15.6, 75.4), (18.6, 76), (19, 78.2), (17.4, 79.6), (12, 80.4), (11, 82), (5, 83), (4.4, 86), (2, 87), (.01, 87.4)], 40)); return g


def arches(n_all=14):
    """Arquería ciega del tambor alto: pilarillos, arcos y zócalo."""
    g = Geo(); R = lambda h: lerp(70.5, 75.5, clamp((h + 23) / 33) ** 1.6); step = 2 * pi / n_all
    for k in range(n_all):
        a = step * k; q = [on(a, R(h) + .4, h) for h in (-23, -14, -4, 4, 9)]
        if on(a, 74, 0)[0].x < 172 or on(a + step, 74, 0)[0].x < 168: continue  # lado que tapan la cubierta y la rampa
        g.join(sweep([p for p, n in q], pbar(3.0, 3.4, .8), [n for p, n in q])); c = a + step / 2; A = []
        for i in range(11): t = pi * i / 10; h = -4.5 + 11.5 * sin(t); A.append(on(c - (step / 2 - .05) * cos(t), R(h) + .3, h))
        g.join(sweep([p for p, n in A], pbar(2.2, 2.6, .6), [n for p, n in A]))
    return g


def pendant(ang, big):
    """Portilla con cadena y colgante (grande), o solo el colgante."""
    g = Geo(); r = 72.0
    if big:
        p, n = on(ang, r, -56); M = basis(p, n, (0, 0, 1)); g.join(revolve([(9.4, -.5), (9.4, 1.6), (8.4, 2.6), (6.2, 2.8), (5.6, 1.4)], 20, m=0), M); g.join(revolve([(5.7, 1.2), (3.2, 2.2), (.01, 2.6)], 16, m=2), M)
        for k, h in enumerate((-67, -70.5, -74)): g.join(revolve([(.01, 0), (2.3, .4), (2.6, 1.4), (1.6, 2.6), (.01, 2.9)], 8, m=0), basis(on(ang, r, h)[0], n))
        g.join(diamond(7, 5, 2.4, 0, 0), wall_basis(on(ang, r, -65.5)[0], n)); g.join(sweep([on(ang, r + .6, h)[0] for h in (-64, -78)], pbar(1.1, 1.1, .3), n, m=0))
    w, h, hc = (18, 42, -97) if big else (15, 28, -91); p, n = on(ang, r + 1.6, hc); M = wall_basis(p, n); g.join(diamond(w, h, 3.6, 1, 1, .72), M)
    g.join(diamond(w * .62, h * .62, 5.4, 0, 0, .5), M); g.join(star2(w * .34, h * .30, 6.2, 0), M @ Matrix.Translation((0, 0, 1.2))); return g

def star2(rx, ry, z, m=0):
    g = Geo(); pts = [V(((rx if k % 4 == 2 else ry if k % 4 == 0 else 0) and 0, 0, 0)) for k in range(8)]; pts = []
    for k in range(8): a = pi / 4 * k; r = 1.0 if k % 2 == 0 else .34; pts.append(V((rx * r * sin(a), ry * r * cos(a), 2.6)))
    g.add([V((0, 0, z))] + pts, [(0, (k + 1) % 8 + 1, k + 1) for k in range(8)], m); return g


def build():
    N = 72
    emit('Tower_Dome', dome(), 'dome', 'Towers', mirror=True, sharp=60); emit('Tower_Dome_Iron', dome_iron(), 'bronze', 'Towers', mirror=True)
    # aro de la cúpula y tapa de la torre
    g = ring([(56, 28), (60.4, 28.2), (61.4, 27.2), (61.4, 25.4), (64.8, 24.6), (65.8, 22)], N); emit('Tower_Dome_Ring', g, 'brick', 'Towers', mirror=True)

    # ------------------------------------------------- pared alta (de la repisa a la cubierta) a lo largo de todo el borde, con cornisa
    e = with_normals(path3(platform_edge(0), 0)); k = lambda p: 1.0
    g = band(e, [(-9, -25), (-8.6, -23), (-8, -14), (-6.6, -4), (-3.6, 6), (-3, 10)], 0); emit('Tower_Upper_Wall', g, 'white', 'Towers', mirror=True, outward='axis')
    g = band(e, [(-4, 9.4), (-1.8, 9.8), (-1.2, 11), (-2, 12.4), (-2.2, 13.4)], 1); g.join(band(e, [(-2.2, 13.4), (-1.0, 14.4), (-1.0, 21.4), (-2.2, 23.4), (-8.6, 23.4), (-10, 22), (-10, 20)], 0)); emit('Tower_Platform_Rim', g, ['slate', 'gold'], 'Towers', mirror=True, outward='axis')
    emit('Tower_Arches', arches(), 'white', 'Towers', mirror=True)
    g = Geo()                                                              # agujas-rombo del borde
    for d in (2, 34, 66, 114, 146): p, n = on(rad(d - 8), 74.6, 9); M = wall_basis(p, n, (0, 0, 1)) @ Matrix.Rotation(rad(-7), 4, 'X'); g.join(diamond(13.5, 37, 5.4, 0, 1, .74), M)
    emit('Tower_Rim_Diamonds', g, ['gold', 'ember'], 'Towers', mirror=True, sharp=20)

    # ------------------------------------------------- tambor principal: duelas verticales, faja blanca, ladrillo, copa y cristal
    n = 36; rows = []
    for h in (-46, -60, -72, -84):
        r = []
        for i in range(n):
            for d, dr in ((0, -.9), (.045, 0), (.955, 0)): a = 2 * pi * (i + d) / n; r.append(on(a, 72 + dr, h)[0])
        rows.append(r)
    emit('Tower_Drum', grid(rows, closed_u=True), 'white', 'Towers', mirror=True, sharp=20)
    g = ring([(71, -81.6), (74.4, -82.2), (75, -83.4), (75, -88.2), (74.2, -89.6), (70, -90.2)]); emit('Tower_White_Ring', g, 'white', 'Towers', mirror=True)
    g = ring([(70.6, -89), (70.6, -93), (69.6, -94), (69.8, -120), (71, -121.4), (71, -124), (69.4, -125.6), (62, -132), (57, -136)]); emit('Tower_Brick_Belt', g, 'red', 'Towers', mirror=True)
    g = Geo()
    for i in range(16):
        a = 2 * pi * i / 16; p, nn = on(a, 70.4, -107); M = wall_basis(p, nn); g.join(cbox(M, 3.4, 30, 2.6, .7)); g.join(cbox(M @ Matrix.Translation((0, -14.6, .4)), 5.4, 4, 3.6, .8)); g.join(cbox(M @ Matrix.Translation((0, 13.4, .4)), 5.0, 3, 3.4, .7))
    emit('Tower_Belt_Straps', g, 'bronze', 'Towers', mirror=True)
    # copa oscura de hojas, anillo de acero y copa dorada estriada
    g = ring([(57.4, -127), (54, -133), (48.6, -141), (45.6, -147), (45, -150)], N, 0)
    for i in range(30):
        a = 2 * pi * i / 30; q = [on(a + rad(1.6) * sin(pi * t), r, h) for t, r, h in ((0, 45.6, -149), (.3, 48.6, -142.5), (.6, 53, -135.6), (.85, 58, -129.6), (1, 62.4, -127.6))]; g.join(blade([p for p, nn in q], [nn for p, nn in q], lambda t: 3.6 * (1 - .72 * t), 2.4, 'vane', m=1))
    emit('Tower_Dark_Cup', g, ['dark', 'bronze'], 'Towers', mirror=True)
    g = ring([(45, -148.6), (46.4, -149.6), (46.6, -152.6), (45.4, -154), (44, -154.6), (43.4, -158), (44.6, -159)], N, 0); g.join(ring([(44.6, -158.6), (47.6, -160), (48.2, -162), (47, -163.8), (45, -164.4), (40.4, -181), (41, -182.4), (40.2, -185), (36.4, -186.4), (28, -186)], N, 1))
    for i in range(22):
        a = 2 * pi * i / 22; q = [on(a, r, h) for r, h in ((45.4, -164.6), (43.4, -172), (41, -181))]; g.join(sweep([p for p, nn in q], pbar(4.0, 3.2, 1.0), [nn for p, nn in q], m=1, scale=lambda t: 1 - .28 * t))
        b = a + pi / 22; q = [on(b, r, h) for r, h in ((44.6, -165), (41.6, -174))]; g.join(sweep([p for p, nn in q], pbar(2.0, 2.0, .6), [nn for p, nn in q], m=1, scale=lambda t: 1 - .6 * t))
    emit('Tower_Gold_Cup', g, ['steel', 'gold'], 'Towers', mirror=True)
    nf = 14; rows = []                                                      # cristal tallado
    for r, h in ((28, -184), (33, -187), (31.4, -191), (20.4, -210), (9.6, -229), (.01, -243)): rows.append([on(2 * pi * (i + (.5 if h == -187 else 0) * 0) / nf, r * (1 if i % 2 == 0 else .95), h)[0] for i in range(nf)])
    emit('Tower_Crystal', grid(rows, closed_u=True), 'crystal', 'Towers', mirror=True, sharp=12)

    # ------------------------------------------------- portillas y colgantes alrededor del tambor
    g = Geo()
    for i in range(12):
        a = rad(15 + 30 * i)
        if cos(a - rad(200)) > .80: continue
        g.join(pendant(a, i % 2 == 0))
    emit('Tower_Pendants', g, ['gold', 'white', 'glass'], 'Towers', mirror=True, sharp=22)
    g = Geo()
    for i in range(12):
        a = rad(30 * i)
        if cos(a - rad(200)) > .80: continue
        p, nn = on(a, 76.6, -34)
        if p.x > 142: g.join(diamond(10, 24, 3.6, 0, 1, .6), wall_basis(p, nn))      # los de dentro quedarían sueltos en el casco
    emit('Tower_Band_Diamonds', g, ['gold', 'ember'], 'Towers', mirror=True, sharp=20)

    # ------------------------------------------------- pasarela con mirador de planta apuntada
    ct = [(937, 262), (937, 337)] + catmull([(937, 337), (938.5, 352), (943, 368), (950, 384), (961, 399)], 5)[1:]; ct += [(2 * 961 - a, s) for a, s in reversed(ct[:-1])]
    L = Matrix(((0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))); g = Geo(); g.join(plate(ct, 11, 21, 1.4, back=True), L, 0); emit('Outrigger_Deck', g, 'deck', 'Towers', mirror=True)
    g = Geo(); q = path3(ct, 16); g.join(sweep(q, [(-3.0, -5.6), (1.6, -5.6), (2.6, -4.4), (2.6, 6.2), (1.6, 7.4), (-2.4, 7.4), (-3.2, 6.6), (-3.2, 5.2)], m=0)); g.join(sweep([p + V((0, 0, .8)) for p in q], pmould(1.8, 4.4, 2.0), m=1))
    for a, s in ((938, 300), (938, 330), (984, 300), (984, 330), (947, 378), (975, 378)): g.join(cbox(Matrix.Translation(P(a, s, 25)), 3.6, 3.6, 13, .9, 0)); g.join(revolve([(1.9, 0), (2.4, 1.4), (1.2, 3.2), (.01, 4.4)], 8, P(a, s, 31), m=1))
    for a in (937.5, 984.5): q = [P(a, 266 + 12.8 * i, 29.5 - 2.0 * sin(pi * ((i % 3) / 3))) for i in range(6)]; g.join(tube(q, .9, 5, m=1))
    q = catmull([P(961, 268, -14), P(961, 286, -9), P(961, 306, 1), P(961, 330, 9), P(961, 352, 11)], 5)
    for da in (-14, 14): g.join(sweep([p + V((0, da, 0)) for p in q], pbar(5, 7.5, 1.3), [V((0, 0, 1))] * len(q), m=0)); g.join(sweep([p + V((0, da, -4)) for p in q], pbar(2.4, 1.6, .5), [V((0, 0, 1))] * len(q), m=1))
    g.join(diamond(12, 20, 7, 1, 2, .7), wall_basis(P(961, 399.6, 16), (1, 0, 0))); emit('Outrigger_Frame', g, ['slate', 'gold', 'ember'], 'Towers', mirror=True)
    # farol colgante bajo el mirador
    c = P(961, 364, 0); g = Geo(); f = lambda pr, n=12, m=0: g.join(revolve(pr, n, c, m=m))
    f([(16, 11), (15.6, 8.6), (12, 6.8), (11.2, 4.4), (6.8, 2.6), (5.8, -.2), (.01, -.6)], 24); f([(2.4, .4), (2.4, -3.2), (3.8, -4.0), (4.0, -5.6), (3.1, -6.8), (6.6, -9.2), (8.4, -11.8), (8.8, -14.4), (7.8, -15.6), (5.6, -15.2)], 16); f([(.01, -30.2), (2.9, -30.6), (2.5, -32.2), (1.1, -33.8), (.01, -37.4)], 10)
    for k in range(6): a = pi / 3 * k; d = V((sin(a), cos(a), 0)); g.join(blade([c + d * r + V((0, 0, z)) for r, z in ((6.8, -14.8), (7.0, -18.6), (5.8, -24.6), (2.4, -31.2))], [d] * 4, 1.5, 1.3, 'roof'))
    g.join(sweep([c + V((6.2 * cos(2 * pi * k / 18), 6.2 * sin(2 * pi * k / 18), -23)) for k in range(18)], pbar(1.0, 1.5, .3), (0, 0, 1), closed=True))
    emit('Outrigger_Lantern', g, 'dark', 'Towers', mirror=True); emit('Outrigger_Lantern_Glow', revolve([(.01, -14), (6.0, -14.6), (6.2, -18.4), (5.1, -24.4), (2.2, -30.6), (.01, -31)], 12, c), 'lamp', 'Towers', mirror=True, sharp=14)
