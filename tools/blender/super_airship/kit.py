"""Herramientas de geometría para modelar el superdirigible por código.

Todo se construye en «espacio de lámina»: 1 unidad = 1 px de las láminas de referencia (perfil y planta, 2000 px de ancho).
  P(a, s, h):  a = x de la lámina (hacia proa) · s = distancia al plano central (estribor +) · h = 620 - y del perfil (arriba +)
Al crear cada objeto (emit) se pasa a metros: S metros por px, para que el barco mida 1000 m de eslora. Blender: X = estribor,
Y = proa, Z = arriba. El origen queda en a = A0, h = H0 (centro del casco)."""
import bpy, bmesh, math
from math import sin, cos, pi, radians as rad, hypot, atan2, sqrt
from mathutils import Vector as V, Matrix
from mathutils.geometry import tessellate_polygon

S = 1000.0 / 1927.0
A0, H0 = 1000.0, -90.0
TO_WORLD = Matrix.Scale(S, 4) @ Matrix.Translation((0.0, -A0, -H0))

COLL = {}                                                # colecciones por nombre
MATS = {}                                                # materiales por nombre (los pone materials.py)
ONLY = None                                              # si no es None, solo se crean las colecciones de este conjunto


def P(a, s, h): return V((s, a, h))
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def lerp(a, b, t): return a + (b - a) * t
def sstep(a, b, x):
    t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------------------ curvas y tablas
def table(pts, smooth=True):
    """Función x -> y (o tupla) por puntos: interpolación cúbica monótona (Fritsch-Carlson) o lineal."""
    xs = [float(p[0]) for p in pts]; multi = len(pts[0]) > 2
    ys = [tuple(float(c) for c in p[1:]) for p in pts]; n = len(xs); k = len(ys[0])
    ms = []
    for c in range(k):
        d = [(ys[i + 1][c] - ys[i][c]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
        m = [d[0]] + [0.0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, n - 1)] + [d[-1]] if n > 1 else [0]
        ms.append(m)
    def f(x):
        if x <= xs[0]: r = ys[0]
        elif x >= xs[-1]: r = ys[-1]
        else:
            i = 0
            while x > xs[i + 1]: i += 1
            h = xs[i + 1] - xs[i]; t = (x - xs[i]) / h
            if not smooth: r = tuple(lerp(ys[i][c], ys[i + 1][c], t) for c in range(k))
            else:
                t2, t3 = t * t, t * t * t
                r = tuple((2 * t3 - 3 * t2 + 1) * ys[i][c] + (t3 - 2 * t2 + t) * h * ms[c][i] + (-2 * t3 + 3 * t2) * ys[i + 1][c]
                          + (t3 - t2) * h * ms[c][i + 1] for c in range(k))
        return r if multi else r[0]
    return f


def catmull(ctrl, per=8, closed=False, alpha=0.5):
    """Catmull-Rom centrípeta por los puntos dados (V o tuplas); «per» tramos entre cada dos."""
    C = [V(c) if len(c) == 3 else V((c[0], c[1], 0.0)) for c in ctrl]; n = len(C); flat = len(ctrl[0]) == 2
    if n < 3 and not closed:
        out = [C[0].lerp(C[-1], i / per) for i in range(per + 1)]
        return [(p.x, p.y) for p in out] if flat else out
    if closed: Q = [C[-1]] + C + [C[0], C[1]]
    else: Q = [C[0] * 2 - C[1]] + C + [C[-1] * 2 - C[-2]]
    out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        t0 = 0.0; t1 = t0 + max(1e-6, (p1 - p0).length ** alpha); t2 = t1 + max(1e-6, (p2 - p1).length ** alpha); t3 = t2 + max(1e-6, (p3 - p2).length ** alpha)
        for k in range(per):
            t = lerp(t1, t2, k / per)
            a1 = p0 * ((t1 - t) / (t1 - t0)) + p1 * ((t - t0) / (t1 - t0)); a2 = p1 * ((t2 - t) / (t2 - t1)) + p2 * ((t - t1) / (t2 - t1))
            a3 = p2 * ((t3 - t) / (t3 - t2)) + p3 * ((t - t2) / (t3 - t2))
            b1 = a1 * ((t2 - t) / (t2 - t0)) + a2 * ((t - t0) / (t2 - t0)); b2 = a2 * ((t3 - t) / (t3 - t1)) + a3 * ((t - t1) / (t3 - t1))
            out.append(b1 * ((t2 - t) / (t2 - t1)) + b2 * ((t - t1) / (t2 - t1)))
    if not closed: out.append(C[-1].copy())
    return [(p.x, p.y) for p in out] if flat else out


def length(pts): return sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))

