"""Proa: el fénix dorado con su capa en V, el rombo encendido, las alas de plumas que abrazan el casco, el espolón calado, el cuerno rojo
de la quilla y el reactor abierto en la cubierta."""
from lines import *
from hull import with_normals, band
from castle import horn, volute, feather, on_surface
from decks import flat, path3, H_FORE
from stern import draped

FWD, OUT = V((0, 1, 0)), V((1, 0, 0))


# ================================================================================================ superficies de apoyo (px de la lámina de perfil)
def surf(sfun):
    """fn(x, y) en px del perfil -> (punto, normal) sobre la superficie s = sfun(a, h)."""
    def pt(x, y):
        s = 40.0
        for _ in range(5): s = sfun(x + .09 * s, 620 - y + .035 * s)
        return P(x + .09 * s, s, 620 - y + .035 * s)
    def fn(x, y):
        p = pt(x, y); n = (pt(x + 1.2, y) - pt(x - 1.2, y)).cross(pt(x, y - 1.2) - pt(x, y + 1.2)); n = n.normalized() if n.length > 1e-9 else OUT.copy(); return p, (n if n.x >= 0 else -n)
    return fn

skin = surf(lambda a, h: hull_s(a, h) + 4.8)                                # sobre el costado blanco de proa
inner = surf(lambda a, h: max(4.0, W_NECK(min(a, 1840)) - 12.5))            # escalón interior de la amurada

def resample_len(q):
    L = [0.0]
    for a, b in zip(q, q[1:]): L.append(L[-1] + (b - a).length)
    return L

def dense(o, step=7.0, closed=True):
    q = []
    for i in range(len(o) if closed else len(o) - 1): a, b = o[i], o[(i + 1) % len(o)]; n = max(1, int(sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) / step)); q += [(lerp(a[0], b[0], k / n), lerp(a[1], b[1], k / n)) for k in range(n)]
    return q if closed else q + [o[-1]]

def lay(fn, o, z0, z1, bev=1.4, m=0, step=7.0):
    """Placa sobre una superficie, con contorno en px del perfil."""
    return draped([(x, -y) for x, y in dense(o, step)], lambda x, y: fn(x, -y), z0, z1, bev, m)

def cord(fn, pts, off, w, th, per=5, m=0, sec=None, scale=None):
    q, u = on_surface(fn, catmull(pts, per) if per > 1 else pts, off); return sweep(q, sec or pbar(w, th, min(w, th) * .28), u, m=m, scale=scale)


# ================================================================================================ alas que abrazan la proa
def XE(y): return 1804 + 33 * clamp((y - 675) / 70)                        # hasta donde llegan las plumas: el canto del marco del rombo

