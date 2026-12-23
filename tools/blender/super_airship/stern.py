"""Popa: blindaje blanco y dorado de las aletas, brazo en C con el soporte de la vela lateral, orbes, emblema del ala, góndolas, motores con
su llama, turbinas del espejo y ventanas de popa."""
from lines import *
from hull import window, diamond, stern_a, stern_plane, gothic
from castle import volute, feather, horn, scrolls, on_surface
from decks import path3

HUB = (530.0, 217.0, 8.0)                                   # cubo de la vela lateral
FWD = (0, 1, 0)


# ------------------------------------------------------------------------------------------------ superficies de apoyo
def side(a, h, smooth=False):
    """Piel exterior del costado de popa (estribor) y su normal; smooth: puente suave entre la traca blanca y la madera roja."""
    def s(a, h):
        if smooth: return lerp(W_RED(a) + 1.5, W_DECK(a) + 4.5, sstep(-33, -10, h)) if h > -33 else hull_s(a, h) + 1.5
        return W_DECK(a) + 3.0 * (1 - clamp((h - H_RED) / (sheer(a) - 8 - H_RED))) if h > H_RED else hull_s(a, h)
    p = P(a, s(a, h), h); u = P(a + 3, s(a + 3, h), h) - P(a - 3, s(a - 3, h), h); v = P(a, s(a, h + 1.5), h + 1.5) - P(a, s(a, h - 1.5), h - 1.5); n = u.cross(v).normalized(); return p, (n if n.x > 0 else -n)

def px(x, y):
    """De la lámina de perfil (px) a la piel del costado."""
    a, h = x + 14.6, 620 - y + 5.7; return side(a, h)

def pxs(x, y): a, h = x + 16.2, 620 - y + 6.2; return side(a, h, True)

def draped(outline, fn, z0, z1, bev, m=0, holes=()):
    """Placa de contorno 2D que se adapta a una superficie fn(x, y) -> (punto, normal)."""
    g = plate(outline, z0, z1, bev, holes, m); out = []
    for v in g.v: p, n = fn(v.x, v.y); out.append(p + n * v.z)
    g.v = out; g.f = [tuple(reversed(f)) for f in g.f]; return g


# ------------------------------------------------------------------------------------------------ motores
def flame(c, r, L, axis=(0, -1, 0), n=20, k=14):
    """Llama: huso con UV (u = 0 en la tobera, 1 en la cola)."""
    prof = [(r * (.86 + .22 * sin(pi * min(1, t * 3.2))) * (1 - t) ** .62 + .02, L * t) for t in [i / k for i in range(k + 1)]]; g = revolve(prof, n, c, axis); uv = [(i / k, j / n) for i in range(k + 1) for j in range(n)]; return g, uv

def pod(c, r, x0, x1, nose, seams=(), n=40, m=0, m_ring=1, ogive=1.75):
    """Góndola de motor: cuerpo cilíndrico de x0 a x1 (a lo largo de proa) y morro ojival hasta x1 + nose, con juntas y aros."""
    q = [(r * .90, x0), (r * .97, x0 + r * .12), (r, x0 + r * .5)]
    for s in seams: q += [(r, s - 1.1), (r - 1.1, s - .7), (r - 1.1, s + .7), (r, s + 1.1)]
    q.append((r, x1)); q += [(r * (1 - (i / 12) ** ogive), x1 + nose * i / 12) for i in range(1, 12)] + [(.01, x1 + nose)]
    return revolve(sorted(q, key=lambda v: v[1]), n, P(0, c[0], c[1]), FWD, (1, 0, 0), m=m)

def nozzle(c, r, x, L, petals=18, m=0, m_in=1, m_glow=2):
    """Tobera: anillo grueso, pétalos y fondo encendido. Mira hacia popa desde x."""
    o = P(x, c[0], c[1]); ax = (0, -1, 0); g = revolve([(r * .92, -2), (r * 1.06, 0), (r * 1.10, L * .12), (r * 1.10, L * .30), (r * 1.03, L * .36), (r * 1.03, L * .46), (r * 1.08, L * .50), (r * 1.08, L * .60), (r * .99, L * .66), (r * .86, L), (r * .80, L), (r * .74, L * .72), (r * .66, L * .30)], 40, o, ax, (1, 0, 0), m=m)
    for i in range(petals):
        a = 2 * pi * i / petals; d = V((cos(a), 0, sin(a))); q = [o + d * (r * k) + V((0, -L * t, 0)) for k, t in ((1.05, .62), (1.0, .8), (.90, 1.04))]; g.join(sweep(q, pbar(2 * pi * r / petals * .62, 2.6, .7), d, m=m))
    g.join(revolve([(.01, L * .04), (r * .70, L * .04), (r * .70, L * .30), (r * .62, L * .34), (r * .56, L * .24), (r * .30, L * .20), (.01, L * .34)], 32, o, ax, (1, 0, 0), m=m_glow)); g.join(revolve([(r * .30, L * .2), (r * .26, L * .46), (r * .10, L * .66), (.01, L * .72)], 16, o, ax, (1, 0, 0), m=m_in)); return g