def resample(pts, n=None, step=None):
    """Puntos repartidos por igual a lo largo de la polilínea (n puntos, o uno cada «step» aproximadamente)."""
    flat = len(pts[0]) == 2; Q = [V((p[0], p[1], 0.0)) if flat else V(p) for p in pts]
    d = [0.0]
    for i in range(1, len(Q)): d.append(d[-1] + (Q[i] - Q[i - 1]).length)
    if n is None: n = max(2, int(round(d[-1] / step)) + 1)
    out, j = [], 0
    for k in range(n):
        x = d[-1] * k / (n - 1)
        while j < len(d) - 2 and d[j + 1] < x: j += 1
        out.append(Q[j].lerp(Q[j + 1], (x - d[j]) / max(1e-9, d[j + 1] - d[j])))
    return [(p.x, p.y) for p in out] if flat else out


def at_len(pts, x):
    """Punto y tangente a la distancia x a lo largo de la polilínea."""
    j = 0; acc = 0.0
    while j < len(pts) - 2 and acc + (pts[j + 1] - pts[j]).length < x: acc += (pts[j + 1] - pts[j]).length; j += 1
    seg = pts[j + 1] - pts[j]; L = max(1e-9, seg.length)
    return pts[j] + seg * ((x - acc) / L), seg / L


def arc(cx, cy, r, a0, a1, n): return [(cx + r * cos(lerp(a0, a1, i / n)), cy + r * sin(lerp(a0, a1, i / n))) for i in range(n + 1)]

def spiral(cx, cy, r0, r1, a0, turns, n=28, power=1.0):
    """Voluta: radio de r0 a r1 mientras gira «turns» vueltas desde el ángulo a0 (en 2D)."""
    return [(cx + lerp(r0, r1, (i / n) ** power) * cos(a0 + 2 * pi * turns * i / n), cy + lerp(r0, r1, (i / n) ** power) * sin(a0 + 2 * pi * turns * i / n)) for i in range(n + 1)]


# ------------------------------------------------------------------------------------------------ geometría
class Geo:
    """Acumula vértices, caras y el índice de material de cada cara."""
    def __init__(self): self.v, self.f, self.m, self.uv = [], [], [], None
    def add(self, vs, fs, m=0):
        b = len(self.v); self.v.extend(vs)
        if isinstance(m, int): self.m.extend([m] * len(fs))
        else: self.m.extend(m)
        self.f.extend(tuple(i + b for i in f) for f in fs); return self
    def join(self, g, M=None, m=None):
        vs = g.v if M is None else [M @ v for v in g.v]
        fs = g.f if M is None or M.to_3x3().determinant() > 0 else [tuple(reversed(f)) for f in g.f]
        return self.add(vs, fs, list(g.m) if m is None else m)
    def map(self, fn): self.v = [fn(v) for v in self.v]; return self
    def mirror(self):
        g = Geo(); g.v = [V((-v.x, v.y, v.z)) for v in self.v]; g.f = [tuple(reversed(f)) for f in self.f]; g.m = list(self.m); return g
    def both(self): return self.join(self.mirror())
    def tris(self): return sum(len(f) - 2 for f in self.f)


def grid(rows, closed_u=False, closed_v=False, m=0, flip=False):
    """Superficie de filas de puntos (todas con el mismo número). m: material, o función (fila, columna)."""
    g = Geo(); nr, nc = len(rows), len(rows[0]); vs = [p for r in rows for p in r]; fs, ms = [], []
    for i in range(nr if closed_v else nr - 1):
        for j in range(nc if closed_u else nc - 1):
            a, b = i * nc + j, i * nc + (j + 1) % nc; c, d = ((i + 1) % nr) * nc + (j + 1) % nc, ((i + 1) % nr) * nc + j
            fs.append((a, d, c, b) if flip else (a, b, c, d)); ms.append(m(i, j) if callable(m) else m)
    g.add(vs, fs, ms); return g


