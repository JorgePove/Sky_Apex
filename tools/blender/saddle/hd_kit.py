"""Herramientas de la silla definitiva (detail_saddle.py): cada pieza se hace a la vez en alta (colección «Saddle_Hi», para hornear) y en ligera
(«Saddle_Lo», la del juego, con sus UV en metros). Cada objeto lleva en sus propiedades «group» (alta y ligera del mismo grupo se hornean juntas,
lejos de las demás) y «set» (la textura: hard o soft). Todo con numpy: las piezas de alta suman millones de triángulos."""
import bpy, bmesh
import numpy as np
from math import pi, sin, cos, radians as rad, sqrt
from mathutils import Vector as V, Matrix


def sst(a, b, x): t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def gs(A, sig, axis=0):
    """Suaviza con una gaussiana a lo largo de un eje, sin mover los extremos."""
    A = np.moveaxis(np.asarray(A, float), axis, 0); n = len(A); r = min(int(3 * sig + 1), n - 1); k = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2); k /= k.sum()
    E = np.concatenate([2 * A[:1] - A[r:0:-1], A, 2 * A[-1:] - A[-2:-r - 2:-1]]); out = sum(k[i] * E[i:i + n] for i in range(2 * r + 1)); return np.moveaxis(out, 0, axis)


def gs_loop(A, sig):
    n = len(A); r = min(int(3 * sig + 1), n - 1); k = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2); k /= k.sum(); return sum(k[i + r] * np.roll(A, i, 0) for i in range(-r, r + 1))


def arr(P): return np.array([tuple(p) for p in P], float)
def cum(P): return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])


def resamp(P, n, extra=None):
    """n puntos a la misma distancia sobre la polilínea (extra: otros valores por punto que se llevan igual)."""
    P = arr(P) if not isinstance(P, np.ndarray) else P; d = cum(P); t = np.linspace(0, d[-1], n); f = lambda A: np.stack([np.interp(t, d, A[:, k]) for k in range(A.shape[1])], 1)
    return f(P) if extra is None else (f(P), f(np.asarray(extra, float)))


def resamp_at(P, t, extra=None):
    """Como resamp, en las distancias t (de 0 a 1)."""
    d = cum(P); f = lambda A: np.stack([np.interp(t * d[-1], d, A[:, k]) for k in range(A.shape[1])], 1); return (f(P), None if extra is None else f(np.asarray(extra, float)))


def unit(A): A = np.asarray(A, float); return A / np.maximum(np.linalg.norm(A, axis=-1, keepdims=True), 1e-12)


def noise(x, y, freq, seed=0):
    """Ruido de valores en 2D, de -1 a 1."""
    x, y = np.asarray(x, float) * freq, np.asarray(y, float) * freq; rng = np.random.default_rng(seed); G = rng.random((256, 256)) * 2 - 1
    i, j = np.floor(x).astype(int), np.floor(y).astype(int); u, v = x - i, y - j; u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v); g = lambda a, b: G[(i + a) & 255, (j + b) & 255]
    return (g(0, 0) * (1 - u) + g(1, 0) * u) * (1 - v) + (g(0, 1) * (1 - u) + g(1, 1) * u) * v


def fbm(x, y, freq, oct=4, seed=0): return sum(noise(x, y, freq * 2 ** k, seed + k) * 0.5 ** k for k in range(oct)) / (2 - 0.5 ** (oct - 1))


def poly_dist(X, Y, pts):
    """Distancia de cada (X, Y) a una polilínea."""
    pts = np.asarray(pts, float); D = np.full(X.shape, 1e9)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
        if L < 1e-14: continue
        t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L, 0, 1); D = np.minimum(D, (X - ax - t * dx) ** 2 + (Y - ay - t * dy) ** 2)
    return np.sqrt(D)


