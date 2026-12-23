"""Adornos de cubierta: portal gótico encendido entre las rampas, estandarte, banderas de cúpulas y pasarelas, y banderines de la brújula."""
from lines import *
from castle import horn, feather
from hull import diamond, gothic, with_normals
from decks import path3

OUT = V((1, 0, 0))


# ================================================================================================ telas
def pennant(p0, L, W, dirv=(0, -1, 0), amp=5.0, waves=1.35, tail=.30, side=(1, 0, 0), droop=.10, n=34, th=.55, fork=True):
    """Gallardete ondeando desde el asta: L largo, W alto junto al asta; cola partida en dos puntas."""
    g = Geo(); d, sd = V(dirv).normalized(), V(side).normalized(); up = V((0, 0, 1)); rows = []; ups = []; m = 8
    for i in range(n + 1):
        t = i / n; ph = 2 * pi * waves * t; c = V(p0) + d * (L * t) + sd * (amp * sin(ph) * t ** .7) + up * (W * .26 * sin(ph + .9) * t ** .8 - droop * L * t * t); w = W * (1 - .42 * t) / 2; tw = rad(24 * sstep(0, .25, t) + 34 * sin(ph * .8 + .5) * t ** .6); upv = up * cos(tw) + sd * sin(tw); ups.append(upv); r = []
        for j in range(m + 1):
            v = j / m * 2 - 1
            if fork and t > 1 - tail: k = (t - (1 - tail)) / tail; lo, hi = k * .82, 1 - .10 * k; v = (1 if v >= 0 else -1) * lerp(lo, hi, abs(v)) if abs(v) > 1e-6 else 0
            r.append(c + upv * (w * v))
        rows.append(r)
    cut = [i for i in range(n + 1) if i / n > 1 - tail] if fork else []; k0 = cut[0] if cut else n + 1
    for sg in ((0, m // 2 + 1), (m // 2, m + 1)):
        rr = [r[sg[0]:sg[1]] for r in rows]
        if fork:                                                           # cada mitad cierra su borde interior en la hendidura
            mid = m // 2 if sg[0] else m // 2
            for i, r in enumerate(rr):
                if i >= k0: t = i / n; k = (t - (1 - tail)) / tail; c = (rows[i][0] + rows[i][-1]) / 2; w = W * (1 - .42 * t) / 2; e = c + ups[i] * (w * k * .82 * (1 if sg[0] else -1)); (r.__setitem__(0, e) if sg[0] else r.__setitem__(-1, e))
        g.join(grid(rr))
    a = [r[0] for r in rows]; b = [r[-1] for r in rows]; return g, a, b

def flag(p0, H, L, W, r=1.5, top='spear', **kw):
    """Asta con remate y gallardete. Devuelve (asta, tela, vivos)."""
    base = V(p0); g = Geo(); g.join(revolve([(r * 2.3, 0), (r * 2.3, 1.6), (r * 1.5, 2.6), (r * 1.25, 5.6), (r, 7), (r * .82, H - 3), (r * 1.7, H - 2.2), (r * 1.7, H - .8), (r * .8, H)], 10, base, m=0))
    g.join(revolve([(r * .8, H), (r * 1.5, H + r * 1.6), (r * .9, H + r * 3.4), (.01, H + r * 6.4)] if top == 'spear' else [(r * .8, H), (r * 1.9, H + r), (r * 2.2, H + r * 2.3), (r * 1.4, H + r * 3.7), (.01, H + r * 4.4)], 10, base, m=1))
    c, a, b = pennant(base + V((0, -r * .6, H - W / 2 - 3.4)), L, W, **kw); t = Geo()
    for e in (a, b): t.join(sweep(e, pbar(.9, .9, .2), OUT, m=1))
    for z in (H - 3.8, H - 3 - W): t.join(revolve([(r * .8, -.7), (r * 1.45, -.5), (r * 1.45, .5), (r * .8, .7)], 10, base + V((0, 0, z)), m=1))
    return g, c, t


# ================================================================================================ portal y estandarte
def shrine():
    A = 914.0; M = wall_basis(P(A, 0, 0), (0, 1, 0)); F, G_, E, W_ = Geo(), Geo(), Geo(), Geo(); hb = -7.4
    arch = lambda w, h, n=12: [(-w, hb)] + [(-w * cos(pi / 2 * (i / n)) ** .74, hb + h * .46 + h * .54 * sin(pi / 2 * (i / n)) ** 1.12) for i in range(n + 1)]
    def full(w, h): l = arch(w, h); return l + [(-x, y) for x, y in reversed(l[:-1])]
    def ribbon(w, h, pr, m, G, z=0): o = [M @ V((x, y, z)) for x, y in full(w, h)]; G.join(sweep(o, pr, (0, 1, 0), m=m))
    # cuerpo oscuro con contrafuertes, jamba escalonada y arcos encendidos en profundidad
    body = [(-14.4, hb), (-14.4, 24), (-10.6, 30.4), (-6.4, 37.6), (-3.0, 45.6), (-1.0, 53.4), (0, 58), (1.0, 53.4), (3.0, 45.6), (6.4, 37.6), (10.6, 30.4), (14.4, 24), (14.4, hb)]; hole = full(10.4, 42)
    F.join(plate(body, -8.6, 3.2, .8, (list(reversed(hole)),), back=False), M, 0); F.join(plate(body, -9.6, -8.4, .3, back=True), M, 0)
    ribbon(10.4, 42, [(-1.6, -2.6), (1.4, -2.6), (1.4, 4.4), (.4, 5.6), (-1.0, 5.6), (-1.6, 4.4)], 1, F); ribbon(8.6, 39.4, prect(-1.3, 1.3, -8, 2.2, .5), 0, E); ribbon(6.6, 35.4, prect(-1.0, 1.0, -8, .6, .4), 1, F, 0); ribbon(5.2, 32.4, prect(-.9, .9, -8, -.6, .3), 0, E)
    W_.join(polygon([M @ V((x, y, -5.4)) for x, y in full(10, 41)], (), 0, (0, 1, 0)))
    for q in ([(0, hb), (0, 24)], [(-5.2, 12), (0, 5.4), (5.2, 12)], [(-5.0, 1.2), (5.0, 1.2)], [(-5.4, 5), (0, 12), (5.4, 5)]): F.join(sweep([M @ V((x, y, -4.4)) for x, y in q], pbar(1.0, 1.4, .3), (0, 1, 0), m=1))
    # tejadillo en cortina, con vivos, pináculos y remate
    for sg in (1, -1):
        ro = catmull([(0, 60.5), (1.6, 52.6), (4.4, 44), (8.6, 35.6), (13.2, 29), (18.6, 25.2)], 5); F.join(sweep([M @ V((sg * x, y, -2.6)) for x, y in ro], prect(-1.0, 1.5, -8.8, 8.4, .5), (0, 1, 0), m=0)); G_.join(sweep([M @ V((sg * x, y + 1.2, 6.2)) for x, y in ro], pbar(1.5, 1.7, .4), (0, 1, 0)))
        F.join(cbox(M @ Matrix.Translation((sg * 16.4, 8.6, -2.2)), 5.6, 33, 11, 1.0, 0)); F.join(cbox(M @ Matrix.Translation((sg * 16.4, 25.8, -2.2)), 7.4, 2.6, 12.8, .8, 1)); F.join(cbox(M @ Matrix.Translation((sg * 16.4, -5.6, -2.2)), 7.4, 4.0, 12.8, .8, 0)); G_.join(revolve([(2.3, 0), (2.7, 1.4), (1.7, 3), (.01, 10)], 8, M @ V((sg * 16.4, 27, -2.2))))
        # paneles laterales con vidriera clara hasta las rampas
        F.join(plate([(sg * 19, hb), (sg * 19, 20), (sg * 23.4, 20), (sg * 23.4, hb)] if sg > 0 else [(sg * 23.4, hb), (sg * 23.4, 20), (sg * 19, 20), (sg * 19, hb)], -6, -1.4, .5), M, 0); W_.join(cbox(M @ Matrix.Translation((sg * 21.2, 6.6, -1.6)), 2.4, 18, 1.0, .2))
    G_.join(diamond(4.2, 7.4, 1.8, 0, 0, .6), M @ Matrix.Translation((0, 47.5, 4.0))); G_.join(revolve([(1.6, 0), (2.2, 1.2), (1.1, 2.6), (1.7, 3.8), (.01, 8.6)], 8, M @ V((0, 60.4, -2.4))))
    emit('Shrine_Frame', F, ['ledge', 'bronze'], 'Ornaments'); emit('Shrine_Gold', G_, 'gold', 'Ornaments'); emit('Shrine_Glow', E, 'ember', 'Ornaments'); emit('Shrine_Panes', W_, 'lamp', 'Ornaments')
    # escalón de entrada y luz en la cubierta
    g = Geo(); g.join(cbox(Matrix.Translation(P(A + 5.4, 0, -7.4)), 26, 7, 2.4, .7)); g.join(cbox(Matrix.Translation(P(A + 8, 0, -8)), 32, 8, 1.6, .5)); emit('Shrine_Steps', g, 'slate', 'Ornaments')

def banner():
    """Estandarte morado con el emblema del fénix, entre dos vuelos laterales, colgado de su verga y arriostrado a la cubierta."""
    A = 889.0; pole, cl, tr = Geo(), Geo(), Geo(); c = P(A, 0, H_UP); pole.join(revolve([(4.6, 0), (4.6, 2.4), (3.2, 4), (2.6, 9), (1.9, 11), (1.7, 70), (2.7, 71), (2.7, 73), (1.6, 74), (1.6, 78), (2.6, 80), (1.4, 82.6), (.01, 91)], 12, c, m=0)); pole.join(revolve([(2.0, 16), (3.0, 17), (3.0, 19), (2.0, 20)], 12, c, m=1))
    pole.join(sweep([P(A, s, H_UP + 74.6) for s in (-15.6, 15.6)], pcirc(1.5, 10), (0, 0, 1), m=0))
    for sg in (1, -1):
        pole.join(revolve([(1.5, 0), (2.7, .8), (2.7, 2.6), (1.4, 3.6), (.01, 7.4)], 10, P(A, sg * 15.4, H_UP + 74.6), (sg, 0, 0), (0, 0, 1), m=1)); pole.join(horn([P(A + 1.6, sg * 14, H_UP + 75.6), P(A + 3, sg * 17, H_UP + 78.4), P(A + 2, sg * 18.4, H_UP + 82.4), P(A, sg * 16.4, H_UP + 84.6)], (0, 1, 0), 1.6, 1.6, 5, 'round', .9, .6))
        for k in range(4): pole.join(revolve([(1.4, -.8), (2.3, -.6), (2.3, .6), (1.4, .8)], 10, P(A, sg * (2 + 3.8 * k), H_UP + 74.6), (1, 0, 0), (0, 0, 1), m=1))
        # riostras doradas hacia popa
        pole.join(horn([P(A - 17, sg * 13, H_UP + .4), P(A - 9, sg * 7.4, H_UP + 11), P(A - 1.5, sg * 1.2, H_UP + 27)], (.2, 1, 0), 2.8, 2.4, 5, 'lens', 1.0, .4)); pole.join(revolve([(3.4, 0), (3.4, 1.2), (2.0, 2.4), (.01, 2.6)], 10, P(A - 17, sg * 13, H_UP)))
    pole.join(sweep([P(A - 13, -10, H_UP + 5.8), P(A - 13, 10, H_UP + 5.8)], pbar(1.8, 1.8, .4), (0, 0, 1), m=1))
    top = H_UP + 73.2; wave = lambda s, h: 2.6 + 1.5 * sin(s * .55 + .4) * clamp((top - h) / 26) + 3.2 * sin(clamp((top - h) / 46) * pi * .9)
    nx, nz = 20, 18; rows = []
    for j in range(nz + 1): v = j / nz; rows.append([P(A + wave(s, h), s, h) for s, h in ((lerp(-9.6, 9.6, i / nx), lerp(top, H_UP + lerp(35, 24, 1 - abs(lerp(-1, 1, i / nx)) ** 1.15), v)) for i in range(nx + 1))])
    cl.join(grid(rows)); e = [r[0] for r in rows] + rows[-1][1:-1] + [r[-1] for r in reversed(rows)]; tr.join(sweep(e, pbar(1.1, 1.5, .3), (0, 1, 0)))
    for sg in (1, -1):                                                      # vuelos laterales, algo más atrás
        rr = []
        for j in range(nz + 1): v = j / nz; rr.append([P(A - 1.0 + .7 * wave(s, h) + 1.4 * sin(u * pi), s, h) for u, s, h in ((i / 6, sg * lerp(9.2, 14.8, i / 6), lerp(top, H_UP + lerp(37, 32, i / 6), v)) for i in range(7))])
        cl.join(grid(rr)); tr.join(sweep([r[0] for r in rr] + rr[-1][1:-1] + [r[-1] for r in reversed(rr)], pbar(1.0, 1.4, .3), (0, 1, 0)))
    emit('Banner_Pole', pole, ['bronze', 'gold'], 'Ornaments'); emit('Banner_Cloth', cl, 'cloth', 'Ornaments', solid=.7, recalc=False)
    # emblema: alas en tres órdenes que cierran en escudo, con cuerpo y cola, por las dos caras
    for face in (1, -1):
        fn = lambda x, y, f=face: (P(A + wave(x, y) + .5 * f, x, y), V((0, f, 0))); hc = H_UP + 57
        for sg in (1, -1):
            for x1, y1, x0, y0, w in ((7.6, 7.4, 2.0, 1.0, 1.0), (7.2, 3.6, 1.8, -1.2, 1.0), (6.4, .2, 1.6, -3.2, .95), (5.2, -4.0, 1.2, -5.4, .9), (4.0, -8.0, .9, -7.8, .85)): tr.join(feather(fn, [(sg * x0, hc + y0), (sg * lerp(x0, x1, .55), hc + lerp(y0, y1, .3)), (sg * x1, hc + y1)], w, 1.1, 'roof', 0, 4, .6, .5))
            tr.join(sweep([fn(sg * x, hc + y)[0] for x, y in catmull([(8.0, 8.6), (7.9, 2), (6.4, -5), (3.6, -11), (.2, -16)], 4)], pbar(.8, 1.2, .2), (0, face, 0)))
        tr.join(feather(fn, [(0, hc + 7.6), (0, hc + 1), (0, hc - 13)], 1.7, 1.6, 'roof', 0, 4, .5, .6)); tr.join(horn([fn(0, hc + 5)[0], fn(0, hc + 8)[0], fn(.0, hc + 10.6)[0]], (0, face, 0), 1.6, 1.4, 4, 'roof', .9, .6))
    emit('Banner_Trim', tr, 'gold', 'Ornaments')


def flags():
    from towers import C
    Po, Cl, Tr = Geo(), Geo(), Geo()
    def put(r): Po.join(r[0]); Cl.join(r[1]); Tr.join(r[2])
    put(flag(C + V((0, 0, 86)), 40, 66, 14, 1.5, amp=6.0, waves=1.3, tail=.34))                         # cúpula
    put(flag(P(961, 384, 21), 43, 94, 14, 1.5, 'ball', amp=6.4, waves=1.2, tail=.30, side=(.95, 0, .1)))       # pasarela
    g = revolve([(1.7, 0), (1.7, 5.6), (2.2, 6.4), (2.2, 7.6), (1.2, 9.2), (.01, 10)], 8, P(961, 377, 22)); Po.join(g)
    # banderines inclinados sobre la cubierta de la brújula
    b, t = P(1206, W_PAR1(1206) - 2.4, -6), P(1181, 82, 46); d = (t - b).normalized(); Po.join(sweep([b, t], pcirc(1.3, 8), (0, 1, 0), scale=lambda k: 1.15 - .4 * k)); Po.join(revolve([(1.0, 0), (1.9, 1.2), (1.2, 3.4), (.01, 6)], 8, t, d, m=1)); Po.join(revolve([(3.0, -1), (3.0, 1.4), (1.6, 3)], 10, b, d)); cc, a, bb = pennant(t - d * 1.5 + V((0, -1, -6)), 46, 10, (-.12, -1, 0), 4.0, 1.2, .3); Cl.join(cc); [Tr.join(sweep(e, pbar(.8, .8, .2), OUT, m=1)) for e in (a, bb)]
    emit('Flag_Poles', Po, ['bronze', 'gold'], 'Ornaments', mirror=True); emit('Flag_Cloth', Cl, 'cloth', 'Ornaments', mirror=True, solid=.7, recalc=False); emit('Flag_Trims', Tr, ['cloth', 'gold'], 'Ornaments', mirror=True)


def clamps():
    """Abrazaderas que cruzan el paseo entre el pretil y la repisa, con su farolillo."""
    L = with_normals(ledge_path()); W_, G_, E = Geo(), Geo(), Geo()
    for a in (1050, 1111, 1177, 1243, 1315, 1376, 1452, 1528):
        i = min(range(len(L)), key=lambda k: abs(L[k][0].y - a)); p, n = L[i]; t = V((-n.y, n.x, 0)); w = max(12, ((W_LEDGE(a) - W_PAR1(a)) if a < 1234 else (W_NECK(a) - W_PAR2(a))) * abs(n.x) + 1.4)
        for d in (-3.4, 3.4): q = [p + n * x + t * d + V((0, 0, z)) for x, z in ((1.6, -31), (2.0, -21.4), (-.6, -18.8), (-w * .5, -17.4), (-w + 3, -13), (-w + 1.4, -9))]; W_.join(sweep(q, pbar(2.0, 2.4, .5), t))
        for x, z in ((-3.4, -18.4), (-w * .62, -16.6)): W_.join(cbox(basis(p + n * x + V((0, 0, z)), (0, 0, 1), t), 7.6, 1.8, 1.6, .4))
        c = p + n * .4 + V((0, 0, -20)); G_.join(revolve([(3.6, 0), (3.6, 1.2), (2.2, 2.2), (2.2, 3.4)], 10, c)); E.join(revolve([(2.0, 3.2), (2.4, 5.0), (1.6, 7.2), (.01, 7.4)], 10, c)); G_.join(revolve([(2.6, 7.0), (2.8, 7.8), (1.2, 9.4), (.01, 12)], 10, c))
    emit('Walkway_Clamps', W_, 'white', 'Ornaments', mirror=True); emit('Walkway_Lamp_Caps', G_, 'gold', 'Ornaments', mirror=True); emit('Walkway_Lamps', E, 'lamp', 'Ornaments', mirror=True)


def build():
    shrine(); banner(); flags(); clamps()