def cap(ring, m=0, flip=False):
    """Tapa de un anillo (n-gono)."""
    g = Geo(); n = len(ring); g.add(list(ring), [tuple(reversed(range(n))) if flip else tuple(range(n))], m); return g


def loft(rings, closed=True, cap0=False, cap1=False, m=0):
    g = grid(rings, closed_u=closed, m=m)
    if cap0: g.join(cap(rings[0], m if isinstance(m, int) else 0, flip=True))
    if cap1: g.join(cap(rings[-1], m if isinstance(m, int) else 0))
    return g


def frames(pts, up, closed=False):
    """Triedros a lo largo de un camino: (tangente, lado = t × up, arriba, factor de inglete)."""
    n = len(pts); out = []
    ups = up if isinstance(up, (list, tuple)) else [up] * n
    for i in range(n):
        d0 = pts[i] - pts[i - 1] if (i > 0 or closed) else pts[1] - pts[0]
        d1 = pts[(i + 1) % n] - pts[i] if (i < n - 1 or closed) else pts[-1] - pts[-2]
        d0 = d0.normalized() if d0.length > 1e-9 else d1.normalized(); d1 = d1.normalized() if d1.length > 1e-9 else d0
        t = d0 + d1; t = t.normalized() if t.length > 1e-6 else d1
        u = V(ups[i]); u = u - t * u.dot(t)
        if u.length < 1e-6: u = t.orthogonal()
        u.normalize(); b = t.cross(u)
        b0 = d0.cross(u); k = b0.normalized().dot(b) if b0.length > 1e-6 else 1.0
        out.append((t, b, u, 1.0 / max(0.45, k)))
    return out


def transport(pts, up0):
    """Vectores «arriba» transportados en paralelo (para tubos que giran en 3D)."""
    ups = []; u = V(up0)
    for i in range(len(pts)):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); u = u - t * u.dot(t)
        if u.length < 1e-6: u = t.orthogonal()
        u.normalize(); ups.append(u.copy())
    return ups


def sweep(pts, prof, up=(0, 0, 1), closed=False, caps=True, scale=None, m=0, open_prof=False):
    """Barrido de un perfil 2D (x = lado exterior t×up, y = arriba) a lo largo de un camino. scale: número, o función t (0-1) -> k o (kx, ky)."""
    pts = [V(p) for p in pts]; F = frames(pts, V(up) if not isinstance(up, list) else up, closed); n = len(pts); rings = []
    for i, (p, (t, b, u, k)) in enumerate(zip(pts, F)):
        sc = 1.0 if scale is None else scale(i / max(1, n - 1)) if callable(scale) else scale
        sx, sy = sc if isinstance(sc, tuple) else (sc, sc)
        rings.append([p + b * (x * sx * k) + u * (y * sy) for (x, y) in prof])
    g = grid(rings, closed_u=not open_prof, closed_v=closed, m=m)
    if caps and not closed and not open_prof: g.join(cap(rings[0], m if isinstance(m, int) else 0, flip=True)); g.join(cap(rings[-1], m if isinstance(m, int) else 0))
    return g


# perfiles 2D (x hacia fuera, y hacia arriba), en sentido antihorario
def pcirc(r, n=8, ph=0.0): return [(r * cos(ph + 2 * pi * k / n), r * sin(ph + 2 * pi * k / n)) for k in range(n)]
def prect(x0, x1, y0, y1, c=0.0):
    if c <= 0: return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [(x0, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0, y1)]
def pbar(w, h, c):
    """Barra centrada con las cuatro aristas achaflanadas."""
    a, b = w / 2, h / 2; return [(-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c)]