def round_rect(X, Y, cx, cy, hx, hy, r):
    """Distancia con signo a un rectángulo de esquinas redondas (negativa dentro)."""
    qx, qy = np.abs(X - cx) - hx + r, np.abs(Y - cy) - hy + r; return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def fillet(prof, radius=0.0012, n=3, ang=20):
    """Redondea las esquinas de un perfil (para la versión de alta)."""
    P = [np.array(p, float) for p in prof]; out = [P[0]]
    for a, b, c in zip(P[:-2], P[1:-1], P[2:]):
        u, v = a - b, c - b; lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        if lu < 1e-9 or lv < 1e-9: continue
        turn = np.degrees(np.arccos(np.clip(-(u @ v) / (lu * lv), -1, 1)))
        if turn < ang: out.append(b); continue
        d = min(radius, 0.45 * lu, 0.45 * lv); p0, p1 = b + u / lu * d, b + v / lv * d
        for t in np.linspace(0, 1, n + 1): out.append((1 - t) ** 2 * p0 + 2 * t * (1 - t) * b + t * t * p1)
    return [tuple(p) for p in out] + [tuple(P[-1])]


def np_mesh(name, verts, loops, sizes, uv=None, midx=None, smooth=True):
    """Malla desde arrays: loops, los índices de vértice seguidos; sizes, cuántos tiene cada cara."""
    me = bpy.data.meshes.new(name); verts = np.asarray(verts, np.float32); loops = np.asarray(loops, np.int32).ravel(); sizes = np.asarray(sizes, np.int32)
    me.vertices.add(len(verts)); me.vertices.foreach_set('co', verts.ravel()); me.loops.add(len(loops)); me.loops.foreach_set('vertex_index', loops)
    me.polygons.add(len(sizes)); me.polygons.foreach_set('loop_start', np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int32))
    if midx is not None: me.polygons.foreach_set('material_index', np.asarray(midx, np.int32))
    me.update(calc_edges=True)
    if uv is not None: l = me.uv_layers.new(name='UVMap'); l.data.foreach_set('uv', np.asarray(uv, np.float32).ravel())
    me.polygons.foreach_set('use_smooth', np.full(len(sizes), smooth)); me.validate(); me.update(); return me