def wings():
    g = Geo(); b = Geo()
    # respaldos de las tres filas
    b.join(lay(skin, [(1630, 657), (1664, 652), (1760, 653), (1812, 661), (1816.4, 676), (1819.6, 692), (1788, 691), (1748, 690), (1712, 687.6), (1678, 684), (1656, 682), (1645, 677), (1652, 672), (1636, 672), (1645, 666)], -1.5, 1.6, .5))
    b.join(lay(skin, [(1671.4, 692), (1690, 690), (1706, 684), (1790, 680), (1817, 677), (1830.6, 722), (1802, 718), (1760, 716.6), (1720, 714.6), (1704, 712.6), (1692, 708.6), (1681, 700.6)], -1.5, .6, .4)); b.join(lay(skin, [(1696.4, 720), (1712, 719), (1728, 711), (1806, 712), (1829, 716), (1839.4, 737), (1828, 735.4), (1800, 735.6), (1760, 735.6), (1724, 733.4), (1708, 727.6)], -1.5, .2, .1))
    b.join(lay(skin, [(1799, 677), (1806, 672), (1814.4, 673), (1816.4, 683), (1818.6, 692.6), (1802, 692.6)], .2, 3.0, .7))     # bajo el nudo
    emit('Bow_Wing_Backing', b, 'bronze', 'Bow', mirror=True, outward='axis', solid=1.2)
    def quill(tip, root, W, z0, z1, th, point=.4, bow_=0.0, n=10):
        """Pluma recta: la raíz queda debajo de la siguiente y la punta se levanta sobre la anterior."""
        q, u = [], []
        for i in range(n + 1): t = i / n; p, nn = skin(lerp(root[0], tip[0], t), lerp(root[1], tip[1], t) + bow_ * sin(pi * t)); q.append(p + nn * lerp(z0, z1, t)); u.append(nn)
        g.join(blade(q, u, lambda t: W * min(1.0, max(.02, (1 - t) / point)), th, 'roof'))
    for k in range(7):                                                       # fila de abajo, inclinada
        x = 1697 + 18.4 * k; y = 720.4 + 13.4 * min(1, k * .62); quill((x, y), (min(x + 37, XE(720) + 3), 717.6 + (2.0 if k > 5 else 0)), 9.6, -.6, 3.0, 2.2, .5, 1.6)
    for k in range(8):                                                       # fila media, en punta de flecha
        x = 1672 + 18.2 * k; y = 692.4 + 9.0 * min(1, k * .7); quill((x, y), (min(x + 35, XE(702) + 3), 701.6 + (k > 5) * (k - 5) * .9), 14.6 if k else 11, -.2, 4.0, 2.4, .4)
    tips = [(1638, 672), (1649, 677.4), (1662, 681.6), (1678.6, 683.4), (1695, 685.4), (1712, 686.6), (1730.6, 687.6), (1748.6, 688.8), (1766.6, 689.6), (1784.4, 690.4)]
    for k, (x, y) in enumerate(tips):                                        # fila de arriba: plumas en S con su orla
        yr = 656 + 12 * sstep(1744, 1770, x + 38); c = catmull([(min(x + 38, XE(yr) + 1), yr), (min(x + 28, XE(yr) - 3), yr + 2.6), (x + 22, lerp(yr, y, .32)), (x + 15, lerp(yr, y, .56)), (x + 7, y - 4.4), (x, y)], 4); q, u = on_surface(skin, c, 0); q = [p + n * lerp(.4, 3.0, i / (len(q) - 1)) for i, (p, n) in enumerate(zip(q, u))]; wf = lambda t: 8.6 * taper(.05, .5, .7, .03)(t); g.join(blade(q, u, wf, 3.2, 'flat')); F = frames(q, u)
        for sg in (1, -1): e = [p + bb * (sg * wf(i / (len(q) - 1)) * .84) + uu * 3.2 for i, (p, (t, bb, uu, kk)) in enumerate(zip(q, F))]; g.join(sweep(e[::2] + [e[-1]], pbar(1.5, 1.8, .4), u[::2] + [u[-1]]))
        g.join(sweep([p + uu * 3.0 for p, (t, bb, uu, kk) in zip(q[2:-2:2], F[2:-2:2])], pbar(1.2, 1.8, .3), u[2:-2:2]))
    emit('Bow_Wing_Feathers', g, 'gold', 'Bow', mirror=True, sharp=30)
    # amurada dorada: hoja lisa de popa, barandal, escalón de arriba y labio que baja al rombo
    g = Geo(); g.join(lay(skin, [(1614.6, 649), (1624, 648.6), (1641, 651.4), (1662, 648.6), (1690, 648), (1756, 647.6), (1757.6, 655.4), (1720, 656), (1664, 654.4), (1655, 660), (1643, 667.6), (1634, 665), (1623, 659.4)], -2.5, 6.8, 1.8)); g.join(cord(skin, [(1664, 651.6), (1690, 651.4), (1720, 651.6), (1755, 651.4)], 6.2, 2.2, 2.4))
    g.join(lay(inner, [(1684, 648.6), (1690, 642), (1696, 637), (1730, 636.4), (1773, 636.4), (1766, 642.4), (1761.6, 649), (1762, 655), (1756, 658), (1720, 655), (1690, 654)], -5, 2.6, 1.4)); g.join(cord(inner, [(1693, 641), (1700, 639.6), (1730, 639.2), (1766, 639.2)], 2.0, 2.4, 2.4))
    lip = [(1756.6, 648), (1757.4, 655), (1762.6, 660), (1773, 661.8), (1790, 661.4), (1812, 661.6)]; q, u = on_surface(skin, catmull(lip, 6), 1.6); pr = [(-3.6, -3.5), (3.6, -3.5), (3.6, 2.6), (2.6, 4.6), (.6, 5.4), (-1.6, 4.9), (-3.2, 3.4), (-3.6, 1.6)]; g.join(sweep(q, pr, u))
    emit('Bow_Rails', g, 'gold', 'Bow', mirror=True)
    # nudo de hojas en la esquina del rombo y barra que sube en arco hasta el cristal
    g = Geo(); K = lambda x, y: (P(x + 3.8, 42.6 - .30 * (x - 1808) - .06 * max(0, y - 668), 621.5 - y), V((1, .55, 0)).normalized())
    for pts, w in (([(1812, 668), (1808, 667.4), (1804, 668.6), (1801.6, 672.6)], 3.6), ([(1812, 671), (1807.6, 673.4), (1804, 677), (1803.4, 681.4)], 4.0), ([(1813, 674), (1809.8, 678.6), (1808.4, 683.6), (1810.4, 688)], 4.2), ([(1815, 675), (1814, 680), (1814.6, 684.6), (1818, 687.6)], 3.6), ([(1814, 670), (1812, 665), (1811.6, 660), (1813.4, 655)], 3.0)): q, u = on_surface(K, catmull(pts, 4), .4); g.join(blade(q, u, lambda t, w=w: w * taper(.05, .7, .85, .05)(t), 4.6, 'roof'))
    g.join(revolve([(5.4, 0), (5.2, 2.6), (3.6, 4.8), (1.4, 5.8), (.01, 6)], 12, *K(1813, 671.4)))
    bar = catmull([P(1817.4, 41.6, -57), P(1821.6, 38.4, -51.4), P(1827.6, 31.0, -48), P(1834.6, 21.6, -46.8), P(1841.6, 12.4, -47.4)], 6); n2 = V((.67, .74, 0)).normalized(); g.join(sweep(bar, [(-2.6, -3), (2.6, -3), (2.6, 2.4), (1.6, 4.2), (0, 4.8), (-1.6, 4.2), (-2.6, 2.4)], n2, scale=lambda t: lerp(1.15, .62, t ** 1.4))); emit('Bow_Rhomb_Knot', g, 'gold', 'Bow', mirror=True)

def decks_():
    """Cierres: cubierta bajo el fénix, prolongación del pretil y mamparo."""
    out = [(a, min(_w(a), 29 - (a - 1819) * 1.15)) for a in frange(1604, 1834, 10)]; emit('Bow_Deck', flat([(1604, 0)] + [(1834, 0)] + list(reversed(out)), -37.6), 'bronze', 'Bow', mirror=True, outward='up')
    pp = [q for q in with_normals(parapet_path(a_end=1757)) if q[0].y >= 1629]; g = band(pp, [(-3, -38), (0, -38), (0, -8)], 0); g.join(band(pp, [(.2, -8.4), (1.8, -8.2), (2.2, -6.8), (1.4, -5), (-6.8, -5), (-8, -6), (-8, -13)], 1)); emit('Bow_Bulwark', g, ['white', 'slate'], 'Bow', mirror=True, outward='axis'); emit('Bow_Bulwark_Fillet', band(pp, [(-8.2, -12), (-9.4, -11.4), (-9.6, -9), (-8, -8)]), 'gold', 'Bow', mirror=True, outward='in')
    g = Geo(); q = [(1755, 0), (1755, 36.5)]; g.join(grid([[P(a, s, -38) for a, s in q], [P(a, s, H_FORE) for a, s in q]])); emit('Bow_Bulkhead', g, 'interior', 'Bow', mirror=True, recalc=False)

def _w(a): return hull_s(a, -38) + 4.2