def phalf(w, h, n=6, x0=0.0):
    """Media caña pegada a una pared vertical (x = x0): sobresale w y mide h de alto, centrada en y = 0."""
    return [(x0 + w * sin(pi * k / n), -h / 2 * cos(pi * k / n)) for k in range(n + 1)]
def pmould(w, h, x0=0.0):
    """Moldura con dos filetes y media caña central."""
    return [(x0, -h / 2), (x0 + w * .55, -h / 2), (x0 + w * .55, -h * .32), (x0 + w * .8, -h * .24), (x0 + w, 0), (x0 + w * .8, h * .24), (x0 + w * .55, h * .32), (x0 + w * .55, h / 2), (x0, h / 2)]


def tube(pts, r, n=8, up=(0, 0, 1), caps=True, scale=None, m=0, closed=False):
    pts = [V(p) for p in pts]
    ups = [V(up)] * len(pts) if closed else transport(pts, V(up) if abs((pts[1] - pts[0]).normalized().dot(V(up))) < 0.95 else (pts[1] - pts[0]).orthogonal())
    return sweep(pts, pcirc(r, n), ups, closed=closed, caps=caps, scale=scale, m=m)


def blade(pts, up, w, th, sec='roof', caps=True, m=0, tip=(0.0, 0.0), belly=None):
    """Hoja (pluma, voluta, púa) a lo largo de un camino. up: normal de la superficie donde se apoya (vector o lista).
    w: media anchura (número o función t), th: altura del lomo (número o función t). sec: roof (lomo afilado), round, lens (dos caras), flat."""
    pts = [V(p) for p in pts]; n = len(pts); W = w if callable(w) else (lambda t: w); H = th if callable(th) else (lambda t: th)
    F = frames(pts, up if isinstance(up, list) else V(up)); rings = []
    prof = {'roof': [(-1, 0), (-.94, .34), (0, 1), (.94, .34), (1, 0)], 'round': [(-1, 0), (-.86, .5), (-.5, .87), (0, 1), (.5, .87), (.86, .5), (1, 0)],
            'flat': [(-1, 0), (-1, .55), (-.82, 1), (.82, 1), (1, .55), (1, 0)], 'lens': [(-1, 0), (-.55, .62), (0, 1), (.55, .62), (1, 0), (.55, -.62), (0, -1), (-.55, -.62)],
            'vane': [(-1, 0), (-.96, .3), (-.16, .62), (-.1, 1), (.1, 1), (.16, .62), (.96, .3), (1, 0)]}[sec]
    for i, (p, (t, b, u, k)) in enumerate(zip(pts, F)):
        x = i / max(1, n - 1); ww, hh = max(1e-3, W(x)), max(1e-3, H(x))
        rings.append([p + b * (q[0] * ww) + u * (q[1] * hh) for q in prof])
    g = grid(rings, closed_u=True, m=m)
    if caps: g.join(cap(rings[0], m, flip=True)); g.join(cap(rings[-1], m))
    return g


def taper(t0=0.12, t1=0.35, k0=0.0, k1=0.0):
    """Anchura relativa: crece desde k0 en el primer tramo t0 y se afila hasta k1 en el último tramo t1."""
    def f(t):
        a = k0 + (1 - k0) * sin(pi / 2 * clamp(t / t0)) if t0 > 0 else 1.0
        b = k1 + (1 - k1) * sin(pi / 2 * clamp((1 - t) / t1)) if t1 > 0 else 1.0
        return min(a, b)
    return f