class Kit:
    """Registro de piezas y constructores de los dos niveles."""
    def __init__(self, M):
        self.M = M; self.cols = {}; self.isl = 0; self.count = {}
        for n in ('Saddle_Hi', 'Saddle_Lo'): c = bpy.data.collections.new(n); bpy.context.scene.collection.children.link(c); self.cols[n] = c

    def put(self, me, kind, group, sett='hard', mats=('lacquer',), boost=1.0, smart=False):
        o = bpy.data.objects.new(me.name, me); self.cols['Saddle_Hi' if kind == 'hi' else 'Saddle_Lo'].objects.link(o); o['group'], o['set'], o['boost'], o['smart'] = group, sett, float(boost), bool(smart)
        for m in ([mats] if isinstance(mats, str) else mats): me.materials.append(self.M[m])
        return o

    def offset(self): self.isl += 1; return np.array([(self.isl % 100) * 5.0, (self.isl // 100) * 5.0])

    # ------------------------------------------------------------------ rejillas
    def grid(self, kind, group, name, P, mat, closed=False, out=None, sett='hard', boost=1.0, cut_u=(), cut_v=(), maxlen=0.95, caps=(False, False), midx=None, loop=False, follow=None, scale_v=None):
        """Superficie de puntos P[u][v]. closed: v se cierra (tubo); loop: u se cierra. out: hacia dónde mira (vector, o None en los tubos). En la ligera, UV en
        metros, cortadas en cut_u, cut_v y cada maxlen; scale_v: un factor de tamaño de textura por tramo de v."""
        P = np.asarray(P, float)
        if loop: P = np.concatenate([P, P[:1]])
        nu, nv = P.shape[:2]; cols = nv if closed else nv - 1; I, J = np.meshgrid(np.arange(nu - 1), np.arange(cols), indexing='ij'); J2 = (J + 1) % nv
        Q = np.stack([I * nv + J, I * nv + J2, (I + 1) * nv + J2, (I + 1) * nv + J], -1)
        c = (P[I, J] + P[I + 1, J2]) / 2; ref = c - P.mean(1)[I] if out is None else np.broadcast_to(np.asarray(out(c) if callable(out) else out, float), c.shape)
        n2 = np.cross(P[I, J2] - P[I, J], P[I + 1, J] - P[I, J]); flip = np.sum(n2 * ref) < 0
        order = [0, 3, 2, 1] if flip else [0, 1, 2, 3]; quads = Q[..., order].reshape(-1, 4); uv = None; verts = [P.reshape(-1, 3)]; loops = [quads.ravel()]; sizes = [np.full(len(quads), 4)]; mi = [np.zeros(len(quads), int) if midx is None else np.asarray(midx).ravel()]
        if kind == 'lo':
            W = np.concatenate([P, P[:, :1]], 1) if closed else P; cv = np.concatenate([np.zeros((nu, 1)), np.cumsum(np.linalg.norm(np.diff(W, axis=1), axis=2), 1)], 1)
            cu = np.concatenate([np.zeros((1, W.shape[1])), np.cumsum(np.linalg.norm(np.diff(W, axis=0), axis=2), 0)], 0); UV = np.zeros((nu - 1, cols, 4, 2)); du = [(0, 0), (0, 1), (1, 1), (1, 0)]
            tot = cu.mean(1)[-1]; cu_ = sorted(set([0, nu - 1, *cut_u])); marks = []
            for a, b in zip(cu_[:-1], cu_[1:]):
                L = cu[b].mean() - cu[a].mean(); k = max(1, int(np.ceil(L / maxlen))); marks += [a + int(round((b - a) * i / k)) for i in range(k)]
            marks = sorted(set(marks + [nu - 1])); vv = sorted(set([0, cols, *cut_v]))
            for a, b in zip(marks[:-1], marks[1:]):
                for q, (va, vb) in enumerate(zip(vv[:-1], vv[1:])):
                    o = self.offset(); vm = (va + vb) // 2; sc = 1.0 if scale_v is None else scale_v[q]
                    for k, (di, dj) in enumerate(du):
                        ii, jj = np.arange(a, b)[:, None] + di, np.arange(va, vb)[None, :] + dj; ii, jj = np.broadcast_arrays(ii, jj)
                        UV[a:b, va:vb, k, 0] = (cu[ii, vm] - cu[a, vm]) * sc + o[0]; UV[a:b, va:vb, k, 1] = (cv[ii, jj] - cv[ii, vm]) * sc + o[1]
            uv = [UV[:, :, order].reshape(-1, 2)]
        fol = [np.repeat(np.asarray(follow, float) if not loop else np.append(follow, follow[0]), nv)] if follow is not None else None; nver = nu * nv
        if closed:
            for end, on in enumerate(caps):
                if not on: continue
                r = P[0 if end == 0 else -1]; ce = r.mean(0); base = (0 if end == 0 else (nu - 1) * nv); t = unit(P[0].mean(0) - P[1].mean(0)) if end == 0 else unit(P[-1].mean(0) - P[-2].mean(0))
                j = np.arange(nv); j2 = (j + 1) % nv; f = np.stack([np.full(nv, nver), base + j, base + j2], -1); nn = np.cross(r[j] - ce, r[j2] - ce).sum(0)
                if nn @ t < 0: f = f[:, [0, 2, 1]]; j, j2 = j2, j
                verts.append(ce[None]); loops.append(f.ravel()); sizes.append(np.full(nv, 3)); mi.append(np.zeros(nv, int)); nver += 1
                if fol is not None: fol.append(np.array([follow[0 if end == 0 else -1]]))
                if uv is not None:
                    x = unit(r[0] - ce); y = np.cross(t, x); o = self.offset(); pr = lambda q: np.stack([(q - ce) @ x, (q - ce) @ y], -1) + o; uv.append(np.stack([np.broadcast_to(o, (nv, 2)), pr(r[j]), pr(r[j2])], 1).reshape(-1, 2))
        me = np_mesh(name, np.concatenate(verts), np.concatenate(loops), np.concatenate(sizes), np.concatenate(uv) if uv else None, np.concatenate(mi))
        if fol is not None: a = me.attributes.new('Follow', 'FLOAT', 'POINT'); a.data.foreach_set('value', np.concatenate(fol).astype(np.float32))
        if loop: bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bm.to_mesh(me); bm.free()
        if any(caps) and closed: me.set_sharp_from_angle(angle=rad(62))
        return self.put(me, kind, group, sett, mat, boost)

    def surface(self, group, name, fn, mat, lo, hi, hi_fn=None, **k):
        """La misma superficie en ligera y en alta: fn(nu, nv) -> P; hi_fn(P) -> P con el relieve (o (P, materiales por cara))."""
        self.grid('lo', group, name, fn(*lo), mat, **k); P = fn(*hi); mi = None
        if hi_fn is not None: P = hi_fn(P)
        if isinstance(P, tuple): P, mi = P
        k = {a: b for a, b in k.items() if a in ('closed', 'out', 'sett', 'caps', 'loop')}; return self.grid('hi', group, name + '_HD', P, mat, midx=mi, **k)

    # ------------------------------------------------------------------ barridos
    @staticmethod
    def rings(pts, ups, prof, scale, loop):
        n = len(pts); t = unit(np.roll(pts, -1, 0) - np.roll(pts, 1, 0)) if loop else unit(np.gradient(pts, axis=0)); u = unit(ups - t * np.sum(ups * t, 1, keepdims=True)); b = np.cross(t, u); prof = np.asarray(prof, float)
        if prof.ndim == 2: prof = np.broadcast_to(prof, (n, *prof.shape))
        return pts[:, None] + (b[:, None] * prof[..., :1] + u[:, None] * prof[..., 1:]) * np.asarray(scale).reshape(-1, 1, 1)

    @staticmethod
    def carry(pts, up0=None):
        """Transporta un «arriba» a lo largo de la curva, sin giros raros."""
        t = unit(np.gradient(pts, axis=0))
        if up0 is None: up0 = (0, 0, 1) if abs(unit(pts[-1] - pts[0])[2]) < 0.9 else (0, 1, 0)
        u = np.array(up0, float); out = []
        for k in range(len(pts)): u = u - t[k] * (u @ t[k]); u = u / max(np.linalg.norm(u), 1e-9); out.append(u.copy())
        return np.array(out)

    def tube(self, group, name, pts, prof, mat, lo, hi, ups=None, scale=None, mod=None, loop=False, caps=(True, True), up0=None, only=None, follow=None, ends=0.0, **k):
        """Perfil (radio, o función: número de lados -> puntos (x, y)) a lo largo de pts; lo y hi: (tramos, lados). scale(t): grosor; mod(t, ángulo): relieve solo en la de alta;
        ends: puntas redondeadas en esa longitud."""
        pts = arr(pts) if not isinstance(pts, np.ndarray) else pts; pf = (lambda n: [(prof * cos(2 * pi * j / n), prof * sin(2 * pi * j / n)) for j in range(n)]) if isinstance(prof, (int, float)) else prof
        src = np.concatenate([pts, pts[:1]]) if loop else pts; ups0 = None if ups is None else (arr(ups) if not isinstance(ups, np.ndarray) else ups); ups0 = ups0 if ups0 is None or not loop else np.concatenate([ups0, ups0[:1]])
        for kind, (n, m) in (('lo', lo), ('hi', hi)):
            if only and kind != only: continue
            t = np.linspace(0, 1, n + (1 if loop else 0)); rnd = None
            if ends: L = cum(src)[-1]; a = ends / L * (1 - np.cos(np.linspace(0, pi / 2, 9 if kind == 'hi' else 3)))[:-1]; t = np.concatenate([a, np.linspace(ends / L, 1 - ends / L, n), 1 - a[::-1]]); n = len(t); rnd = np.sqrt(np.clip(1 - (1 - np.minimum(1, np.minimum(t, 1 - t) * L / ends)) ** 2, 0.03, 1))
            q, u = resamp_at(src, t, ups0)
            if loop: q = q[:-1]; u = u[:-1] if u is not None else None
            if u is None: u = self.carry(q, up0)
            t = t[:n]; sc = np.ones(n) if scale is None else np.array([scale(x) for x in t]); sc = sc if rnd is None else sc * rnd; pr = np.asarray(pf(m), float)
            if kind == 'hi' and mod is not None: pr = pr[None] * np.asarray(mod(t[:, None], (np.arange(len(pr)) / len(pr))[None]))[..., None]
            R = self.rings(q, unit(u), pr, sc, loop); f = None if follow is None else np.interp(t, np.linspace(0, 1, len(follow)), follow)
            kw = {a: b for a, b in k.items() if kind == 'lo' or a in ('sett',)}; o = self.grid(kind, group, name + ('_HD' if kind == 'hi' else ''), R, mat, closed=True, caps=(False, False) if loop else caps, loop=loop, follow=f if kind == 'lo' else None, **kw)
        return o

    # ------------------------------------------------------------------ tornos
    def lathe(self, kind, group, name, Mx, prof, seg, mat, sett='hard', boost=1.0, a0=0.0):
        """Perfil (radio, altura) de abajo a arriba por fuera. UV: las paredes, desenrolladas; las caras planas, en disco."""
        Mx = np.array(Mx); prof = [(max(0.0, r), z) for r, z in prof]; n = len(prof); ang = a0 + 2 * pi * np.arange(seg) / seg; verts, idx = [], []
        for r, z in prof:
            if r < 1e-6: idx.append(np.full(seg, len(verts))); verts.append((0, 0, z))
            else: idx.append(np.arange(len(verts), len(verts) + seg)); verts += [(r * cos(a), r * sin(a), z) for a in ang]
        verts = np.array(verts) @ Mx[:3, :3].T + Mx[:3, 3]; loops, sizes, uv = [], [], []; runs = []
        for k in range(n - 1):
            dr, dz = prof[k + 1][0] - prof[k][0], prof[k + 1][1] - prof[k][1]; flat = abs(dz) < abs(dr) * 0.9
            if runs and runs[-1][0] == flat and not (flat and dr * runs[-1][3] < 0): runs[-1][2] = k + 1
            else: runs.append([flat, k, k + 1, dr])
        for flat, a, b, _ in runs:
            o = self.offset(); sl = 0.0; R = max(prof[k][0] for k in range(a, b + 1)); w = 2 * pi * R; s = 1 if prof[b][0] < prof[a][0] else -1
            for k in range(a, b):
                (r0, z0), (r1, z1) = prof[k], prof[k + 1]; L = sqrt((r1 - r0) ** 2 + (z1 - z0) ** 2)
                for j in range(seg):
                    j2 = (j + 1) % seg; c = [(idx[k][j], r0, j, sl), (idx[k][j2], r0, j + 1, sl), (idx[k + 1][j2], r1, j + 1, sl + L), (idx[k + 1][j], r1, j, sl + L)]
                    if r0 < 1e-6: c.pop(1)
                    elif r1 < 1e-6: c.pop(2)
                    loops += [x[0] for x in c]; sizes.append(len(c))
                    if kind == 'lo': uv += [(o[0] + x[1] * cos(2 * pi * x[2] / seg), o[1] + s * x[1] * sin(2 * pi * x[2] / seg)) for x in c] if flat else [(o[0] + w * x[2] / seg, o[1] + x[3]) for x in c]
                sl += L
        me = np_mesh(name, verts, loops, sizes, uv if kind == 'lo' else None); me.set_sharp_from_angle(angle=rad(48 if kind == 'lo' else 60)); return self.put(me, kind, group, sett, mat, boost)

    def turn(self, group, name, Mx, prof, mat, seg=(24, 72), fil=0.0012, only=None, a0=0.0, hi_prof=None, **k):
        if only != 'hi': self.lathe('lo', group, name, Mx, prof, seg[0], mat, a0=a0, **k)
        if only != 'lo': return self.lathe('hi', group, name + '_HD', Mx, fillet(hi_prof or prof, fil), seg[1], mat, a0=a0, **{a: b for a, b in k.items() if a == 'sett'})

    # ------------------------------------------------------------------ bloques y piezas sueltas
    def solid(self, group, name, build, mat, bev=0.0015, lo_bev=True, sett='hard', boost=1.0, only=None, ang=32):
        """build(bm) llena un bmesh; en la de alta, cantos redondeados; en la ligera, un chaflán (o nada)."""
        for kind in ('lo', 'hi'):
            if only and kind != only: continue
            bm = bmesh.new(); build(bm); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); seg = 3 if kind == 'hi' else 1
            if bev and (kind == 'hi' or lo_bev):
                e = [x for x in bm.edges if len(x.link_faces) == 2 and x.calc_face_angle(0) > rad(ang)]; bmesh.ops.bevel(bm, geom=e, offset=bev, segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True)
            me = bpy.data.meshes.new(name + ('_HD' if kind == 'hi' else '')); bm.to_mesh(me); bm.free(); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.set_sharp_from_angle(angle=rad(50 if kind == 'lo' else 40)); me.update()
            o = self.put(me, kind, group, sett, mat, boost, smart=kind == 'lo')
            if kind == 'hi': w = o.modifiers.new('WN', 'WEIGHTED_NORMAL'); w.keep_sharp = True
        return o

    def box(self, group, name, Mx, size, mat, **k): return self.solid(group, name, lambda bm: bmesh.ops.create_cube(bm, size=1.0, matrix=Mx @ Matrix.Diagonal((*size, 1))), mat, **k)

    def prism(self, group, name, Mx, pts, z0, z1, mat, **k):
        def go(bm):
            a = [bm.verts.new(Mx @ V((x, y, z0))) for x, y in pts]; b = [bm.verts.new(Mx @ V((x, y, z1))) for x, y in pts]; n = len(pts); bm.faces.new(a[::-1]); bm.faces.new(b)
            for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
        return self.solid(group, name, go, mat, **k)

    # ------------------------------------------------------------------ detalles repetidos (solo en la de alta)
    PROTO = {}

    def inst(self, group, name, proto, mats, mat, sett='hard'):
        """Copias de una pieza pequeña (remache, tornillo, puntada), colocadas con matrices."""
        if not mats: return
        vs, fs = self.proto(proto); X = np.array([np.array(m) for m in mats]); P = np.einsum('kab,nb->kna', X[:, :3, :3], vs) + X[:, None, :3, 3]; n, k = len(vs), len(X)
        off = (np.arange(k) * n)[:, None]; loops = np.concatenate([(np.asarray(f)[None] + off) for f in fs], 1).ravel() if len(fs) < 400 else None
        sizes = np.tile([len(f) for f in fs], k); me = np_mesh(name, P.reshape(-1, 3), loops, sizes); me.set_sharp_from_angle(angle=rad(45)); return self.put(me, 'hi', group, sett, mat)

    def proto(self, name):
        if name in self.PROTO: return self.PROTO[name]
        def turned(prof, seg):
            vs, fs, rows = [], [], []
            for r, z in prof:
                if r < 1e-6: rows.append([len(vs)] * seg); vs.append((0, 0, z))
                else: rows.append(list(range(len(vs), len(vs) + seg))); vs += [(r * cos(2 * pi * j / seg), r * sin(2 * pi * j / seg), z) for j in range(seg)]
            for a, b in zip(rows[:-1], rows[1:]):
                for j in range(seg):
                    f = []; [f.append(x) for x in (a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j]) if x not in f]; fs.append(f)
            return np.array(vs, float), fs
        if name == 'rivet': p = turned([(1.18, -0.25), (1.18, 0.06), (1.02, 0.12), (0.95, 0.32), (0.78, 0.52), (0.48, 0.66), (0, 0.72)], 18)
        elif name == 'bolt': p = turned([(1.55, -0.2), (1.55, 0.10), (1.45, 0.18), (1.02, 0.18), (1.0, 0.2), (1.0, 0.72), (0.86, 0.86), (0, 0.90)], 6)
        elif name == 'screw': p = turned([(1.1, -0.2), (1.1, 0.16), (1.0, 0.30), (0.75, 0.40), (0, 0.44)], 18)
        elif name == 'slot': v = np.array([(x, y, z) for x in (-0.95, 0.95) for y in (-0.14, 0.14) for z in (0.0, 0.46)], float); p = (v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3), (0, 2, 6, 4)])
        elif name == 'disc': p = turned([(1, -0.5), (1, 0), (0, 0)], 20)
        elif name == 'stitch':                                                               # cápsula a lo largo de x, de -1 a 1; y, z: grosor
            vs, fs, rows = [], [], []; seg = 8
            for x, r in ((-1, 0), (-0.94, 0.55), (-0.75, 0.9), (-0.3, 1), (0.3, 1), (0.75, 0.9), (0.94, 0.55), (1, 0)):
                if r == 0: rows.append([len(vs)] * seg); vs.append((x, 0, -0.35))
                else: rows.append(list(range(len(vs), len(vs) + seg))); vs += [(x, r * cos(2 * pi * j / seg), r * sin(2 * pi * j / seg) + 0.45 * (1 - x * x) - 0.35) for j in range(seg)]
            for a, b in zip(rows[:-1], rows[1:]):
                for j in range(seg): f = []; [f.append(q) for q in (a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j]) if q not in f]; fs.append(f)
            p = (np.array(vs, float), fs)
        self.PROTO[name] = p; return p

    @staticmethod
    def frame(p, n, x=None, s=1.0):
        """Matriz en p con Z = n (y X hacia x), a escala s (número o terna)."""
        n = V(n).normalized(); x = V(x) if x is not None else (V((1, 0, 0)) if abs(n.x) < 0.9 else V((0, 1, 0))); x = x - n * x.dot(n); x.normalize(); M = Matrix((x, n.cross(x), n)).transposed().to_4x4(); M.translation = V(p)
        return M @ Matrix.Diagonal((*((s,) * 3 if isinstance(s, (int, float)) else s), 1))

    def rivets(self, group, name, pn, r, mat='gold', proto='rivet', sett='hard', spin=0):
        ms = [self.frame(p, n, (cos(i * spin), sin(i * spin), 0.3) if spin else None, r) for i, (p, n) in enumerate(pn)]; self.inst(group, name, proto, ms, mat, sett)
        if proto == 'screw': self.inst(group, name + '_Slot', 'slot', [m for m in ms], 'black', sett)

    def stitches(self, group, name, pts, ups, mat='thread', step=0.0075, length=0.0056, r=0.00105, sett='soft', tilt=0.14, loop=False):
        """Hilera de puntadas a lo largo de una curva."""
        pts = arr(pts) if not isinstance(pts, np.ndarray) else pts; ups = arr(ups) if not isinstance(ups, np.ndarray) else ups; n = max(3, int(cum(pts)[-1] / step)); q, u = resamp(pts, n, ups); t = unit(np.gradient(q, axis=0)); ms = []
        for p, d, w in zip(q, t, u): w = V(w).normalized(); d = V(d); d = (d + w.cross(d) * tilt).normalized(); ms.append(self.frame(p, w, d, (length / 2, r, r)))
        self.inst(group, name, 'stitch', ms, mat, sett)