# ================================================================================================ capa y cuerpo del fénix
RIM = [(1726, 0, 52), (1736, 9.4, 45.6), (1747, 17.4, 35), (1757, 23.4, 21), (1766, 28.0, 5), (1773, 31.6, -11), (1778, 34.4, -26), (1781, 36.6, -40)]
NAPE = [(1783, 0, 20), (1786.5, 7.6, 19), (1791, 13, 12), (1796, 18.6, 2), (1800, 23, -10), (1804, 27, -22), (1807, 30, -32), (1809, 32, -40)]
_AB = table([(-46, 1771), (-30, 1773), (-14, 1775), (0, 1777), (12, 1778), (22, 1779), (32, 1780.4), (42, 1783.4), (52, 1788), (64, 1794), (68, 1797.4), (71, 1804)]); _AF = table([(-46, 1818), (-30, 1822), (-14, 1826), (0, 1825), (12, 1820.5), (22, 1815.5), (32, 1811.6), (42, 1811), (52, 1813.4), (64, 1815), (68, 1812.6), (71, 1805)]); _HW = table([(-46, 33), (-30, 29), (-14, 24.6), (0, 20.4), (12, 17), (22, 14.6), (32, 13.2), (42, 12.6), (52, 12.4), (64, 11.4), (68, 7.6), (71, .3)])

def torso(th, h):
    """Punto y normal del cuello y el pecho: th = 0 hacia proa, 180° hacia popa."""
    def p(t, z): a0, a1 = _AB(z), _AF(z); return P((a0 + a1) / 2 + (a1 - a0) / 2 * cos(t), _HW(z) * max(0.0, sin(t)) ** .92, z)
    q = p(th, h); t = min(max(th, .06), pi - .06); n = (p(t + .05, h) - p(t - .05, h)).cross(p(t, h + 1) - p(t, h - 1)).normalized(); return q, (n if n.dot(q - P((_AB(h) + _AF(h)) / 2, 0, h)) > 0 else -n)

def phoenix_body():
    hs = [-46, -38, -30, -22, -14, -7, 0, 6, 12, 17, 22, 27, 32, 37, 42, 47, 52, 58, 64, 67, 69.4, 71]; emit('Phoenix_Body', grid([[torso(pi * k / 18, h)[0] for k in range(19)] for h in hs]), 'bronze', 'Phoenix', mirror=True, outward=(1798, 0, 0))
    g = Geo(); h = 67.6; i = 0
    while h > -30:
        L = lerp(15, 23, clamp((56 - h) / 80)); W = lerp(4.6, 8.6, clamp((60 - h) / 74)); n = 7 if h > 10 else 8
        for j in range(n + 1):
            th = pi * (j + (.5 if i % 2 else 0)) / n
            if th > pi * .97: continue
            z1 = max(-42, h - L); q, u = [], []
            for k in range(6): t = k / 5; p, nn = torso(max(.001, th), lerp(h, z1, t)); q.append(p + nn * (.2 + 2.9 * t ** 1.3)); u.append(nn)
            if th < .02: q = [V((0, p.y, p.z)) for p in q]; u = [V((0, v.y, v.z)) for v in u]
            g.join(blade(q, u, lambda t: W * taper(.30, .60, .55, .03)(t), 2.4, 'vane' if h > 6 else 'roof'))
        h -= 7.6; i += 1
    emit('Phoenix_Scales', g, 'gold', 'Phoenix', mirror=True, sharp=30)
    # capa: superficie entre el ribete y la nuca, ribete dorado y nervios de tabla
    R, N = catmull([P(*p) for p in RIM], 4), catmull([P(*p) for p in NAPE], 4); rows = []
    for r, n in zip(R, N): mid = r.lerp(n, .5); d = (n - r); bul = V((d.z * .0, 0, 0)); rows.append([r.lerp(n, k / 8) + V((3.4 * sin(pi * k / 8) * min(1, r.x / 8), 0, 2.6 * sin(pi * k / 8))) for k in range(9)])
    emit('Phoenix_Cape', grid(rows), 'bronze', 'Phoenix', mirror=True, solid=2.4, outward=(1790, 0, -60))
    g = Geo(); up_ = []
    for i, r in enumerate(R): d = (N[i] - r).normalized(); t = (R[min(i + 1, len(R) - 1)] - R[max(i - 1, 0)]).normalized(); n = d.cross(t).normalized(); up_.append(n if n.z + n.x > 0 else -n)
    g.join(sweep(R, [(-3.6, -2.4), (3.6, -2.4), (3.6, .8), (2.2, 2.4), (.6, 1.2), (-.6, 2.8), (-2.4, 3.2), (-3.6, 1.6)], up_, scale=lambda t: .62 + .5 * min(1, t * 2.4)))
    g.join(horn([P(1735, 0, 46), P(1728, 0, 51.4), P(1722, 0, 56)], OUT, 3.4, 3.4, 4, 'lens', .95, .9)); g.join(horn([P(1727, 0, 53), P(1745, 0, 43.4), P(1764, 0, 32.4), P(1784, 0, 22)], (0, .5, 1), 2.0, 2.6, 5, 'roof', .9, .3))
    for i in range(3, len(rows) - 1, 3): q = [p + V((.9, 0, 1.0)) for p in rows[i][1:]]; g.join(sweep(q, pbar(1.4, 1.8, .4), (1, 0, .8)))
    emit('Phoenix_Cape_Trim', g, 'gold', 'Phoenix', mirror=True)


# ================================================================================================ cabeza
HEAD = [((1779.6, 63.2), (1779.7, 62.8), .05), ((1779.8, 67), (1781.4, 58), 3.6), ((1781.4, 71.6), (1785, 52), 6.8), ((1784.4, 75.8), (1790, 47.6), 9.6), ((1789, 79), (1796, 45), 11.6), ((1799, 76.6), (1802, 41.6), 14.0), ((1808, 72.8), (1809.6, 39.8), 14.6), ((1816, 69.6), (1817, 41.0), 13.4), ((1823, 66.4), (1823.6, 42.8), 11.2), ((1829, 62.4), (1829, 43.2), 8.8), ((1833.6, 58.8), (1832.6, 43.0), 7.0),
        ((1835, 59.2), (1833.4, 42.4), 7.2), ((1839.6, 56.4), (1836, 41.8), 5.8), ((1843.2, 51.4), (1838, 41.0), 4.5), ((1844.9, 45.4), (1839.6, 39.4), 3.2), ((1844.4, 40.2), (1840.8, 37.2), 1.9), ((1842.4, 35.2), (1841.6, 34.4), .3)]