def cbox(M, sx, sy, sz, c=0.0, m=0):
    """Caja centrada en M con las aristas achaflanadas (c)."""
    g = Geo(); x, y, z = sx / 2, sy / 2, sz / 2
    if c <= 0:
        vs = [M @ V((i, j, k)) for k in (-z, z) for (i, j) in ((-x, -y), (x, -y), (x, y), (-x, y))]
        g.add(vs, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m); return g
    c = min(c, x * .98, y * .98, z * .98)
    def ring(X, Y, Z): return [M @ V(q) for q in ((-X + c, -Y, Z), (X - c, -Y, Z), (X, -Y + c, Z), (X, Y - c, Z), (X - c, Y, Z), (-X + c, Y, Z), (-X, Y - c, Z), (-X, -Y + c, Z))]
    r0 = [M @ V(q) for q in ((-x + c, -y + c, -z), (x - c, -y + c, -z), (x - c, -y + c, -z), (x - c, y - c, -z), (x - c, y - c, -z), (-x + c, y - c, -z), (-x + c, y - c, -z), (-x + c, -y + c, -z))]
    r3 = [v + (M.to_3x3() @ V((0, 0, 2 * z))) for v in r0]
    r1, r2 = ring(x, y, -z + c), ring(x, y, z - c)
    g.join(grid([r0, r1, r2, r3], closed_u=True, m=m))
    g.join(cap([r0[0], r0[1], r0[3], r0[5]], m, flip=True)); g.join(cap([r3[0], r3[1], r3[3], r3[5]], m)); return g


def revolve(prof, n=48, c=(0, 0, 0), axis=(0, 0, 1), xdir=None, a0=0.0, a1=2 * pi, m=0, squash=1.0, cap0=False, cap1=False):
    """Revolución de un perfil [(radio, altura)] alrededor de «axis» por el punto c. m: material o función (tramo de perfil)."""
    z = V(axis).normalized(); x = V(xdir) if xdir else (V((1, 0, 0)) if abs(z.x) < 0.9 else V((0, 1, 0)))
    x = (x - z * x.dot(z)).normalized(); y = z.cross(x); full = abs(a1 - a0 - 2 * pi) < 1e-6; c = V(c); rows = []
    for (r, h) in prof:
        k = n if full else n + 1
        rows.append([c + z * h + x * (r * cos(a0 + (a1 - a0) * i / n)) + y * (r * squash * sin(a0 + (a1 - a0) * i / n)) for i in range(k)])
    g = grid(rows, closed_u=full, m=(lambda i, j: m(i)) if callable(m) else m)
    if cap0: g.join(cap(rows[0], m(0) if callable(m) else m, flip=True))
    if cap1: g.join(cap(rows[-1], m(len(prof) - 2) if callable(m) else m))
    return g


def basis(o, z, x=None):
    """Matriz con origen o, eje Z = z y X lo más cerca posible de x."""
    z = V(z).normalized(); x = V(x) if x is not None else (V((1, 0, 0)) if abs(z.x) < 0.9 else V((0, 1, 0)))
    x = (x - z * x.dot(z)).normalized(); y = z.cross(x); M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = V(o); return M


def wall_basis(o, normal, up=(0, 0, 1)):
    """Matriz para pegar piezas a una pared: Z local = normal (hacia fuera), Y local = arriba, X local = a la derecha mirando la pared desde fuera."""
    z = V(normal).normalized(); y = V(up); y = (y - z * y.dot(z)).normalized(); x = y.cross(z)
    M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = V(o); return M


def area2(poly): return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly))) / 2

def inset2(poly, d):
    """Contorno cerrado desplazado hacia dentro d (antihorario), con ingletes limitados."""
    n = len(poly); out = []
    for i in range(n):
        p0, p1, p2 = V((*poly[i - 1], 0)), V((*poly[i], 0)), V((*poly[(i + 1) % n], 0))
        d0, d1 = (p1 - p0), (p2 - p1)
        d0 = d0.normalized() if d0.length > 1e-9 else V((1, 0, 0)); d1 = d1.normalized() if d1.length > 1e-9 else d0
        n0, n1 = V((-d0.y, d0.x, 0)), V((-d1.y, d1.x, 0)); b = n0 + n1
        b = b.normalized() if b.length > 1e-6 else n0
        k = d / max(0.38, b.dot(n0)); out.append((p1.x + b.x * k, p1.y + b.y * k))
    return out