def slit(o, n, along, L, w, m_rim=0, m_glow=1):
    """Ranura luminosa con bisel. o: centro; n: normal; along: dirección del largo."""
    M = basis(o, n, along); k = 8; out = [(L / 2 - w / 2 + w / 2 * cos(t), w / 2 * sin(t)) for t in [-pi / 2 + pi * i / k for i in range(k + 1)]] + [(-L / 2 + w / 2 + w / 2 * cos(t), w / 2 * sin(t)) for t in [pi / 2 + pi * i / k for i in range(k + 1)]]
    g = Geo(); g.join(sweep([V((x, y, .2)) for x, y in out], prect(-.9, 1.5, -1.2, 1.9, .6), V((0, 0, 1)), closed=True, m=m_rim)); g.join(plate(out, -1, .9, .3, m=m_glow)); r = Geo(); r.join(g, M); return r


# ------------------------------------------------------------------------------------------------ construcción
def armour():
    # paño blanco con marco dorado bajo la brazola
    g = Geo(); o = [(424, 536), (503, 536), (513, 545), (524, 561), (536, 579), (528, 584), (512, 583), (492, 580), (470, 568), (446, 566), (437, 556)]; g.join(draped([(x, -y) for x, y in o], lambda x, y: px(x, -y), .5, 5.0, 1.2, 0)); emit('Stern_Armour_Panel', g, 'white', 'Stern', mirror=True)
    g = Geo(); f = lambda x, y: px(x, y); e = [(418, 534), (436, 534), (470, 534.4), (501, 534.6), (510, 541), (520, 553), (530, 569), (538, 582)]
    for d, w, z in ((0, 2.4, 6.4), (6.4, 1.5, 5.0)): q, u = on_surface(f, [(x - d * .55 * sstep(495, 515, x), y + d * (1 - .45 * sstep(495, 515, x))) for x, y in catmull(e, 5)], 1.0); g.join(sweep(q, pbar(w * 2, z * 1.5, 1.0), u))
    for q in ([(456, 548), (466, 545), (474, 543), (482, 546), (486, 554)], [(486, 554), (488, 547), (497, 550), (504, 557), (510, 565)], [(510, 565), (513, 557), (520, 565), (528, 576)], [(484, 543), (492, 545), (500, 548), (508, 552)]): c, u = on_surface(f, catmull(q, 5), 4.4); g.join(blade(c, u, lambda t: 1.9 * taper(.3, .3, .5, .2)(t), 3.0, 'round'))
    p, n = f(497, 544.5); g.join(diamond(8, 8, 4.4, 0, 0, .5), wall_basis(p + n * 4.6, n))
    g.join(volute(f, 530, 585, 8.4, 1.4, 0, -1, 2.6, 5.0, [(548, 593), (541, 596)], off=3)); g.join(volute(f, 555, 593, 6.0, 1.3, pi, 1, 2.2, 4.6, [(541, 586), (546, 584)], off=3))
    q, u = on_surface(f, catmull([(538, 580), (545, 590), (553, 585), (564, 581), (576, 582), (587, 588), (593, 598), (594, 608)], 6), 3.0); g.join(blade(q, u, lambda t: 3.6 * taper(.1, .3, .6, .25)(t), 6.4, 'round'))
    q, u = on_surface(f, catmull([(532, 590), (522, 588), (514, 583), (513, 576), (519, 573.6), (522, 577)], 5), 3.0); g.join(blade(q, u, lambda t: 2.6 * (1 - .5 * t), 4.4, 'round')); emit('Stern_Armour_Gold', g, 'gold', 'Stern', mirror=True)
    # lámpara redonda de la voluta: aro, corola y bola encendida
    p, n = side(596, 18); n = (n + V((0, .25, .35))).normalized(); M = basis(p + n * 4, n, (0, 1, 0)); g = Geo(); g.join(revolve([(9, -8), (13.6, -6), (15.4, -1), (15.4, 3), (13.8, 5.4), (11.4, 5.4), (10.4, 3), (9.6, 0)], 36, m=0), M)
    for i in range(18): t = 2 * pi * i / 18; g.join(revolve([(1.7, -.4), (1.5, 1.0), (.8, 1.8), (.01, 2.0)], 8, M @ V((12.6 * cos(t), 12.6 * sin(t), 5.2)), M.to_3x3() @ V((0, 0, 1)), m=0))
    for q in ([(585, 617), (581, 625), (584, 632)], [(590, 612), (597, 618), (599, 625)], [(577, 616), (571, 619), (566, 618)]): c, u = on_surface(f, catmull(q, 4), 2); g.join(blade(c, u, lambda t: 3.2 * (1 - .85 * t), 4.0, 'round', m=0))
    g.join(revolve([(9.8, 1), (6.4, 2), (5.6, 3.6)], 28, m=2), M); g.join(revolve([(6.6 * cos(t), 2.4 + 6.0 * sin(t)) for t in [pi / 2 * i / 7 for i in range(8)]], 20, m=1), M); emit('Stern_Volute_Lamp', g, ['gold', 'lamp', 'ember'], 'Stern', mirror=True)

