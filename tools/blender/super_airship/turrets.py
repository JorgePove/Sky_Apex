"""Cañones de energía: las armas que disparan al jugador, cada una fijable y destruible por separado. Son 13: tres en cubierta, cuatro en la
quilla (uno, dentro de la esfera rayada) y tres por costado, estos sobre su balcón.

Cada cañón son cuatro objetos, uno colgando de otro y con el origen en su eje de giro; en Unity basta con girarlos:
  Turret_X          base fija: +Z = eje de giro, +Y = hacia donde mira con todo a cero
  Turret_X_Yaw      plataforma y horquilla: gira en Z
  Turret_X_Pitch    el cañón: se eleva en X (positivo = se aleja del casco)
  Turret_X_Muzzle   vacío en la punta del cristal: por ahí salen los disparos
Los topes de giro van en las propiedades yaw_min, yaw_max, pitch_min y pitch_max de la base, y en cada pieza como restricción de Blender.
El vacío Turrets_Target es para probarlos: con su propiedad «aim» a 1, todos lo apuntan.
Cotas en px de lámina, como el resto. En las piezas: x = derecha, y = hacia la boca, z = arriba, con el origen en el eje de elevación."""
import random
from lines import *
from castle import volute
from hull import diamond
from stern import slit

SC = Matrix.Scale(S, 4)                                    # las piezas van en metros, alrededor de su propio origen
AX, AY, AZ = (1, 0, 0), (0, 1, 0), (0, 0, 1)
PIVOT = 36.5                                               # altura del eje de elevación sobre la base: la culata (radio 30,7) pasa por el foso
TIP = 66.5                                                 # del eje de elevación a la punta del cristal
R_BALL, BALL_OUT = 38.5, 26.0                              # esfera de la quilla: radio y cuánto se adelanta el cañón dentro de ella
GUN = ['dark', 'slate', 'gold', 'bronze', 'gun_crystal', 'gun_glow', 'steel']
DARK, SLATE, GOLD, BRONZE, CRYSTAL, GLOW, STEEL = range(7)