def plate(outline, z0, z1, bev=0.0, holes=(), m=0, back=False, dome=0.0):
    """Placa plana de contorno 2D (con agujeros) entre z0 y z1, con el canto de arriba biselado «bev». Coordenadas locales (x, y, z)."""
    g = Geo(); loops = [list(outline) if area2(outline) > 0 else list(reversed(outline))] + [list(h) if area2(h) < 0 else list(reversed(h)) for h in holes]
    tops = []
    for k, L in enumerate(loops):
        n = len(L); lo = [V((x, y, z0)) for x, y in L]
        if bev > 0:
            hi = [V((x, y, z1 - bev)) for x, y in L]; T = inset2(L, bev); tp = [V((x, y, z1)) for x, y in T]; g.join(grid([lo, hi, tp], closed_u=True, m=m))
        else: T = L; tp = [V((x, y, z1)) for x, y in L]; g.join(grid([lo, tp], closed_u=True, m=m))
        tops.append(tp)
    def face(loops3, flip):
        flat = [p for L in loops3 for p in L]
        if len(loops3) == 1 and len(flat) <= 4: tr = [tuple(range(len(flat)))]
        else: tr = tessellate_polygon(loops3)
        out = []
        for t in tr:
            a, b, c = (flat[t[0]], flat[t[1]], flat[t[2]]); up = (b - a).cross(c - a).z > 0
            out.append(tuple(t) if up != flip else tuple(reversed(t)))
        g.add(flat, out, m)
    face(tops, False)
    if back: face([[V((x, y, z0)) for x, y in L] for L in loops], True)
    return g


def polygon(pts3, holes=(), m=0, up=(0, 0, 1)):
    """Cara plana (o casi) de contorno 3D con agujeros, triangulada y orientada hacia «up»."""
    g = Geo(); loops = [[V(p) for p in pts3]] + [[V(p) for p in h] for h in holes]; flat = [p for L in loops for p in L]; out = []
    for t in tessellate_polygon(loops):
        a, b, c = flat[t[0]], flat[t[1]], flat[t[2]]; nn = (b - a).cross(c - a)
        if nn.length < 1e-9: continue
        out.append(tuple(t) if nn.dot(V(up)) > 0 else tuple(reversed(t)))
    g.add(flat, out, m); return g


def offset_path(pts, d):
    """Camino en planta desplazado d hacia fuera (t × z), punto a punto y con ingletes."""
    F = frames(pts, V((0, 0, 1))); dd = d if isinstance(d, (list, tuple)) else [d] * len(pts)
    return [p + b * (dd[i] * k) for i, (p, (t, b, u, k)) in enumerate(zip(pts, F))]


# ------------------------------------------------------------------------------------------------ salida a Blender
def collection(name, parent='Super_Airship'):
    if name in COLL: return COLL[name]
    c = bpy.data.collections.new(name)
    (COLL[parent] if parent in COLL else bpy.context.scene.collection).children.link(c); COLL[name] = c; return c


def orient(bm, outward=None):
    """Orienta cada isla de caras hacia fuera. Las cerradas, por su volumen con signo; las abiertas también, tapando su borde con un
    abanico desde el centro del borde (las medias piezas, desde el plano del espejo). Con «outward», las abiertas se guían por él:
    'axis' (lejos del eje), 'in' (hacia el eje), 'up' (hacia arriba), 'pit' (foso: suelos hacia arriba, paredes hacia el eje) o un punto interior (a, s, h).
    Las chapas planas sin canto no tienen volumen: hacia arriba o lejos del eje."""
    bm.faces.ensure_lookup_table(); bm.faces.index_update(); bm.normal_update(); seen = set()
    for f0 in bm.faces:
        if f0.index in seen: continue
        st, isl = [f0], []; seen.add(f0.index); edge = []
        while st:
            f = st.pop(); isl.append(f)
            for e in f.edges:
                if len(e.link_faces) == 1: edge.append(e)
                for g2 in e.link_faces:
                    if g2.index not in seen: seen.add(g2.index); st.append(g2)
        cut = [e for e in edge if all(abs(v.co.x) < 1e-2 for v in e.verts)]; free = [e for e in edge if e not in set(cut)] if cut else edge
        area = sum(f.calc_area() for f in isl) or 1e-9; ref = free or edge
        if ref: L = [(e.calc_length(), (e.verts[0].co + e.verts[1].co) / 2) for e in ref]; c = sum((m * l for l, m in L), V((0, 0, 0))) / (sum(l for l, m in L) or 1e-9)
        else: c = isl[0].verts[0].co.copy()
        if cut: c.x = 0.0
        vol = 0.0
        for f in isl:
            v = [l.vert.co - c for l in f.loops]
            for q in range(1, len(v) - 1): vol += v[0].dot(v[q].cross(v[q + 1])) / 6
        if not free or (outward is None and abs(vol) > 1e-3 * area ** 1.5): tot = vol
        else:
            tot = 0.0; flat = sum(abs(f.normal.z) * f.calc_area() for f in isl) / area > .5
            for f in isl:
                q = f.calc_center_median()
                if outward == 'up' or (outward in (None, 'pit') and flat): d = V((0, 0, 1))
                elif outward in ('pit', 'in'): d = V((-1 if q.x > 0 else 1, 0, 0))
                elif outward in ('axis', None): d = (q - V((0.0, q.y, -60.0))).normalized()
                else: d = (q - P(*outward)).normalized()
                tot += f.calc_area() * f.normal.dot(d)
        if tot < 0: bmesh.ops.reverse_faces(bm, faces=isl)