def claw():
    """Brazo blanco en C que abraza el soporte de la vela lateral, con su hueco oscuro."""
    c = [(446, 577), (462, 580), (477, 586), (491, 593), (515, 594.5), (539, 598), (556, 608), (563.5, 625), (557, 642), (539, 650.5), (518, 649), (502, 646), (485, 651), (466, 660), (446, 668)]; w = table([(0, 12.4), (.14, 12.6), (.28, 10.6), (.40, 7.6), (.50, 7.8), (.62, 8.8), (.72, 7.6), (.80, 7.4), (.90, 7.4), (1, 5.8)])
    q, u = on_surface(px, catmull(c, 6), .2); g = blade(q, u, w, lambda t: 9.6 + 2.4 * sin(pi * t), 'round'); emit('Stern_Claw_Arm', g, 'white', 'Stern', mirror=True, sharp=50)
    g = Geo()
    for t0 in (.30, .66): i = int(t0 * (len(q) - 1)); d = (q[i + 1] - q[i - 1]).normalized(); g.join(blade([q[i] - d * 1.4, q[i] + d * 1.4], u[i], w(t0) + .8, 12.4 + .6, 'round'))
    for k in (0, -1): d = (q[1] - q[0]).normalized() if k == 0 else (q[-1] - q[-2]).normalized(); g.join(blade([q[k] - d * 5, q[k] - d * 3, q[k] + d * 3, q[k] + d * 5], u[k], lambda t, k=k: w(0 if k == 0 else 1) * (1.12 + .12 * sin(pi * t)), lambda t: 12.4 + 2 * sin(pi * t), 'round'))
    emit('Stern_Claw_Rings', g, 'gold', 'Stern', mirror=True)
    hole = catmull([(470, 596), (487, 604), (515, 604.6), (540, 606), (552, 615), (554, 629), (547, 641), (528, 643), (508, 638), (492, 642), (474, 650)], 4); g = draped([(x, -y) for x, y in hole], lambda x, y: px(x, -y), .3, 2.2, .5); emit('Stern_Claw_Socket', g, 'dark', 'Stern', mirror=True)
    q, u = on_surface(px, catmull([(504, 658), (528, 661), (552, 658), (571, 646), (583, 630)], 5), .2); emit('Stern_Claw_Lip', blade(q, u, lambda t: 2.6 * taper(.2, .3, .3, .2)(t), 4.0, 'round'), 'white', 'Stern', mirror=True)
    # soporte: puntal blanco con aros, segundo puntal, cubo y cabos
    g = Geo(); a0, _ = side(562, -8); hub = P(*HUB); d = (hub - a0).normalized(); L = (hub - a0).length; g.join(revolve([(9.6, -6), (9.6, 4), (8.4, 5), (8.4, 16), (9.4, 17), (9.4, 20), (8.0, 21), (8.0, L * .58), (9.2, L * .60), (9.2, L * .66), (6.4, L * .70), (6.0, L)], 20, a0, d, m=0))
    for k in range(6): t = 2 * pi * k / 6; b = basis(a0, d); g.join(sweep([b @ V((8.4 * cos(t), 8.4 * sin(t), z)) for z in (21, L * .57)], pbar(1.4, 1.6, .4), b.to_3x3() @ V((cos(t), sin(t), 0)), m=0))
    for off in (3.2, -3.2): b0, n0 = side(592, 4 + off); g.join(tube([b0, b0.lerp(hub, .5) + V((0, 0, 2)), hub + V((0, 0, off))], 2.2, 8, m=0))
    b0, n0 = side(541, 20); g.join(tube([b0, hub + V((0, 6, 4))], 4.4, 10, m=1)); g.join(revolve([(.01, -11), (6, -10), (9.4, -6), (10.4, 0), (9.4, 6), (6, 10), (.01, 11)], 20, hub, (0, 0, 1), m=2)); g.join(revolve([(11.4, -2.6), (12.4, -1.4), (12.4, 1.4), (11.4, 2.6), (9, 2.6), (9, -2.6)], 24, hub, (0, 0, 1), m=2)); emit('Stern_Sail_Strut', g, ['white', 'dark', 'bronze'], 'Stern', mirror=True)
    g = Geo()                                                                # cabos enrollados
    def coil(p0, p1, r, turns, th=1.5):
        ax = (p1 - p0).normalized(); B = basis(p0, ax); L = (p1 - p0).length; n = int(turns * 12); return tube([B @ V((r * cos(2 * pi * turns * i / n), r * sin(2 * pi * turns * i / n), L * i / n)) for i in range(n + 1)], th, 6, up=ax)
    c1 = b0.lerp(hub, .30); c2 = b0.lerp(hub, .86); g.join(coil(c1, c2, 5.8, 7, 1.7)); g.join(coil(a0.lerp(hub, .74), a0.lerp(hub, .90), 7.2, 4, 1.7))
    for q in ([side(505, 14)[0] + V((3, 0, 0)), P(516, 188, 10), hub + V((2, -4, 8))], [side(497, 6)[0] + V((3, 0, 0)), P(512, 186, -3), hub + V((0, -8, 0))], [hub + V((4, 2, 9)), P(541, 200, 20), side(556, 14)[0] + V((3, 0, 0))]): g.join(tube(catmull(q, 6), 1.5, 6))
    emit('Stern_Ropes', g, 'bronze', 'Stern', mirror=True)