# ================================================================================================ herramientas
def tb(prof, m=0, n=32): return revolve([(r, y) for y, r in prof], n, (0, 0, 0), AY, AZ, m=m)            # torneado a lo largo del cañón: (y, radio)
def tz(prof, m=0, n=48): return revolve(prof, n, (0, 0, 0), AZ, AY, m=m)                                   # torneado en el eje de giro: (radio, z)
def side(sg, x0=0.0): return Matrix(((0, 0, sg, sg * x0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))        # placa (u, v, w) -> (x = lado, y, z)
def cyl(R): return lambda u, v: (V((R * sin(u), v, R * cos(u))), V((sin(u), 0, cos(u))))                    # (ángulo desde arriba hacia la derecha, y) -> punto, normal

def rivet(p, n, r=.75, h=.6, k=8, m=BRONZE): return revolve([(r, -.4), (r, h * .35), (r * .6, h * .85), (.01, h)], k, p, n, m=m)

def pill(p1, r1, p2, r2, n=8):
    """Contorno que envuelve dos círculos (brazos y palancas)."""
    d = hypot(p2[0] - p1[0], p2[1] - p1[1]); f = atan2(p2[1] - p1[1], p2[0] - p1[0]); b = math.acos(clamp((r1 - r2) / d, -1, 1))
    return arc(*p1, r1, f + b, f + 2 * pi - b, n) + arc(*p2, r2, f - b, f + b, n)

def prism(n, rows, c=(0, 0), ph=0.0, jit=.07, seed=1, m=CRYSTAL, skew=.8):
    """Cristal facetado a lo largo de Y: rows = (y, radio). Las caras son desiguales a propósito."""
    q = random.Random(seed); k = [1 + q.uniform(-jit, jit) for _ in range(n)]; a = [2 * pi * i / n + ph + q.uniform(-.13, .13) for i in range(n)]
    return loft([[V((c[0] + r * k[i] * sin(a[i]), y + (q.uniform(-skew, skew) if r > 1 else 0), c[1] + r * k[i] * cos(a[i]))) for i in range(n)] for y, r in rows], True, True, True, m=m)


# trazos angulares en una celda de 0,6 x 1 (alfabeto inventado, de aire rúnico)
RUNES = [[(0, 0, 0, 1), (0, 1, .6, .7), (0, .6, .6, .3)], [(0, 0, 0, 1), (0, .5, .6, 1), (0, .5, .6, 0)], [(0, 0, 0, 1), (.6, 0, .6, 1), (0, .65, .6, .35)], [(0, 0, .3, 1), (.3, 1, .6, 0), (.12, .4, .48, .4)],
         [(0, 0, 0, 1), (0, 1, .6, .72), (.6, .72, 0, .45), (0, .45, .6, 0)], [(.3, 0, .6, .5), (.6, .5, .3, 1), (.3, 1, 0, .5), (0, .5, .3, 0), (.3, .3, .3, .7)], [(0, 0, .6, 1), (0, 1, .6, 0)], [(0, 0, 0, 1), (0, 1, .3, .55), (.3, .55, .6, 1), (.6, 1, .6, 0)], [(0, 0, 0, 1), (.6, 0, .6, 1), (0, 0, .6, 1), (0, 1, .6, 0)]]

def rune(k, fn, w, h, t=.5, up=.42, m=BRONZE):
    """Runa en relieve: fn(gx, gy) -> (punto, normal), con gx, gy centrados y en px."""
    g = Geo()
    for x0, y0, x1, y1 in RUNES[k % len(RUNES)]:
        (p, n), (q, n2) = fn((x0 - .3) * w / .6, (y0 - .5) * h), fn((x1 - .3) * w / .6, (y1 - .5) * h); e = (q - p).normalized() * (t * .5)
        g.join(sweep([p - e, q + e], [(-t / 2, -.35), (t / 2, -.35), (t * .32, up), (-t * .32, up)], [n, n2], m=m))
    return g

def band(y0, y1, r, rim=.75, w=1.15, runes=0, seed=0, n=32):
    """Aro dorado con filete a cada lado y runas entre medias."""
    g = tb([(y0, r - 2.2), (y0, r + rim - .28), (y0 + .28, r + rim), (y0 + w, r + rim), (y0 + w + .22, r), (y1 - w - .22, r), (y1 - w, r + rim), (y1 - .28, r + rim), (y1, r + rim - .28), (y1, r - 2.2)], GOLD, n); f = cyl(r)
    for k in range(runes):
        th = 2 * pi * (k + .5) / runes; sd = 1 if sin(th) >= 0 else -1; yc = (y0 + y1) / 2                       # derechas vistas desde cada costado
        g.join(rune(k * 5 + seed, lambda gx, gy, th=th, sd=sd: f(th - sd * gy / r, yc + sd * gx), (y1 - y0 - 2 * w) * .74, 2 * pi * r / runes * .58))
    return g


# ================================================================================================ el cañón
def barrel():
    """De la punta de cristal al aro grande: tubo de cristal entre dos rieles de acero."""
    g = Geo()
    g.join(prism(6, [(16.6, 5.0), (20.6, 5.9), (43.0, 6.3), (52.0, 5.8)], ph=.2, seed=3))                                   # cristal del tubo, con esquirlas adosadas
    for x, z, r, y0, y1, sd in ((2.0, 3.7, 3.0, 18, 39.5, 5), (-2.8, 3.2, 2.7, 25, 45.5, 8), (.6, -4.1, 3.0, 18, 42, 11), (-3.0, -2.9, 2.4, 23, 37, 14)): g.join(prism(6, [(y0, r * .8), (y0 + 2, r), (y1 - 4.2, r), (y1, .05)], (x, z), .3 * sd, seed=sd, skew=.5))
    g.join(prism(7, [(52.5, 5.5), (58.7, 5.95), (60.4, 5.2), (TIP, .03)], ph=.45, seed=21, jit=.05, skew=.35))
    g.join(tb([(50.2, 5.9), (50.2, 7.1), (50.8, 7.6), (57.6, 7.6), (59.2, 7.2), (59.5, 6.6), (59.1, 6.0), (51, 6.0)], SLATE)); g.join(tb([(56.0, 7.5), (56.2, 8.0), (57.2, 8.0), (57.4, 7.5)], DARK))      # manguito de la boca
    g.join(band(43.6, 50.4, 7.9, .7, 1.1, 8, 2)); g.join(tb([(42.6, 6.4), (42.6, 7.0), (43.8, 7.1)], GLOW, 24))
    g.join(band(14.3, 19.8, 8.5, .55, .9, 10, 3)); g.join(tb([(19.7, 7.6), (20.8, 7.4), (20.8, 6.0)], GLOW, 24)); g.join(tb([(14.4, 11.0), (15.0, 10.5), (15.2, 8.0)], DARK))      # aros escalonados del arranque
    g.join(band(8.2, 14.6, 11.3, .8, 1.15, 12, 0)); ro = lambda a0, a1, b, r: [(a0 + r, -b), (a1 - r, -b), (a1, -b + r), (a1, b - r), (a1 - r, b), (a0 + r, b), (a0, b - r), (a0, -b + r)]
    for sg in (1, -1):                                                                                                # rieles con su ventana, gancho dorado de la punta y tornillo
        M = side(sg, 7.7); X = V((sg, 0, 0))
        g.join(plate([(13.4, -2.9), (60.6, -2.9), (62.2, -1.4), (62.2, 1.4), (60.6, 2.9), (13.4, 2.9)], 0, 2.6, .4, [ro(24.2, 42.4, 1.15, .6)], DARK, back=True), M); g.join(sweep([V((sg * 10.25, y, z)) for y, z in ro(23.5, 43.1, 1.85, .8)], pbar(.55, .5, .12), X, closed=True, m=SLATE))
        q = catmull([(10.45, 45.6), (10.6, 52), (10.6, 59.6), (10.0, 62.5), (8.2, 63.4), (6.6, 62.6)], 3); g.join(sweep([V((sg * x, y, 0)) for x, y in q], pbar(2.3, 1.35, .35), [X if y < 61 else V((sg * .5, .8, 0)) for x, y in q], m=GOLD))
        for y in (47.4, 58.4): g.join(rivet(V((sg * 11.1, y, 0)), X, .72, .6, 8, STEEL))
        g.join(revolve([(2.4, 10.1), (2.4, 12.1), (2.0, 12.9), (1.2, 13.2), (.01, 13.2)], 10, (0, 17.6, 0), X, m=SLATE))
        for y in (28.0, 31.6, 35.2, 38.8): g.join(rivet(V((sg * 10.2, y, -2.3)), X, .38, .3, 6, SLATE))
    return g


def breech():
    """Del aro grande a la culata: cuerpo, ejes laterales, agarres con cuernos dorados y fondo encendido."""
    g = Geo(); f = cyl(10.5)
    g.join(tb([(9.0, 10.2), (8.0, 10.4), (1.5, 10.7), (-4.6, 10.5), (-5.8, 10.4)], DARK)); g.join(tb([(2.7, 10.4), (2.7, 11.2), (3.0, 11.45), (4.0, 11.45), (4.3, 11.2), (4.3, 10.4)], GOLD))
    for sa in (1, -1):
        for lo in (0, 1): q = [(rad(180 * lo + (1 if not lo else -1) * lerp(24, 66, t)) * sa, lerp(8.0, -5.2, t)) for t in (i / 6 for i in range(7))]; c = [f(*x) for x in q]; g.join(sweep([p for p, n in c], pbar(1.25, 1.5, .3), [n for p, n in c], m=GOLD))
    g.join(band(-11.4, -5.2, 11.8, .85, 1.1, 12, 4)); g.join(tb([(-11.0, 11.1), (-12.0, 11.3), (-15.4, 11.3)], DARK)); g.join(tb([(-14.9, 11.0), (-14.9, 12.1), (-15.3, 12.5), (-16.0, 12.5), (-16.4, 12.1), (-16.4, 11.0)], SLATE))
    # culata: domo con cuatro pares de rejillas largas, corona de roleos y lente
    D = table([(-27.5, 7.6), (-25.6, 9.0), (-23.6, 10.2), (-21.4, 11.1), (-19, 11.65), (-16, 11.75)]); g.join(tb([(y, D(y)) for y in (-16, -17.5, -19, -20.5, -22, -23.5, -25, -26)], DARK))
    def dome(u, y): e = .1; dr = (D(y + e) - D(y - e)) / (2 * e); r = D(y); n = V((sin(u), -dr, cos(u))).normalized(); return V((r * sin(u), y, r * cos(u))), n
    for uc in (0, 90, 180, 270):
        for du in (-10, 10):
            W = [(-17.5, 4.2), (-18.4, 7.2), (-20.9, 7.4), (-23.2, 7.8), (-24.2, 5.0)]; at = lambda d, y: dome(rad(uc + du + d), y)
            g.join(grid([[at(w * k, y)[0] + at(w * k, y)[1] * .22 for k in (-1, -.5, 0, .5, 1)] for y, w in W], m=GLOW)); c = [at(w, y) for y, w in W] + [at(-w, y) for y, w in reversed(W)]
            g.join(sweep([p + n * .1 for p, n in c], pbar(.85, 1.3, .22), [n for p, n in c], closed=True, m=SLATE))
    g.join(tb([(-25.2, 8.9), (-25.2, 10.0), (-25.5, 10.3), (-26.4, 10.3), (-26.8, 9.9), (-26.8, 8.4)], GOLD)); g.join(tb([(-26.5, 9.6), (-28.6, 6.6)], DARK))
    def cone(u, v): t = u / 8.1; r = 8.1 - v * .82; return V((r * sin(t), -27.55 - v * .574, r * cos(t))), V((sin(t) * .574, -.82, cos(t) * .574))
    for k in range(10): sg = 1 if k % 2 else -1; u = 8.1 * 2 * pi * k / 10; g.join(volute(cone, u, 0, 1.3, 1.05, .6 if sg > 0 else pi + .6, sg, .42, .55, [(u - 3.2, sg * 1.0), (u - 2.0, .1)], n=9, m=GOLD, off=0))
    g.join(tb([(-28.2, 6.4), (-28.2, 7.4), (-28.6, 7.8), (-29.4, 7.8), (-29.8, 7.3), (-29.8, 6.1), (-29.2, 5.8)], GOLD)); g.join(tb([(-29.1, 6.1), (-29.5, 5.2), (-29.9, 3.5), (-30.2, .01)], GLOW, 28))
    # tapones con aro encendido, a los lados del agarre trasero
    for sg in (1, -1): d = (sin(rad(37)) * sg, 0, cos(rad(37))); o = (0, -13.2, 0); g.join(revolve([(2.3, 10.6), (2.3, 12.9), (1.9, 13.2)], 8, o, d, m=DARK)); g.join(revolve([(2.0, 13.0), (2.0, 14.2)], 8, o, d, m=GLOW)); g.join(revolve([(1.9, 14.1), (2.5, 14.3), (2.5, 16.0), (1.8, 16.8), (.01, 16.8)], 8, o, d, m=SLATE))
    # agarres: bisagra, brazo y cuerno dorado
    for y, r in ((5.9, 10.7), (-13.2, 11.3)):
        z = r + 2.0; h = (y - 1.3, z + 9.2)
        for x in (1.95, -1.95): g.join(plate(pill((y, z), 1.8, (y, r - .8), 2.3, 6), -.6, .6, .25, m=DARK, back=True), side(1, x))
        g.join(revolve([(.01, -3.1), (1.0, -3.1), (1.2, -2.8), (1.2, 2.8), (1.0, 3.1), (.01, 3.1)], 10, (0, y, z), AX, m=STEEL)); arm = Geo(); arm.join(plate(pill((y, z), 1.5, h, 2.75, 7), 0, 1.25, .35, m=SLATE)); g.join(arm, side(1)); g.join(arm, side(-1))
        for sg in (1, -1): g.join(revolve([(1.65, 1.1), (1.65, 1.65), (1.3, 1.85), (.8, 1.6), (.01, 1.6)], 12, (0, *h), (sg, 0, 0), m=STEEL))
        q = catmull([(h[0] + 1.6, h[1] + 1.0), (h[0] + 4.2, h[1] + 2.5), (h[0] + 7.4, h[1] + 2.5), (h[0] + 10.0, h[1] + .5), (h[0] + 11.2, h[1] - 2.9)], 4); g.join(tube([V((0, a, b)) for a, b in q], 1.75, 8, AX, scale=lambda t: 1.08 - .92 * t ** 1.5, m=GOLD)); p, t = V((0, *q[2])), V((0, q[3][0] - q[1][0], q[3][1] - q[1][1])).normalized(); g.join(revolve([(1.7, -.6), (2.15, -.4), (2.15, .4), (1.7, .6)], 10, p, t, m=BRONZE))
    # ejes: placa dorada, cuello encendido y tambor que gira dentro de la horquilla
    for sg in (1, -1):
        g.join(plate([(x * cos(.2) - y * sin(.2), x * sin(.2) + y * cos(.2)) for x, y in ((-4.3, -3.6), (-3.6, -4.3), (3.6, -4.3), (4.3, -3.6), (4.3, 3.6), (3.6, 4.3), (-3.6, 4.3), (-4.3, 3.6))], -2.6, 1.3, .4, m=GOLD), side(sg, 10.1))
        for a in (45, 135, 225, 315): t = rad(a) + .2; g.join(rivet(V((sg * 11.35, 4.75 * cos(t), 4.75 * sin(t))), (sg, 0, 0), .75, .55, 8))
        X = (sg, 0, 0); r = lambda p, m, n=24: revolve(p, n, (0, 0, 0), X, AZ, m=m)
        g.join(r([(3.8, 11.0), (4.9, 11.3), (4.9, 12.3), (4.5, 12.6)], SLATE)); g.join(r([(4.4, 12.4), (4.4, 13.8)], GLOW)); g.join(r([(4.4, 13.6), (5.1, 13.8), (5.1, 17.8)], DARK)); g.join(r([(5.0, 17.5), (6.1, 17.7), (6.4, 18.1), (6.4, 19.2), (6.0, 19.6), (4.7, 19.6), (4.5, 18.9)], GOLD)); g.join(r([(4.7, 18.9), (.01, 18.9)], GLOW))
        g.join(rune(5, lambda gx, gy, sg=sg: (V((sg * 18.95, sg * gx, gy)), V((sg, 0, 0))), 3.6, 6.4, .95, .6, GOLD))
    return g


# ================================================================================================ horquilla, base y esfera
def cell(sg):
    """Depósito de energía colgado del canto trasero de cada brazo: válvula de bola, tubo encendido y cilindro con aros."""
    g = Geo(); X = V((sg, 0, 0)); T = V((sg * 15.4, -11.8, 30.8)); d = (V((sg * 15.4, -15.2, 10.6)) - T).normalized(); r = lambda p, m, n=16, ax=d: revolve(p, n, T, ax, X if abs(V(ax).dot(X)) < .9 else AY, m=m)
    g.join(r([(.01, -3.3), (1.8, -2.8), (2.9, -1.6), (3.3, 0), (2.9, 1.6), (1.9, 2.7)], DARK)); q = [(3.1, -.75), (3.65, -.75), (3.65, .75), (3.1, .75), (3.1, -.75)]; g.join(r(q, GOLD, 16, d.cross(X))); g.join(r(q, GOLD, 16, X)); g.join(r([(1.5, 3.2), (1.5, 4.2), (1.0, 4.6), (.01, 4.6)], STEEL, 8, X))
    g.join(r([(2.2, 2.5), (2.2, 6.6)], GLOW, 14)); g.join(r([(2.1, 2.7), (2.75, 2.9), (2.75, 3.6), (2.1, 3.8)], SLATE, 14)); g.join(r([(2.1, 5.9), (3.7, 6.1), (4.2, 6.6), (4.2, 18.6), (3.5, 19.5), (.01, 19.5)], DARK, 20))
    for a, b in ((6.6, 8.6), (16.0, 18.2)): g.join(r([(4.1, a), (4.65, a + .2), (4.65, b - .2), (4.1, b)], GOLD, 20))
    g.join(slit(T + d * 12.3 + X * 4.0, X, d, 7.0, 3.5, SLATE, GLOW)); g.join(cbox(Matrix.Translation(T + d * 11.4 + V((0, 5.6, 0))), 5.0, 4.4, 3.4, .5, SLATE)); g.join(revolve([(1.7, 0), (1.7, 5.2)], 12, T + V((0, 2.6, .5)), AY, m=SLATE)); return g

def fork():
    """Plataforma giratoria con foso central (por él pasa la culata), los dos brazos que sujetan el cañón y sus depósitos. Origen: eje de giro, a ras de la base."""
    g = Geo(); z0 = PIVOT
    g.join(tz([(.01, 4.95), (12.5, 4.95), (12.9, 5.3), (12.9, 7.9), (13.3, 8.3), (18.9, 8.3), (19.4, 7.8), (19.4, 6.0), (18.6, 5.6)], DARK)); g.join(tz([(6.2, 4.8), (6.2, 5.2), (8.2, 5.2), (8.2, 4.8)], GLOW, 36)); g.join(tz([(19.2, 6.5), (20.0, 6.7), (20.0, 7.4), (19.2, 7.7)], GOLD))
    for k in range(8): t = 2 * pi * (k + .5) / 8; g.join(cbox(Matrix.Rotation(-t, 4, 'Z') @ Matrix.Translation((0, 10.2, 5.0)), 1.0, 3.4, .7, .2, SLATE))
    ol = [(9.6, 7.8), (9.6, 10.4), (8.2, 12.8), (6.7, 19.5), (7.0, z0 - 8.4)] + arc(0, z0, 8.3, rad(-28), rad(208), 18) + [(-7.0, z0 - 8.4), (-6.7, 19.5), (-8.2, 12.8), (-9.6, 10.4), (-9.6, 7.8)]
    for sg in (1, -1):
        g.join(plate(ol, 0, 3.5, .7, [arc(0, z0, 5.35, 0, 2 * pi, 24)[:-1]], DARK, back=True), side(sg, 13.5)); q = inset2(ol, 1.5); q = q[1:-1]; g.join(sweep([V((sg * 17.0, y, z)) for y, z in q], pbar(1.15, 1.1, .3), (sg, 0, 0), m=GOLD))
        X = (sg, 0, 0); g.join(revolve([(5.4, 16.6), (5.6, 17.6), (7.3, 17.6), (7.7, 16.8)], 28, (0, 0, z0), X, AY, m=BRONZE)); g.join(diamond(7.2, 11.6, 1.5, GOLD, GLOW), wall_basis(V((sg * 16.9, 0, 18.8)), X)); g.join(cell(sg))
        for y in (7.4, -7.4): g.join(cbox(Matrix.Translation((sg * 15.3, y * 1.15, 8.7)), 6.4, 4.2, 1.6, .45, SLATE)); g.join(rivet(V((sg * 17.2, y * 1.15, 9.5)), AZ, .75, .6)); g.join(rivet(V((sg * 13.6, y * 1.15, 9.5)), AZ, .75, .6))
    for c in (0, 180):                                                                                              # pernos de la plataforma, entre los brazos
        for d in (-30, -10, 10, 30): t = rad(c + d); g.join(rivet(V((16.2 * sin(t), 16.2 * cos(t), 8.3)), AZ, .8, .6))
    return g

def base():
    """Zócalo fijo, con faldón para hundirlo en la cubierta o en el casco."""
    g = Geo(); g.join(tz([(21.2, -8), (21.2, 3.2), (20.6, 3.8), (20.6, 4.7), (20.0, 5.2), (12.6, 5.2), (12.2, 4.8), (12.2, 2.6)], SLATE)); g.join(tz([(12.4, 2.7), (6.0, 2.7), (5.4, 3.3), (.01, 3.3)], DARK, 36)); g.join(tz([(21.0, 1.0), (21.9, 1.3), (21.9, 2.3), (21.0, 2.6)], GOLD))
    for k in range(12): t = 2 * pi * (k + .5) / 12; g.join(cbox(Matrix.Rotation(-t, 4, 'Z') @ Matrix.Translation((0, 20.5, 3.2)), 2.6, 1.6, 2.2, .35, BRONZE if k % 3 else GLOW))
    return g

def ball():
    """La esfera rayada de la quilla con el cañón dentro: gira entera. z local = eje de las rayas, hacia abajo."""
    g = Geo(); r = R_BALL; dk = lambda z: 1 if (z > 26 or 5 < z < 12.6 or -14.6 < z < -11.4) else 0; zs = sorted(set([r * sin(rad(t)) for t in range(-90, 91, 6)] + [z + d for z in (26, 12.6, 5, -11.4, -14.6) for d in (-.3, .3)]))
    prof = [(max(.01, sqrt(max(0, r * r - z * z)) - ((1.3 if z < 26 else .7) if dk(z) else 0)), z) for z in zs]; g.join(revolve(prof, 56, (0, 0, 0), AZ, AY, m=lambda i: DARK if dk((prof[i][1] + prof[i + 1][1]) / 2) else STEEL))
    b = barrel(); b.map(lambda v: V((v.x, v.y + BALL_OUT, v.z))); g.join(b)
    g.join(tb([(32.0, 20.6), (35.0, 20.2), (36.4, 19.2), (37.4, 16.4), (37.6, 12.0)], DARK, 40)); g.join(tb([(31.6, 21.2), (33.4, 21.6), (34.4, 21.0), (34.4, 19.8)], GOLD, 40)); g.join(tb([(37.2, 15.4), (38.4, 15.0), (38.6, 13.8), (38.0, 12.0)], GOLD, 36))
    for k in range(12): t = 2 * pi * (k + .5) / 12; g.join(rivet(V((17.8 * sin(t), 36.9, 17.8 * cos(t))), (sin(t) * .35, .94, cos(t) * .35), .85, .7, 8, BRONZE))
    for sg in (1, -1):                                                                                                 # ejes a los lados y rejillas entre el collar y los ejes
        X = (sg, 0, 0); h = lambda p, m, n=28: revolve(p, n, (0, 0, 0), X, AZ, m=m); g.join(h([(9.4, 36.4), (9.4, 38.2), (8.6, 39.2), (6.6, 39.2), (6.3, 38.5)], GOLD)); g.join(h([(6.5, 38.5), (.01, 38.5)], GLOW)); g.join(rune(5, lambda gx, gy, sg=sg: (V((sg * 38.55, sg * gx, gy)), V((sg, 0, 0))), 4.8, 8.6, 1.2, .7, GOLD))
        for dz in (-3.4, 3.4): n = V((sg * sin(rad(52)), cos(rad(52)), dz / r)).normalized(); g.join(slit(n * (r - .3), n, V((sg * cos(rad(52)), -sin(rad(52)), 0)), 11.0, 3.2, SLATE, GLOW))
    g.join(tb([(-35.6, 13.8), (-37.6, 13.2), (-38.8, 11.6), (-38.6, 9.6), (-37.2, 9.2)], GOLD, 36)); g.join(tb([(-37.6, 9.6), (-38.4, 7), (-38.9, 4), (-39.1, .01)], GLOW, 28)); return g

def ball_ring():
    """Aro fijo que ciñe la esfera donde sale de la quilla."""
    g = tz([(33.6, -28), (38.6, -26), (39.6, -23.6), (39.6, -19.6), (38.6, -17.6), (36.2, -16.4), (35.2, -16.8), (34.0, -19)], GOLD, 56); g.join(tz([(39.4, -22.8), (40.4, -22.4), (40.4, -20.8), (39.4, -20.4)], SLATE, 56))
    for k in range(20): t = 2 * pi * (k + .5) / 20; g.join(rivet(V((37.6 * sin(t), 37.6 * cos(t), -17.0)), (sin(t) * .5, cos(t) * .5, .75), .95, .8, 8))
    return g


# ================================================================================================ balcones de los costados
BALC = ['red', 'gold', 'slate', 'deck', 'white', 'bronze', 'ember']
R_BALC = 25.5

def balcony(a0, s0, hf, hb):
    """Balcón artillero de estribor: piso en D alrededor de (a0, s0) a la altura hf, pretil bajo, faja con rombos y concha con costillas que muere en el casco a la altura hb."""
    g = Geo(); N = 28; TH = [lerp(-pi / 2, pi / 2, i / N) for i in range(N + 1)]
    def ring_(r, sc, h): return [P(a0 - r, min(sc - .5, hull_s(a0 - r, h) - 6), h)] + [P(a0 + r * sin(t), sc + r * cos(t), h) for t in TH] + [P(a0 + r, min(sc - .5, hull_s(a0 + r, h) - 6), h)]
    top = ring_(R_BALC, s0, hf); g.join(cap(top, 3)); up = list(reversed(top))
    g.join(sweep(up, [(-2.6, -1), (.4, -1), (.4, 3.6), (.9, 4.0), (.9, 5.2), (.2, 5.8), (-2.4, 5.8), (-3.1, 5.2), (-3.1, 4.0), (-2.6, 3.6)], m=2)); g.join(sweep([p + V((0, 0, -2.2)) for p in up], pmould(3.4, 5.0, -1.2), m=1))
    g.join(grid([ring_(R_BALC, s0, hf - 4.4), ring_(R_BALC, s0, hf - 11)], m=4)); g.join(sweep([p + V((0, 0, -11.6)) for p in up], pmould(2.0, 3.2, -1.0), m=1))
    h1 = hf - 12.0; e0, e1 = s0 + R_BALC - .8, hull_s(a0, hb) + 5.0; F = [rad(90 * k / 10) for k in range(11)]
    def shell(f): r = lerp(6.5, R_BALC - .8, cos(f) ** .8 if f < rad(89.9) else 0); h = lerp(h1, hb, sin(f)); return r, lerp(e1, e0, cos(f)) - r, h
    g.join(grid([ring_(*shell(f)) for f in F], m=0)); r, sc, h = shell(F[-1]); g.join(cap(ring_(r, sc, h), 0, flip=True))
    for t in (-68, -34, 0, 34, 68):
        q = [shell(f) for f in F]; pt = [P(a0 + r * sin(rad(t)), sc + r * cos(rad(t)), h) for r, sc, h in q]; c = P(a0, s0 - 30, hf); tg = [(pt[min(i + 1, 10)] - pt[max(i - 1, 0)]).normalized() for i in range(11)]
        g.join(sweep(pt, pbar(2.6, 2.6, .6), [((p - c) - x * (p - c).dot(x)).normalized() for p, x in zip(pt, tg)], m=1, scale=lambda k: 1 - .35 * k))
        p, n = P(a0 + R_BALC * sin(rad(t)), s0 + R_BALC * cos(rad(t)), hf - 7.4), V((cos(rad(t)), sin(rad(t)), 0)); g.join(diamond(7.4, 14.5, 2.6, 1, 6), wall_basis(p + n * -.2, n))
    p = P(a0, sc + 1.5, hb + 1.5); g.join(revolve([(8.4, .5), (8.8, -.6), (8.4, -1.8), (6.0, -2.6), (4.4, -4.4), (5.2, -6.6), (4.4, -9.0), (2.4, -10.6), (1.6, -12), (2.2, -13.2), (1.2, -15), (.01, -18)], 20, p, AZ, m=1)); return g


# ================================================================================================ montaje
def mesh_of(name, geo, sharp=34):
    ob = emit(name, geo, GUN, 'Turrets', sharp=sharp, xf=SC); me = ob.data; bpy.data.objects.remove(ob); used = sorted({p.material_index for p in me.polygons}); idx = {k: i for i, k in enumerate(used)}
    mats = [me.materials[k] for k in used]; pm = [idx[p.material_index] for p in me.polygons]; me.materials.clear(); [me.materials.append(x) for x in mats]; me.polygons.foreach_set('material_index', pm); me.update(); me.name = name; return me

UP, DOWN, BOW, ABEAM = V((0, 0, 1)), V((0, 0, -1)), V((0, 1, 0)), V((1, 0, 0))
H_SIDE, H_BOW = -152.4, -127.4                             # piso de los balcones: su moldura sigue la del casco
BALCONIES = {'Aft': (1083.5, 174.8, H_SIDE, -186, (-35, 75)), 'Mid': (1349.5, 118.6, H_SIDE, -182, (-75, 75)), 'Bow': (1645.2, 109.4, H_BOW, -158, (-75, 75))}   # a, s, h del piso, h donde muere, topes de giro. s: la culata libra el casco al girar
# nombre · sitio (a, s, h) · eje de giro · hacia dónde mira a cero · topes de giro (None: sin tope) · topes de elevación · reposo. Con s > 0 hay pareja a babor
SPOTS = [('Turret_Deck_Center', (1030, 0, H_MID), UP, BOW, None, (-5, 85), (0, 14)), ('Turret_Deck', (829, 116, H_UP), UP, BOW, None, (-5, 85), (-38, 16)),
         ('Turret_Keel_Bow', (1714, 0, -188), DOWN, BOW, None, (0, 85), (0, 14)), ('Turret_Keel_Mid', (1466, 0, -200.5), DOWN, BOW, None, (-5, 85), (0, 14)), ('Turret_Keel_Aft', (798, 0, -177), DOWN, BOW, None, (-5, 85), (180, 14)),
         ('Turret_Keel_Sphere', (1153.5, 0, -220.5), DOWN, BOW, (-100, 100), (0, 85), (0, 16))] + [('Turret_Side_' + k, (a, s, h), UP, ABEAM, yaw, (-15, 80), (22, 6)) for k, (a, s, h, hb, yaw) in BALCONIES.items()]
RIG = {}                                                   # nombre -> (matriz de la base en px, altura del eje, topes)


def place(name, me, at, up, fwd, yaw, pitch, rest, target):
    """Cuelga las piezas de un cañón. at: P(...) en px de lámina; me: mallas de base, plataforma (o None) y cañón."""
    col = collection('Turrets'); y = V(fwd).normalized(); z = V(up); z = (z - y * z.dot(y)).normalized(); x = y.cross(z); R = Matrix((x, y, z)).transposed().to_4x4(); M = R.copy(); M.translation = TO_WORLD @ V(at); out = []; is_ball = me[1] is None; zp = 0.0 if is_ball else PIVOT; tip = TIP + (BALL_OUT if is_ball else 0)
    for suf, m, par, loc, rot in (('', me[0], None, None, None), ('_Yaw', me[1], 0, (0, 0, 0), (0, 0, rad(rest[0]))), ('_Pitch', me[2], 1, (0, 0, zp * S), (rad(rest[1]), 0, 0)), ('_Muzzle', None, 2, (0, tip * S, 0), (0, 0, 0))):
        o = bpy.data.objects.new(name + suf, m); col.objects.link(o)
        if par is None: o.matrix_world = M
        else: o.parent = out[par]; o.location = loc; o.rotation_euler = rot
        if m is None: o.empty_display_type = 'SINGLE_ARROW' if suf == '_Muzzle' else 'PLAIN_AXES'; o.empty_display_size = 6
        o.lock_scale = (True,) * 3; o.lock_location = (par is not None,) * 3; out.append(o)
    b, w, p, z_ = out; w.lock_rotation = (True, True, False); p.lock_rotation = (False, True, True); z_.lock_rotation = (True,) * 3
    for o, ax, lock, lim in ((w, 'z', 'LOCK_Z', yaw), (p, 'x', 'LOCK_X', pitch)):
        c = o.constraints.new('LOCKED_TRACK'); c.name = 'Aim'; c.target = target; c.track_axis = 'TRACK_Y'; c.lock_axis = lock; d = c.driver_add('influence').driver; d.type = 'AVERAGE'; v = d.variables.new(); v.targets[0].id = target; v.targets[0].data_path = '["aim"]'
        if lim: c = o.constraints.new('LIMIT_ROTATION'); c.name = 'Limits'; c.owner_space = 'LOCAL'; c.use_transform_limit = True; setattr(c, 'use_limit_' + ax, True); setattr(c, 'min_' + ax, rad(lim[0])); setattr(c, 'max_' + ax, rad(lim[1]))
    for k, v in (('yaw_min', yaw[0] if yaw else -180), ('yaw_max', yaw[1] if yaw else 180), ('pitch_min', pitch[0]), ('pitch_max', pitch[1])): b[k] = float(v)
    R.translation = V(at) - V((0, A0, H0)); RIG[name] = (R, zp, yaw, pitch); return out


def build():
    if ONLY is not None and 'Turrets' not in ONLY: return
    g = Geo()
    for a, s, h, hb, yaw in BALCONIES.values(): g.join(balcony(a, s, h, hb))
    emit('Turret_Balconies', g, BALC, 'Turrets', mirror=True); gun = barrel(); gun.join(breech()); me = (mesh_of('Turret_Base', base()), mesh_of('Turret_Fork', fork()), mesh_of('Turret_Gun', gun)); bl = (mesh_of('Turret_Ball_Ring', ball_ring()), None, mesh_of('Turret_Ball', ball()))
    t = bpy.data.objects.new('Turrets_Target', None); collection('Turrets').objects.link(t); t.empty_display_type = 'SPHERE'; t.empty_display_size = 12; t.location = TO_WORLD @ P(1420, 560, 60); t['aim'] = 0.0; t.id_properties_ui('aim').update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0, description='A 1, todos los cañones apuntan a este objeto')
    for n, (a, s, h), up, fwd, yaw, pitch, rest in SPOTS:
        for sg in ((1, -1) if s else (1,)):
            nm = n + ('' if not s else '_Starboard' if sg > 0 else '_Port'); f = V((fwd.x * sg, fwd.y, fwd.z)); yw = yaw if sg > 0 or not yaw else (-yaw[1], -yaw[0]); place(nm, bl if n.endswith('Sphere') else me, P(a, s * sg, h), up, f, yw, pitch, (rest[0] * sg, rest[1]), t)
