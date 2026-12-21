"""Silla de montar del Tyrant, modelada por código (18-dic-2026), a partir del segundo concept de Gemini y de los ajustes que aprobó Jorge
(blockout.py): manómetros 19 cm más adelante, morro más corto y más alto, un puño por mano, asiento más estrecho entre los muslos y
correas que esquivan las alas. Pedido por Jorge (18-dic): el morro bien apoyado en la espalda, sin el hueco de los concepts; por eso
la base de cuero llega hasta la punta del morro, se calca a la piel del dragón y el casco se asienta encima.
Cambios de Jorge tras probarla montada en Unity (18-dic): las correas de delante salen del chasis, de donde estaba la placa del 3 (que se
quita), y solo quedan los dos medidores de los lados, vacíos (más adelante serán la Vida y la Energía).
  node tools/blender/run.mjs tools/blender/saddle/build_saddle.py -- [--draft] [--nosave] [--norender]   (construye, guarda y fotos de estudio)
  node tools/blender/run.mjs tools/blender/saddle/build_saddle.py -- --mounted [--draft] [--collide]     (con el piloto sobre el dragón)
  node tools/blender/run.mjs tools/blender/saddle/build_saddle.py -- --fp [--draft]                     (1.ª persona, con y sin casco)
Guarda <BLENDER_PROYECTOS>/saddle.blend (colección «Saddle»). Fotos en source_assets/references/saddle/model_v1/ (fuera de git).
Ejes, como blockout.py: los del dragón con spine_02 en el origen, morro del dragón en -Y, Z arriba, +X a su izquierda, metros.
Se construye en dos pasos: las piezas del casco, en las cotas del dibujo («físicas», con los manómetros ya adelantados), y luego todas
pasan por blockout.fit (morro más corto, panza sobre la base); el resto (asiento, manómetros, puños, base, correas) va ya en su sitio."""
import bpy, bmesh, os, sys
import numpy as np
from math import radians as rad, pi, sin, cos, atan2
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import blockout as BO, race_pose as RP, fit_test as F, pose_sheets as PS
from race_pose import C, K
from blockout import at, sy, sz, ty, tx, FACE, BOTTOM, HALF, CREST, EDGE, SEAT_T, SEAT_B, SEAT_W, GAUGES

ARG = F.ARG; DRAFT = F.DRAFT
OUT = C.carpeta(C.RAIZ, 'source_assets', 'references', 'saddle', 'model_v1'); BLEND = os.path.join(C.PROYECTOS, 'saddle.blend')
SHIFT = 0.19; CEND = -0.826 - SHIFT                                                         # manómetros adelantados; donde acaba el capó
T = 0.035                                                                                   # grosor de la base de cuero
CLEAR_G = np.array(((-2.0, T + 0.003), (1.0, T + 0.003)))                                   # el casco, apoyado en la base
mirror = lambda p, s: V((p.x * s, p.y, p.z))
def sstep(a, b, x): t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def rise(y): return 0.115 * max(0.0, 1 - abs(y - CEND) / 0.36) if y > CEND else 0.0         # el salpicadero sube hacia el capó


# ------------------------------------------------------------------------------- la espalda del dragón y la base que la calca
class Back:
    """Altura de la piel en reposo (tyrant_saddle.blend) y la de la base: la piel con los huecos pequeños rellenos, como un cuero tensado."""
    X0, Y0, D = -0.80, -1.80, 0.01

    def __init__(self):
        with bpy.data.libraries.load(os.path.join(C.PROYECTOS, 'tyrant_saddle.blend')) as (a, b): b.objects = ['Tyrant_Neutral']
        ob = b.objects[0]; col = bpy.data.collections.new('Dragon_Ref'); bpy.context.scene.collection.children.link(col); col.objects.link(ob); ob.hide_render = True; self.ob = ob
        me = ob.data; me.calc_loop_triangles(); p = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', p)
        self.bv = BVHTree.FromPolygons([tuple(x) for x in p.reshape(-1, 3)], [tuple(t.vertices) for t in me.loop_triangles])
        xs, ys = np.arange(self.X0, 0.8 + 1e-6, self.D), np.arange(self.Y0, 0.9 + 1e-6, self.D); H = np.array([[self.skin(x, y) for x in xs] for y in ys])
        r = 5; P = np.pad(H, r, mode='edge'); M = P.copy()
        for d in range(-r, r + 1): M = np.maximum(M, np.roll(P, d, 0))
        P2 = M.copy()
        for d in range(-r, r + 1): P2 = np.maximum(P2, np.roll(M, d, 1))
        M = P2.copy()
        for d in range(-r, r + 1): M = np.minimum(M, np.roll(P2, d, 0))
        P2 = M.copy()
        for d in range(-r, r + 1): P2 = np.minimum(P2, np.roll(M, d, 1))
        G = P2[r:-r, r:-r]; S = G.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy or dx: S += np.roll(np.roll(G, dy, 0), dx, 1)
        self.G = np.maximum(S / 9, H); self.nx, self.ny = len(xs), len(ys)

    def skin(self, x, y):
        h = self.bv.ray_cast(V((x, y, 4)), V((0, 0, -1)))[0]; return h.z if h else -9.0

    def __call__(self, x, y):
        """Altura de la cara de abajo de la base (la piel tensada)."""
        fx, fy = (x - self.X0) / self.D, (y - self.Y0) / self.D; i, j = int(np.clip(np.floor(fx), 0, self.nx - 2)), int(np.clip(np.floor(fy), 0, self.ny - 2)); u, v = min(1, max(0, fx - i)), min(1, max(0, fy - j))
        g = self.G; return float((g[j, i] * (1 - u) + g[j, i + 1] * u) * (1 - v) + (g[j + 1, i] * (1 - u) + g[j + 1, i + 1] * u) * v)

    def normal(self, x, y, e=0.03):
        return V((self(x - e, y) - self(x + e, y), self(x, y - e) - self(x, y + e), 2 * e)).normalized()

    def wide(self, x, y, r=0.04):
        """Fuera de la base (correas): la piel con lo que sobresale alrededor."""
        return max(self.skin(x + a, y + b) for a in (-r, 0, r) for b in (-r, 0, r))