def ico(sub):
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0); bm.verts.ensure_lookup_table(); g = Geo(); g.add([v.co.copy() for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces]); bm.free(); return g

def orbs():
    p, n = side(471, 11); n = (n * V((1, .25, 1))).normalized(); M = basis(p + n * 1.0, n, (0, 1, 0)); g = Geo(); g.join(revolve([(20, -3), (29, -2), (30, 3), (30, 9), (28.4, 11), (25, 11), (24, 9), (23, 7)], 48, m=0), M)
    for i in range(16): t = 2 * pi * i / 16; g.join(cbox(M @ Matrix.Rotation(t, 4, 'Z') @ Matrix.Translation((27.4, 0, 8)), 7.4, 2.6, 7.6, .8, 1))
    g.join(revolve([(24.4, 9.4), (23.4, 12), (22, 12.4), (21.4, 10)], 48, m=1), M); emit('Stern_Orb_Ring', g, ['dark', 'gold'], 'Stern', mirror=True)
    g = Geo(); g.join(ico(2), M @ Matrix.Translation((0, 0, 8)) @ Matrix.Diagonal((21.8, 21.8, 14, 1)))          # bola facetada como un panal encendido
    emit('Stern_Orb_Glow', g, 'energy', 'Stern', mirror=True, sharp=8)
    g = Geo()                                                                # pico dorado de la esquina del alcázar
    q = [P(458, 153, 52), P(440, 152, 76), P(420, 148, 94), P(402, 142, 110)]; g.join(horn(q, (1, -.2, .2), 12, 7, 6, 'roof', .9, .95, m=0)); q2 = [p + V((2.2, 0, 1)) for p in q]; g.join(horn(q2, (1, -.2, .2), 6, 8.4, 6, 'roof', .9, .95, m=1)); emit('Stern_Corner_Beak', g, ['gold', 'ledge'], 'Stern', mirror=True)