def phoenix_head():
    rows = []
    for (at, ht), (ab, hb), w in HEAD:
        r = []
        for k in range(13): f = pi / 2 - pi * k / 12; y = sin(f); c = max(0.0, cos(f)) ** .82; t = (1 + (abs(y) ** .9) * (1 if y > 0 else -1)) / 2; r.append(P(lerp(ab, at, t), w * c * (1 - .10 * max(0, -y)), lerp(hb, ht, t)))
        rows.append(r)
    g = grid(rows, m=lambda i, j: 0); emit('Phoenix_Head', g, 'gold', 'Phoenix', mirror=True, outward=(1815, 0, 55), sharp=48)
    g = Geo()                                                               # cejas-cuerno, penacho, plumas de la mejilla y filo del pico
    g.join(horn([P(1838, 3.4, 58.0), P(1828, 9.4, 64.8), P(1816, 13.0, 70.8), P(1804, 14.8, 77.4), P(1794, 15.2, 85.4), P(1785, 13.6, 97)], (.8, 0, .55), 3.6, 4.6, 6, 'lens', .5, .72))
    for q, w in (([(1817, 12.4, 65), (1803, 15.2, 69.4), (1793.6, 15.8, 75.6), (1787.6, 15, 83)], 3.8), ([(1815, 13.4, 59), (1802, 16, 61), (1793, 16.4, 66), (1787.6, 15.8, 73)], 3.8), ([(1815, 13.4, 53), (1803, 16, 53), (1794.4, 16.4, 57), (1789.6, 15.8, 63)], 3.6), ([(1814, 13, 47.6), (1804, 15.6, 45.6), (1796.6, 16, 47.4), (1792.4, 15.4, 52)], 3.3), ([(1813, 11.4, 43.4), (1806, 14, 39.6), (1800, 14.2, 39), (1796.4, 13.6, 42.4)], 3.0)): g.join(horn([P(*p) for p in q], (1, 0, .25), w, 3.4, 5, 'roof', .6, .8))
    g.join(horn([P(1826, 0, 65.6), P(1812, 0, 73.4), P(1800, 0, 82), P(1791, 0, 91.6), P(1786.6, 0, 99)], (0, .6, 1), 4.4, 4.2, 6, 'roof', .5, .7))
    for k in range(4): a, h = 1812 - 5.6 * k, 74 + 4.4 * k; g.join(horn([P(a, .6, h), P(a - 6, 4.6 + .4 * k, h + 5.4), P(a - 10.6, 8.6 - .6 * k, h + 12)], (.35, .5, 1), 2.7, 2.6, 4, 'roof', .8, .85))
    cl = catmull([P(1832, 0, 59.4), P(1838.6, 0, 56.6), P(1842.6, 0, 51.4), P(1844.2, 0, 45.4), P(1843.8, 0, 40.2), P(1842.2, 0, 34.6)], 4); g.join(blade(cl, [V((0, (p.y - 1828) / 16, (p.z - 38) / 22)) for p in cl], lambda t: 2.0 * (1 - .75 * t), 1.5, 'round'))
    g.join(horn([P(1838.4, 4.4, 42.2), P(1830, 9.0, 44.6), P(1820, 12.4, 46.4), P(1812, 14.0, 49)], (1, 0, 0), 1.3, 1.7, 5, 'round', .8, .5)); emit('Phoenix_Crest', g, 'gold', 'Phoenix', mirror=True, sharp=30)
    # ojo encendido con su cuenca
    M = Matrix.Translation(P(1823.4, 9.9, 58.6)) @ Matrix.Rotation(rad(-14), 4, 'X') @ Matrix.Rotation(rad(-24), 4, 'Z'); e = revolve([(sin(pi * k / 8), -cos(pi * k / 8)) for k in range(1, 8)], 14, axis=(0, 1, 0), cap0=True, cap1=True); g = Geo(); g.join(e, M @ Matrix.Diagonal((2.4, 7.2, 3.3, 1))); emit('Phoenix_Eyes', g, 'ember', 'Phoenix', mirror=True)
    c = [M @ V((1.5, 8.8 * cos(t), 4.5 * sin(t) * (1 - .25 * cos(t)))) for t in (2 * pi * i / 18 for i in range(18))]; emit('Phoenix_Eye_Rims', sweep(c, pbar(1.5, 2.2, .4), M.to_3x3() @ V((1, 0, 0)), closed=True), 'gold', 'Phoenix', mirror=True)


# ================================================================================================ rombo encendido
def rhomb():
    """Marco escalonado del rombo, gema que sobresale con los costados encendidos y cuello estriado que baja hasta el espolón."""
    # estaciones de arriba abajo: O = canto de fuera del marco, I = canto de dentro (en el cuello, el nervio central), G = cintura de la gema
    O = [P(1822, 0, 13), P(1819.6, 16.8, -15), P(1816.5, 35, -46.5), P(1818, 31.4, -65), P(1825, 25.4, -86), P(1832, 19, -106), P(1838.4, 14.4, -119), P(1843, 12.6, -129)]
    I = [P(1838.5, 0, -25), P(1834.2, 8, -36.5), P(1830, 16, -48), P(1834, 12.2, -58.4), P(1839.6, 7.8, -70), P(1844.8, 3.7, -80), P(1849, 0, -89), P(1855, 0, -118)]
    G = [P(1841, 0, -30.5), P(1840.5, 6, -39), P(1840, 12, -47.5), P(1842.5, 9.2, -56.6), P(1845.2, 6.1, -66), P(1847.8, 3.0, -75), P(1850, 0, -83.4)]
    nO, nI = [], []; e = len(O) - 1
    for k in range(e + 1):
        a, b = max(0, k - 1), min(e, k + 1); n = (I[k] - O[k]).cross((O[b] - O[a]) + (I[b] - I[a])).normalized(); n = n if n.x + n.y > 0 else -n
        for p, l in ((O[k], nO), (I[k], nI)): l.append(V((0 if p.x < .01 else n.x, n.y, n.z)).normalized())
    ring = lambda t, off=0.0: [o.lerp(i, t) + no.lerp(ni, t) * off for o, i, no, ni in zip(O, I, nO, nI)]
    back = [p + V((-3.4 if p.x > 5 else 0, -15, 0)) for p in O]
    steps = [(0, 0, 0), (0, 3.0, 0), (.02, 3.5, 0), (.17, 4.0, 0), (.185, 2.6, 1), (.225, 2.6, 1), (.24, 3.9, 0), (.32, 4.2, 0), (.335, 2.8, 1), (.375, 2.8, 1), (.39, 4.1, 0), (.47, 4.4, 0), (.485, 3.0, 1), (.525, 3.0, 1), (.54, 4.3, 0), (.62, 4.6, 0), (.635, 3.2, 1), (.68, 3.2, 1), (.70, 4.4, 2), (.95, 4.8, 2), (1.0, 4.2, 2), (1.0, -3, 2)]
    rows = [back] + [ring(t, o) for t, o, m in steps]; ms = [0] + [m for t, o, m in steps]; emit('Rhomb_Frame', grid(rows, m=lambda i, j: ms[min(i + 1, len(ms) - 1)]), ['gold', 'bronze', 'gold_hot'], 'Phoenix', mirror=True, outward=(1790, 0, -50), sharp=20)
    side = lambda t, o: [i.lerp(g, t) + n * o for i, g, n in zip(I, G, nI)]
    emit('Rhomb_Glow', grid([side(-.10, -1.6), side(.02, .6), side(.24, .8), side(.30, 0), side(1.0, 0)], m=lambda i, j: 0 if i < 2 else 1), ['lamp', 'ember'], 'Phoenix', mirror=True, outward=(1800, 0, -50), sharp=25)
    c = P(1845, 0, -48); ap = P(1853.4, 0, -46.8); rim = [c + (p - c) * .90 + V((0, 1.6, 0)) for p in G]; n = len(G); g = Geo(); g.join(grid([G, rim])); g.add(rim + [ap], [(i, i + 1, n) for i in range(n - 1)]); emit('Rhomb_Crystal', g, 'crystal', 'Phoenix', mirror=True, sharp=5, outward=(1830, 0, -50))
    # nervio del cuello y remate de arriba
    g = Geo(); g.join(horn([P(1857.6, 0, -121), P(1855.2, 0, -109), P(1853, 0, -98), P(1851.2, 0, -87.6)], (0, 1, .2), 4.6, 3.2, 5, 'roof', 1.0, .6))
    g.join(horn([P(1823.6, 0, 9), P(1822.6, 0, 15), P(1819.8, 0, 23)], (0, 1, .4), 4.4, 4.0, 4, 'roof', .8, .9)); emit('Rhomb_Keel', g, 'gold', 'Phoenix', mirror=True)