def emit(name, geo, mats, coll, mirror=False, sharp=34, bevel=None, recalc=True, outward=None, solid=None, smooth=True, weld=1e-3, uvs=None, subsurf=0, xf=None):
    """Crea el objeto en metros. mirror: modificador Espejo en X. bevel: (ancho px, segmentos). outward: ver orient(). sharp: ángulo (grados) a partir del cual la arista es viva. xf: otra matriz en vez de TO_WORLD (piezas con su propio origen)."""
    if ONLY is not None and coll not in ONLY: return None
    if not geo.f: return None
    me = bpy.data.meshes.new(name); me.from_pydata([v[:] for v in geo.v], [], geo.f)
    mats = [mats] if isinstance(mats, str) else mats
    for mt in mats: me.materials.append(MATS.get(mt) or bpy.data.materials.get(mt))
    me.polygons.foreach_set('material_index', geo.m)
    if uvs is not None:
        lay = me.uv_layers.new(name='UVMap'); idx = [i for f in geo.f for i in f]
        lay.data.foreach_set('uv', [c for i in idx for c in uvs[i]])
    bm = bmesh.new(); bm.from_mesh(me)
    if weld: bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    if mirror and any(v.co.x < -1e-3 for v in bm.verts):          # lo que cruza el eje se corta: el espejo lo cierra sin caras repetidas
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-4, plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(abs(v.co.x) < 1e-4 for v in f.verts)], context='FACES')
    if recalc: bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if recalc or outward is not None: orient(bm, outward)
    bm.to_mesh(me); bm.free(); me.transform(TO_WORLD if xf is None else xf)
    me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons))
    if smooth and sharp is not None: me.set_sharp_from_angle(angle=rad(sharp))
    me.update(); ob = bpy.data.objects.new(name, me); collection(coll).objects.link(ob)
    if mirror:
        md = ob.modifiers.new('Mirror', 'MIRROR'); md.use_axis[0] = True; md.use_clip = True; md.merge_threshold = 0.002; md.use_mirror_merge = True
    if solid:
        md = ob.modifiers.new('Solidify', 'SOLIDIFY'); md.thickness = solid * S; md.offset = 0.0
    if bevel:
        md = ob.modifiers.new('Bevel', 'BEVEL'); md.width = bevel[0] * S; md.segments = bevel[1]; md.limit_method = 'ANGLE'; md.angle_limit = rad(38)
        md.use_clamp_overlap = True; md.harden_normals = True
    if subsurf:
        md = ob.modifiers.new('Subdivision', 'SUBSURF'); md.levels = subsurf; md.render_levels = subsurf
    return ob


def tri_count(objs=None):
    """Triángulos reales (con los modificadores) por objeto."""
    dg = bpy.context.evaluated_depsgraph_get(); out = {}
    for o in (objs or bpy.data.objects):
        if o.type != 'MESH': continue
        e = o.evaluated_get(dg); me = e.to_mesh(); out[o.name] = sum(len(p.vertices) - 2 for p in me.polygons); e.to_mesh_clear()
    return out