def emblem():
    """Ala dorada del costado, por capas: plumas largas hacia popa, plumas cortas, la gran voluta y su cresta con pico."""
    g = Geo(); f = lambda x, y: pxs(x, -y)
    def lay(o, z0, z1, bev=1.5, smooth=False, step=8.0):
        o = catmull(o, 4, True) if smooth else o; q = []
        for i in range(len(o)): a, b = o[i], o[(i + 1) % len(o)]; n = max(1, int(sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) / step)); q += [(lerp(a[0], b[0], k / n), lerp(a[1], b[1], k / n)) for k in range(n)]
        g.join(draped([(x, -y) for x, y in q], f, z0, z1, bev))
    def line(pts, z, w=1.2, th=1.6, per=5): q, u = on_surface(pxs, catmull(pts, per) if per > 1 else pts, z); g.join(sweep(q, pbar(w, th, .3), u))
    lay([(668, 640), (712, 640), (712, 672), (690, 672), (664, 652)], -1, 3.0)
    lay([(563, 653.5), (612, 655.6), (662, 656.4), (690, 660), (690, 669), (664, 665.4), (575, 665)], -1, 3.6); lay([(656, 686.5), (676, 690), (700, 691), (716, 702.4), (690, 701.6), (669, 700), (661, 694.4)], -1, 3.6)
    lay([(578.5, 643.5), (620, 645.6), (661, 647), (671, 656), (700, 658), (700, 665), (668, 664), (656, 656.6), (589, 655)], -1, 5.2); lay([(653.5, 673.5), (670, 677.4), (700, 681), (700, 692), (678, 690.4), (664, 682.6)], -1, 5.2)
    lay([(594, 634), (636, 635.4), (672, 636), (690, 645), (704, 656), (700, 662), (672, 656.4), (662, 647), (603, 644.6)], -1, 6.8); lay([(656, 665.5), (668, 667.4), (698, 669), (698, 681), (680, 680), (664, 675.4)], -1, 6.8)
    lay([(667, 631), (694, 631.6), (721, 631.6), (741, 643), (724, 661), (712, 666), (700, 662), (708, 650), (706, 644.4), (682, 643.4)], -1, 8.6, 1.8)
    out = catmull([(711, 645), (701.5, 656), (695.4, 668), (694, 682), (698.6, 693.4), (708, 700.4), (724, 703), (740, 701.4), (750.4, 695), (757, 685), (757.4, 675), (751, 667), (741, 665)], 4); inn = catmull([(737, 670), (743.6, 678), (743.4, 688), (736, 695.8), (725.4, 697.6), (715.6, 693), (711, 684), (711.4, 673.6), (717, 664), (724, 656.6)], 4)
    g.join(draped([(x, -y) for x, y in out + inn], f, -1, 10.4, 1.9)); line(out[2:-3], 9.8, 1.3, 2.2, 1); line(inn[2:-2], 9.8, 1.3, 2.2, 1)
    lay([(750, 671), (771, 678), (760, 681.4), (748, 684)], -1, 6.4, 1.6); lay([(750, 681), (763.4, 687), (756, 692), (744, 694)], -1, 5.0, 1.6)
    q, u = on_surface(pxs, catmull([(720.6, 682), (722.6, 675), (728, 668.4), (737, 664.6), (752, 664), (768, 663.8), (784, 666.4)], 6), 1.0); g.join(blade(q, u, lambda t: 5.4 * taper(.30, .45, .06, .03)(t), lambda t: 13.4 - 6.4 * t, 'roof'))
    for x, y, r, an in ((711, 657.6, 8.4, 30), (705.4, 666.6, 8.4, 18), (702, 676, 8, 6), (702.4, 685.6, 7.4, -12), (708, 693.4, 7, -40)):
        p, n = pxs(x, y); M = wall_basis(p + n * 9.8, n) @ Matrix.Rotation(rad(-an), 4, 'Z'); tr = [(-r * .30, -r * .42), (r * .30, -r * .42), (0, r * .46)]; g.join(sweep([M @ V((x_, y_, .5)) for x_, y_ in tr], pbar(1.0, 1.9, .3), M.to_3x3() @ V((0, 0, 1)), closed=True))
    for o in ([(746, 672), (750, 678), (748.6, 687), (742, 694)], [(750.4, 671.6), (754, 679), (752, 689), (745, 697)]): line(o, 10.0, 1.1, 1.8)
    for y, x0, x1, z in ((649.6, 586, 654, 5.0), (660.6, 572, 656, 3.4), (639.6, 602, 664, 6.6)): line([(lerp(x0, x1, i / 7), y) for i in range(8)], z, 1.1, 1.4, 1)
    emit('Stern_Wing_Emblem', g, 'gold', 'Stern', mirror=True)