# ================================================================================================ espolón calado
_HR = table([(1778, -22), (1800, -50), (1820, -76), (1840, -99), (1850, -109), (1856, -120), (1866, -131), (1880, -143), (1900, -158), (1925, -171), (1945, -181), (1957, -192.6)])
_AR = table([(-193, 1957.5), (-181, 1945), (-171, 1925), (-158, 1900), (-143, 1880), (-131, 1866), (-120, 1856), (-109, 1850), (-99, 1843), (-76, 1822)]); _RL = table([(-193, 92), (-187, 85), (-170, 62), (-150, 54), (-134, 42), (-121, 32), (-108, 26)])
def ram_s(a, h):
    f = max(0.0, 1814 - a); return 44 * (1 - math.exp(-max(0.0, _AR(h) - a) / _RL(h))) + .30 * f * f / (f + 10)     # las puntas de los lóbulos se abren hacia fuera
ram = surf(ram_s)
LEFT_A = table([(-186.6, 1834.5), (-177.8, 1826), (-177, 1794), (-173, 1786), (-169, 1779.4), (-163.7, 1798.5), (-160, 1819), (-158.7, 1798.5), (-156, 1792), (-153, 1788), (-150, 1793), (-146, 1804), (-140, 1810.5), (-137, 1803), (-134, 1798.4), (-131, 1803.5), (-130, 1806), (-129.4, 1829), (-127.6, 1838), (-124.6, 1843.4), (-119, 1846), (-114, 1848), (-109, 1849.6)], smooth=False)
LEFT_U = table([(-130, 1806), (-126, 1812.4), (-121.4, 1822.4)], smooth=False); RIGHT_U = table([(-130, 1829.6), (-127, 1827.2), (-124, 1825.2), (-121.4, 1823.4)], smooth=False)
RIGHT_A = table([(-186.6, 1836.5), (-180.4, 1873.4), (-177, 1869), (-173, 1867), (-169, 1867), (-163.7, 1868.5), (-159, 1872.4), (-156, 1873), (-137, 1871.6), (-131, 1866), (-126, 1861), (-121, 1857), (-119.5, 1856), (-114, 1853), (-109, 1850)], smooth=False)
LEFT_B = table([(-192.4, 1951), (-190, 1890), (-186.6, 1875.6), (-176, 1883), (-168, 1884), (-161, 1879.4), (-159, 1872.4), (-156, 1873), (-137, 1871.6)], smooth=False)
RIGHT_B = table([(-192.4, 1957), (-190, 1955.4), (-186.6, 1951.6), (-176, 1935), (-168, 1919), (-161, 1905.6), (-159, 1901.6), (-156, 1897.4), (-146, 1884), (-137, 1871.7)], smooth=False)