# ------------------------------------------------------------------------------- materiales
def mat_quilt(name, base, seam, cell=0.042):
    """Cuero acolchado en rombos (coordenadas del objeto, vista desde arriba), con el grano del cuero de la base."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; P = N.get('Principled BSDF'); m.diffuse_color = (*base, 1)
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sep.inputs[0]); k = pi / cell; mt = K.mathn
    a = mt(nt, 'ABSOLUTE', mt(nt, 'SINE', mt(nt, 'MULTIPLY', mt(nt, 'ADD', sep.outputs[0], mt(nt, 'MULTIPLY', sep.outputs[1], 0.72)), k)))
    b = mt(nt, 'ABSOLUTE', mt(nt, 'SINE', mt(nt, 'MULTIPLY', mt(nt, 'SUBTRACT', sep.outputs[0], mt(nt, 'MULTIPLY', sep.outputs[1], 0.72)), k)))
    h = mt(nt, 'POWER', mt(nt, 'MULTIPLY', a, b), 0.35)
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'; L.new(h, K.sock(mix.inputs, 'Factor_Float')); K.sock(mix.inputs, 'A_Color').default_value = (*seam, 1); K.sock(mix.inputs, 'B_Color').default_value = (*base, 1); col = K.sock(mix.outputs, 'Result_Color')
    mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (5, 5, 5); L.new(tc.outputs['Object'], mp.inputs['Vector']); g = K.timg(nt, mp.outputs['Vector'], 'Leather037', 'Color')
    if g is not None:
        bw = N.new('ShaderNodeRGBToBW'); L.new(g, bw.inputs['Color']); mm = N.new('ShaderNodeMix'); mm.data_type = 'RGBA'; mm.blend_type = 'MULTIPLY'; K.sock(mm.inputs, 'Factor_Float').default_value = 0.85
        L.new(col, K.sock(mm.inputs, 'A_Color')); L.new(mt(nt, 'MULTIPLY', bw.outputs['Val'], 2.2), K.sock(mm.inputs, 'B_Color')); col = K.sock(mm.outputs, 'Result_Color')
    L.new(col, P.inputs['Base Color']); P.inputs['Roughness'].default_value = 0.52; P.inputs['Specular IOR Level'].default_value = 0.4
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 1.0; bp.inputs['Distance'].default_value = 0.006; L.new(h, bp.inputs['Height']); L.new(bp.outputs['Normal'], P.inputs['Normal'])
    return m


def materials():
    W = K.mat_worn; M = {}
    M['lacquer'] = W('Lacquer_Black', (0.014, 0.013, 0.012), (0.10, 0.088, 0.072), (0.004, 0.003, 0.003), 0.35, (0.26, 0.42, 0.7), mscale=16, wear_ramp=(0.64, 0.93),
                     ao=0.02, grime_k=1.1, bump=0.04, bscale=260, spec=0.55, tex='Metal038', tscale=3.0, tint=(0.30, 0.29, 0.28), tbump=0.25, twear=0.25)
    M['gunmetal'] = W('Gunmetal_Plates', (0.060, 0.060, 0.064), (0.30, 0.285, 0.26), (0.012, 0.011, 0.010), 0.9, (0.30, 0.22, 0.72), mscale=14, wear_ramp=(0.58, 0.9),
                      ao=0.02, grime_k=1.2, bump=0.05, bscale=240, rust=(0.10, 0.05, 0.025), rust_ramp=(0.62, 0.72), rust_scale=7, tex='Metal021', tscale=2.5, tint=(0.52, 0.51, 0.50), tbump=0.4, twear=0.3)
    M['gold'] = W('Brass_Gold', (0.42, 0.27, 0.085), (0.78, 0.58, 0.25), (0.05, 0.032, 0.012), 1.0, (0.34, 0.20, 0.66), mscale=24, wear_ramp=(0.6, 0.9), ao=0.012, grime_k=1.6,
                  bump=0.05, bscale=300, rust=(0.07, 0.05, 0.025), rust_ramp=(0.55, 0.68), rust_scale=9, rust_metal=0.3, tex='Metal048C', tscale=3.0, tint=(0.70, 0.56, 0.36), tbump=0.4, twear=0.3)
    M['copper'] = W('Copper', (0.46, 0.17, 0.08), (0.70, 0.31, 0.16), (0.05, 0.025, 0.012), 1.0, (0.36, 0.24, 0.66), mscale=30, wear_ramp=(0.6, 0.9), ao=0.012,
                    rust=(0.09, 0.16, 0.12), rust_ramp=(0.66, 0.74), rust_scale=8, tex='Metal047B', tscale=4.0, tint=(1.0, 0.92, 0.88), tbump=0.3, twear=0.2)
    M['steel'] = W('Steel_Worn', (0.105, 0.096, 0.086), (0.23, 0.215, 0.195), (0.028, 0.022, 0.018), 0.9, (0.48, 0.34, 0.78), mscale=24, wear_ramp=(0.62, 0.92), ao=0.01,
                   grime_k=1.2, rust=(0.13, 0.055, 0.022), rust_ramp=(0.54, 0.68), rust_scale=8, tex='Metal021', tscale=4.0, tint=(0.66, 0.62, 0.58), tbump=0.4, twear=0.25)
    M['iron'] = W('Iron_Dark', (0.05, 0.045, 0.04), (0.11, 0.095, 0.08), (0.01, 0.008, 0.006), 0.8, (0.45, 0.4, 0.7), mscale=40, tex='Metal038', tscale=5.0, tint=(0.8, 0.8, 0.8), tbump=0.3, twear=0.15)
    M['rubber'] = W('Hose_Rubber', (0.022, 0.018, 0.015), (0.05, 0.042, 0.034), (0.006, 0.005, 0.004), 0.0, (0.45, 0.38, 0.7), mscale=40, ao=0.004, tex='Rubber004', tscale=20.0,
                    tint=(0.40, 0.37, 0.34), tbump=0.5, twear=0.15)
    M['leather'] = W('Leather_Base', (0.070, 0.021, 0.012), (0.17, 0.058, 0.028), (0.016, 0.006, 0.003), 0.0, (0.58, 0.44, 0.8), mscale=6, wear_ramp=(0.5, 0.9), ao=0.03, grime_k=1.1,
                     bump=0.15, bscale=80, spec=0.35, tex='Leather033A', tscale=2.5, tint=(1.15, 0.72, 0.58), tbump=0.9, twear=0.2)
    M['strap'] = W('Leather_Strap', (0.060, 0.026, 0.014), (0.15, 0.075, 0.04), (0.014, 0.007, 0.004), 0.0, (0.55, 0.42, 0.8), mscale=12, ao=0.012, bump=0.12, bscale=120, spec=0.35,
                   tex='Leather030', tscale=4.0, tint=(0.95, 0.62, 0.46), tbump=0.8, twear=0.22)
    M['seat'] = W('Leather_Oxblood', (0.16, 0.030, 0.024), (0.30, 0.085, 0.06), (0.02, 0.005, 0.004), 0.0, (0.48, 0.36, 0.75), mscale=10, ao=0.02, bump=0.1, bscale=110, spec=0.4,
                  tex='Leather037', tscale=4.0, tint=(1.0, 0.42, 0.36), tbump=0.8, twear=0.2)
    M['quilt'] = mat_quilt('Leather_Quilted', (0.20, 0.040, 0.030), (0.045, 0.010, 0.008), cell=0.068)
    M['fur'] = W('Fur_Sheepskin', (0.55, 0.50, 0.42), (0.68, 0.63, 0.54), (0.16, 0.13, 0.10), 0.0, (0.95, 0.9, 1.0), mscale=10, ao=0.01, grime_k=0.5, tex='Fabric084', tscale=6.0,
                 tint=(1.75, 1.45, 1.02), tbump=1.0, twear=0.1, tbw=True)
    M['black'] = K.mat_pbr('Black', (0.008, 0.007, 0.006), None, 0.0, 0.6)
    M['lamp'] = K.mat_pbr('Lamp_Amber', (1.0, 0.55, 0.15), None, 0.0, 0.15, emis=(1.0, 0.46, 0.08), estr=7.0)
    M['ember'] = K.mat_pbr('Furnace_Ember', (1.0, 0.30, 0.05), None, 0.0, 0.4, emis=(1.0, 0.26, 0.03), estr=3.2)
    M['bowl'] = K.mat_pbr('Gauge_Bowl', (0.012, 0.011, 0.010), None, 0.2, 0.28)
    M['glass'] = K.mat_glass('Glass_Gauge', tint=(1.0, 0.98, 0.95), frac=0.0, fres=0.12)
    return M


# ------------------------------------------------------------------------------- utilidades
def smooth_poly(pts, n):
    """n puntos repartidos por igual sobre la curva suave que pasa por pts ((x, z))."""
    c = K.catmull([V((x, 0, z)) for x, z in pts], 10); return [(p.x, p.z) for p in K.resample(c, n)]


def ring_faces(nr, n, caps=True, closed=True):
    fs = []
    for i in range(nr - 1):
        for j in range(n if closed else n - 1): q = (j + 1) % n; fs.append((i * n + j, i * n + q, (i + 1) * n + q, (i + 1) * n + j))
    if caps: fs += [tuple(range(n))[::-1], tuple((nr - 1) * n + j for j in range(n))]
    return fs


def closed_sweep(pts, prof):
    """Tubo a lo largo de un lazo cerrado, sin costura (Z arriba)."""
    n, m = len(pts), len(prof); vs, fs = [], []
    for i, p in enumerate(pts):
        t = (pts[(i + 1) % n] - pts[i - 1]).normalized(); u = V((0, 0, 1)) - t * t.z; u.normalize(); b = t.cross(u)
        vs += [p + b * x + u * y for x, y in prof]
    for i in range(n):
        for j in range(m): a, c = i * m, ((i + 1) % n) * m; fs.append((a + j, a + (j + 1) % m, c + (j + 1) % m, c + j))
    return vs, fs


def mirror_ring(half):
    """Media sección de arriba a abajo (x >= 0) -> sección entera cerrada."""
    return list(half) + [(-x, z) for x, z in half[-2:0:-1]]


class Builder:
    def __init__(self, M, back):
        self.M, self.back = M, back; self.col = bpy.data.collections.new('Saddle'); bpy.context.scene.collection.children.link(self.col); K.COL = self.col
        self.root = bpy.data.objects.new('Saddle_Root', None); self.col.objects.link(self.root); self.hull_group = []; self.parts = []; self._bt = {}

    def obj(self, name, vs, fs, mat, smooth=True, hull=False, recalc=True):
        o = K.mesh_obj(name, vs, fs, [self.M[m] if isinstance(m, str) else m for m in (mat if isinstance(mat, (list, tuple)) else [mat])], self.root, smooth, recalc=recalc)
        (self.hull_group if hull else self.parts).append(o); return o

    def parts_obj(self, P, name, mat, smooth=True, hull=False):
        o = P.obj(name, [self.M[m] for m in (mat if isinstance(mat, (list, tuple)) else [mat])], self.root, smooth=smooth); (self.hull_group if hull else self.parts).append(o); return o

    def sweep(self, name, pts, prof, mat, ups=None, hull=False, smooth=True, scales=None, closed=True):
        pts = [V(p) for p in pts]; ups = ups or K.transport_ups(pts, V((0, 0, 1)) if abs((pts[-1] - pts[0]).normalized().z) < 0.9 else V((0, 1, 0)))
        vs, fs = K.sweep_geom(pts, ups, prof, closed_prof=closed, caps=closed, scales=scales); return self.obj(name, vs, fs, mat, smooth, hull)

    # --------------------------------------------------------------- el casco (en cotas físicas)
    def half(self, y, n=15):
        """Media sección del casco en y (de arriba a abajo)."""
        zt = at(FACE, BO.warp(y, SHIFT)) + rise(y) if y > CEND else at(FACE, y); zb, w = at(BOTTOM, y), at(HALF, y)
        if y > SEAT_T[0, 0] + 0.03: zt = min(zt, at(SEAT_B, y) + 0.012)                     # bajo el asiento, la cubierta entra 1 cm en él y no asoma
        h = max(zt - zb, 0.004)
        nose = ((0, zt), (0.60 * w, zt - 0.02 * h), (0.94 * w, zt - 0.22 * h), (w, zb + 0.35 * h), (0.97 * w, zb + 0.07 * h), (0.62 * w, zb), (0, zb))
        core = ((0, zt), (0.58 * w, zt - 0.015 * h), (0.88 * w, zt - 0.14 * h), (w, zt - 0.42 * h), (0.97 * w, zb + 0.22 * h), (0.80 * w, zb + 0.03 * h), (0.40 * w, zb), (0, zb))
        a, b = smooth_poly(nose, n), smooth_poly(core, n); t = sstep(-1.10, -0.96, y); return [(a[i][0] * (1 - t) + b[i][0] * t, a[i][1] * (1 - t) + b[i][1] * t) for i in range(n)]

    def side_pt(self, y, z, s=1, out=0.0):
        """Punto de la cara lateral del casco a la altura z (cotas físicas), con su normal; out: separado de la piel."""
        H = self.half(y, 41); w = max(p[0] for p in H); best = None
        for i in range(len(H) - 1):
            (x0, z0), (x1, z1) = H[i], H[i + 1]
            if min(x0, x1) < 0.5 * w or not (min(z0, z1) <= z <= max(z0, z1)) or z0 == z1: continue
            t = (z - z0) / (z1 - z0); x = x0 + (x1 - x0) * t
            if best is None or x > best[0]: best = (x, V((-(z1 - z0), 0, x1 - x0)).normalized())
        if best is None: i = max(range(len(H)), key=lambda k: H[k][0]); best = (H[i][0], V((1, 0, 0)))
        n = V((best[1].x * s, 0, best[1].z)); return V((best[0] * s, y, z)) + n * out, n

    def surf_pt(self, y, z, s=1, out=0.0):
        """Como side_pt, pero el primer corte desde arriba (la cara de arriba del pico)."""
        H = self.half(y, 41)
        for i in range(len(H) - 1):
            (x0, z0), (x1, z1) = H[i], H[i + 1]
            if z0 != z1 and min(z0, z1) <= z <= max(z0, z1):
                t = (z - z0) / (z1 - z0); n = V((-(z1 - z0) * s, 0, x1 - x0)).normalized() if s > 0 else V(((z1 - z0), 0, x1 - x0)).normalized()
                return V(((x0 + (x1 - x0) * t) * s, y, z)) + n * out, n
        return None

    def hull(self):
        ys = list(np.linspace(-1.661, -1.40, 34)) + list(np.linspace(-1.392, 0.33, 146)); vs = []
        for y in ys: r = mirror_ring(self.half(y, 17)); vs += [V((x, y, z)) for x, z in r]
        return self.obj('Saddle_Hull', vs, ring_faces(len(ys), len(r)), 'lacquer', hull=True)

    def floor(self, x, y):
        """La cara de arriba de la base (donde se posa el casco)."""
        w = self.padw(y); e = sstep(0.75, 1.0, min(1.0, abs(x) / max(w, 1e-3))); return self.back(x, y) + T * (1 - 0.45 * e) + 0.002

    def place(self, p):
        """De las cotas físicas a su sitio: el ajuste del morro (blockout.fit) y, después, la parte de abajo del casco se estira o se encoge
        en vertical hasta posarse en la base en todo su ancho, para que no quede hueco ni por el centro ni por los lados."""
        q = BO.fit(p, self.back, CLEAR_G); k = round(p.y, 3)
        if k not in self._bt:
            H = self.half(k, 17); self._bt[k] = (BO.fit(V((0, k, H[-1][1])), self.back, CLEAR_G).z, BO.fit(V((0, k, H[0][1])), self.back, CLEAR_G).z)
        b, t = self._bt[k]; g = 1 - sstep(0.05, 0.13, p.y)                                       # detrás, la panza sube hacia el asiento como en el dibujo
        if q.z >= t or t - b < 0.01 or g <= 0: return q
        w = at(HALF, p.y); f = self.floor(max(-w, min(w, q.x)), q.y); z = f + (q.z - b) * (t - f) / (t - b); q.z = q.z + (z - q.z) * g; return q

    def cowl(self):
        """Cuatro placas solapadas y la del pico, con el borde de atrás levantado y en punta en la cresta, filo dorado y remaches."""
        ends = (-1.424, -1.18, -1.07, -0.942, -0.826); inv = lambda e: float(np.interp(e, (-1.424, -0.826), (-1.424, CEND))); P, R = K.Parts(), K.Parts()
        def k_(e): return float(np.interp(e, (-1.424, -1.38, -1.28, -1.15, -0.826), (0.10, 0.40, 0.78, 0.96, 1)))
        for i in range(4):
            a, b = inv(ends[i]), inv(ends[i + 1]) + (0.012 if i < 3 else 0); ys = np.linspace(a, b, 14); rings = []; tops = []; lean = []
            for y in ys:
                e = BO.warp(y, SHIFT); t = (y - a) / (b - a); k = k_(e) * (1 + 0.07 * t); zr, ze = at(CREST, e) + 0.022 * t - 0.004, at(EDGE, e) - 0.006
                out = smooth_poly(((0, zr), (0.07 * k, zr - 0.07 * (zr - ze)), (0.137 * k, zr - 0.40 * (zr - ze)), (0.185 * k, zr - 0.76 * (zr - ze)), (0.208 * k, ze)), 11)
                sp = (0.036 - 0.004 * i) * t ** 1.4; out = [(x, z + sp * max(0.0, 1 - x / (0.075 * k + 0.02)) ** 1.6) for x, z in out]      # púa: el borde de atrás sube en punta
                inn = [(x * 0.95, z - 0.009) for x, z in out[::-1]]; full = out + inn; rings.append(full + [(-x, z) for x, z in full[-2:0:-1]]); tops.append((y, out)); lean.append((t, k))
            lean_y = lambda x, t, k: 0.03 * t ** 2 * max(0.0, 1 - abs(x) / (0.075 * k + 0.02)) ** 1.6                    # la punta se inclina hacia atrás
            vs = [V((x, y + lean_y(x, t, k), z)) for y, r, (t, k) in zip(ys, rings, lean) for x, z in r]
            self.obj('Cowl_Plate_%d' % (i + 1), vs, ring_faces(len(ys), len(rings[0])), 'gunmetal', hull=True)
            y, out = tops[-1]; kl = lean[-1][1]; edge = [V((x, y + 0.002 + lean_y(x, 1, kl), z + 0.001)) for x, z in out[::-1]] + [V((-x, y + 0.002 + lean_y(x, 1, kl), z + 0.001)) for x, z in out[1:]]
            self.sweep('Cowl_Trim_%d' % (i + 1), edge, K.prof_circle(0.0065, 8), 'gold', hull=True)
            for j in (2, 5, 8):                                                              # remaches: una fila cerca del borde de delante y otra en el de abajo
                for s in (1, -1):
                    yf, o2 = tops[2]; x, z = o2[j]; R.rivet(V((x * s, yf, z + 0.003)), V((x * s * 3, 0, 1)), 0.005)
            for s in (1, -1):
                for yf, o2 in tops[1::4]: x, z = o2[-1]; R.rivet(V((x * s * 0.99, yf, z + 0.012)), V((s, 0, 0.3)), 0.0045)
        self.parts_obj(R, 'Cowl_Rivets', 'gold', hull=True)

    def beak(self):
        """La placa del pico (de la punta a la primera placa) y la quilla dorada del centro."""
        ys = np.linspace(-1.655, -1.39, 22); rings = []; ridge = []
        for y in ys:
            H = self.half(y, 31); top = H[:9]; out = [(x * 1.02 + 0.002, z + 0.006) for x, z in top]; inn = [(x, z - 0.004) for x, z in top[::-1]]; full = out + inn
            rings.append(full + [(-x, z) for x, z in full[-2:0:-1]]); ridge.append(V((0, y, out[0][1] + 0.002)))
        vs = [V((x, y, z)) for y, r in zip(ys, rings) for x, z in r]; self.obj('Beak_Plate', vs, ring_faces(len(ys), len(rings[0])), 'gunmetal', hull=True)
        self.sweep('Beak_Keel', ridge, K.prof_halfround(0.016, 0.008), 'gold', ups=[V((0, 0, 1))] * len(ridge), hull=True)
        for s in (1, -1):                                                                    # filo dorado del borde del pico
            e = [V((s * (r[8][0]), y, r[8][1] + 0.002)) for y, r in zip(ys, rings)]; self.sweep('Beak_Trim', e, K.prof_circle(0.0055, 8), 'gold', hull=True)

    def grille(self):
        """Rejilla: seis ranuras por lado en la cara de delante, con su visera de acero."""
        P, L = K.Parts(), K.Parts()
        for s in (1, -1):
            for k in range(6):                                                               # medidas del concept: de z 0,805 a 0,95; cada ranura sale del centro del pico
                z0 = 0.805 + 0.029 * k; ys = np.linspace(-1.66, -1.38, 141); y0 = next((y for y in ys if self.half(y, 17)[0][1] > z0 + 0.012), -1.45); pts = []
                for y in np.linspace(y0, y0 + 0.085, 10):
                    q = self.surf_pt(y, z0, s, 0.001)
                    if q: pts.append(q)
                if len(pts) < 3: continue
                vs, fs = K.sweep_geom([p for p, _ in pts], [n for _, n in pts], K.prof_rect(0.013, -0.004, 0.002)); P.add(vs, fs)
                vs, fs = K.sweep_geom([p + V((0, 0, 0.009)) for p, _ in pts], [n for _, n in pts], K.prof_rect(0.004, -0.001, 0.007)); L.add(vs, fs)
        self.parts_obj(P, 'Grille_Slots', 'black', hull=True); self.parts_obj(L, 'Grille_Louvres', 'steel', hull=True)

    def lamps(self):
        """Cuatro faros: carcasa de bala negra, aro de latón y cristal ámbar que brilla."""
        for y0, y1, zc, x, r in ((sy(365), sy(495), sz(327), 0.200, 0.046), (sy(395), sy(560), sz(440), 0.232, 0.049)):
            for s in (1, -1):
                L = y1 - y0; axis = V((0.10 * s, -1, 0.02)).normalized(); c = self.side_pt(y0 + 0.03, zc, s, r * 0.55)[0]; c.y = y0; pts = [c - axis * (L * u) for u in np.linspace(0, 1, 12)]
                sc = [1.0, 1.0] + [max(0.35, 1 - 0.65 * u ** 1.4) for u in np.linspace(0.12, 1, 10)]; self.sweep('Lamp_Housing', pts, K.prof_circle(r, 24), 'lacquer', scales=sc, hull=True)
                self.sweep('Lamp_Bezel', [c + axis * 0.004, c - axis * 0.012], K.prof_circle(r * 1.06, 24), 'gold', hull=True)
                dome = [c + axis * (0.004 + 0.016 * sin(a)) for a in np.linspace(0, pi / 2, 6)]; self.sweep('Lamp_Lens', dome, K.prof_circle(r * 0.86, 24), 'lamp', scales=[cos(a) * 0.9 + 0.1 for a in np.linspace(0, pi / 2, 6)], hull=True)
                arc = [(r * 1.10 * cos(a), r * 1.10 * sin(a)) for a in np.linspace(rad(15), rad(165), 11)]; arc += [(x * 0.9, y * 0.9) for x, y in arc[::-1]]   # visera
                self.sweep('Lamp_Hood', [c + axis * 0.022, c - axis * 0.05], arc, 'gunmetal', ups=[V((0, 0, 1))] * 2, hull=True)

    def hub(self):
        """Rueda dentada del costado (de donde sale el brazo del puño): disco negro, aros de latón, buje y tornillos."""
        self.hub_c = {}
        for s in (1, -1):
            p, n = self.side_pt(sy(800), sz(360), s, 0.0); M_ = K.basis(p, n); self.hub_c[s] = (p, n); P, B = K.Parts(), K.Parts()
            P.cyl(M_ @ Matrix.Translation((0, 0, 0.006)), 0.074, 0.070, 0.020, 48)
            vs, fs = K.gear_geom(0.071, 0.081, 30, 0.014); P.add([M_ @ (Matrix.Rotation(rad(90), 4, 'Y') @ v) for v in vs], fs)
            for r0, r1, z in ((0.074, 0.084, 0.010), (0.044, 0.052, 0.018), (0.016, 0.024, 0.028)):
                pts = [M_ @ V(((r0 + r1) / 2 * cos(a), (r0 + r1) / 2 * sin(a), z)) for a in np.linspace(0, 2 * pi, 49)]; vs, fs = K.sweep_geom(pts, [n] * len(pts), K.prof_halfround(r1 - r0, 0.006), caps=False); B.add(vs, fs)
            B.cyl(M_ @ Matrix.Translation((0, 0, 0.026)), 0.018, 0.014, 0.022, 24)
            for k in range(8): a = 2 * pi * k / 8; B.rivet(M_ @ V((0.062 * cos(a), 0.062 * sin(a), 0.018)), n, 0.0045)
            self.parts_obj(P, 'Hub_Gear', 'lacquer', hull=True); self.parts_obj(B, 'Hub_Brass', 'gold', hull=True)

    def furnace(self):
        """Ventana del horno a cada lado: marco de latón y cinco barras de brasa (medidas del concept)."""
        y0, y1, z0, z1 = -0.515, -0.330, 0.730, 0.875
        for s in (1, -1):
            P = K.Parts(); loop = []
            for t in np.linspace(0, 4, 81):
                k = int(t) % 4; f = t - int(t); a = ((y0, z0), (y1, z0), (y1, z1), (y0, z1))[k]; b = ((y1, z0), (y1, z1), (y0, z1), (y0, z0))[k]; loop.append(self.side_pt(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, s, 0.004))
            self.sweep('Furnace_Frame', [p for p, _ in loop], K.prof_rect(0.016, -0.004, 0.006), 'gold', ups=[n for _, n in loop], hull=True)
            vs, fs = [], []; ny = 10
            for i, y in enumerate(np.linspace(y0 + 0.01, y1 - 0.01, ny)):
                for z in np.linspace(z0 + 0.01, z1 - 0.01, 6): p, n = self.side_pt(y, z, s, 0.0015); vs.append(p)
            for i in range(ny - 1):
                for j in range(5): fs.append((i * 6 + j, (i + 1) * 6 + j, (i + 1) * 6 + j + 1, i * 6 + j + 1))
            self.obj('Furnace_Back', vs, fs, 'black', hull=True)
            for y in np.linspace(y0 + 0.03, y1 - 0.03, 5):
                pts = [self.side_pt(y, z, s, 0.006) for z in np.linspace(z0 + 0.025, z1 - 0.025, 8)]; self.sweep('Furnace_Bar', [p for p, _ in pts], K.prof_circle(0.0105, 12), 'ember', hull=True)

    def trims(self):
        """Filos dorados de los paneles del casco."""
        lines = (((-1.40, 0.792), (-1.20, 0.778), (-1.00, 0.768), (-0.80, 0.760), (-0.62, 0.735), (-0.50, 0.700), (-0.34, 0.665)),
                 ((-1.02, 0.80), (-1.02, 0.86), (-1.03, 0.95), (-1.04, 1.0)))
        for s in (1, -1):
            for k, l in enumerate(lines):
                c = K.catmull([V((0, y, z)) for y, z in l], 8); pts = [self.side_pt(p.y, p.z, s, 0.001) for p in c]
                self.sweep('Hull_Trim', [p for p, _ in pts], K.prof_halfround(0.011, 0.0045), 'gold', ups=[n for _, n in pts], hull=True)
                R = K.Parts()
                for j, t, q in K.along([p for p, _ in pts], 0.035, 0.02, 0.02):
                    n = pts[j][1]; R.rivet(q + n * 0.002 + (V((0, 0, 0.016)) if k == 0 else V((0, 0.016, 0))), n, 0.0038)
                self.parts_obj(R, 'Hull_Rivets', 'steel', hull=True)

    def plumbing(self):
        """Tubos de cobre de los faros, mangueras negras con racores y los cilindros de abajo."""
        for s in (1, -1):
            for a, b, z in ((550, 665, 415), (560, 755, 468)):
                self.sweep('Lamp_Pipe', [V((s * 0.222, sy(a), sz(z - 2))), V((s * 0.221, sy((a + b) / 2), sz(z))), V((s * 0.218, sy(b), sz(z + 2)))], K.prof_circle(0.0135, 12), 'copper', hull=True)
            for q in (((885, 435), (980, 500), (1110, 553)), ((850, 475), (940, 540), (1110, 572))):
                pts = K.catmull([V((s * x, sy(p[0]), sz(p[1]))) for p, x in zip(q, (0.205, 0.238, 0.238))], 10); sc = [1 + 0.12 * (0.5 + 0.5 * cos(i * 2.2)) for i in range(len(pts))]
                self.sweep('Hose', pts, K.prof_circle(0.019, 14), 'rubber', scales=sc, hull=True)
                for e in (pts[0], pts[-1]): d = (pts[1] - pts[0]).normalized() if e is pts[0] else (pts[-1] - pts[-2]).normalized(); self.sweep('Hose_Fitting', [e - d * 0.012, e + d * 0.012], K.prof_circle(0.025, 6), 'gold', hull=True)
            a, b, z = V((s * 0.238, sy(1118), sz(566))), V((s * 0.238, sy(1345), sz(574))), 0
            self.sweep('Tank_Copper', [a + (b - a) * u for u in np.linspace(0, 1, 16)], K.prof_circle(0.050, 28), 'copper', scales=[0.6, 0.92] + [1] * 12 + [0.92, 0.6], hull=True)
            for u in (0.06, 0.30, 0.70, 0.94): c = a + (b - a) * u; self.sweep('Tank_Band', [c - (b - a).normalized() * 0.007, c + (b - a).normalized() * 0.007], K.prof_circle(0.0535 if 0.1 < u < 0.9 else 0.045, 28), 'gold', hull=True)
            a, b = V((s * 0.170, sy(1165), sz(495))), V((s * 0.170, sy(1285), sz(498)))
            self.sweep('Tank_Small', [a + (b - a) * u for u in np.linspace(0, 1, 8)], K.prof_circle(0.026, 20), 'gold', scales=[0.7, 1, 1, 1, 1, 1, 1, 0.7], hull=True)

    def apply_fit(self):
        """Todo lo del casco pasa a su sitio a la vez, así que las piezas de los costados siguen pegadas a él."""
        for o in self.hull_group:
            me = o.data
            for v in me.vertices: v.co = self.place(v.co.copy())
            me.update()
        me = bpy.data.objects['Saddle_Hull'].data; bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table(); self.hbv = BVHTree.FromBMesh(bm); bm.free()

    def skirt(self):
        """Fleje de latón por la base del casco, donde se posa en el cuero: marca que el morro va pegado."""
        for s in (1, -1):
            pts, ups = [], []
            for y in np.linspace(-1.57, 0.05, 110):
                ph = -1.03 + (y + 1.03) / BO.NOSE if y < -1.03 else y; w = at(HALF, ph)
                if w < 0.035: continue
                z = self.floor(0.9 * w * s, y) + 0.011; h = self.hbv.ray_cast(V((0.9 * s, y, z)), V((-s, 0, 0)))
                if h[0] is not None and abs(h[0].x) > 0.3 * w: pts.append(h[0] + h[1] * 0.0015); ups.append(h[1])
            if len(pts) > 4: self.sweep('Hull_Skirt', pts, K.prof_halfround(0.018, 0.006), 'gold', ups=ups)

    def top(self, x, y):
        h = self.hbv.ray_cast(V((x, y, 3)), V((0, 0, -1)))[0]; return h.z if h else 1.0

    # --------------------------------------------------------------- lo que va ya en su sitio
    def gauge(self, c, n, r):
        """Medidor vacío: caja de latón con su aro, cuenco oscuro y cristal abombado. Sin esfera ni aguja: más adelante se llenará y se vaciará
        de arriba abajo, como las esferas de vida y maná de Diablo (Vida en verde, Energía en naranja; petición de Jorge, 18-dic)."""
        M_ = K.basis(c, n, V((0, -1, 0))); seg = 48; ri, deep = r * 0.88, r * 0.80
        def lathe(prof, name, mat):                                                          # superficie de revolución: (radio, altura) de fuera a dentro
            vs = [M_ @ V((q * cos(a), q * sin(a), z)) for q, z in prof for a in np.linspace(0, 2 * pi, seg, endpoint=False)]
            fs = ring_faces(len(prof), seg, caps=False); self.obj(name, vs, fs, mat, recalc=False)
            me = self.parts[-1].data; me.update(); out = sum(1 for f in me.polygons if f.normal.dot(n) > 0)
            if out < len(me.polygons) / 2: me.flip_normals()
        lathe([(r * 0.95, -deep)] + [(r * 1.02, -0.004)] + [(r * (1.0 - 0.10 * cos(t)) + r * 0.0, r * 0.13 * sin(t)) for t in np.linspace(pi, 0, 11)] + [(ri, -r * 0.06)], 'Gauge_Case', 'gold')
        lathe([(ri * cos(t) + 1e-5, -r * 0.06 - (deep - r * 0.08) * sin(t)) for t in np.linspace(0, pi / 2, 12)], 'Gauge_Bowl', 'bowl')
        lathe([(ri * cos(t) + 1e-5, r * 0.02 + r * 0.26 * sin(t)) for t in np.linspace(0, pi / 2, 10)], 'Gauge_Glass', 'glass')

    def wheel(self, c, n, r):
        """Volante de válvula: aro, cinco radios y buje."""
        M_ = K.basis(c, n); P = K.Parts(); pts = [M_ @ V((r * cos(a), r * sin(a), 0)) for a in np.linspace(0, 2 * pi, 37)]; vs, fs = K.sweep_geom(pts, [n] * len(pts), K.prof_circle(r * 0.13, 10), caps=False); P.add(vs, fs)
        for k in range(5): a = 2 * pi * k / 5 + 0.3; vs, fs = K.sweep_geom([M_ @ V((0, 0, 0)), M_ @ V((r * cos(a), r * sin(a), 0))], [n] * 2, K.prof_circle(r * 0.08, 8)); P.add(vs, fs)
        P.cyl(M_ @ Matrix.Translation((0, 0, -0.01)), r * 0.25, r * 0.2, 0.03, 16); P.cyl(M_ @ Matrix.Translation((0, 0, -0.04)), r * 0.12, r * 0.12, 0.05, 12); self.parts_obj(P, 'Valve_Wheel', 'gold')

    def cockpit(self):
        """Los dos medidores de los lados, inclinados hacia los ojos, volantes de válvula, pistones y el filo del salpicadero."""
        eye = V((0, -0.475, 1.568))
        for i, (px, py, r) in enumerate(GAUGES):
            if i in (0, 1, 4, 5): continue                                                   # los del centro, fuera (Jorge, 18-dic): tapaban y no servían para nada
            y0, x = ty(px), tx(py); y = float(np.interp(y0, (-0.826, -0.50, -0.312), (-0.826 - SHIFT, -0.50 - SHIFT, -0.312))); z = self.top(x, y)
            if i < 6:
                c = V((x, y, z)); n = (V((x * 0.3, 0, 0)) + (eye - c).normalized() * 0.6 + V((0, 0, 0.4))).normalized(); c = c + n * (0.022 + r * 0.55)
                self.gauge(c, n, r); P = K.Parts(); P.cyl(K.basis(c - n * (r * 0.80 + 0.030), n), r * 0.7, r * 0.85, 0.062, 24); self.parts_obj(P, 'Gauge_Pedestal', 'lacquer')
            else: self.wheel(V((x, y, z + 0.035)), V((0, 0.25, 1)).normalized(), r * 0.95)
        P = K.Parts()                                                                        # pistones a los lados de los manómetros
        for s in (1, -1):
            for yy in (-0.47 - SHIFT * 0.3, -0.36):
                z = self.top(0.112 * s, yy) + 0.016; P.cyl(K.basis(V((0.112 * s, yy, z)), V((0, 1, 0))), 0.016, 0.016, 0.11, 16); P.cyl(K.basis(V((0.112 * s, yy - 0.065, z)), V((0, 1, 0))), 0.010, 0.010, 0.04, 12)
        self.parts_obj(P, 'Deck_Pistons', 'gold')
        loop = []                                                                            # filo dorado alrededor del salpicadero
        for t in np.linspace(0, 1, 40): y = -0.98 + 0.66 * t; loop.append(V((0.125, y, 0)))
        for t in np.linspace(0, 1, 9)[1:-1]: loop.append(V((0.125 * cos(pi * t), -0.32, 0)))
        for t in np.linspace(0, 1, 40): y = -0.32 - 0.66 * t; loop.append(V((-0.125, y, 0)))
        for t in np.linspace(0, 1, 9)[1:]: loop.append(V((-0.125 * cos(pi * t), -0.98, 0)))
        pts = [V((p.x, p.y, self.top(p.x, p.y) + 0.002)) for p in loop]; self.sweep('Deck_Trim', pts, K.prof_halfround(0.010, 0.004), 'gold', ups=[V((0, 0, 1))] * len(pts))

    def handles(self):
        """Un puño por mano, en el sitio del piloto: elevador desde el salpicadero, puño de cuero, palanca de latón y la biela que baja a la rueda del costado."""
        for s in (1, -1):
            gi, go = mirror(BO.GRIP_IN, s), mirror(BO.GRIP_OUT, s); d = (go - gi).normalized(); base = V((0.150 * s, -0.935, 0)); base.z = self.top(base.x, base.y) - 0.02
            clamp = gi - d * 0.03; riser = K.catmull([base, base + V((0.01 * s, 0.02, 0.05)), clamp + V((0, -0.005, -0.03)), clamp], 6)
            self.sweep('Grip_Riser', riser, K.prof_circle(0.017, 16), 'gold', scales=[1.25] + [1] * (len(riser) - 1))
            self.sweep('Grip_Clamp', [clamp - d * 0.012, clamp + d * 0.022], K.prof_circle(0.024, 16), 'gold')
            ring = [gi + d * (0.22 * u) for u in np.linspace(0, 1, 23)]; self.sweep('Grip_Leather', ring, K.prof_circle(0.0175, 16), 'strap', scales=[1 + 0.06 * (k % 2) for k in range(23)])
            self.sweep('Grip_Cap', [go - d * 0.004, go + d * 0.012, go + d * 0.024], K.prof_circle(0.021, 16), 'gold', scales=[1, 1, 0.7])
            f = V((0, -1, -0.25)).normalized(); f = (f - d * f.dot(d)).normalized(); piv = clamp + d * 0.018 + f * 0.022
            lev = K.catmull([piv, piv + f * 0.035 + d * 0.03, piv + f * 0.05 + d * 0.10, piv + f * 0.046 + d * 0.165], 6); self.sweep('Grip_Lever', lev, K.prof_rect(0.012, -0.003, 0.003), 'gold', ups=[V((0, 0, 1))] * len(lev))
            P = K.Parts(); P.cyl(K.basis(piv, V((0, 0, 1))), 0.009, 0.009, 0.024, 12); self.parts_obj(P, 'Grip_Pivot', 'gold')
            hp, hn = self.hub_c[s]; hp = self.place(hp) + mirror(V((0.03, 0, 0)), s); rod = K.catmull([hp, hp + V((0.02 * s, -0.02, 0.10)), base + V((0.02 * s, 0.03, -0.03))], 8)
            self.sweep('Hub_Rod', rod, K.prof_circle(0.011, 12), 'gold')

    def seat(self):
        """Asiento de carreras acolchado (granate), canto de cuero liso con vivo, bandeja negra con filo dorado y la joroba de atrás."""
        ys = np.linspace(SEAT_T[0, 0], SEAT_T[-1, 0], 80); n = 36; vs, rim = [], []
        for y in ys:
            zt, zb, w = at(SEAT_T, y), at(SEAT_B, y), at(SEAT_W, y) - 0.028 * max(0, 1 - abs(y + 0.02) / 0.24); zm, h = (zt + zb) / 2, (zt - zb) / 2
            for j in range(n): a = 2 * pi * j / n; c, s_ = cos(a), sin(a); vs.append(V((w * np.sign(c) * abs(c) ** 0.55, y, zm + h * np.sign(s_) * abs(s_) ** 0.55)))
            rim.append((V((w * 0.93, y, zm + h * 0.62)), V((-w * 0.93, y, zm + h * 0.62)), V((w * 1.0, y, zm - h * 0.45)), V((-w * 1.0, y, zm - h * 0.45))))
        o = self.obj('Seat', vs, ring_faces(len(ys), n), ['seat', 'quilt', 'iron'])
        for f in o.data.polygons: f.material_index = 1 if f.normal.z > 0.55 else 2 if f.normal.z < -0.88 else 0
        for k in (0, 1): self.sweep('Seat_Piping', [r[k] for r in rim][1:-1], K.prof_circle(0.0065, 8), 'seat')
        for k in (2, 3): self.sweep('Seat_Pan_Trim', [r[k] for r in rim][2:-2], K.prof_circle(0.0055, 8), 'gold')
        y = 0.225; zt, zb, w = at(SEAT_T, y), at(SEAT_B, y), at(SEAT_W, y); zm, h = (zt + zb) / 2, (zt - zb) / 2       # costura del escalón del asiento (concept)
        seam = [V((w * 1.012 * np.sign(cos(a)) * abs(cos(a)) ** 0.55, y, zm + h * 1.012 * abs(sin(a)) ** 0.55)) for a in np.linspace(0.12, pi - 0.12, 31)]
        self.sweep('Seat_Seam', seam, K.prof_circle(0.0065, 8), 'seat')
        P = K.Parts()                                                                        # muelles y sus platos
        for s in (1, -1):
            zb, zt = self.back(0.093 * s, 0.43) + T, at(SEAT_B, 0.43); zs = np.linspace(zb + 0.02, zt - 0.01, 110)
            hx = [V((s * 0.093 + 0.034 * cos(i * 0.6), 0.43 + 0.034 * sin(i * 0.6), z)) for i, z in enumerate(zs)]; vs, fs = K.sweep_geom(hx, [V((cos(i * 0.6), sin(i * 0.6), 0)) for i in range(len(zs))], K.prof_circle(0.0058, 8)); P.add(vs, fs)
            self.sweep('Spring_Plate', [V((s * 0.093, 0.43, zb)), V((s * 0.093, 0.43, zb + 0.016))], K.prof_circle(0.048, 20), 'gold'); self.sweep('Spring_Plate', [V((s * 0.093, 0.43, zt - 0.012)), V((s * 0.093, 0.43, zt + 0.004))], K.prof_circle(0.044, 20), 'iron')
        self.parts_obj(P, 'Seat_Springs', 'steel')
        for s in (1, -1):                                                                    # medallón del costado, bajo la punta del asiento (concept: y 0,066, z 0,712)
            p, n = self.side_pt(0.066, 0.712, s, 0.002); M_ = K.basis(p, n); P = K.Parts(); P.cyl(M_ @ Matrix.Translation((0, 0, 0.004)), 0.034, 0.030, 0.012, 32); P.cyl(M_ @ Matrix.Translation((0, 0, 0.012)), 0.014, 0.010, 0.010, 16)
            R = K.Parts()
            for k in range(6): a = 2 * pi * k / 6; R.rivet(M_ @ V((0.024 * cos(a), 0.024 * sin(a), 0.011)), n, 0.003)
            o = self.parts_obj(P, 'Seat_Medallion', 'gold'); o2 = self.parts_obj(R, 'Seat_Medallion_Rivets', 'gold')
            for x in (o, o2):
                for v in x.data.vertices: v.co = self.place(v.co.copy())

    def pegs(self):
        """Apoyos de los pies: pisa estriada, talonera de latón y brazo articulado."""
        for s in (1, -1):
            p = mirror(BO.PEG, s); P, B = K.Parts(), K.Parts()
            for k in range(6): P.box(K.basis(p + V((0, -0.030 + 0.012 * k, -0.002)), V((0, 0, 1)), V((1, 0, 0))), 0.12, 0.007, 0.012)
            P.box(K.basis(p + V((0, 0, -0.012)), V((0, 0, 1)), V((1, 0, 0))), 0.125, 0.074, 0.008)
            B.box(K.basis(p + V((0, 0.045, 0.025)), V((0, -1, 0.15)), V((1, 0, 0))), 0.075, 0.05, 0.005)
            e0 = self.place(self.side_pt(0.13, 0.66, s, 0.0)[0]); e1 = V((s * 0.245, 0.24, 0.58)); arm = K.catmull([e0, e1, p + V((-0.06 * s, 0.04, -0.008))], 8); self.sweep('Peg_Arm', arm, K.prof_circle(0.012, 12), 'gold')
            B.cyl(K.basis(e1, V((s, 0, 0))), 0.019, 0.019, 0.03, 16); B.cyl(K.basis(e0, V((s, 0, 0))), 0.022, 0.022, 0.03, 16)
            self.parts_obj(P, 'Peg_Tread', 'steel', smooth=False); self.parts_obj(B, 'Peg_Brass', 'gold', smooth=False)

    def outline(self):
        """El contorno de la base en planta (medio ancho por y): padw."""
        W = np.array(((-1.64, 0.0), (-1.60, 0.07), (-1.52, 0.15), (-1.40, 0.225), (-1.25, 0.285), (-1.10, 0.305), (-0.95, 0.295), (-0.82, 0.300), (-0.692, 0.330), (-0.576, 0.429), (-0.448, 0.487),
                      (-0.306, 0.493), (-0.180, 0.450), (-0.062, 0.410), (0.131, 0.435), (0.336, 0.465), (0.516, 0.39), (0.593, 0.262), (0.65, 0.13), (0.70, 0.0)))
        c = K.catmull([V((w, y, 0)) for y, w in W], 8); ys = np.array([p.y for p in c]); ws = np.array([max(0.0, p.x) for p in c]); self.padw = lambda y: float(np.interp(y, ys, ws))

    def pad(self):
        """La base: cuero calcado a la piel, que llega hasta la punta del morro, con borde de borrego y dos vivos dorados."""
        self.outline()
        st = np.linspace(-1.636, 0.696, 180); m = 40; vs = []
        for top in (0, 1):
            for y in st:
                w = self.padw(y)
                for j in range(m + 1):
                    u = 2 * j / m - 1; x = w * u; e = sstep(0.75, 1.0, abs(u)); vs.append(V((x, y, self.back(x, y) + (0.003 if not top else T * (1 - 0.45 * e)))))
        N = len(st) * (m + 1); fs = []
        for i in range(len(st) - 1):
            for j in range(m): a = i * (m + 1) + j; q = (a, a + 1, a + m + 2, a + m + 1); fs += [tuple(N + k for k in q), q[::-1]]
        self.obj('Pad_Leather', vs, fs, 'leather')
        loop = [V((self.padw(y), y, 0)) for y in st] + [V((-self.padw(y), y, 0)) for y in st[::-1]]; loop = K.resample(loop + [loop[0]], 420)[:-1]
        def at_edge(p, inset, lift):
            d = V((p.x, 0, 0)); w = self.padw(p.y)
            if w < 1e-3: return None
            x = np.sign(p.x) * max(0.0, abs(p.x) - inset); return V((x, p.y, self.back(x, p.y) + lift))
        fur = [V((p.x, p.y, self.back(p.x, p.y) + 0.016)) for p in loop]; self.obj('Pad_Fleece', *closed_sweep(fur, K.prof_circle(0.021, 12)), 'fur')
        for inset, wd in ((0.060, 0.010), (0.080, 0.006)):
            g = [at_edge(p, inset, T * 0.97) for p in loop if abs(p.x) > inset + 0.02 and self.padw(p.y) > inset + 0.05]
            for half in ([q for q in g if q.x > 0], [q for q in g if q.x < 0]):
                if len(half) > 4: half = sorted(half, key=lambda q: q.y); self.sweep('Pad_Piping', half, K.prof_halfround(wd, 0.003), 'gold', ups=[self.back.normal(q.x, q.y) for q in half])

    def taut(self, pts, off=0.020, steps=400):
        """Tensa una correa con los extremos fijos: se estira y lo que se mete en el dragón sale a la piel (off por encima, para que los bultos no asomen a lo ancho)."""
        P = [p.copy() for p in pts]
        for _ in range(steps):
            Q = [P[0]] + [(P[i - 1] + P[i + 1]) / 2 for i in range(1, len(P) - 1)] + [P[-1]]
            for i in range(1, len(Q) - 1):
                c, n, _, d = self.back.bv.find_nearest(Q[i])
                if c is not None and (Q[i] - c).dot(n) < off: Q[i] = c + n * off
            P = Q
        return P

    def buckle(self, name, p, u, d):
        Mb = K.basis(p + u * 0.006, u, d); B = K.Parts()
        for a, b, sx, sy_ in ((0, 0.026, 0.07, 0.008), (0, -0.026, 0.07, 0.008), (0.031, 0, 0.008, 0.06), (-0.031, 0, 0.008, 0.06)): B.box(Mb @ Matrix.Translation((b, a, 0)), sy_, sx, 0.007)
        B.box(Mb @ Matrix.Translation((0, 0.0, 0.002)), 0.006, 0.05, 0.004); return self.parts_obj(B, name, 'gold', smooth=False)

    def follow(self, o, values):
        """Cuánto sigue cada vértice a la piel del dragón (0: va con el chasis; 1: con la piel); lo lee export_saddle.py."""
        a = o.data.attributes.new('Follow', 'FLOAT', 'POINT'); a.data.foreach_set('value', [float(v) for v in values])

    def front_straps(self):
        """Las de delante, ancladas al chasis donde estaba la placa del 3 (Jorge, 18-dic): placa de pavón con marco de latón, pasador y correa tensa
        que salta al hombro y baja por el pecho, por delante del ala. Así, arriba van con la silla y solo abajo con el dragón."""
        for s in (1, -1):
            p, n = self.side_pt(-0.888, 0.936, s, 0.004); p = self.place(p); M_ = K.basis(p, n, V((0, s, 0)))
            P = K.Parts(); P.box(M_, 0.094, 0.082, 0.006); self.parts_obj(P, 'Anchor_Plate', 'gunmetal', smooth=False)
            fr = [M_ @ V((0.051 * cos(a) / max(abs(cos(a)), abs(sin(a))), 0.045 * sin(a) / max(abs(cos(a)), abs(sin(a))), 0.002)) for a in np.linspace(0, 2 * pi, 41)]; self.sweep('Anchor_Frame', fr, K.prof_circle(0.005, 8), 'gold')
            R = K.Parts()
            for a, b in ((1, 1), (1, -1), (-1, 1), (-1, -1)): R.rivet(M_ @ V((0.038 * a, 0.031 * b, 0.0035)), n, 0.0048)
            self.parts_obj(R, 'Anchor_Rivets', 'gold')
            pin = p + n * 0.026; air = V((0.30 * s, -0.27, -0.19)); run = (air - n * air.dot(n)).normalized(); ax = n.cross(run).normalized()      # el pasador, de través a la correa
            H = K.Parts()
            for k in (1, -1):
                H.box(K.basis(p + ax * 0.034 * k + n * 0.015, n, run), 0.026, 0.006, 0.032); H.cyl(K.basis(p + ax * 0.034 * k + n * 0.029, ax), 0.013, 0.013, 0.006, 20)
            H.cyl(K.basis(pin, ax), 0.0055, 0.0055, 0.086, 14); self.parts_obj(H, 'Anchor_Hinge', 'gold', smooth=False)
            self.sweep('Anchor_Loop', [pin - ax * 0.025, pin + ax * 0.025], K.prof_circle(0.0115, 20), 'strap')
            path = [V((0.245 * s, -0.91, 0.94)), V((0.40 * s, -1.04, 0.85)), V((0.54 * s, -1.18, 0.78)), V((0.64 * s, -1.42, 0.72)), V((0.72 * s, -1.66, 0.60))]      # al hombro y, después, pecho abajo
            for z in (0.45, 0.30, 0.12, -0.08, -0.28, -0.46): h = self.back.bv.ray_cast(V((0.75 * s, -3.2, z)), V((0, 1, 0))); path.append(h[0] + h[1] * 0.006)
            path[0] = pin + n * 0.0085; path.append(path[-1] + V((0, 0.05, -0.10)))            # (el final se mete en la piel: no se ve cortada)
            pts = K.resample(self.taut(K.resample(K.catmull(path, 10), 90)), 90); near = [self.back.bv.find_nearest(q) for q in pts]
            touch = next(i for i in range(8, len(pts)) if near[i][3] < 0.024)                                        # donde toca al dragón
            ups = [(n * (1 - t) + nr[1] * t).normalized() for nr, t in zip(near, (sstep(0, touch, i) for i in range(len(pts))))]
            for _ in range(6): ups = [ups[0]] + [(ups[i - 1] + ups[i] * 2 + ups[i + 1]).normalized() for i in range(1, len(ups) - 1)] + [ups[-1]]
            o = self.sweep('Strap_Front', pts, K.prof_rect(0.05, 0.0, 0.0045, 0.0015), 'strap', ups=ups); nv = len(o.data.vertices) // len(pts)
            d = [0.0]
            for i in range(1, len(pts)): d.append(d[-1] + (pts[i] - pts[i - 1]).length)
            f = [min(1.0, x / d[touch]) for x in d]; self.follow(o, [f[i // nv] for i in range(len(o.data.vertices))])
            k = next(i for i in range(len(pts)) if d[i] > 0.36 * d[touch]); fu = K.frames(pts, ups)[k]; b = self.buckle('Strap_Front_Buckle', pts[k], fu[1], fu[0]); self.follow(b, [f[k]] * len(b.data.vertices))
            C.info('correa delantera %+d: toca al dragón a %.2f m del chasis, en %s; largo %.2f m' % (s, d[touch], tuple(round(x, 2) for x in pts[touch]), d[-1]))

    def straps(self):
        """Las de atrás, por detrás de la membrana, con su hebilla de latón; las de delante, en front_straps."""
        self.front_straps()
        for s in (1, -1):
            c = K.resample(K.catmull([V((s * x, y, 0)) for x, y in ((0.28, 0.36), (0.50, 0.56), (0.80, 0.62))], 10), 60); pts, ups = [], []      # (x, y): las del ensayo con el piloto
            for p in c:
                on = abs(p.x) < self.padw(p.y) - 0.01; z = self.back(p.x, p.y) + T + 0.004 if on else self.back.wide(p.x, p.y) + 0.006; pts.append(V((p.x, p.y, z))); ups.append(self.back.normal(p.x, p.y) if on else V((0, 0, 1)))
            for i in range(1, len(pts) - 1): pts[i].z = max(pts[i].z, (pts[i - 1].z + pts[i + 1].z) / 2 - 0.004)
            self.sweep('Strap_Rear', pts, K.prof_rect(0.05, 0.0, 0.0045, 0.0015), 'strap', ups=ups)
            k = int(len(pts) * 0.55); self.buckle('Strap_Rear_Buckle', pts[k], ups[k], (pts[k + 1] - pts[k - 1]).normalized())

    def build(self):
        self.hull(); self.cowl(); self.beak(); self.grille(); self.lamps(); self.hub(); self.furnace(); self.trims(); self.plumbing()
        self.pad(); self.apply_fit(); self.skirt(); self.cockpit(); self.handles(); self.seat(); self.pegs(); self.straps()
        objs = [o for o in self.col.objects if o.type == 'MESH']; C.info('silla: %d piezas, %d triángulos' % (len(objs), C.triangulos(objs)))
        return objs


# ------------------------------------------------------------------------------- fotos
def concept_views():
    """Las cuatro vistas de la silla sola del concept, sueltas, para compararlas."""
    a = F.pixels(BO.CONCEPT); out = []
    for i, n in enumerate(('side', 'top', 'front', 'rear')):
        h, w = a.shape[0] // 2, a.shape[1] // 2; q = a[(i // 2) * h:(i // 2) * h + h, (i % 2) * w:(i % 2) * w + w]; f = os.path.join(OUT, '_concept_%s.png' % n); F.save(q, f); out.append(f)
    return out


def studio():
    F.studio(32 if DRAFT else 128); PS.backdrop(); W = dict(centre=(0, BO.CY, BO.CZ), width=2.85); sc = bpy.context.scene; RES = (960, 540) if DRAFT else (1920, 1080)
    bpy.data.collections['Dragon_Ref'].hide_render = True; names = []
    for v in ('side', 'top', 'front', 'rear'):
        cam = C.camara('Cam_' + v); m = Matrix(PS.ROT[v]); cam.location = V(W['centre']) + m.col[2] * 60; cam.rotation_euler = m.to_euler(); cam.data.type = 'ORTHO'; cam.data.ortho_scale = W['width']; cam.data.clip_end = 300
        sc.camera = cam; F.render(os.path.join(OUT, 'studio_' + v + '.png'), *RES); C.ok('studio_' + v); names.append(v)
    for n, at_, look in (('studio_front_quarter', (2.3, -3.2, 2.1), (0, -0.55, 0.85)), ('studio_rear_quarter', (2.2, 2.4, 2.2), (0, -0.30, 0.80)), ('studio_cockpit', (0.55, 0.15, 1.75), (0, -0.85, 1.05))):
        cam = C.camara('Cam_' + n); cam.location = at_; cam.rotation_euler = (V(look) - V(at_)).to_track_quat('-Z', 'Y').to_euler(); cam.data.type = 'PERSP'; cam.data.lens = 40 if 'cockpit' in n else 50; cam.data.clip_start = 0.02
        sc.camera = cam; F.render(os.path.join(OUT, n + '.png'), *RES); C.ok(n)
    cv = concept_views(); f = lambda n: os.path.join(OUT, 'studio_%s.png' % n)
    BO.OUT = OUT; BO.compare('compare_side_top', (cv[0], f('side'), cv[1], f('top'))); BO.compare('compare_front_rear', (cv[2], f('front'), cv[3], f('rear')))
    for x in cv: os.remove(x)


def mounted():
    """El piloto en su postura sobre la silla y el dragón en reposo, con las vistas de pose_sheets."""
    rig, seat, _ = F.load(F.NEW_BAR)
    for x in list(bpy.data.collections['Saddle_Proxy'].objects): bpy.data.objects.remove(x, do_unlink=True)
    o = dict(RP.RACE, bar=F.NEW_BAR); seat.location = (0, PS.SY, PS.SZ); pose, origin, rep = RP.race_pose(o); rig.location = origin; pose.apply(rig); bpy.context.view_layer.update(); eye = seat.matrix_world @ rep['eyes']
    with bpy.data.libraries.load(BLEND) as (a, b): b.collections = ['Saddle']
    bpy.context.scene.collection.children.link(b.collections[0]); return eye


if __name__ == '__main__':
    if '--mounted' in ARG or '--fp' in ARG:
        eye = mounted(); F.OUT = PS.OUT = OUT; RES = (960, 540) if DRAFT else (1920, 1080)
        if '--fp' in ARG:
            F.dragon(); F.studio(24 if DRAFT else 128); F.sky(); at_ = eye + F.CAM_BACK; F.ONLY = []
            F.first_person('fp', at_, res=RES); F.first_person('fp_helmet', at_, helmet=True, res=RES)
        else:
            F.studio(24 if DRAFT else 128); PS.backdrop(); PS.D, back = PS.neutral(); PS.D['front'] = PS.slab(PS.D['cut'], -0.92, 1.05, 'Slab_Shoulders'); bpy.context.scene.collection.children.link(bpy.data.collections.new('Guide'))
            if '--collide' in ARG: BO.collide(type('S', (), {'out': [x for x in bpy.data.collections['Saddle'].objects if x.type == 'MESH']})(), skip=('Pad', 'Strap', 'Grip', 'Lever', 'Peg', 'Gauge', 'Fleece'))
            W = dict(centre=(0, BO.CY, BO.CZ), width=2.85); P34 = dict(at=(2.9, -3.3, 2.5), look=(0, -0.22, 0.88), lens=45); R34 = dict(at=(2.8, 3.1, 2.5), look=(0, -0.12, 0.85), lens=45)
            PS.shot('mounted_side', 'cut', 'side', **W); PS.shot('mounted_top', 'full', 'top', **W); PS.shot('mounted_front', 'front', 'front', **W); PS.shot('mounted_rear', 'rear', 'rear', **W)
            PS.shot('mounted_front_quarter', 'full', **P34); PS.shot('mounted_rear_quarter', 'full', **R34); PS.shot('mounted_nose', 'full', at=(1.25, -2.55, 1.25), look=(0, -1.35, 0.88), lens=50)
            PS.sheet('sheet_mounted', ('mounted_side', 'mounted_top', 'mounted_front', 'mounted_rear'))
        sys.exit()
    C.vacia(); back = Back(); M = materials(); B = Builder(M, back); objs = B.build()
    if '--nosave' not in ARG: bpy.ops.wm.save_as_mainfile(filepath=BLEND); C.ok('guardado ' + BLEND)
    if '--norender' not in ARG: studio()