def vent():
    """Rejilla oscura con escamas en la madera roja."""
    f = lambda x, y: side(x + 16, -y + 6); up_ = table([(438, 71), (520, 77), (600, 82), (637, 84)]); lo = table([(438, 90), (520, 95), (600, 98), (637, 98)]); xs = frange(446, 625, 12.8); o = [(x, -up_(x)) for x in xs] + [(634, -86.5), (637.5, -91), (634, -95.5)] + [(x, -lo(x)) for x in reversed(xs)]; g = Geo(); g.join(draped([(x, y) for x, y in o], lambda x, y: f(x, -y), -1, 1.8, .7, 0))
    q, u = on_surface(lambda x, y: f(x, -y), o, .6); g.join(sweep(q, pbar(2.4, 4.0, .7), u, closed=True, m=1))
    for k in range(24):
        x = 452 + 7.6 * k; c = (up_(x) + lo(x)) / 2; h = (lo(x) - up_(x)) / 2 - 2.4
        q, u = on_surface(lambda x, y: f(x, y), catmull([(x + 2.6, c - h), (x - 1.8, c - h * .4), (x - 1.8, c + h * .4), (x + 2.6, c + h)], 3), 1.4); g.join(blade(q, u, lambda t: 2.4 * (.4 + .6 * sin(pi * t)), 3.0, 'roof', m=1))
    emit('Stern_Vent', g, ['dark', 'slate'], 'Stern', mirror=True, outward='axis')