def prow():
    def sheet(hs, L, R, n=14):
        rows = []
        for h in hs:
            l, r = L(h), R(h); rows.append([P(a, ram_s(a, h), h) for a in (r - (r - l) * (k / n) ** 1.5 for k in range(n + 1))])
        return grid(rows)
    ka = [-186.6, -184, -181, -180.4, -177.9, -177, -175, -173, -171, -169, -166.5, -163.7, -161.6, -160, -158.7, -157.4, -156, -154.5, -153, -151.5, -150, -148, -146, -143, -140, -138.5, -137, -135.5, -134, -132.5, -131, -130, -129.4, -128.4, -127.6, -126, -124.6, -121.8, -119, -116.4, -114, -111.5, -109]
    kb = [-192.4, -191.4, -190, -188.4, -186.6, -184, -181, -178, -176, -173, -170, -168, -166, -163.6, -161, -159, -157.5, -156, -153, -150, -146, -141.5, -137]
    g = sheet(ka, LEFT_A, RIGHT_A); g.join(sheet(kb, LEFT_B, RIGHT_B)); g.join(sheet([-130, -128, -126, -124, -122.6, -121.4], LEFT_U, RIGHT_U, 8)); emit('Prow_Ram', g, 'bronze', 'Bow', mirror=True, solid=4.4, outward=(1800, 0, -150), sharp=40)
    g = Geo(); L = lambda pts, w=3.4, th=4.0, off=2.0, per=1: g.join(cord(ram, pts, off, w, th, per)); BAND = lambda w: [(-w / 2, -.6), (w / 2, -.6), (w / 2, .9), (w * .30, 1.6), (w * .10, .9), (-w * .10, .9), (-w * .30, 1.6), (-w / 2, .9)]; FADE = lambda t: min(1.0, .2 + t / .09, .2 + (1 - t) / .09)
    # orlas de los lóbulos, la muesca y la punta
    L([(1853, 744), (1846, 747.4), (1838, 749), (1829, 750.6), (1823.6, 742.4), (1809, 749.4), (1795.6, 756), (1801, 760.4), (1808, 763), (1797, 769), (1784.6, 774.4), (1790.6, 779.2), (1799, 781.4), (1812, 782.2), (1796, 786), (1776.6, 790.6), (1784, 795.4), (1791, 797.6), (1814, 797.4), (1823, 799.4), (1831.6, 807.2), (1850, 804.4), (1870, 801.2), (1865.4, 794), (1865.6, 787.4), (1870, 783.4), (1876.6, 783.8), (1880.6, 789), (1880, 797), (1873, 807.6), (1890, 809.4), (1920, 811), (1953, 812.2)])
    # laceria calcada de la lámina de perfil
    for q, w in (([(1810, 762.4), (1819, 759), (1824.4, 758), (1829, 764), (1833, 765.6), (1838, 763.7), (1842, 760.6), (1848, 758.7), (1855, 759), (1861, 756)], 1.9), ([(1824.4, 759), (1825.6, 754.8), (1830, 752.6), (1836, 751)], 1.7), ([(1831, 755), (1837.8, 757.6), (1843, 759), (1847.4, 756), (1849.4, 751.4), (1853.3, 748.9), (1857.8, 750.6), (1859, 754.6), (1856.7, 759), (1850.4, 761.6), (1847.8, 766.4), (1843.3, 771)], 1.9),
                 ([(1823, 762.4), (1817.4, 766.2), (1819, 771.4), (1824.4, 774.4), (1829.4, 772), (1832, 768.4), (1836.7, 767)], 1.8), ([(1829.4, 772), (1830, 776.2), (1834, 778.6), (1838.4, 777), (1841.4, 772.4)], 1.7), ([(1833, 766), (1839, 770), (1845.6, 771.6), (1853.3, 771), (1859, 768.8), (1862, 763.4), (1864.6, 759.4), (1869, 757.8), (1873, 760.2), (1874.4, 765), (1871.6, 769)], 2.0),
                 ([(1799, 781.8), (1810, 779.6), (1820, 779.2), (1830, 782.4), (1836.7, 784.2), (1843.3, 782.6), (1852.2, 778.4), (1859, 773.6), (1864.4, 769.6), (1871, 768.8), (1880, 769)], 2.3), ([(1812.6, 782.6), (1816, 787), (1820.4, 790), (1827, 789.6), (1833, 786.8), (1841, 787.6), (1848, 785), (1858, 781.6), (1863, 779)], 2.1), ([(1841, 803.6), (1840.4, 796.6), (1844.2, 792.6), (1849, 792.6), (1853.3, 796), (1857.8, 798.8), (1863, 796.4)], 2.0), ([(1827.4, 794), (1832, 799.8), (1838, 802)], 1.7), ([(1846.4, 790), (1852.2, 789.4), (1858.6, 787.4), (1860, 797.4)], 1.6),
                 ([(1866.4, 800), (1862.6, 792), (1862.8, 784.2), (1866.7, 777.8), (1873.3, 773.8), (1881, 773), (1887.8, 775), (1891, 779.8), (1894, 785.2), (1901, 789.8), (1907, 791)], 2.5), ([(1873.3, 778), (1879, 783), (1888, 789.8), (1896.7, 794.4), (1905.6, 799), (1910, 809)], 2.1), ([(1882, 799), (1891, 803), (1901, 804.4), (1908, 808)], 1.8), ([(1891, 785), (1903, 786.8), (1910, 789), (1920, 794.4), (1928, 800), (1934.4, 809.4)], 2.2), ([(1903, 785.4), (1914.4, 791), (1925.6, 795.6), (1934.4, 799), (1940, 803), (1944.4, 809.6)], 2.0), ([(1917, 800), (1921, 798.8), (1925.4, 801), (1924.4, 804.4), (1919, 806), (1914, 804.6), (1912, 800)], 1.5), ([(1895.6, 797.4), (1901, 799.4), (1904.6, 804)], 1.5)): g.join(cord(ram, q, 2.4, 0, 0, 4, sec=BAND(w * 1.7), scale=FADE))
    rd = [P(a, 0, _HR(a) + 1.0) for a in (1850.6, 1856, 1862, 1868, 1874, 1880, 1890, 1900, 1912, 1925, 1935, 1945, 1951, 1957, 1961)]; g.join(sweep(rd, [(-4.4, -2.6), (4.4, -2.6), (3.6, 1.8), (1.6, 3.0), (0, 4.8), (-1.6, 3.0), (-3.6, 1.8)], (0, .5, 1), scale=lambda t: 1.1 - .8 * t ** 3)); emit('Prow_Filigree', g, 'gold', 'Bow', mirror=True)
    # nudo de acanto bajo el rombo y rombos de la cresta
    g = Geo()
    for q, w in (([(1849, 731.6), (1846, 737), (1841, 740.6), (1834.6, 741)], 3.0), ([(1851, 733), (1851.4, 740), (1847.6, 745.6), (1841, 748.6)], 3.2), ([(1853, 736), (1856.4, 743), (1855, 750), (1849.6, 754.6)], 3.2)): p_, u = on_surface(ram, catmull(q, 4), 3.4); g.join(blade(p_, u, lambda t, w=w: w * taper(.05, .7, .8, .05)(t), 3.6, 'vane'))
    for k, a in enumerate((1851.6, 1861, 1870.6, 1880)): q = [P(x, 0, _HR(x) + 3.2 + 4.2 * (1 - i / 5) ** 2) for i, x in enumerate([a + 3.0 * j for j in range(6)])]; g.join(blade(q, (0, .6, .8), lambda t: 4.6 * taper(.1, .35, .95, .04)(t), 3.4, 'roof'))
    for a, w, l in ((1901, 7, 15), (1944, 5, 11)): n = V((0, .62, .78)); g.join(diamond_small(P(a, 0, _HR(a) + 4.6), n, w, l))
    emit('Prow_Acanthus', g, 'gold', 'Bow', mirror=True)

def ram_core():
    """Alma roja de la punta: macizo entre las dos chapas, para que el espolón no quede hueco por debajo ni por la muesca."""
    rows = []
    for a in (1889, 1896, 1904, 1912, 1920, 1928, 1936, 1943, 1949, 1954, 1958):
        top = _HR(a) - 1.4; hb = -190.6; k = clamp((1961 - a) / 14); hs = [lerp(top, hb, f) for f in (0, .12, .3, .55, .8, 1)]
        r = [P(a, 0, top)] + [P(a, max(.2, ram_s(a, h) - 2.6) * min(1, k * 1.2), h) for h in hs[1:]]; rows.append(r + [P(a, 0, hb - 2.0 * k)])
    g = grid(rows); g.join(polygon(rows[0], (), 0, (0, -1, 0))); emit('Prow_Core', g, 'red', 'Bow', mirror=True, sharp=30)

def keel_horn():
    """Panel rojo de la roda, cuerno de la quilla ribeteado de oro y friso floral entre las costillas."""
    al = lambda h: lerp(1726, 1757, clamp((-114 - h) / 74)); hs = frange(-112, -186.5, -6.2); rows = [[hull_p(a, h, 5.6 if h > -132 else lerp(5.6, 2.2, sstep(-132, -140, h))) for a in [al(h)] + [lerp(al(h), 1845, k / 12) for k in range(1, 13)]] for h in hs]; g = grid(rows); g.join(grid([[r[0] for r in rows], [hull_p(al(h), h, -1) for h in hs]])); emit('Bow_Red_Panel', g, 'red', 'Bow', mirror=True, outward='axis', sharp=30)
    g = Geo(); n = lambda a, h: hull_n(a, h)
    for q in ([(al(h) + 17, h) for h in hs[1:]],): g.join(sweep([hull_p(a, h, 5.8 if h > -132 else lerp(5.8, 2.4, sstep(-132, -140, h))) for a, h in q], pbar(1.6, 1.4, .4), [n(a, h) for a, h in q]))
    for h in (-130, -147, -164): q = [(a, h) for a in frange(al(h) + 18, 1838, 14)]; g.join(sweep([hull_p(a, h, 5.8 if h > -132 else 2.4) for a, h in q], pbar(1.2, 1.2, .3), [n(a, h) for a, h in q]))
    q = [(al(h), h) for h in hs]; g.join(sweep([hull_p(a, h, 5.4 if h > -132 else lerp(5.4, 2.0, sstep(-132, -140, h))) for a, h in q], pbar(3.0, 3.0, .7), [n(a, h) for a, h in q])); emit('Bow_Panel_Seams', g, 'red', 'Bow', mirror=True)
    sk = table([(1718, 35), (1746, 30), (1776, 23), (1801, 16), (1820, 10.4), (1832, 6.6)]); o = [(1722, -209.4), (1732, -201.5), (1736.6, -191), (1739, -180), (1776, -180), (1802, -179), (1830, -176), (1829, -180.4), (1819, -187), (1802, -194.4), (1777, -201.8), (1748, -207)]; M = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))); g = Geo(); g.join(plate(dense(o, 9), -2.4, 2.4, .9, back=True), M); g.map(lambda v: V((v.x + sk(v.y), v.y, v.z))); emit('Keel_Horn', g, 'red', 'Bow', mirror=True)
    g = Geo(); f = lambda a, h: P(a, sk(a), h); g.join(sweep([f(*p) for p in catmull([(1722, -209.6), (1748, -207.6), (1777, -202.4), (1802, -195.6), (1819, -187.6), (1830, -180)], 5)], pbar(4.6, 7.0, 1.4), OUT, scale=lambda t: 1.1 - .5 * t)); g.join(sweep([f(*p) for p in catmull([(1722, -209.6), (1732, -201), (1737, -191), (1739, -181)], 5)], pbar(4.2, 6.6, 1.3), OUT)); g.join(horn([f(1732, -206.6), f(1725, -209), f(1718, -211.4)], OUT, 4.0, 3.4, 4, 'lens', .95, .9)); emit('Keel_Horn_Trim', g, 'gold', 'Bow', mirror=True)
    g = Geo(); f = lambda x, y: (hull_p(x, y, .5), hull_n(x, y))
    for k in range(5):
        a, h = 1588.5 + 31.5 * k, -170.0
        for t0 in range(4): t = pi / 2 * t0; q = [(a + cos(t) * r * (1.0 if t0 % 2 else .82), h + sin(t) * r) for r in (1.2, 5, 9.4)]; g.join(feather(f, q, 2.0, 2.0, 'roof', 0, 3, .5, .6))
        for sg in (1, -1): g.join(volute(f, a + sg * 8.6, h + 7.4, 3.0, 1.1, pi / 2, sg, 1.0, 1.5, [(a + sg * 2, h - 12.6), (a + sg * 9.4, h - 7), (a + sg * 12, h + 1)], n=9, off=0)); g.join(volute(f, a + sg * 5.0, h - 9.4, 2.2, 1.0, pi, sg, .8, 1.3, None, n=8, off=0))
    emit('Bow_Floral_Frieze', g, 'bronze', 'Bow', mirror=True)