def nacelles():
    # góndola lateral, pegada al costado
    s, h = 171.0, -115.0; g = Geo(); g.join(pod((s, h), 16.4, 594, 752, 84, (602, 648, 700, 766, 790), m=0))
    for x in (598, 652): g.join(revolve([(15.4, x - 3), (17.6, x - 2.4), (17.6, x + 2.4), (15.4, x + 3)], 40, P(0, s, h), FWD, m=2))
    g.join(nozzle((s, h), 16, 596, 13, 14, 1, 1, 3)); q = [P(x, s - 11, h + 14) for x in (604, 640, 690, 740)]; g.join(sweep(q, pbar(20, 12, 3), (0, 0, 1), m=1)); n = V((1, 0, .32)).normalized(); g.join(slit(P(689, s, h) + n * 16.4, n, FWD, 40, 6.4, 2, 3)); g.join(slit(P(664, s, h) + n * 16.4, n, FWD, 10, 7.4, 2, 1)); emit('Engine_Side_Nacelles', g, ['red', 'dark', 'bronze', 'ember'], 'Engines', mirror=True)
    # motor inferior con tobera y llama
    s, h, r = 95.0, -169.0, 27.0; g = Geo(); g.join(pod((s, h), r, 500, 574, 74, (512, 552), 48, ogive=1.6)); g.join(nozzle((s, h), r, 504, 21, 20, 1, 1, 3))
    for x in (520,): g.join(revolve([(r - 1, x - 4), (r + 1.8, x - 3), (r + 1.8, x + 3), (r - 1, x + 4)], 48, P(0, s, h), FWD, m=1))
    for sg in (1, -1): n = V((sg, 0, .05)).normalized(); g.join(slit(P(590, s, h) + n * (r - 1.6), (n + V((0, .13, 0))).normalized(), FWD, 42, 6.6, 2, 3)); g.join(slit(P(563, s, h) + n * (r - .4), n, FWD, 11, 8, 2, 1))
    emit('Engine_Lower_Pods', g, ['red', 'dark', 'bronze', 'ember'], 'Engines', mirror=True)
    # pilón que lo cuelga del casco, con herrajes dorados
    def belly(a, s):                                                        # altura de la panza del casco a la distancia s del eje
        lo, hi = keel(a), H_RED
        for _ in range(24): mi = (lo + hi) / 2; lo, hi = (lo, mi) if hull_s(a, mi) > s else (mi, hi)
        return (lo + hi) / 2
    rows = []
    for a in (508, 516, 530, 548, 566, 584, 602, 618, 630): t = (a - 508) / 122; w = 10.5 * sin(pi * clamp(.10 + .84 * t)) ** .7; z0 = h + r * (.86 if a < 574 else .86 - .5 * ((a - 574) / 56) ** 1.4); z1 = belly(a, s) + 5; dx = 16 * (1 - t); rows.append([P(a + dx, s - w, z1), P(a + dx * .35, s - w * .8, lerp(z0, z1, .5)), P(a, s - w, z0), P(a, s + w, z0), P(a + dx * .35, s + w * .8, lerp(z0, z1, .5)), P(a + dx, s + w, z1)])
    g = Geo(); g.join(grid(rows, m=0)); g.join(cap(rows[0], 0)); g.join(cap(rows[-1], 0))
    for k in (2, 3): g.join(sweep([r_[k] + V((0, 0, .6)) for r_ in rows], pbar(3.2, 3.2, .8), (0, 0, 1), m=1))
    for sg in (1, -1):
        fn = lambda x, y, sg=sg: (P(x, s + sg * (9.6 if x > 520 else 7), y), V((sg, 0, 0))); g.join(volute(fn, 519, h + 34, 5.6, 1.3, 0, 1, 1.9, 2.6, [(560, h + 26), (540, h + 27)], m=1)); g.join(volute(fn, 533, h + 37, 4.2, 1.2, pi, -1, 1.6, 2.4, [(566, h + 28), (548, h + 32)], m=1)); g.join(feather(fn, [(510, h + 30), (524, h + 25), (545, h + 24), (580, h + 23)], 2.4, 3, 'round', 0, 5, .4, .5, 1))
    emit('Engine_Pylons', g, ['red', 'gold'], 'Engines', mirror=True)
    # aleta colgada del motor
    o = [(556, -190), (563, -207), (565, -226), (556, -252), (591, -236), (606, -214), (622, -200), (642, -188), (643, -174), (600, -176)]; M = Matrix(((0, 0, 1, s), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))); c = catmull(o[0:4], 5) + catmull(o[3:9], 5)[1:] + [o[9]]; g = Geo(); g.join(plate(c, -1.3, 1.3, .5, back=True), M, 0)
    e = [P(a, s, z) for a, z in catmull(o[0:4], 5)]; g.join(sweep(e, pbar(4.2, 3.4, 1.0), (1, 0, 0), m=1)); e = [P(a, s, z) for a, z in catmull(o[3:9], 5)]; g.join(sweep(e, pbar(4.2, 3.4, 1.0), (1, 0, 0), m=1)); g.join(horn([P(566, s, -236), P(560, s, -248), P(551, s, -262)], (1, 0, 0), 5, 4, 4, m=1))
    for q in ([(566, -222), (590, -214), (602, -216)], [(562, -206), (600, -196), (622, -199)]): g.join(sweep([P(a, s, z) for a, z in q], pbar(1.2, 3.6, .3), (1, 0, 0), m=1))
    emit('Engine_Pod_Fins', g, ['canvas', 'gold'], 'Engines', mirror=True)
    g, uv = flame(P(484, 95, -169), 21, 128); emit('Engine_Flames', g, 'flame', 'Engines', mirror=True, uvs=uv, recalc=False, weld=0); g, uv = flame(P(486, 95, -169), 12, 84); emit('Engine_Flames_Core', g, 'flame', 'Engines', mirror=True, uvs=uv, recalc=False, weld=0)