# ================================================================================================ reactor de cubierta
def reactor():
    F0 = H_FORE; so = table([(1684, 37.6), (1700, 35.2), (1720, 32), (1740, 28.4), (1752, 26), (1764, 22.6)]); path = lambda d, a0=1684, a1=1762: [P(a, so(a) - d, 0) for a in frange(a0, a1, 8)]
    W, E, D, Go = Geo(), Geo(), Geo(), Geo(); aft = [P(1665, 0, 0), P(1667, 13, 0), P(1671.4, 26, 0), P(1676.6, 37.6, 0), P(1684, 39.4, 0)]
    # marco blanco: quilla en flecha a popa, larguero alto, larguero bajo y cantos
    W.join(sweep([p + V((0, 0, 0)) for p in aft], [(3.4, F0), (3.4, 11), (1.2, 16.4), (-3.6, 17.4), (-8.4, 14.6), (-9.6, 6), (-9.6, F0)], (0, 0, 1), scale=1.0)); q = path(0); W.join(sweep(q, [(0, F0), (0, -3.4), (-2.2, -2), (-9, -2), (-9, F0)], (0, 0, 1))); W.join(sweep(q, [(-1.0, 6), (-1.0, 11), (-3.4, 14.8), (-8.4, 14.8), (-10.4, 12), (-10.4, 6)], (0, 0, 1)))
    W.join(sweep([P(a, so(a) - 17.5, 0) for a in (1700, 1720, 1740, 1756)], [(1.4, F0), (1.4, 9), (0, 10.4), (-1.6, 10.4), (-1.6, F0)], (0, 0, 1)))
    for a in (1684.6, 1761): W.join(cbox(Matrix.Translation(P(a, so(a) - 5, 2)), 9.4, 5.4, 25, 1.4))
    W.join(horn([P(1676, 34, 13), P(1674, 40, 15), P(1671, 46, 20)], (0, 0, 1), 4, 4, 4, 'lens', .9, .9))
    # losetas al rojo: hilera exterior en el costado e hilera interior inclinada
    for k in range(8): a = 1691.5 + 8.7 * k; n = V((1, .16, .12)).normalized(); E.join(cbox(wall_basis(P(a, so(a) - 2.6, 2), n), 7.4, 6.8, 3.4, 1.0))
    for k in range(7): a = 1705 + 7.9 * k; n = V((-.62, 0, 1)).normalized(); E.join(cbox(basis(P(a, so(a) - 13.0, 16.0), n, (0, 1, 0)), 6.8, 6.4, 4.4, 1.0))
    D.join(sweep(path(12.6, 1698), prect(-2.6, 2.6, F0, 14.4), (0, 0, 1))); D.join(polygon([P(1668, 0, -2), P(1674, 24, -2), P(1684, 28, -2), P(1757, 9, -2), P(1757, 0, -2)])); D.join(polygon([P(1698, 0, 4), P(1703, 13.6, 4), P(1752, 7, 4), P(1752, 0, 4)])); D.join(sweep([P(1698, 0, 0), P(1703, 13.6, 0), P(1752, 7, 0)], prect(-1.2, 1.2, -4, 5.2, .5), (0, 0, 1), m=1))
    # núcleo: válvula en cruz, tubos y toberas
    c = P(1712, 0, 4); D.join(revolve([(8, 0), (8, 3), (6, 4), (6, 9), (4.4, 10), (.01, 10)], 18, c, m=1)); E.join(revolve([(4.2, 9.8), (4.2, 12), (2.4, 13.4), (.01, 13.8)], 14, c))
    for a, b in ((P(1712, 5, 9), P(1702, 11, 9)), (P(1712, 5, 9), P(1724, 9, 8)), (P(1718, 0, 10), P(1740, 0, 8)), (P(1728, 0, 8), P(1734, 6, 7)), (P(1706, 0, 10), P(1698, 0, 8))): D.join(tube([a, a.lerp(b, .5) + V((0, 0, 2.6)), b], 1.7, 8, m=1)); E.join(revolve([(1.2, 0), (2.6, .6), (2.6, 2.6), (1.2, 3.4)], 10, b - V((0, 0, 1.4)), (0, 0, 1)))
    for k in range(3): D.join(cbox(Matrix.Translation(P(1743, 0, 6.4)) @ Matrix.Translation((0, 3.4 * k - 4, 0)), 9, 1.8, 3.4, .5, 1))
    Go.join(diamond_small(P(1673.6, 0, 18.4), (0, .1, 1), 5, 11)); Go.join(sweep([P(a, so(a) + .8, F0 + 2.4) for a in frange(1686, 1760, 9)], pbar(2, 2.4, .5), (0, 0, 1)))
    # tambores al rojo entre el reactor y la capa
    for a, s, r, h0, h1 in ((1768, 39, 8.2, -37, 0),): E.join(revolve([(r * .8, h0), (r, h0 + 3), (r, h1 - 5), (r * .72, h1 - 1), (.01, h1)], 22, P(a, s, 0))); [D.join(revolve([(r - .6, h - 1.6), (r + 1.5, h - .8), (r + 1.5, h + .8), (r - .6, h + 1.6)], 22, P(a, s, 0), m=1)) for h in (h0 + 4, h0 + 15, h0 + 26, h1 - 5)]
    E.join(sweep([P(1757, 10, 2), P(1762, 20, 1), P(1766, 32, -3)], prect(-3, 3, -5, 7, 1.5), (0, 0, 1)))
    emit('Reactor_Frame', W, 'white', 'Bow', mirror=True); emit('Reactor_Glow', E, 'ember', 'Bow', mirror=True); emit('Reactor_Core', D, ['dark', 'slate'], 'Bow', mirror=True); emit('Reactor_Gold', Go, 'gold', 'Bow', mirror=True)
    # vigas en aspa y brasas junto a la última placa
    g = Geo()
    for a, b, w in (((1624, 50, -7), (1660, 15, -5), 5), ((1636, 14, -7), (1664, 42, -6), 4.4), ((1621, 57, -9), (1650, 58, -9), 4)): q = [P(*a), P(*b)]; g.join(sweep(q, pbar(w, 6, 1), (0, 0, 1), m=0)); g.join(sweep([p + V((0, 0, 3.4)) for p in q], pbar(w * .4, 1.4, .3), (0, 0, 1), m=1))
    for a, s in ((1624, 50), (1660, 15), (1664, 42)): g.join(revolve([(5, F0), (5, -3), (3.6, -1.6), (.01, -1.6)], 14, P(a, s, 0), m=1))
    emit('Bow_Cross_Beams', g, ['dark', 'slate'], 'Bow', mirror=True); emit('Bow_Ember_Vents', polygon([P(1616, 34, F0 + 1.2), P(1642, 17, F0 + 1.2), P(1634, 13, F0 + 1.2), P(1613, 22, F0 + 1.2)]), 'ember', 'Bow', mirror=True, outward='up')

def diamond_small(p, n, w, h):
    from hull import diamond
    g = Geo(); g.join(diamond(w, h, 2.4, 0, 0, .5), basis(p, V(n), (1, 0, 0))); return g


def build():
    wings(); decks_(); phoenix_body(); phoenix_head(); rhomb(); prow(); ram_core(); keel_horn(); reactor()