def turbines():
    """Dos turbinas grandes en el espejo, a los lados de las ventanas de popa."""
    s, h, r = 104.0, 12.0, 36.0; x = stern_a(h) + 6; g = Geo(); o = P(x, s, h); ax = (0, -1, 0)
    g.join(revolve([(r + 7, -14), (r + 7, 8), (r + 4, 11), (r + 1, 12), (r + 1, 20), (r + 3.4, 22), (r + 3.4, 28), (r, 30), (r, 44), (r + 2.4, 46), (r + 2.4, 52), (r - 2, 56), (r - 6, 60), (r - 8.6, 60), (r - 9.4, 50), (r - 11, 34)], 56, o, ax, (1, 0, 0), m=0))
    for i in range(24): a = 2 * pi * i / 24; d = V((cos(a), 0, sin(a))); g.join(sweep([o + d * (r + .8) + V((0, -t, 0)) for t in (11, 30, 45)], pbar(4.4, 3.4, 1), d, m=1)); g.join(sweep([o + d * k + V((0, -t, 0)) for k, t in ((r - 1, 52), (r - 5, 60), (r - 9, 66))], pbar(5.6, 2.8, .8), d, m=0))
    for t0, w in ((9, 5), (36, 4)): g.join(revolve([(r + 1, t0), (r + 5.4, t0 + .8), (r + 5.4, t0 + w - .8), (r + 1, t0 + w)], 56, o, ax, (1, 0, 0), m=2))
    g.join(revolve([(r - 10, 36), (r - 13, 33), (12, 30), (.01, 33)], 48, o, ax, (1, 0, 0), m=3))
    for i in range(18): a = 2 * pi * i / 18; d = V((cos(a), 0, sin(a))); e = V((-sin(a), 0, cos(a))); g.join(blade([o + d * k + e * (k * .18) + V((0, -t, 0)) for k, t in ((9, 38), (17, 37), (r - 10, 36))], (d.cross(V((0, 1, 0))) * .7 + V((0, -1, 0))).normalized(), lambda t: 2.0 + 1.4 * t, 1.6, 'flat', m=0))
    g.join(revolve([(11, 30), (11, 42), (8.4, 48), (4, 53), (.01, 55)], 24, o, ax, (1, 0, 0), m=2)); emit('Engine_Stern_Turbines', g, ['dark', 'slate', 'gold', 'ember'], 'Engines', mirror=True)
    g, uv = flame(P(x - 40, s, h), 25, 66); emit('Engine_Turbine_Glow', g, 'flame', 'Engines', mirror=True, uvs=uv, recalc=False, weld=0)

def transom_front():
    """Espejo de popa: ventanas apuntadas encendidas entre pilastras, molduras y el emblema central."""
    W = 128.0; fn = lambda x, y: (stern_plane(x, y, W), V((0, -1, -.25)).normalized()); M = lambda x, y, z=0: wall_basis(fn(x, y)[0] + fn(x, y)[1] * z, fn(x, y)[1]); g = Geo()
    for x in (0, 22, 44): g.join(window(17 if x else 19, 42 if x else 46, 2, 3.2, 0, 1, 2.4), M(x, 17, .6))
    for x in (11, 33, 55): b = M(x, 39, 2); g.join(cbox(b, 5.4, 54, 6, 1.2, 2)); g.join(cbox(b @ Matrix.Translation((0, 26, .8)), 8, 4, 8, 1, 0)); g.join(cbox(b @ Matrix.Translation((0, -26, .8)), 8, 4, 8, 1, 0))
    for y, h, w in ((69, 6, 7), (8, 7, 8), (-27, 5, 6)): q = [fn(x, y)[0] for x in (frange(0, 66, 11) if y > 0 else frange(0, 60, 12))]; g.join(sweep(q, pmould(w, h, -.5), (0, 0, 1), m=0))
    from hull import red_skin, aft_side
    ring = [p for p in red_skin()[1] if p.x > .4]; up_ = [p for p in aft_side()[1]]; q = list(reversed(ring)) + [p for p in up_ if p.z > ring[0].z + 4]; g.join(tube([p + V((0, -1.5, 0)) for p in resample(q, step=9)], 2.6, 7, m=0))
    for h_ in (-52, -74): w_ = max((p.x for p in ring if abs(p.z - h_) < 9), default=60); q = [stern_plane(w_ * k / 8, h_, w_) + V((0, -.6, 0)) for k in range(9)]; g.join(sweep(q, pmould(3, 4, -.5), (0, 0, 1), m=0))
    emit('Stern_Transom_Windows', g, ['gold', 'window', 'white'], 'Stern', mirror=True, outward=(1200, 0, 60))
    g = Geo(); b = M(0, -10, 1.0); g.join(diamond(20, 27, 6, 0, 1, .56), b)
    for sg in (1, -1):
        f = lambda x, y, sg=sg: fn(sg * x, y)
        for k in range(5): t = k / 4; g.join(feather(f, [(8, -8 - 2 * k), (24, -3 - 4.4 * k), (42 - 3 * k, 1 - 5 * k), (62 - 7 * k, 1.5 - 5.4 * k)], 3.6, 5, 'vane', .6, 6, .6, .45, 0))
    emit('Stern_Transom_Emblem', g, ['gold', 'ember'], 'Stern')


def build():
    armour(); claw(); orbs(); emblem(); vent(); nacelles(); turbines(); transom_front()
