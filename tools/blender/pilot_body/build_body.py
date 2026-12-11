"""Cuerpo del piloto de dragón (steampunk), modelado por código sobre la base CC0 «Human Base Meshes» de Blender Studio
(cuerpo masculino realista de Dan Ulrich) a partir del concept source_assets/references/pilot_body (frente, perfil, espalda).
El casco va aparte (tools/blender/pilot_helmet); se juntan en el juego.

Uso:  node tools/blender/run.mjs tools/blender/pilot_body/build_body.py [-- --render] [--quick] [--nosave] [--samples 32]
      --shots neck,shoulder,q34,q34b,legs,belt,toe,fp_l,hand_l,arm_out,elbow  vistas en perspectiva (shots.png); --wb en Workbench; --only Obj1,Obj2
      (también shin, arm_r)
      --landmarks  imprime hombros, codos, muñecas, caderas, rodillas y tobillos
      --probe script.py  ejecuta un script con el cuerpo base (B, M) y sale; --post script.py, lo mismo tras construirlo todo
Guarda:  <BLENDER_PROYECTOS>/pilot_body.blend
Renders: tools/blender/output/pilot_body/  (comparaciones con el concept: cmp_front/side/back.png)

Ejes: Z arriba, el piloto mira a -Y, +X = su lado izquierdo. Unidades: metros; los pies (suela) en z = 0.
Pensado para riggear: la ropa sale de la malla del cuerpo (mismos bucles en codos, rodillas y hombros) y las piezas
rígidas de latón van en objetos aparte para emparentarlas a los huesos."""
import bpy, bmesh, os, sys, math
import numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
from math import sin, cos, pi, radians as rad

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common
import steam_kit as K
from steam_kit import Parts, basis, mesh_obj, sweep_geom, prof_rect, prof_circle, transport_ups, frames, along, catmull, \
    resample, lerp, sstep, mx

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default=None):
    if name in ARGS:
        i = ARGS.index(name)
        return ARGS[i + 1] if i + 1 < len(ARGS) and not ARGS[i + 1].startswith('--') else True
    return default

OUT = common.carpeta(common.SALIDA, 'pilot_body')
REF = os.path.join(common.RAIZ, 'source_assets', 'references', 'pilot_body')
SRC = os.path.join(common.RAIZ, 'source_assets', 'models', 'human_base_meshes', 'human-base-meshes-bundle-v1.4.1',
                   'human_base_meshes_bundle.blend')
BLEND = os.path.join(common.PROYECTOS, 'pilot_body.blend')
HEIGHT, SOLE = 1.80, 0.03          # altura del piloto (coronilla) y grosor de la suela: el cuerpo empieza a SOLE del suelo

# concept: recortes de 600×1075 px a la misma escala; la suela está en la fila 1065 y el centro en la columna 300
REF_W, REF_H, REF_SOLE = 600, 1075, 1065
PX = float(arg('--px', 0.00184))   # metros por píxel del concept

# ----------------------------------------------------------------------------------------------- cuerpo base
def load_body():
    with bpy.data.libraries.load(SRC, link=False) as (src, dst): dst.objects = ['GEO-body_male_realistic']
    ob = dst.objects[0]; K.COL.objects.link(ob); ob.location = (0, 0, 0)
    for o in bpy.context.view_layer.objects: o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    for m in list(ob.modifiers):
        if m.type == 'MULTIRES':
            try: bpy.ops.object.multires_base_apply(modifier=m.name)
            except Exception as e: common.aviso('multires_base_apply: %s' % e)
        ob.modifiers.remove(m)
    me = ob.data; co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    s = HEIGHT / (co[:, 2].max() - co[:, 2].min())
    me.transform(Matrix.Translation((0, 0, SOLE - co[:, 2].min() * s)) @ Matrix.Scale(s, 4)); me.update()
    ob.name = me.name = 'Body_Base'
    common.info('cuerpo base: %d vértices, escala %.4f' % (len(me.vertices), s))
    return ob

# ----------------------------------------------------------------------------------------------- datos del cuerpo
FINGERS, TOES = set(range(64, 104)), set(range(25, 64))
STITCH_EXTRA, GLOVE = [], {}            # costuras que añaden otras piezas; dedos del guante (para sus costuras)
FS_HEAD = {2, 3, 4, 5, 7, 8, 17, 22}

class BodyData:
    """Posiciones, normales, caras, grupos de caras (face sets del paquete) y un BVH del cuerpo base."""
    def __init__(self, ob):
        me = ob.data; self.ob = ob; n = len(me.vertices)
        self.co = np.empty(n * 3); me.vertices.foreach_get('co', self.co); self.co = self.co.reshape(-1, 3)
        self.no = np.empty(n * 3); me.vertex_normals.foreach_get('vector', self.no); self.no = self.no.reshape(-1, 3)
        self.polys = [tuple(p.vertices) for p in me.polygons]
        self.fs = np.zeros(len(me.polygons), dtype=np.int32)
        a = me.attributes.get('.sculpt_face_set')
        if a: a.data.foreach_get('value', self.fs)
        self.cen = np.array([self.co[list(f)].mean(0) for f in self.polys])
        self.bvh = BVHTree.FromPolygons([V(c) for c in self.co], self.polys)
    def sets(self, ids): return np.isin(self.fs, list(ids))

def _adjacency(F, n):
    nb = [set() for _ in range(n)]; ec = {}
    for f in F:
        for a, b in zip(f, f[1:] + f[:1]):
            nb[a].add(b); nb[b].add(a); k = (min(a, b), max(a, b)); ec[k] = ec.get(k, 0) + 1
    bnb = [set() for _ in range(n)]
    for (a, b), c in ec.items():
        if c == 1: bnb[a].add(b); bnb[b].add(a)
    def pad(lists):
        d = max(1, max(len(l) for l in lists)); idx = np.zeros((n, d), dtype=np.int64); m = np.zeros((n, d), bool)
        for i, l in enumerate(lists):
            l = list(l); idx[i, :len(l)] = l; m[i, :len(l)] = True
        return idx, m
    bnd = np.array([len(b) > 0 for b in bnb])
    return pad(nb), pad(bnb), bnd

def taubin(P, adj, k, lam=0.5, mu=-0.53, pin=None):
    """Suavizado de Taubin (no encoge): los bordes solo se suavizan a lo largo del borde."""
    (idx, m), (bidx, bm), bnd = adj
    cnt = m.sum(1)[:, None].clip(1); bcnt = bm.sum(1)[:, None].clip(1)
    for _ in range(k):
        for f in (lam, mu):
            mean = (P[idx] * m[..., None]).sum(1) / cnt
            bmean = (P[bidx] * bm[..., None]).sum(1) / bcnt
            L = np.where(bnd[:, None], np.where(bcnt >= 2, bmean, P), mean) - P
            if pin is not None: L[pin] = 0
            P = P + f * L
    return P

def push_out(P, bvh, tmin):
    """Ningún vértice a menos de tmin de la superficie (por fuera)."""
    for i in range(len(P)):
        loc, nrm, _, _ = bvh.find_nearest(V(P[i]))
        if loc is None: continue
        d = (V(P[i]) - loc).dot(nrm)
        if d < tmin[i]: P[i] = np.array(V(P[i]) + nrm * (tmin[i] - d))
    return P

def garment(B, name, sel, thick, mats, iters=18, tmin_k=0.8, pin_bnd=False, subsurf=1, solid=0.0, rounds=3):
    """Prenda que sale de la malla del cuerpo (las caras de sel), separada según thick(p) y suavizada para que no
    marque los músculos. Conserva los bucles del cuerpo (codos, rodillas), útil para el rig."""
    faces = [B.polys[i] for i in np.where(sel)[0]]
    used = sorted({v for f in faces for v in f}); rm = {v: i for i, v in enumerate(used)}
    F = [[rm[v] for v in f] for f in faces]
    P0 = B.co[used]; T = np.array([thick(V(p)) for p in P0])
    P = P0 + B.no[used] * T[:, None]
    adj = _adjacency(F, len(used)); pin = adj[2] if pin_bnd else None
    for _ in range(rounds):
        P = taubin(P, adj, max(1, iters // rounds), pin=pin); P = push_out(P, B.bvh, T * tmin_k)
    ob = mesh_obj(name, P, F, mats, smooth=True)
    if solid:
        so = ob.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = solid; so.offset = -1.0; so.use_even_offset = True
    if subsurf:
        ss = ob.modifiers.new('Subdivision', 'SUBSURF'); ss.levels = subsurf; ss.render_levels = subsurf
    return ob

def mesh_arrays(ob):
    me = ob.data; n = len(me.vertices); co = np.empty(n * 3); me.vertices.foreach_get('co', co)
    return co.reshape(-1, 3), [tuple(p.vertices) for p in me.polygons]

def bvh_of(ob, evaluated=False):
    if evaluated:
        dg = bpy.context.evaluated_depsgraph_get(); return BVHTree.FromObject(ob, dg)
    co, F = mesh_arrays(ob); return BVHTree.FromPolygons([V(c) for c in co], F)

# ----------------------------------------------------------------------------------------------- materiales
def make_materials():
    W = K.mat_worn; M = {}
    M['coat'] = W('Coat_Leather', (0.085, 0.040, 0.020), (0.20, 0.11, 0.06), (0.02, 0.011, 0.006), 0.0, (0.58, 0.44, 0.8),
                  mscale=5, stretch=(1, 1, 2.2), wear_ramp=(0.5, 0.9), ao=0.03, grime_k=1.1, bump=0.15, bscale=60, spec=0.35,
                  tex='Leather014', tscale=2.4, tint=(1.40, 0.62, 0.30), tbump=1.0, twear=0.22, tbw=True)
    M['bib'] = W('Bib_Leather', (0.14, 0.05, 0.025), (0.28, 0.12, 0.06), (0.03, 0.012, 0.006), 0.0, (0.55, 0.42, 0.78),
                 mscale=7, ao=0.02, bump=0.12, bscale=80, spec=0.35, tex='Leather038', tscale=3.0, tint=(0.82, 0.33, 0.18),
                 tbump=0.8, twear=0.2, tbw=True)
    M['dark'] = W('Leather_Dark', (0.045, 0.024, 0.014), (0.10, 0.058, 0.034), (0.012, 0.007, 0.004), 0.0, (0.6, 0.48, 0.8),
                  mscale=20, ao=0.015, bump=0.15, bscale=150, spec=0.35, tex='Leather030', tscale=5.0, tint=(0.55, 0.44, 0.38),
                  tbump=0.8, twear=0.15)
    M['boot'] = W('Leather_Boot', (0.06, 0.032, 0.018), (0.14, 0.08, 0.045), (0.015, 0.008, 0.005), 0.0, (0.5, 0.38, 0.8),
                  mscale=12, ao=0.02, bump=0.12, bscale=120, spec=0.4, tex='Leather030', tscale=4.0, tint=(0.70, 0.52, 0.40),
                  tbump=0.8, twear=0.25)
    M['cloth'] = W('Trousers_Cloth', (0.035, 0.032, 0.024), (0.06, 0.055, 0.042), (0.01, 0.009, 0.007), 0.0, (0.85, 0.8, 0.95),
                   mscale=8, ao=0.03, tex='Fabric030', tscale=9.0, tint=(0.075, 0.068, 0.052), tbump=0.5, twear=0.1, tbw=True)
    M['knit'] = W('Knit_Black', (0.012, 0.012, 0.012), (0.03, 0.03, 0.03), (0.004, 0.004, 0.004), 0.0, (0.85, 0.8, 0.95),
                  mscale=20, ao=0.01, tex='Fabric085', tscale=16.0, tint=(0.028, 0.027, 0.026), tbump=0.6, twear=0.1, tbw=True)
    M['fur'] = W('Fur_Sheepskin', (0.55, 0.50, 0.42), (0.68, 0.63, 0.54), (0.16, 0.13, 0.10), 0.0, (0.95, 0.9, 1.0),
                 mscale=10, ao=0.01, grime_k=0.5, tex='Fabric084', tscale=5.0, tint=(1.75, 1.45, 1.02), tbump=1.0, twear=0.1, tbw=True)
    M['brass'] = W('Brass', (0.34, 0.215, 0.07), (0.64, 0.45, 0.17), (0.035, 0.022, 0.009), 1.0, (0.42, 0.24, 0.74),
                   mscale=18, wear_ramp=(0.6, 0.9), ao=0.02, grime_k=1.7, bump=0.07, bscale=300,
                   rust=(0.06, 0.045, 0.024), rust_ramp=(0.5, 0.66), rust_scale=8, rust_metal=0.3,
                   tex='Metal048C', tscale=3.5, tint=(0.60, 0.48, 0.32), tbump=0.4, twear=0.3)
    M['steel'] = W('Steel_Worn', (0.105, 0.096, 0.086), (0.23, 0.215, 0.195), (0.028, 0.022, 0.018), 0.9, (0.48, 0.34, 0.78),
                   mscale=24, wear_ramp=(0.62, 0.92), ao=0.01, grime_k=1.2, rust=(0.13, 0.055, 0.022), rust_ramp=(0.54, 0.68),
                   rust_scale=8, tex='Metal021', tscale=5.0, tint=(0.66, 0.62, 0.58), tbump=0.4, twear=0.25)
    M['iron'] = W('Iron_Dark', (0.05, 0.045, 0.04), (0.11, 0.095, 0.08), (0.01, 0.008, 0.006), 0.8, (0.45, 0.4, 0.7), mscale=60,
                  tex='Metal038', tscale=7.0, tint=(0.8, 0.8, 0.8), tbump=0.3, twear=0.15)
    M['sole'] = W('Rubber_Sole', (0.03, 0.025, 0.02), (0.06, 0.05, 0.04), (0.008, 0.007, 0.006), 0.0, (0.75, 0.6, 0.9), mscale=30, ao=0.01,
                  tex='Rubber004', tscale=9.0, tint=(0.55, 0.50, 0.45), tbump=0.6, twear=0.2)
    M['glove'] = W('Glove_Leather', (0.040, 0.022, 0.013), (0.095, 0.055, 0.032), (0.010, 0.006, 0.004), 0.0, (0.5, 0.36, 0.75),
                   mscale=26, ao=0.008, bump=0.1, bscale=200, spec=0.35, tex='Leather021', tscale=9.0, tint=(2.10, 1.25, 0.78),
                   tbump=0.7, twear=0.18, tbw=True)
    M['black'] = K.mat_pbr('Black', (0.008, 0.007, 0.006), None, 0.0, 0.6)
    M['rubber'] = W('Hose_Rubber', (0.022, 0.018, 0.015), (0.05, 0.042, 0.034), (0.006, 0.005, 0.004), 0.0, (0.45, 0.38, 0.7),
                    mscale=40, ao=0.004, tex='Rubber004', tscale=28.0, tint=(0.40, 0.37, 0.34), tbump=0.5, twear=0.15)
    M['thread'] = K.mat_pbr('Thread', (0.30, 0.22, 0.13), None, 0.0, 0.7)
    M['face'] = W('Gauge_Face', (0.74, 0.68, 0.52), (0.55, 0.46, 0.30), (0.2, 0.15, 0.09), 0.0, (0.4, 0.45, 0.6), mscale=140, ao=0.004)
    M['red'] = K.mat_pbr('Needle_Red', (0.70, 0.015, 0.008), None, 0.0, 0.3)
    M['glass'] = K.mat_glass('Glass_Gauge', tint=(0.92, 0.92, 0.9), frac=0.0, fres=0.22)
    return M

# ----------------------------------------------------------------------------------------------- ropa
Z_BELT = 1.058                       # centro del cinturón (concept)

def coat_thick(p):
    torso = 1.0 - sstep(0.15, 0.24, abs(p.x))
    chest = torso * sstep(-0.02, -0.08, p.y) * sstep(1.06, 1.16, p.z) * (1 - sstep(1.42, 1.50, p.z))
    fore = sstep(0.24, 0.30, abs(p.x)) * (1 - sstep(1.14, 1.22, p.z))          # antebrazo más fino que el brazo
    return 0.021 + 0.006 * torso + 0.010 * chest - 0.006 * fore

def build_coat(B, M):
    c = B.cen
    torso = B.sets({1, 19}) | (B.sets({18}) & (c[:, 2] > 1.015))
    torso &= ~(c[:, 2] > 1.53)                                        # el cuello va aparte (cuello alto y borrego)
    arms = B.sets({20, 21}) | (B.sets({11, 12}) & (c[:, 2] > 1.0))        # la manga acaba bajo el puño del guante
    ob = garment(B, 'Coat', torso | arms, coat_thick, [M['coat']], iters=30, subsurf=0)
    envelope_torso(ob, B); drape_back(ob)
    ss = ob.modifiers.new('Subdivision', 'SUBSURF'); ss.levels = ss.render_levels = 1
    return ob

# perfil de la espalda del abrigo (z, y del punto más saliente de cada corte): casi vertical, del cuello al cinturón
BACK = [(1.00, 0.165), (1.06, 0.167), (1.15, 0.169), (1.26, 0.172), (1.36, 0.174), (1.42, 0.172), (1.47, 0.165), (1.50, 0.156), (1.54, 0.135)]

def drape_back(ob):
    """La espalda del abrigo cae recta del cuello al cinturón: cada corte horizontal de la mitad trasera se escala en Y hasta
    el perfil BACK (el cuerpo marcaba los omóplatos y la curva lumbar, y eso hacía chepa). Las mangas no se tocan."""
    co, F = mesh_arrays(ob); bv = BVHTree.FromPolygons([V(p) for p in co], [list(f) for f in F])
    zs = np.arange(1.00, 1.541, 0.01); top = []
    for z in zs:
        hs = [bv.ray_cast(V((x, 0.6, z)), V((0, -1, 0)), 0.6)[0] for x in np.linspace(-0.11, 0.11, 13)]
        ys = [h.y for h in hs if h is not None and h.y > 0.03]; top.append(max(ys) if ys else np.nan)
    top = np.array(top); ok = ~np.isnan(top); top = np.interp(zs, zs[ok], top[ok])
    k = np.interp(zs, [b[0] for b in BACK], [b[1] for b in BACK]) / top
    for _ in range(2): k[1:-1] = (k[:-2] + 2 * k[1:-1] + k[2:]) / 4
    f = np.interp(co[:, 2], zs, k); w = np.array([1 - sstep(0.17, 0.23, abs(x)) for x in co[:, 0]])
    m = co[:, 1] > 0; co[m, 1] *= 1 + (f[m] - 1) * w[m]
    ob.data.vertices.foreach_set('co', co.ravel()); ob.data.update()

def envelope_torso(ob, B, win=24.0):
    """Rellena los huecos del torso (entre pectorales, abdominales) con la envolvente de cada corte: el abrigo cae
    recto sobre el pecho en vez de marcar los músculos."""
    me = ob.data; co, F = mesh_arrays(ob)
    tor = (np.abs(co[:, 0]) < 0.19) & (co[:, 2] > 1.0) & (co[:, 2] < 1.5)
    new = co.copy()
    for i in np.where(tor)[0]:
        z = co[i, 2]; sl = co[tor & (np.abs(co[:, 2] - z) < 0.025)]
        yc = 0.0; a = np.arctan2(sl[:, 0], -(sl[:, 1] - yc)); r = np.hypot(sl[:, 0], sl[:, 1] - yc)
        ai = math.atan2(co[i, 0], -(co[i, 1] - yc)); d = np.abs((a - ai + pi) % (2 * pi) - pi)
        w = d < rad(win if abs(ai) < pi / 2 else 42.0); renv = r[w].max() if w.any() else 0.0; ri = math.hypot(co[i, 0], co[i, 1] - yc)
        if renv > ri:
            k = 0.92 * (renv - ri) * sstep(1.0, 1.08, z) * (1 - sstep(1.44, 1.5, z))
            new[i, 0] += sin(ai) * k; new[i, 1] -= cos(ai) * k
    adj = _adjacency([list(f) for f in F], len(co))
    new = taubin(new, adj, 22, pin=~tor); new = push_out(new, B.bvh, np.full(len(new), 0.013))
    new = taubin(new, adj, 4); new = push_out(new, B.bvh, np.full(len(new), 0.012))
    me.vertices.foreach_set('co', new.ravel()); me.update()

def build_trousers(B, M):
    c = B.cen
    sel = B.sets({23, 24}) | (B.sets({15, 16}) & (c[:, 2] > 0.36)) | (B.sets({18}) & (c[:, 2] < 1.08))
    th = lambda p: 0.012 + 0.012 * sstep(0.45, 0.72, p.z) * (1 - sstep(0.98, 1.06, p.z))
    return garment(B, 'Trousers', sel, th, [M['cloth']], iters=24)

def build_gloves(B, M):
    c = B.cen
    sel = B.sets({9, 10} | FINGERS) | (B.sets({11, 12}) & (c[:, 2] < 1.0))
    return garment(B, 'Gloves', sel, lambda p: 0.0032, [M['glove']], iters=2, tmin_k=0.85, rounds=1, subsurf=0)

BOOT_TOP = lambda y: 0.455 + 0.30 * y        # borde de la caña: más alto por detrás

def build_boots(B, M):
    c = B.cen
    sel = B.sets({13, 14} | TOES) | (B.sets({15, 16}) & (c[:, 2] < BOOT_TOP(c[:, 1]) + 0.03))
    th = lambda p: 0.021 - 0.007 * sstep(0.10, 0.25, p.z) + 0.009 * sstep(-0.02, 0.10, -p.y) * (1 - sstep(0.07, 0.13, p.z))   # puntera más llena
    ob = garment(B, 'Boots', sel, th, [M['boot']], iters=60, subsurf=0)
    # el pie de la bota sale de la envolvente convexa del pie: puntera lisa, sin marcar los dedos
    co, F = mesh_arrays(ob); adj = _adjacency([list(f) for f in F], len(co))
    m = (co[:, 2] < 0.14) & (co[:, 1] < 0.09); T = np.array([th(V(p)) for p in co]) * 0.85
    fidx = sorted({v for i in np.where(B.sets({13, 14} | TOES))[0] for v in B.polys[i]})
    hulls = {}
    for sgn in (1, -1):
        bm2 = bmesh.new(); vs = [bm2.verts.new(B.co[i]) for i in fidx if np.sign(B.co[i][0]) == sgn]
        bmesh.ops.convex_hull(bm2, input=vs); bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces[:])
        hulls[sgn] = BVHTree.FromBMesh(bm2); bm2.free()
    wgt = 1 - np.array([sstep(0.09, 0.14, z) for z in co[:, 2]])          # pegado a la envolvente (desplazada T) y relajado
    (idx, msk), _, _ = adj; cnt = msk.sum(1)[:, None].clip(1)
    for it in range(200):                                                 # Laplace + pegado: deshace los pliegues de los dedos
        if it:
            mean = (co[idx] * msk[..., None]).sum(1) / cnt; co[m] += 0.7 * (mean - co)[m]
        for i in np.where(m)[0]:
            loc, nrm, _, _ = hulls[1 if co[i, 0] > 0 else -1].find_nearest(V(co[i]))
            if loc is not None: co[i] = co[i] * (1 - wgt[i]) + np.array(loc + nrm * T[i]) * wgt[i]
    rest = np.where(~(m & (wgt > 0.5)))[0]; co[rest] = push_out(co[rest], B.bvh, T[rest])   # la envolvente ya está fuera del pie
    ob.data.vertices.foreach_set('co', co.ravel()); ob.data.update()
    me = ob.data; bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0.455), plane_no=V((0, -0.30, 1)).normalized(),
                           clear_outer=True)
    for v in bm.verts:                         # planta plana sobre la suela
        if v.co.z < SOLE + 0.004: v.co.z = SOLE + 0.002
    bm.to_mesh(me); bm.free(); me.update()
    so = ob.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.005; so.offset = -1.0; so.use_rim_only = True
    # suela y tacón: contorno de la planta (envolvente convexa) + 5 mm
    co, _ = mesh_arrays(ob); sole, welts = Parts(), Parts()
    for sgn in (1, -1):
        pts = co[(co[:, 2] < SOLE + 0.03) & (np.sign(co[:, 0]) == sgn)][:, :2]
        hull = _hull2d(pts); cen = hull.mean(0)
        out = [tuple(q + (q - cen) / max(1e-6, np.linalg.norm(q - cen)) * 0.005) for q in hull]
        ys = [q[1] for q in out]; y0_, y1_ = min(ys), max(ys); Lf = y1_ - y0_      # puntera = y mínima (mira a -Y)
        sole.prism(Matrix(), clip_y(out, None, y0_ + 0.60 * Lf), 0.0, SOLE + 0.011)          # planta
        sole.prism(Matrix(), clip_y(out, y1_ - 0.28 * Lf, None), 0.0, SOLE + 0.011)          # tacón
        sole.prism(Matrix(), clip_y(out, y0_ + 0.60 * Lf - 0.001, y1_ - 0.28 * Lf + 0.001), 0.011, SOLE + 0.011)   # cintura (puente)
        wp = [V((q[0], q[1], SOLE + 0.011)) - V((q[0] - cen[0], q[1] - cen[1], 0)).normalized() * 0.0012 for q in out]
        wp = resample(wp + [wp[0]], 90); wp[-1] = wp[0]                     # vira: tira de cuero sobre la suela, cosida
        welts.add(*sweep_geom(wp, [V((0, 0, 1))] * len(wp), prof_rect(0.0075, 0.0, 0.0030, 0.0010), caps=False))
        so_ = [p_ + V((0, 0, 0.0031)) + V((p_.x - cen[0], p_.y - cen[1], 0)).normalized() * 0.0016 for p_ in wp]
        STITCH_EXTRA.append((so_, [V((0, 0, 1))] * len(so_), (0.0,)))
    sole.obj('Boot_Soles', M['sole'], smooth=False, bevel=0.0025, bevel_seg=2)
    welts.obj('Boot_Welts', M['boot'], smooth=True)
    return ob

def clip_y(poly, lo, hi):
    """Recorta un polígono 2D a la banda lo <= y <= hi (None = sin límite)."""
    P = [tuple(q) for q in poly]
    for bound, keep in ((lo, lambda q, b: q[1] >= b), (hi, lambda q, b: q[1] <= b)):
        if bound is None or not P: continue
        out = []
        for i in range(len(P)):
            a, b_ = P[i - 1], P[i]; ia, ib = keep(a, bound), keep(b_, bound)
            if ia != ib:
                t = (bound - a[1]) / (b_[1] - a[1]); out.append((a[0] + t * (b_[0] - a[0]), bound))
            if ib: out.append(b_)
        P = out
    return P

def _hull2d(P):
    P = sorted(map(tuple, np.round(P, 6)))
    if len(P) < 3: return np.array(P)
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in P:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return np.array(lo[:-1] + up[:-1])

def neck_center(B, z):
    m = (np.abs(B.co[:, 2] - z) < 0.012) & (np.abs(B.co[:, 0]) < 0.085) & (B.co[:, 1] > -0.11) & (B.co[:, 1] < 0.10)
    q = B.co[m]; return V((0.0, (q[:, 1].min() + q[:, 1].max()) / 2, z)) if len(q) else V((0, -0.01, z))

def ring_radii(bvh, c, n, zdir=0.0, maxd=0.5):
    r = np.zeros(n)
    for k in range(n):
        a = 2 * pi * k / n; d = V((sin(a), -cos(a), zdir)).normalized()
        hit = bvh.ray_cast(c, d, maxd); r[k] = (hit[0] - c).length if hit[0] is not None else np.nan
    if np.isnan(r).all(): return np.full(n, 0.06)
    good = ~np.isnan(r); idx = np.arange(n)
    r[~good] = np.interp(idx[~good], idx[good], r[good], period=n)
    return r

def circ_smooth(r, k=2, it=2):
    for _ in range(it): r = sum(np.roll(r, s) for s in range(-k, k + 1)) / (2 * k + 1)
    return r

def build_turtleneck(B, M):
    NA, zs = 40, np.linspace(1.485, 1.60, 9)
    verts = []
    for j, z in enumerate(zs):
        c = neck_center(B, z); r = circ_smooth(ring_radii(B.bvh, c, NA), 3, 3) + 0.009 + 0.004 * (j == len(zs) - 1)
        for k in range(NA):
            a = 2 * pi * k / NA; verts.append(c + V((sin(a), -cos(a), 0)) * r[k])
    faces = [(j * NA + k, j * NA + (k + 1) % NA, (j + 1) * NA + (k + 1) % NA, (j + 1) * NA + k) for j in range(len(zs) - 1) for k in range(NA)]
    ob = mesh_obj('Turtleneck', verts, faces, [M['knit']], smooth=True, outward=neck_center(B, 1.54))
    so = ob.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.004; so.offset = -1.0
    return ob

def build_skirt(B, M, coat, trousers):
    """Faldón del abrigo en 4 paneles (delante y detrás, izquierda y derecha) para que caiga a los lados de la silla."""
    co = np.concatenate([mesh_arrays(trousers)[0], mesh_arrays(coat)[0]])
    co = co[np.abs(co[:, 0]) < 0.235]
    NA, NZ = 96, 15
    zt, zf, zbk = 1.075, 0.652, 0.592                        # arriba (bajo el cinturón), bajo delante y detrás
    yc = float(np.median(co[np.abs(co[:, 2] - zt) < 0.03][:, 1]))
    ang = np.linspace(0, 2 * pi, NA, endpoint=False)
    R = np.zeros((NZ, NA)); prev = None
    for j in range(NZ):
        t = j / (NZ - 1); zr = lerp(zt, (zf + zbk) / 2, t)
        sl = co[np.abs(co[:, 2] - zr) < 0.04]; win = rad(lerp(6, 16, sstep(0.0, 0.45, t)))
        if len(sl) == 0: sl = co[np.abs(co[:, 2] - zt) < 0.04]
        a = np.arctan2(sl[:, 0], -(sl[:, 1] - yc)) % (2 * pi); rr = np.hypot(sl[:, 0], sl[:, 1] - yc)
        r = np.full(NA, np.nan)
        for k in range(NA):
            d = np.abs((a - ang[k] + pi) % (2 * pi) - pi); m = d < win
            if m.any(): r[k] = rr[m].max()
        good = ~np.isnan(r)
        r[~good] = np.interp(np.arange(NA)[~good], np.arange(NA)[good], r[good], period=NA)
        r = circ_smooth(r, 4, 3) if t > 0.3 else np.maximum(circ_smooth(r, 2, 2), r - 0.002)
        if prev is not None: r = np.maximum(r, prev)
        prev = r.copy(); R[j] = r
    for j in range(NZ):
        t = j / (NZ - 1); R[j] = lerp(R[j], circ_smooth(R[j], 5, 4), sstep(0.0, 0.25, t))         # sin bandas verticales
        R[j] = R[j] + lerp(0.004, 0.008, sstep(0.0, 0.2, t)) + 0.038 * t ** 1.5 - 0.012 * t * (1 - np.cos(ang)) / 2 * (np.abs(np.sin(ang)) < 0.7)
    def pt(theta, t, dr=0.0):
        th = theta % (2 * pi); jf = t * (NZ - 1); j0 = min(int(jf), NZ - 2); w = jf - j0
        r0 = np.interp(th, ang, R[j0], period=2 * pi); r1 = np.interp(th, ang, R[j0 + 1], period=2 * pi)
        r = lerp(r0, r1, w) + dr
        zh = lerp(zf, zbk, (1 - cos(theta)) / 2); z = lerp(zt, zh, t)
        return V((r * sin(theta), yc - r * cos(theta), z))
    panels = {   # (ángulo inicial, final) en grados en función de t (0 = arriba, 1 = bajo); 0° = delante, 90° = izquierda
        'FL': (lambda t: lerp(47, 43, t), lambda t: 96, 0.003),
        'FR': (lambda t: -96, lambda t: lerp(-47, -43, t), 0.0),
        'BL': (lambda t: 84, lambda t: 182 - 6 * sstep(0.45, 1.0, t), 0.006),
        'BR': (lambda t: -182 + 6 * sstep(0.45, 1.0, t), lambda t: -84, 0.0045),
    }
    obs = []
    for nm, (fa, fb, dr) in panels.items():
        NU = 22; verts = []
        for j in range(NZ):
            t = j / (NZ - 1); a0, a1 = rad(fa(t)), rad(fb(t))
            if nm == 'FR' or nm == 'BR': a0, a1 = rad(fa(t)), rad(fb(t))
            for i in range(NU + 1): verts.append(pt(lerp(a0, a1, i / NU), t, dr))
        faces = [(j * (NU + 1) + i, j * (NU + 1) + i + 1, (j + 1) * (NU + 1) + i + 1, (j + 1) * (NU + 1) + i) for j in range(NZ - 1) for i in range(NU)]
        ob = mesh_obj('Coat_Skirt_' + nm, verts, faces, [M['coat']], smooth=True, outward=V((0, yc, 0.9)))
        so = ob.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.005; so.offset = -1.0; so.use_even_offset = True
        obs.append(ob)
    return obs

def build_collar(B, M, coat):
    """Cuello de borrego: rollo grueso que rodea el cuello sobre los hombros y baja en solapas cortas por delante."""
    NP, NC = 32, 12
    phi = np.linspace(rad(42), rad(318), NP)
    c = neck_center(B, 1.53)
    rn_all = circ_smooth(ring_radii(B.bvh, c, 72), 3, 3)
    cv = bvh_of(coat); verts = []; ztops = None
    def section(f):
        dirf = V((sin(f), -cos(f), 0)); front = ((1 + cos(f)) / 2) ** 1.6
        rn = float(np.interp(f, np.linspace(0, 2 * pi, 72, endpoint=False), rn_all, period=2 * pi))
        endk = min(1.0, min(f - rad(42), rad(318) - f) / rad(30))                 # se afina bajo las solapas
        A, Bh = lerp(0.047, 0.050, 1 - front) * lerp(0.7, 1, endk), lerp(0.030, 0.034, 1 - front) * lerp(0.6, 1, endk)
        return dirf, front, A, Bh, c + dirf * (rn + 0.013 + A * 0.9)
    hs = [cv.ray_cast(V((q.x, q.y, 1.9)), V((0, 0, -1)), 1.0)[0] for q in (section(f)[4] for f in phi)]     # se apoya en el abrigo
    ztops = np.array([h.z if h is not None else 1.50 for h in hs])
    back = np.clip((np.abs(np.degrees(phi)) - 100) / 30, 0, 1) * np.clip((260 - np.degrees(phi)) / 30, 0, 1)
    zs_ = ztops.copy()                                                         # por detrás, sin los escalones del borde del abrigo
    for _ in range(12): zs_[1:-1] = (zs_[:-2] + 2 * zs_[1:-1] + zs_[2:]) / 4
    ztops = ztops * (1 - back) + zs_ * back
    for k, f in enumerate(phi):
        dirf, front, A, Bh, ctr = section(f); ztop = float(ztops[k])
        ctr.z = max(ztop + Bh * 0.55, 1.535 - 0.09 * front)
        tilt = rad(lerp(32, 55, front))                                            # el rollo cae hacia fuera
        ax = (dirf * cos(tilt) - V((0, 0, 1)) * sin(tilt)).normalized(); ay = (dirf * sin(tilt) + V((0, 0, 1)) * cos(tilt)).normalized()
        for j in range(NC):
            a = 2 * pi * j / NC
            verts.append(ctr + ax * (A * cos(a)) + ay * (Bh * sin(a)) * (1.15 if sin(a) > 0 else 0.85))
    faces = [(k * NC + j, k * NC + (j + 1) % NC, (k + 1) * NC + (j + 1) % NC, (k + 1) * NC + j) for k in range(NP - 1) for j in range(NC)]
    faces += [tuple(range(NC))[::-1], tuple((NP - 1) * NC + j for j in range(NC))]
    ob = mesh_obj('Collar_Fur', verts, faces, [M['fur']], smooth=True, recalc=True)
    ss = ob.modifiers.new('Subdivision', 'SUBSURF'); ss.levels = ss.render_levels = 1
    tx = bpy.data.textures.new('Fur_Lumps', 'CLOUDS'); tx.noise_scale = 0.02; tx.noise_depth = 2
    dp = ob.modifiers.new('Lumps', 'DISPLACE'); dp.texture = tx; dp.strength = 0.012; dp.mid_level = 0.5
    return ob

# ----------------------------------------------------------------------------------------------- referencias del cuerpo
def set_verts(B, i):
    return sorted({v for k in np.where(B.fs == i)[0] for v in B.polys[k]})

def joint(B, a, b):
    """Centro de la unión entre dos grupos de caras (p. ej. brazo y antebrazo = codo)."""
    va = {v for i in np.where(B.fs == a)[0] for v in B.polys[i]}
    vb = {v for i in np.where(B.fs == b)[0] for v in B.polys[i]}
    s = list(va & vb)
    return V(B.co[s].mean(0)) if s else None

def landmarks(B):
    L = {}
    for sgn, (ua, fa, ha, th, sh, ft) in ((1, (21, 12, 9, 24, 15, 14)), (-1, (20, 11, 10, 23, 16, 13))):
        L[('shoulder', sgn)] = joint(B, 1, ua) or joint(B, 19, ua)
        L[('elbow', sgn)] = joint(B, ua, fa); L[('wrist', sgn)] = joint(B, fa, ha)
        L[('hip', sgn)] = joint(B, 18, th); L[('knee', sgn)] = joint(B, th, sh); L[('ankle', sgn)] = joint(B, sh, ft)
    for k, v in L.items():
        if v is None: common.aviso('sin referencia: %s' % (k,))
    return L

def limb_frame(p0, p1, out):
    a = (p1 - p0).normalized(); o = (V(out) - a * V(out).dot(a)).normalized(); f = a.cross(o)
    return a, o, f

def ray_r(bvh, o, d, default):
    h = bvh.ray_cast(o, d, 0.5); return (h[0] - o).length if h[0] is not None else default

def cyl_patch(bvh, p0, a, o, f, s0, s1, phis, clear, ns=6, bulge=None, flare=0.0, rdef=0.06):
    """Lámina que envuelve un miembro: s a lo largo del eje (desde p0, en metros), ángulos phis alrededor de o."""
    R = np.zeros((ns + 1, len(phis)))
    for j in range(ns + 1):
        s = lerp(s0, s1, j / ns); c = p0 + a * s
        for k, ph in enumerate(phis): R[j, k] = ray_r(bvh, c, o * cos(ph) + f * sin(ph), rdef)
    R = np.maximum.accumulate(R, axis=1) * 0 + R
    for _ in range(2): R[:, 1:-1] = (R[:, :-2] + R[:, 1:-1] + R[:, 2:]) / 3
    rmax = R.max(axis=0)
    verts = []
    for j in range(ns + 1):
        t = j / ns; s = lerp(s0, s1, t); c = p0 + a * s
        for k, ph in enumerate(phis):
            u = k / (len(phis) - 1)
            r = lerp(R[j, k], rmax[k], 0.6) + clear + flare * t + (bulge(u, t) if bulge else 0.0)
            verts.append(c + (o * cos(ph) + f * sin(ph)) * r)
    nu = len(phis)
    faces = [(j * nu + k, j * nu + k + 1, (j + 1) * nu + k + 1, (j + 1) * nu + k) for j in range(ns) for k in range(nu - 1)]
    return verts, faces, nu

def edge_rows(verts, nu, rows):
    return [[V(verts[j * nu + k]) for k in range(nu)] for j in rows]

# ----------------------------------------------------------------------------------------------- armadura de latón
def build_armour(B, M, L, coat, trousers, boots, gloves):
    """Hombreras (casquete y dos láminas), coderas, brazales (manómetro en el izquierdo), guantes (puño, placa del dorso,
    tachuelas y placas en las falanges), rodilleras facetadas, espinilleras, punteras y correas.
    Cada pieza rígida va por lados en su objeto para emparentarla después a su hueso."""
    cb = bvh_of(coat); tb = bvh_of(trousers); bb = bvh_of(boots); gb = bvh_of(gloves); body = B.bvh
    trims, rivets, straps, buckles, studs, patches, cuffs = Parts(), Parts(), Parts(), Parts(), Parts(), Parts(), Parts()
    laces, lacing, hoses, fit = Parts(), Parts(), Parts(), Parts(); HR = 0.0068
    def wheel(Mw, R, r, n=24):
        ax = (Mw.to_3x3() @ V((0, 0, 1))).normalized()
        pts = [Mw @ V((R * cos(2 * pi * k / n), R * sin(2 * pi * k / n), 0)) for k in range(n + 1)]
        fit.add(*sweep_geom(pts, [ax] * len(pts), prof_circle(r, 6), caps=False))
        for q in range(4): fit.box(Mw @ Matrix.Rotation(rad(45 + 90 * q), 4, 'Z') @ Matrix.Translation((R / 2, 0, 0)), R, r * 1.5, r * 1.1)
        fit.cyl(Mw, 0.0040, 0.0040, 0.0040, 12)
    smooth_p, facet_p, gplates = {1: Parts(), -1: Parts()}, {1: Parts(), -1: Parts()}, {1: Parts(), -1: Parts()}
    gauge = {k: Parts() for k in ('brass', 'face', 'glass', 'needle', 'iron')}
    def rivet(p, n, r=0.003):
        rivets.sphere(basis(p, n) @ Matrix.Diagonal((1, 1, 0.6, 1)), r, 12, 6)
    def border(uv):
        return uv[0] + [r[-1] for r in uv[1:]] + uv[-1][::-1][1:] + [r[0] for r in uv[::-1][1:-1]]
    def trim_line(pts, n_out, w=0.008, h=0.004):
        trims.add(*sweep_geom(pts, n_out, K.prof_halfround(w, h), caps=True))
    def rivet_line(pts, n_out, step=0.028, r=0.0034, start=0.012):
        for (j, t_, p) in along(pts, step, start, start):
            rivets.sphere(basis(p + n_out[j] * 0.002, n_out[j]) @ Matrix.Diagonal((1, 1, 0.6, 1)), r, 5, 3)
    def buckle(Mb, w, h, t=0.0026):
        """Hebilla: marco de latón con las esquinas redondeadas (x = ancho de la correa), barra central y pasador."""
        bx, by = w / 2, h / 2; e = min(w, h) * 0.17; rc = min(bx, by) * 0.38; fr = []
        for (cx, cy, a0) in ((bx - rc, by - rc, 0), (-bx + rc, by - rc, 90), (-bx + rc, -by + rc, 180), (bx - rc, -by + rc, 270)):
            for k in range(4):
                a_ = rad(a0 + 30 * k); fr.append(Mb @ V((cx + (rc - e / 2) * cos(a_), cy + (rc - e / 2) * sin(a_), t / 2)))
        fr.append(fr[0]); nz = (Mb.to_3x3() @ V((0, 0, 1))).normalized()
        buckles.add(*sweep_geom(fr, [nz] * len(fr), prof_rect(e, -t / 2, t / 2, e * 0.3), caps=False))
        buckles.box(Mb @ Matrix.Translation((0, 0, t * 0.45)), w - e, e * 0.75, t * 0.8)
        buckles.box(Mb @ Matrix.Translation((0, by / 2 - e / 4, t * 0.95)), e * 0.5, by - e / 2, e * 0.45)
    def strap_ring(bvh, c, a, w, clear=0.003, th=0.004, n=22, buckle_dir=None, front=None, gap=0.0):
        o = (front - a * front.dot(a)).normalized() if front is not None else a.orthogonal().normalized(); f = a.cross(o)
        R = np.array([ray_r(bvh, c, o * cos(2 * pi * k / n) + f * sin(2 * pi * k / n), 0.06) for k in range(n)])
        R = circ_smooth(R, 1, 2); pts, nrm = [], []
        if gap > 0:                                                         # tramo abierto por delante
            for ph in np.linspace(gap, 2 * pi - gap, n):
                d = o * cos(ph) + f * sin(ph); r = float(np.interp(ph, np.linspace(0, 2 * pi, n + 1), np.append(R, R[0])))
                pts.append(c + d * (r + clear)); nrm.append(d)
        else:
            for k in range(n + 1):
                ph = 2 * pi * k / n; d = o * cos(ph) + f * sin(ph); pts.append(c + d * (R[k % n] + clear)); nrm.append(d)
        straps.add(*sweep_geom(pts, nrm, prof_rect(w, 0.0, th), caps=gap > 0))
        if buckle_dir is not None:
            d = (buckle_dir - a * buckle_dir.dot(a)).normalized(); r = ray_r(bvh, c, d, 0.06) + clear + th
            buckle(basis(c + d * r, d, a), w * 1.35, w * 1.25)
    def shell(bvh, c, dirs, clear, smooth_k=0.65):
        """Rejilla de direcciones desde c: radio = superficie + clear, suavizado hacia la media (forma limpia)."""
        R = np.array([[ray_r(bvh, c, d, 0.08) for d in row] for row in dirs])
        Rm = R.mean(); R = R * (1 - smooth_k) + Rm * smooth_k
        for _ in range(3): R[:, 1:-1] = (R[:, :-2] + R[:, 1:-1] + R[:, 2:]) / 3
        return [[c + d * (R[i, k] + clear) for k, d in enumerate(row)] for i, row in enumerate(dirs)]
    def grid(rows, closed=False):
        nu = len(rows[0]); vs = [p for r in rows for p in r]; ku = nu if closed else nu - 1
        fs = [(j * nu + k, j * nu + (k + 1) % nu, (j + 1) * nu + (k + 1) % nu, (j + 1) * nu + k) for j in range(len(rows) - 1) for k in range(ku)]
        return vs, fs
    for sgn in (1, -1):
        S, E, Wr = L[('shoulder', sgn)], L[('elbow', sgn)], L[('wrist', sgn)]
        out = V((sgn, 0, 0)); fwd = V((0, -1, 0))
        # --- hombrera: casquete con el borde en punta hacia el brazo y dos láminas debajo (como el concept)
        a = (E - S).normalized()
        U = (out * 0.70 + V((0, 0, 1)) * 0.71).normalized()
        Pc = V((sgn * 0.185, 0.0, 1.405))
        e1 = (out - U * out.dot(U)).normalized(); e2 = U.cross(e1)
        NT, NPh = 8, 28; phs = [lerp(-180, 180, k / NPh) for k in range(NPh)]
        tm = [lerp(57, 34, sstep(85, 165, abs(ph))) + 8 * max(0.0, 1 - abs(ph) / 40) ** 1.5 for ph in phs]
        dirs = [[(U * cos(rad(lerp(2, tm[k], i / NT))) + (e1 * cos(rad(ph)) + e2 * sin(rad(ph))) * sin(rad(lerp(2, tm[k], i / NT)))).normalized()
                 for k, ph in enumerate(phs)] for i in range(NT + 1)]
        R = np.array([[ray_r(cb, Pc, d, 0.08) for d in row] for row in dirs]); R = R * 0.3 + R.mean() * 0.7
        for _ in range(3): R = (np.roll(R, 1, 1) + R + np.roll(R, -1, 1)) / 3
        rows = [[Pc + d * (R[i, k] + 0.016) for k, d in enumerate(row)] for i, row in enumerate(dirs)]
        vs, fs = grid(rows, closed=True); n0 = len(rows[0]); vs.append(Pc + U * (R[0].mean() + 0.016))          # el polo, cerrado
        fs += [(len(vs) - 1, (k + 1) % n0, k) for k in range(n0)]; smooth_p[sgn].add(vs, fs)
        rim = rows[-1] + [rows[-1][0]]; rn = [(p - Pc).normalized() for p in rim]; trim_line(rim, rn, 0.006, 0.003)
        for ph in (-62, 62):
            k = int(round((ph + 180) / 360 * NPh)) % NPh; p = rows[-2][k]; d = (p - Pc).normalized(); rivet(p + d * 0.0015, d, 0.0032)
        # dos láminas por fuera del brazo, que se solapan como tejas
        o = (out - a * out.dot(a)).normalized(); f = a.cross(o)
        for kk in range(2):
            s0 = 0.075 + 0.036 * kk; NPl = 15; phl = np.linspace(-78, 78, NPl); ds = [(o * cos(rad(ph)) + f * sin(rad(ph))) for ph in phl]
            rowsk = []
            for t in (0.0, 0.33, 0.66, 1.0):
                cs = [S + a * (s0 + 0.046 * t + t * 0.010 * max(0.0, 1 - abs(ph) / 45) ** 1.5) for ph in phl]   # borde inferior en punta
                Rl = np.array([ray_r(cb, c, d, 0.07) for c, d in zip(cs, ds)]); Rl = Rl * 0.35 + Rl.mean() * 0.65
                rowsk.append([c + d * (Rl[i] + 0.009 + 0.008 * t + 0.003 * (1 - kk)) for i, (c, d) in enumerate(zip(cs, ds))])
            smooth_p[sgn].add(*grid(rowsk))
            low = rowsk[-1]; lnr = [(p - (S + a * a.dot(p - S))).normalized() for p in low]; trim_line(low, lnr, 0.006, 0.003)
            for i in (1, NPl - 2):
                p = rowsk[-2][i]; d = (p - (S + a * a.dot(p - S))).normalized(); rivet(p + d * 0.0015, d, 0.0028)
        strap_ring(cb, S + a * 0.195, a, 0.022, buckle_dir=fwd)              # correa del brazo bajo la hombrera
        # --- codera de cuero hexagonal con remaches (espalda del codo)
        ae = ((E - S).normalized() + (Wr - E).normalized()).normalized()
        bk = V((0, 1, 0)); bk = (bk - ae * bk.dot(ae)).normalized(); fk = ae.cross(bk); Rk = ray_r(cb, E, bk, 0.06)
        hexa = [(cos(rad(60 * q + 30)) * 0.031, sin(rad(60 * q + 30)) * 0.040) for q in range(6)]
        rings = []
        for sc_ in (0.0, 0.5, 1.0):
            ring = []
            for (u, v) in hexa:
                c = E + ae * (v * sc_); ang = u * sc_ / (Rk + 0.003); d = bk * cos(ang) + fk * sin(ang)
                ring.append((c + d * (ray_r(cb, c, d, Rk) + 0.0025), d))
            rings.append(ring)
        vs = [rings[0][0][0]] + [p for p, _ in rings[1]] + [p for p, _ in rings[2]]
        fs = [(0, 1 + q, 1 + (q + 1) % 6) for q in range(6)] + [(1 + q, 7 + q, 7 + (q + 1) % 6, 1 + (q + 1) % 6) for q in range(6)]
        patches.add(vs, fs)
        for q in range(6):
            p = rings[0][0][0].lerp(rings[2][q][0], 0.8); d = rings[2][q][1]; rivet(p + d * 0.004, d, 0.0026)
        # --- brazal: placa fina por fuera del antebrazo, más estrecha hacia la muñeca, con panel en punta, borde y remaches
        a = (Wr - E).normalized(); up_o = out + V((0, 0, 0.3)); o = (up_o - a * up_o.dot(a)).normalized(); f = a.cross(o)
        Lf = (Wr - E).length; sA, sB = 0.050, Lf - 0.047; NU, NV = 13, 8
        def vb_frame(u, t):
            ph = u * rad(lerp(64, 54, t)); return E + a * lerp(sA, sB, t), o * cos(ph) + f * sin(ph)
        Rv = np.zeros((NV, NU))
        for j in range(NV):
            for i in range(NU):
                c, d = vb_frame(lerp(-1, 1, i / (NU - 1)), j / (NV - 1)); rc = ray_r(cb, c, d, -1.0); rb = ray_r(body, c, d, 0.04)
                Rv[j, i] = rc if 0 < rc < rb + 0.045 else rb + 0.017
        Rv = Rv * 0.5 + Rv.mean(axis=1, keepdims=True) * 0.5
        def vb_pt(u, t, lift):
            jf = t * (NV - 1); i_f = (u + 1) / 2 * (NU - 1); j0, i0 = min(NV - 2, int(jf)), min(NU - 2, int(i_f)); tj, ti = jf - j0, i_f - i0
            r = (Rv[j0, i0] * (1 - tj) * (1 - ti) + Rv[j0 + 1, i0] * tj * (1 - ti) + Rv[j0, i0 + 1] * (1 - tj) * ti + Rv[j0 + 1, i0 + 1] * tj * ti)
            c, d = vb_frame(u, t); return c + d * (r + 0.0085 + lift + 0.0025 * (1 - abs(u)) ** 2), d
        uvg = [[(lerp(-1, 1, i / (NU - 1)), j / (NV - 1)) for i in range(NU)] for j in range(NV)]
        smooth_p[sgn].add(*grid([[vb_pt(u, t, 0.0)[0] for u, t in row] for row in uvg]))
        luv = border(uvg); lp = [vb_pt(u, t, 0.0) for u, t in luv]
        trim_line([p for p, _ in lp] + [lp[0][0]], [d for _, d in lp] + [lp[0][1]], 0.005, 0.0025)
        for u, t in ((-0.84, 0.08), (0.84, 0.08), (-0.84, 0.92), (0.84, 0.92), (-0.84, 0.5), (0.84, 0.5)):
            p, d = vb_pt(u, t, 0.0); rivet(p + d * 0.0018, d, 0.0026)
        puv = [[(lerp(-w, w, i / 6), t) for i in range(7)] for t, w in
               [(lerp(0.09, 0.50, j / 5), max(0.06, 0.56 if lerp(0.09, 0.50, j / 5) <= 0.36 else 0.56 * (0.50 - lerp(0.09, 0.50, j / 5)) / 0.14)) for j in range(6)]]
        smooth_p[sgn].add(*grid([[vb_pt(u, t, 0.0026)[0] for u, t in row] for row in puv]))
        pb = border(puv); top = [vb_pt(u, t, 0.0026)[0] for u, t in pb]; bot = [vb_pt(u, t, 0.0)[0] for u, t in pb]; n_ = len(pb)
        smooth_p[sgn].add(top + bot, [(q, (q + 1) % n_, n_ + (q + 1) % n_, n_ + q) for q in range(n_)])
        for u, t in ((0.0, 0.17), (0.0, 0.40)):
            p, d = vb_pt(u, t, 0.0026); rivet(p + d * 0.0016, d, 0.0024)
        for s in (0.10, Lf - 0.085): strap_ring(cb, E + a * s, a, 0.016, clear=0.002, buckle_dir=-o)
        if sgn > 0:                                                          # manómetro de muñeca (izquierda): se ve en 1.ª persona
            p, d = vb_pt(0.0, 0.76, 0.0); Mg = basis(p, d, a)
            gauge['brass'].cyl(Mg @ Matrix.Translation((0, 0, 0.0008)), 0.0195, 0.0195, 0.008, 28)
            gauge['brass'].cyl(Mg @ Matrix.Translation((0, 0, 0.0055)), 0.0172, 0.0165, 0.003, 28)
            gauge['face'].cyl(Mg @ Matrix.Translation((0, 0, 0.0062)), 0.0146, 0.0146, 0.0012, 28)
            gauge['glass'].cyl(Mg @ Matrix.Translation((0, 0, 0.0074)), 0.0150, 0.0150, 0.0012, 28)
            gauge['needle'].box(Mg @ Matrix.Rotation(rad(-35), 4, 'Z') @ Matrix.Translation((0, 0.005, 0.0071)), 0.0012, 0.012, 0.0006)
            for q in range(12):
                g = rad(-150 + 300 * q / 11)
                gauge['iron'].box(Mg @ Matrix.Translation((0.0118 * sin(g), 0.0118 * cos(g), 0.0069)) @ Matrix.Rotation(-g, 4, 'Z'), 0.0008, 0.0028 if q % 2 else 0.0018, 0.0004)
            gauge['brass'].cyl(Mg @ Matrix.Translation((-0.021, 0, 0.0045)) @ Matrix.Rotation(rad(90), 4, 'Y'), 0.0028, 0.0028, 0.006, 12)   # corona
            for q in (45, 135, 225, 315):
                g = rad(q); rivet(p + (Mg.to_3x3() @ V((0.0205 * cos(g), 0.0205 * sin(g), 0.0))) + d * 0.004, d, 0.0016)
        # --- manguera de presión: sale del reloj (izq.) o de la válvula (der.), corre por el borde del brazal,
        #     pasa holgada por fuera del codo y entra bajo la lámina baja de la hombrera (se pesa a brazo y antebrazo)
        p0, d0 = vb_pt(0.0, 0.76, 0.0); Mg = basis(p0, d0, a)
        if sgn < 0:                                                           # válvula de volante en el brazal derecho
            fit.cyl(Mg @ Matrix.Translation((0, 0, 0.0035)), 0.0125, 0.0135, 0.007, 20)
            gauge['iron'].cyl(Mg @ Matrix.Translation((0, 0, 0.0095)), 0.0032, 0.0032, 0.006, 10)
            wheel(Mg @ Matrix.Translation((0, 0, 0.0128)), 0.0150, 0.0019)
            fit.cyl(Mg @ Matrix.Translation((-0.017, 0, 0.0040)) @ Matrix.Rotation(rad(90), 4, 'Y'), 0.0034, 0.0034, 0.010, 12)
            for q in (45, 135, 225, 315):
                g = rad(q); rivet(p0 + (Mg.to_3x3() @ V((0.0158 * cos(g), 0.0158 * sin(g), 0.0))) + d0 * 0.0035, d0, 0.0016)
        port = Mg @ V((-0.024 if sgn > 0 else -0.022, 0, 0.0045)); ex = (Mg.to_3x3() @ V((-1, 0, 0))).normalized()
        def surf(c, d, lift):
            rc = ray_r(cb, c, d, -1.0); rb = ray_r(body, c, d, 0.04)
            return c + d * ((rc if 0 < rc < rb + 0.06 else rb + 0.02) + lift)
        uh = 0.60 * sgn                                                       # por encima del brazal, junto al panel
        ctrl = [port, port + ex * 0.012 + d0 * 0.003, vb_pt(uh * 0.75, 0.56, HR + 0.004)[0]]
        for t in (0.36, 0.08):
            ctrl.append(vb_pt(uh, t, HR + 0.004)[0])
        ua = (E - S).normalized(); Lu = (E - S).length
        de = (out * 0.85 + fwd * 0.45); de = (de - ae * de.dot(ae)).normalized()
        ctrl.append(surf(E - ua * 0.012, de, HR + 0.013))                     # holgura sobre el codo
        du = (out * 0.70 + fwd * 0.72); du = (du - ua * du.dot(ua)).normalized()
        for s_ in (Lu - 0.075, 0.180):
            ctrl.append(surf(S + ua * s_, du, HR + 0.0080))
        endp = surf(S + ua * 0.138, du, 0.0085); ctrl += [endp]
        pts = resample(catmull(ctrl, 10), 2); Lh = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
        pts = resample(catmull(ctrl, 12), max(40, int(Lh / 0.0013)))
        sl = [0.0]
        for i in range(1, len(pts)): sl.append(sl[-1] + (pts[i] - pts[i - 1]).length)
        sc = [1.0 if s_ < 0.012 or s_ > Lh - 0.012 else 1 + 0.12 * (0.5 + 0.5 * cos(2 * pi * s_ / 0.0078)) ** 3 for s_ in sl]
        ups = [((p - (S + ua * ua.dot(p - S))) if k > len(pts) // 2 else d0).normalized() for k, p in enumerate(pts)]
        hoses.add(*sweep_geom(pts, ups, prof_circle(HR, 14), caps=True, scales=sc))
        for p, tg in ((pts[0], pts[1] - pts[0]), (pts[-1], pts[-2] - pts[-1])):          # racores de latón con tuerca
            tg = tg.normalized(); Mf = basis(p + tg * 0.006, tg)
            fit.cyl(Mf, HR + 0.0016, HR + 0.0016, 0.012, 12)
            fit.cyl(Mf @ Matrix.Translation((0, 0, -0.004)), HR + 0.0030, HR + 0.0030, 0.004, 6)
        for cp, (o_, ax_) in ((ctrl[3], (E, a)), (ctrl[4], (E, a)), (ctrl[-2], (S, ua))):   # abrazaderas remachadas
            k = min(len(pts) - 2, min(range(len(pts)), key=lambda i: (pts[i] - cp).length)); p = pts[k]; tg = (pts[k + 1] - pts[k]).normalized()
            n = p - (o_ + ax_ * ax_.dot(p - o_)); n = (n - tg * n.dot(tg)).normalized(); sd = tg.cross(n)
            R_ = HR * 1.17 + 0.0010; base = p - n * HR
            arc = [base + sd * (R_ + 0.0045)] + [p + (sd * cos(th) + n * sin(th)) * R_ for th in np.linspace(0, pi, 9)] + [base - sd * (R_ + 0.0045)]
            arc[1] = base + sd * R_; arc[-2] = base - sd * R_
            fit.add(*sweep_geom(arc, [tg] * len(arc), prof_rect(0.0012, -0.0025, 0.0025), caps=True))
            for q in (1, -1): rivet(base + sd * q * (R_ + 0.0032) + n * 0.0012, n, 0.0014)
        # --- guante: puño de cuero con correa, placa en el dorso, tachuelas en los nudillos y placas en las falanges
        hs = 9 if sgn > 0 else 10
        fsets = [i for i in FINGERS if np.sign(B.co[set_verts(B, i)].mean(0)[0]) == sgn]
        roots = [i for i in fsets if joint(B, hs, i) is not None]; chains = []
        for r_ in roots:
            chn = [r_]
            while True:
                nx = [j for j in fsets if j not in chn and joint(B, chn[-1], j) is not None]
                if not nx: break
                chn.append(nx[0])
            chains.append(chn)
        thumb = min(chains, key=lambda c_: (joint(B, hs, c_[0]) - Wr).length); fingers = [c_ for c_ in chains if c_ is not thumb]
        kn = {c_[0]: joint(B, hs, c_[0]) for c_ in chains}; Tk = kn[thumb[0]]
        fingers.sort(key=lambda c_: -(kn[c_[0]] - Tk).length)                  # meñique → índice
        def set_normal(i, ref):
            vv = set_verts(B, i); nn = B.no[vv]; m_ = nn @ np.array(ref) > 0.2
            v_ = nn[m_].mean(0) if m_.any() else nn.mean(0); return V(v_).normalized()
        n_h = sum((set_normal(c_[-1], out) for c_ in fingers), V((0, 0, 0))).normalized()
        Kmid = sum((kn[c_[0]] for c_ in fingers), V((0, 0, 0))) / len(fingers); ah = (Kmid - Wr).normalized()
        n_h = (n_h - ah * n_h.dot(ah)).normalized()
        if n_h.dot(out) < 0: n_h = -n_h
        def seg_plate(P0, P1, d, half=38, s0=0.22, s1=0.80, clear=0.0010):
            ax = P1 - P0; Ls = ax.length; ax = ax.normalized(); o_ = (d - ax * d.dot(ax)).normalized(); f_ = ax.cross(o_); rows_ = []
            for j in range(4):
                c = P0 + ax * (Ls * lerp(s0, s1, j / 3)); dd = [o_ * cos(rad(ph)) + f_ * sin(rad(ph)) for ph in np.linspace(-half, half, 7)]
                Rr = np.array([ray_r(gb, c, x, 0.009) for x in dd]); Rr = Rr * 0.5 + Rr.mean() * 0.5
                rows_.append([c + x * (Rr[i] + clear + 0.0007 * (1 - abs(i / 3 - 1))) for i, x in enumerate(dd)])
            gplates[sgn].add(*grid(rows_))
        for chn in fingers + [thumb]:
            J = [kn[chn[0]]] + [joint(B, chn[q], chn[q + 1]) for q in range(len(chn) - 1)]
            GLOVE.setdefault(sgn, {'n_h': n_h, 'chains': []})['chains'].append((J, chn is thumb))
            dref = n_h
            for q in range(min(2, len(J) - 1)):
                if chn is thumb and q == 0: continue                         # metacarpo del pulgar: sin placa
                ax = (J[q + 1] - J[q]).normalized(); dn = set_normal(chn[q], dref); dn = (dn - ax * dn.dot(ax)).normalized(); dref = dn
                seg_plate(J[q], J[q + 1], dn, 36 if chn is thumb else 38)
            if chn is not thumb:                                             # tachuela del nudillo
                ax = (J[1] - J[0]).normalized(); dk = (n_h + set_normal(chn[0], n_h)).normalized(); dk = (dk - ax * dk.dot(ax) * 0.5).normalized()
                p = J[0] + dk * ray_r(gb, J[0], dk, 0.012); studs.sphere(basis(p - dk * 0.0008, dk) @ Matrix.Diagonal((1, 1, 0.5, 1)), 0.0064, 12, 6)
        # placa del dorso (de la muñeca a los nudillos), con borde y cuatro remaches
        kp, ki = kn[fingers[0][0]], kn[fingers[-1][0]]; tl = ki - kp; tl = (tl - ah * tl.dot(ah) - n_h * tl.dot(n_h)).normalized()
        C0 = Wr + (Kmid - Wr) * 0.14; C1 = Kmid - ah * 0.017
        def hp(u, v, lift=0.0):
            q = C0.lerp(C1, v) + tl * (u * lerp(0.022, 0.029, v)); h = gb.ray_cast(q + n_h * 0.08, -n_h, 0.2)
            base = h[0] if h[0] is not None else q + n_h * 0.02
            return base + n_h * (0.0016 + lift + 0.0012 * (1 - abs(u)) ** 2)
        huv = [[(lerp(-1, 1, i / 6), j / 5) for i in range(7)] for j in range(6)]
        gplates[sgn].add(*grid([[hp(u, v) for u, v in row] for row in huv]))
        hb = border(huv); trim_line([hp(u, v) for u, v in hb] + [hp(*hb[0])], [n_h] * (len(hb) + 1), 0.004, 0.002)
        for u, v in ((-0.8, 0.12), (0.8, 0.12), (-0.8, 0.88), (0.8, 0.88)): rivet(hp(u, v) + n_h * 0.0016, n_h, 0.0022)
        # puño: del dorso de la mano hasta 5 cm por el antebrazo, abierto hacia el codo; correa con hebilla por fuera
        au = (E - Wr).normalized(); oc = (o - au * o.dot(au)).normalized(); fc = au.cross(oc); NCc, NRc = 26, 6
        Rc = np.zeros((NRc, NCc)); cs_ = [Wr + au * lerp(-0.012, 0.047, j / (NRc - 1)) for j in range(NRc)]
        for j in range(NRc):
            for k in range(NCc):
                d = oc * cos(2 * pi * k / NCc) + fc * sin(2 * pi * k / NCc); rg = ray_r(gb, cs_[j], d, 0.035); rc = ray_r(cb, cs_[j], d, -1.0)
                Rc[j, k] = max(rg, rc if 0 < rc < rg + 0.04 else 0.0)
        Rc = np.maximum.accumulate(Rc, axis=0); Rc = Rc * 0.55 + Rc.mean(axis=1, keepdims=True) * 0.45
        for _ in range(2): Rc = (np.roll(Rc, 1, 1) + Rc + np.roll(Rc, -1, 1)) / 3
        def cp(j, k, extra=0.0):
            t = j / (NRc - 1); d = oc * cos(2 * pi * k / NCc) + fc * sin(2 * pi * k / NCc)
            return cs_[j] + d * (Rc[j, k] + 0.003 + 0.004 * t ** 1.6 + extra), d
        cuffs.add(*grid([[cp(j, k)[0] for k in range(NCc)] for j in range(NRc)], closed=True))
        topr = [cp(NRc - 1, k) for k in range(NCc)] + [cp(NRc - 1, 0)]
        cuffs.add(*sweep_geom([p for p, _ in topr], [d for _, d in topr], K.prof_halfround(0.006, 0.0025), caps=False))
        sr = [cp(2, k, 0.0025) for k in range(NCc)] + [cp(2, 0, 0.0025)]
        straps.add(*sweep_geom([p for p, _ in sr], [d for _, d in sr], prof_rect(0.014, 0.0, 0.0032), caps=False))
        p, d = cp(2, 0, 0.0058); Mb = basis(p, d, au)
        buckle(Mb, 0.021, 0.024)
        for j_ in (1, 4):                                                    # pespunte del puño
            rg = [cp(j_, k % NCc, 0.0003) for k in range(NCc + 1)]; STITCH_EXTRA.append(([p_ for p_, _ in rg], [d_ for _, d_ in rg], (0.0,)))
        # --- rodillera (gema facetada en forma de ataúd), lámina bajo la rodilla y espinillera con arista y punta
        K_, A_, H_ = L[('knee', sgn)], L[('ankle', sgn)], L[('hip', sgn)]
        a = (A_ - K_).normalized(); o = (fwd - a * fwd.dot(a)).normalized(); f = a.cross(o)
        leg_src = [tb, bb]
        def leg_r(c, d):
            rs = [ray_r(bv, c, d, -1.0) for bv in leg_src]; rs = [r for r in rs if r > 0]
            return max(rs) if rs else ray_r(body, c, d, 0.06) + 0.015
        def fplate(us, ts, v_of, w_of, lift_of, clear, parts, flat=None):
            R0 = np.mean([leg_r(K_ + a * v_of(0.0, t), o) for t in (0.2, 0.5, 0.8)])
            def place(u, t, lift):
                v = v_of(u, t); c = K_ + a * v
                if flat is not None:                                          # chapa ancha y poco curvada (espinillera)
                    x = u * w_of(t); q = c + o * (R0 + clear) + f * x - o * (x * x / (2 * flat)); d = (q - c).normalized()
                    rmin = leg_r(c, d) + clear * 0.6
                    if (q - c).length < rmin: q = c + d * rmin
                    return q + o * lift, d
                ang = u * w_of(t) / (R0 + clear); d = o * cos(ang) + f * sin(ang)
                return c + d * (leg_r(c, d) * 0.35 + R0 * 0.65 + clear + lift), d
            rows = [[place(u, t, lift_of(u, t))[0] for u in us] for t in ts]
            parts.add(*grid(rows)); return place
        kfac = lambda u, t: min(1.0, (1 - abs(u)) / 0.38, t / 0.28, (1 - t) / 0.28)
        kp = fplate([-1, -0.62, 0, 0.62, 1], [0, 0.28, 0.72, 1],
                    lambda u, t: lerp(-0.100 + 0.017 * abs(u), 0.050 - 0.010 * abs(u), t),
                    lambda t: float(np.interp(t, [0, 0.28, 0.72, 1], [0.040, 0.060, 0.060, 0.046])),
                    lambda u, t: 0.026 * kfac(u, t), 0.010, facet_p[sgn])
        for u, t in ((-0.8, 0.45), (0.8, 0.45), (-0.72, 0.9), (0.72, 0.9)):
            p, d = kp(u, t, 0.026 * kfac(u, t)); rivet(p + d * 0.0012, d, 0.0026)
        lp = fplate([-1, -0.8, 0.8, 1], [0, 0.3, 0.7, 1], lambda u, t: lerp(0.058, 0.084, t), lambda t: 0.052,
                    lambda u, t: 0.006 * min(1.0, (1 - abs(u)) / 0.2, t / 0.3, (1 - t) / 0.3), 0.010, facet_p[sgn])
        for u in (-0.88, 0.88):
            p, d = lp(u, 0.5, 0.004); rivet(p + d * 0.0012, d, 0.0024)
        dout = V((sgn, 0, 0)); dout = (dout - a * dout.dot(a)).normalized(); cK = K_ - a * 0.012   # disco de la bisagra, por fuera
        pK = cK + dout * (leg_r(cK, dout) + 0.006)
        smooth_p[sgn].cyl(basis(pK, dout), 0.015, 0.013, 0.006, 20); rivet(pK + dout * 0.0035, dout, 0.004)
        sb = (K_.z - 0.285) / max(0.3, -a.z)
        sfac = lambda u, t: min(1.0, t / 0.08, (1 - t) / 0.08)
        sp = fplate([-1, -0.8, 0, 0.8, 1], [0, 0.08, 0.5, 0.92, 1],
                    lambda u, t: lerp(0.094 + 0.014 * abs(u), sb - 0.045 + 0.045 * (1 - abs(u)), t),
                    lambda t: float(np.interp(t, [0, 0.15, 0.7, 1], [0.058, 0.066, 0.060, 0.046])),
                    lambda u, t: (0.007 * min(1.0, (1 - abs(u)) / 0.2) + 0.007 * max(0.0, 1 - abs(u) / 0.8)) * sfac(u, t), 0.008, facet_p[sgn], flat=0.085)
        for u, t in ((-0.9, 0.15), (0.9, 0.15), (-0.9, 0.42), (0.9, 0.42), (-0.9, 0.68), (0.9, 0.68), (0.0, 0.06)):
            p, d = sp(u, t, 0.007 * min(1.0, (1 - abs(u)) / 0.2) * sfac(u, t)); rivet(p + d * 0.0012, d, 0.0024)
        # correas: muslo (dos), sobre la rodilla y, en la bota, por los lados (no tapan los cordones ni las placas)
        ah = (H_ - K_).normalized()
        for zz, bd in ((0.80, fwd), (0.69, fwd), (0.585, V((sgn, 0, 0)))):
            c = K_ + ah * ((zz - K_.z) / max(0.05, ah.z)); strap_ring(tb, c, ah, 0.022, clear=0.004, buckle_dir=bd)
        ak = (K_ - A_).normalized(); of = (fwd - ak * fwd.dot(ak)).normalized(); ff = ak.cross(of)
        for zz, w_ in ((0.205, 0.016), (0.355, 0.018), (0.41, 0.018)):
            c = A_ + ak * ((zz - A_.z) / max(0.05, ak.z)); strap_ring(bb, c, ak, w_, clear=0.002, buckle_dir=V((sgn, 0, 0)), front=of, gap=rad(44))
        nA = (ak * cos(rad(38)) + of * sin(rad(38))).normalized()             # correa del empeine, en diagonal
        strap_ring(bb, A_ + ak * 0.004, nA, 0.016, clear=0.002, buckle_dir=V((sgn, 0, 0)))
        # cordones en cruz con ojales de latón, entre dos tiras de cuero
        zs_ = np.linspace(0.122, 0.300, 8); Rf = np.mean([ray_r(bb, A_ + ak * ((z - A_.z) / ak.z), of, 0.05) for z in zs_])
        def lace_pt(z, arc, lift):
            c = A_ + ak * ((z - A_.z) / max(0.05, ak.z)); ang = arc / Rf; d = of * cos(ang) + ff * sin(ang)
            return c + d * (ray_r(bb, c, d, Rf) + lift), d
        for side in (-1, 1):
            strip = [lace_pt(z, side * 0.024, 0.0012) for z in np.linspace(0.112, 0.312, 12)]
            lacing.add(*sweep_geom([p for p, _ in strip], [d for _, d in strip], prof_rect(0.011, 0.0, 0.0022, 0.0008), caps=True))
        eye = {(side, k): lace_pt(z, side * 0.016, 0.0026) for side in (-1, 1) for k, z in enumerate(zs_)}
        LP = prof_circle(0.0013, 6)
        for (side, k), (p, d) in eye.items():                               # ojales: anilla de latón con el agujero oscuro
            Me = basis(p, d); ring = [Me @ V((0.0024 * cos(2 * pi * q / 12), 0.0024 * sin(2 * pi * q / 12), 0.0004)) for q in range(13)]
            rivets.add(*sweep_geom(ring, [d] * 13, prof_circle(0.0009, 6), caps=False)); laces.cyl(Me, 0.0017, 0.0017, 0.0006, 10)
        def lace(ctrl, up, per=5):
            pts_ = catmull(ctrl, per); laces.add(*sweep_geom(pts_, transport_ups(pts_, up), LP, caps=True))
        for k in range(len(zs_) - 1):
            for side in (-1, 1):
                p0, d0 = eye[(side, k)]; p1, d1 = eye[(-side, k + 1)]
                lace([p0, (p0 + p1) / 2 + (d0 + d1).normalized() * (0.0028 + 0.0008 * (side > 0)), p1], d0)
        p0, d0 = eye[(-1, 0)]; p1, _ = eye[(1, 0)]; lace([p0, (p0 + p1) / 2 + d0 * 0.0022, p1], d0, 6)
        kt = len(zs_) - 1; pa, da = eye[(-1, kt)]; pb_, db = eye[(1, kt)]; dn = (da + db).normalized()      # lazada
        T = (pa + pb_) / 2 + dn * 0.0045 + ak * 0.005
        lace([pa, (pa + T) / 2 + dn * 0.002, T], dn); lace([pb_, (pb_ + T) / 2 + dn * 0.002, T], dn)
        for sd_ in (-1, 1):
            lace([T, T + ff * sd_ * 0.010 + ak * 0.008 + dn * 0.004, T + ff * sd_ * 0.021 + ak * 0.003 + dn * 0.006,
                  T + ff * sd_ * 0.013 - ak * 0.004 + dn * 0.006, T + dn * 0.002], dn, 6)
            lace([T, T + ff * sd_ * 0.004 - ak * 0.018 + dn * 0.007, T + ff * sd_ * 0.009 - ak * 0.038 + dn * 0.006], dn, 6)
        laces.sphere(basis(T + dn * 0.0015, dn) @ Matrix.Diagonal((1.2, 1, 0.8, 1)), 0.0034, 12, 8)
        # --- puntera de latón: chapa fina pegada a la bota, con un remache a cada lado
        toe = boots_toe(boots, sgn)
        if toe is not None:
            Ct, fw = toe; EL, AZ = (-17, 40), (-74, 74)
            dirs = [[(fw * cos(rad(el)) * cos(rad(az)) + V((1, 0, 0)) * cos(rad(el)) * sin(rad(az)) + V((0, 0, 1)) * sin(rad(el))).normalized()
                     for az in np.linspace(AZ[0], AZ[1], 15)] for el in np.linspace(EL[0], EL[1], 8)]
            R0 = np.array([[ray_r(bb, Ct, d, 0.06) for d in row] for row in dirs])
            Rp = np.pad(R0, 1, mode='edge'); med = np.median(np.stack([Rp[1 + di:Rp.shape[0] - 1 + di, 1 + dk:Rp.shape[1] - 1 + dk]
                                                                     for di in (-1, 0, 1) for dk in (-1, 0, 1)]), axis=0)
            R0 = np.clip(R0, med - 0.0015, med + 0.0015); R = R0.copy()                  # sin picos sueltos (rayos que se cuelan)
            for _ in range(2):
                R[1:-1, :] = (R[:-2, :] + R[1:-1, :] + R[2:, :]) / 3; R[:, 1:-1] = (R[:, :-2] + R[:, 1:-1] + R[:, 2:]) / 3
            R = np.maximum(R, R0)
            cap = [[Ct + d * (R[i, k] + 0.0026) for k, d in enumerate(row)] for i, row in enumerate(dirs)]
            smooth_p[sgn].add(*grid(cap))
            bco, _ = mesh_arrays(boots); moved = False                       # pliegues de la bota que asomen: bajo la chapa
            for vi in np.where(np.sign(bco[:, 0]) == sgn)[0]:
                q = V(bco[vi]) - Ct; r = q.length
                if r < 1e-6: continue
                dq = q / r; el_ = math.degrees(math.asin(max(-1, min(1, dq.z)))); az_ = math.degrees(math.atan2(dq.x, dq.dot(fw)))
                if not (EL[0] <= el_ <= EL[1] and AZ[0] <= az_ <= AZ[1]): continue
                fi, fk = (el_ - EL[0]) / (EL[1] - EL[0]) * 7, (az_ - AZ[0]) / (AZ[1] - AZ[0]) * 14
                i0, k0 = min(6, int(fi)), min(13, int(fk)); ti, tk = fi - i0, fk - k0
                rc = (R[i0, k0] * (1 - ti) * (1 - tk) + R[i0 + 1, k0] * ti * (1 - tk) + R[i0, k0 + 1] * (1 - ti) * tk + R[i0 + 1, k0 + 1] * ti * tk)
                if r > rc - 0.0004: bco[vi] = np.array(Ct + dq * (rc - 0.0008)); moved = True
            if moved: boots.data.vertices.foreach_set('co', bco.ravel()); boots.data.update()
            for az in (-62, 62):
                d = (fw * cos(rad(2)) * cos(rad(az)) + V((1, 0, 0)) * cos(rad(2)) * sin(rad(az)) + V((0, 0, 1)) * sin(rad(2))).normalized()
                rivet(Ct + d * (ray_r(bb, Ct, d, 0.05) + 0.0035), d, 0.0026)
    for sgn in (1, -1):
        side = 'L' if sgn > 0 else 'R'
        for parts, nm, sm in ((smooth_p[sgn], 'Armour_' + side, True), (facet_p[sgn], 'Armour_Faceted_' + side, False)):
            po = parts.obj(nm, M['brass'], smooth=sm, recalc=True)
            so = po.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.003; so.offset = -1.0
            bv = po.modifiers.new('Bevel', 'BEVEL'); bv.width = 0.0011; bv.segments = 3; bv.limit_method = 'ANGLE'; bv.angle_limit = rad(30)
    for sgn in (1, -1):
        po = gplates[sgn].obj('Glove_Plates_' + ('L' if sgn > 0 else 'R'), M['brass'], smooth=True, recalc=True)
        so = po.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.0013; so.offset = -1.0
        bv = po.modifiers.new('Bevel', 'BEVEL'); bv.width = 0.0005; bv.segments = 2; bv.limit_method = 'ANGLE'; bv.angle_limit = rad(40)
    studs.obj('Glove_Studs', M['brass'], smooth=True)
    po = patches.obj('Elbow_Patches', M['dark'], smooth=True, recalc=True)
    so = po.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.003; so.offset = -1.0
    po = cuffs.obj('Glove_Cuffs', M['dark'], smooth=True, recalc=True)
    so = po.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.0025; so.offset = -1.0
    gauge['brass'].obj('Wrist_Gauge', M['brass'], smooth=True, bevel=0.0005); gauge['face'].obj('Wrist_Gauge_Face', M['face'], smooth=True)
    gauge['glass'].obj('Wrist_Gauge_Glass', M['glass'], smooth=True); gauge['needle'].obj('Wrist_Gauge_Needle', M['red'])
    gauge['iron'].obj('Wrist_Gauge_Ticks', M['black'])
    laces.obj('Boot_Laces', M['dark'], smooth=True)
    hoses.obj('Arm_Hoses', M['rubber'], smooth=True)
    fit.obj('Arm_Hose_Fittings', M['brass'], smooth=True)
    po = lacing.obj('Boot_Lacing_Strips', M['boot'], smooth=True)
    trims.obj('Armour_Trims', M['brass'], smooth=True)
    rivets.obj('Armour_Rivets', M['brass'], smooth=True)
    straps.obj('Straps', M['dark'], smooth=True)
    buckles.obj('Buckles', M['brass'], smooth=False)

def boots_toe(boots, sgn):
    co, _ = mesh_arrays(boots); m = (np.sign(co[:, 0]) == sgn) & (co[:, 2] < 0.12)
    q = co[m]
    if len(q) == 0: return None
    tip = q[q[:, 1].argmin()]
    return V((float(q[:, 0].mean()), float(tip[1]) + 0.085, SOLE + 0.030)), V((0, -1, 0))

# ----------------------------------------------------------------------------------------------- pechera, cinturón y equipo
def _rs2(pts, n):
    P = [np.array(p, float) for p in pts]; d = [0.0]
    for i in range(1, len(P)): d.append(d[-1] + float(np.linalg.norm(P[i] - P[i - 1])))
    out = []
    for k in range(n):
        s = d[-1] * k / (n - 1); j = int(max(0, min(len(P) - 2, np.searchsorted(d, s) - 1)))
        t = (s - d[j]) / max(1e-9, d[j + 1] - d[j]); out.append(P[j] * (1 - t) + P[j + 1] * t)
    return out

def coons(top, bot, left, right, nu, nv):
    """Rejilla que rellena un contorno de cuatro lados (esquinas comunes): top y bot de izquierda a derecha,
    left y right de arriba abajo."""
    T, Bt, Lf, Rt = _rs2(top, nu), _rs2(bot, nu), _rs2(left, nv), _rs2(right, nv)
    g = []
    for j in range(nv):
        v = j / (nv - 1); row = []
        for i in range(nu):
            u = i / (nu - 1)
            row.append((1 - v) * T[i] + v * Bt[i] + (1 - u) * Lf[j] + u * Rt[j]
                       - ((1 - u) * (1 - v) * T[0] + u * (1 - v) * T[-1] + (1 - u) * v * Bt[0] + u * v * Bt[-1]))
        g.append(row)
    return g

def front_hit(srcs, x, z):
    """El punto más adelantado (menor y) de varias prendas en (x, z), visto desde delante; srcs = [(bvh, holgura)]."""
    best = None
    for bv, off in srcs:
        h = bv.ray_cast(V((x, -0.6, z)), V((0, 1, 0)), 1.2)
        if h[0] is not None:
            p = h[0] - V((0, off, 0))
            if best is None or p.y < best.y: best = p
    return best if best is not None else V((x, -0.16, z))

LAPEL = dict(A=(0.054, 1.566), B=(0.152, 1.574), C=(0.198, 1.526), D=(0.182, 1.468), E=(0.130, 1.447), F=(0.085, 1.463), G=(0.052, 1.502))

def build_lapels(B, M, coat):
    """Solapas de borrego en pico sobre el pecho (el rollo del cuello va por detrás y por los lados)."""
    srcs = [bvh_of(coat), B.bvh]; dr = V((0, 0.8, -0.6)).normalized(); verts, faces = [], []
    def depth(x, z):                                                      # rayo desde delante y arriba (pecho y clavícula)
        o = V((x, -0.15, z)) - dr * 0.5; best = None
        for k, bv in enumerate(srcs):
            h = bv.ray_cast(o, dr, 1.0)
            if h[0] is not None:
                t = (h[0] - o).length - (0.024 if k else 0.0)
                best = t if best is None else min(best, t)
        return (o, best if best is not None else 0.5)
    for sgn in (1, -1):
        P = {k: (sgn * x, z) for k, (x, z) in LAPEL.items()}
        g = coons([P['A'], P['B']], [P['F'], P['E'], P['D']], [P['A'], P['G'], P['F']], [P['B'], P['C'], P['D']], 15, 10)
        O = [[depth(x, z) for (x, z) in row] for row in g]; T = np.array([[t for _, t in row] for row in O]); Ts = T.copy()
        for _ in range(4):
            Ts[1:-1, :] = (Ts[:-2, :] + Ts[1:-1, :] + Ts[2:, :]) / 3; Ts[:, 1:-1] = (Ts[:, :-2] + Ts[:, 1:-1] + Ts[:, 2:]) / 3
        T = np.minimum(T, Ts)
        base = len(verts); nu = len(g[0])
        for j, row in enumerate(O):
            for i, (o, _) in enumerate(row):
                z = g[j][i][1]; up = sstep(1.51, 1.566, z)                    # arriba se levanta hacia el rollo
                verts.append(o + dr * (T[j, i] - 0.008 - 0.016 * up))
        faces += [(base + j * nu + i, base + j * nu + i + 1, base + (j + 1) * nu + i + 1, base + (j + 1) * nu + i) for j in range(len(g) - 1) for i in range(nu - 1)]
    ob = mesh_obj('Collar_Lapels', verts, faces, [M['fur']], smooth=True, outward=V((0, 0.15, 1.50)))
    so = ob.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.013; so.offset = 1.0; so.use_even_offset = True
    dp = ob.modifiers.new('Lumps', 'DISPLACE'); dp.texture = bpy.data.textures.get('Fur_Lumps'); dp.strength = 0.008; dp.mid_level = 0.5
    return ob

BIB = [(1.478, 0.108), (1.445, 0.146), (1.075, 0.088), (1.020, 0.076), (0.997, 0.046), (0.988, 0.014)]   # (z, medio ancho)
BIB_ZS = [1.478, 1.462, 1.445] + list(np.linspace(1.42, 1.075, 14)) + [1.05, 1.02, 0.997, 0.988]

def bib_w(z):
    return float(np.interp(z, [p[0] for p in BIB][::-1], [p[1] for p in BIB][::-1]))

def build_bib(M, coat, trousers):
    """Pechera cruzada: trapecio con las esquinas de arriba cortadas, que se estrecha hasta el cinturón y acaba en una
    lengüeta por debajo; borde pespunteado, costura del cruce y dos filas de botones que convergen."""
    srcs = [(bvh_of(coat), 0.0), (bvh_of(trousers), 0.0)]; NU = 17
    yref = {}
    def pt(x, z, off):
        p = front_hit(srcs, x, z)
        if z < 1.06:                                                          # la lengüeta cuelga recta bajo el cinturón
            if x not in yref: yref[x] = front_hit(srcs, x, 1.06).y
            p.y = min(p.y, yref[x] + (1.06 - z) * 0.08)
        return p - V((0, off, 0))
    verts = []
    for z in BIB_ZS:
        w = bib_w(z)
        for i in range(NU): verts.append(pt(round(lerp(-w, w, i / (NU - 1)), 5), z, 0.006))
    faces = [(j * NU + i, (j + 1) * NU + i, (j + 1) * NU + i + 1, j * NU + i + 1) for j in range(len(BIB_ZS) - 1) for i in range(NU - 1)]
    ob = mesh_obj('Coat_Bib', verts, faces, [M['bib']], smooth=True, outward=V((0, 0.2, 1.25)))
    so = ob.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.0045; so.offset = -1.0
    riv, th = Parts(), Parts()
    def on(x, z, lift):
        p = pt(x, z, 0.006 + lift); return p, V((0, -1, 0))
    for side, (w0, w1) in ((-1, (0.103, 0.070)), (1, (0.110, 0.074))):          # botones: dos filas que convergen
        for k in range(6):
            t = k / 5; z = lerp(1.44, 1.115, t); p, n = on(side * lerp(w0, w1, t), z, 0.0045)
            riv.cyl(basis(p - n * 0.0012, n), 0.0080, 0.0076, 0.0020, 28)
            riv.sphere(basis(p + n * 0.0002, n) @ Matrix.Diagonal((1, 1, 0.42, 1)), 0.0066, 24, 12)
    for x, z in ((-0.097, 1.465), (0.097, 1.465), (-0.130, 1.440), (0.130, 1.440)):
        p, n = on(x, z, 0.004); riv.sphere(basis(p, n) @ Matrix.Diagonal((1, 1, 0.6, 1)), 0.0032, 14, 7)
    ins = [(-0.100, 1.469), (0.100, 1.469), (0.136, 1.441), (0.079, 1.075), (0.067, 1.022), (0.040, 1.004), (0.0, 0.997),
           (-0.040, 1.004), (-0.067, 1.022), (-0.079, 1.075), (-0.136, 1.441), (-0.100, 1.469)]
    seam = [(lerp(0.060, 0.040, (1.466 - z) / 0.39), z) for z in np.linspace(1.466, 1.076, 24)]   # costura del cruce
    for line in (ins, seam):
        pts3 = [on(x, z, 0.0042)[0] for x, z in _rs2(line, max(8, int(sum(math.dist(line[i], line[i + 1]) for i in range(len(line) - 1)) / 0.007)))]
        for i in range(0, len(pts3) - 1, 1):
            tg = (pts3[i + 1] - pts3[i]); 
            if tg.length < 1e-6: continue
            tg = tg.normalized(); n_ = V((0, -1, 0)); sd = n_.cross(tg).normalized(); c_ = (pts3[i] + pts3[i + 1]) / 2 + n_ * 0.0004
            th.add([c_ - tg * 0.0021 - sd * 0.00055, c_ + tg * 0.0021 - sd * 0.00055, c_ + tg * 0.0021 + sd * 0.00055, c_ - tg * 0.0021 + sd * 0.00055], [(0, 1, 2, 3)])
    riv.obj('Coat_Buttons', M['brass'], smooth=True)
    th.obj('Coat_Stitches', M['thread'], recalc=False)
    return ob

def build_belt(M, coat, skirts, trousers):
    src = [bvh_of(o, True) for o in skirts] + [bvh_of(coat), bvh_of(trousers)]
    zc, hw, NA = Z_BELT, 0.028, 72
    c = V((0, 0.0, zc)); pts, nrm = [], []
    for k in range(NA + 1):
        a = 2 * pi * k / NA; d = V((sin(a), -cos(a), 0)); best = 0.0
        for bv in src:
            h = bv.ray_cast(c, d, 0.5)                                    # el primer choque hacia fuera (no las mangas)
            if h[0] is not None: best = max(best, (h[0] - c).length)
        pts.append(c + d * (best + 0.003)); nrm.append(d)
    rr = np.array([(p - c).length for p in pts]); rr = circ_smooth(rr[:-1], 2, 2); rr = np.append(rr, rr[0])
    pts = [c + nrm[k] * rr[k] for k in range(NA + 1)]
    belt = Parts(); belt.add(*sweep_geom(pts, nrm, prof_rect(hw * 2, 0.0, 0.006, 0.0015), caps=False))
    br, dk, ir, gl, rd, fc = Parts(), Parts(), Parts(), Parts(), Parts(), Parts()
    def bh(p, d): return basis(p, d, V((0, 0, 1)).cross(d))              # x horizontal, y arriba
    def on_belt(ang, lift=0.0):
        a = rad(ang); d = V((sin(a), -cos(a), 0)); r = float(np.interp(a % (2 * pi), np.linspace(0, 2 * pi, NA + 1), rr))
        return c + d * (r + 0.006 + lift), d
    belt_out = [pts[k] + nrm[k] * 0.006 for k in range(NA + 1)]              # pespunte de los dos cantos
    STITCH_EXTRA.append((belt_out, list(nrm), (-(hw - 0.0045), hw - 0.0045)))
    p, d = on_belt(0)                                                     # hebilla grande: marco redondeado, barra y pasador
    Mb = bh(p, d); W2, H2, rc_ = 0.039, 0.031, 0.009; fr = []
    for (cx, cy, a0) in ((W2 - rc_, H2 - rc_, 0), (-W2 + rc_, H2 - rc_, 90), (-W2 + rc_, -H2 + rc_, 180), (W2 - rc_, -H2 + rc_, 270)):
        for k in range(6): a_ = rad(a0 + 18 * k); fr.append(Mb @ V((cx + rc_ * cos(a_), cy + rc_ * sin(a_), 0.0035)))
    fr.append(fr[0]); br.add(*sweep_geom(fr, [d] * len(fr), prof_rect(0.0078, -0.0028, 0.0028, 0.0018), caps=False))
    belt.prism(Mb, [(-0.034, -0.025), (0.034, -0.025), (0.034, 0.025), (-0.034, 0.025)], 0.0, 0.0065)
    br.box(Mb @ Matrix.Translation((0.006, 0, 0.0040)), 0.0065, 0.058, 0.0050)
    br.box(Mb @ Matrix.Translation((-0.013, 0, 0.0080)), 0.034, 0.0034, 0.0028)
    for sx in (-1, 1):                                                    # trabillas de cuero a los lados de la hebilla
        p_, d_ = on_belt(sx * 8.5, 0.0012); dk.box(bh(p_, d_), 0.013, hw * 2 + 0.008, 0.0035)
    pb = Parts()                                                          # cuerpos de las bolsas (cuero blando)
    def pouch(Mp, w, h, dpt, flap_k=0.46):
        """Bolsa de cuero: cuerpo de cantos blandos, tapa doblada sobre la boca, botón de presión y pespuntes."""
        pb.box(Mp, w, h, dpt); y0, z0, z1, Lf = h / 2, -dpt / 2, dpt / 2 + 0.0022, h * flap_k
        X = (Mp.to_3x3() @ V((1, 0, 0))).normalized(); ctr = Mp @ V((0, 0, 0))
        path = catmull([Mp @ V((0, y0 - 0.003, z0 + 0.004)), Mp @ V((0, y0 + 0.0025, z0 + dpt * 0.35)), Mp @ V((0, y0 + 0.0025, z1 - dpt * 0.3)),
                        Mp @ V((0, y0 - 0.005, z1)), Mp @ V((0, y0 - Lf, z1 + 0.0006))], 6)
        ups = []
        for k in range(len(path)):
            tg = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized(); u = X.cross(tg).normalized()
            ups.append(u if u.dot(path[k] - ctr) > 0 else -u)
        dk.add(*sweep_geom(path, ups, prof_rect(w * 1.05, 0.0, 0.0042, 0.0014), caps=True))
        Z_ = (Mp.to_3x3() @ V((0, 0, 1))).normalized(); fz = z1 + 0.0042 + 0.0006 + 0.0005
        Msn = Matrix.Translation(Mp @ V((0, y0 - Lf + 0.013, fz - 0.0005))) @ Mp.to_3x3().normalized().to_4x4()
        br.cyl(Msn @ Matrix.Translation((0, 0, 0.0008)), 0.0062, 0.0058, 0.0016, 24)
        br.sphere(Msn @ Matrix.Translation((0, 0, 0.0016)) @ Matrix.Diagonal((1, 1, 0.45, 1)), 0.0052, 20, 10)
        xs_ = w * 0.525 - 0.0055
        STITCH_EXTRA.append(([Mp @ V((-xs_, y0 - 0.006, fz)), Mp @ V((-xs_, y0 - Lf + 0.0055, fz)), Mp @ V((xs_, y0 - Lf + 0.0055, fz)),
                              Mp @ V((xs_, y0 - 0.006, fz))], [Z_] * 4, (0.0,)))
        for sx in (-1, 1):
            STITCH_EXTRA.append(([Mp @ V((sx * (w / 2 - 0.0055), -h / 2 + 0.006, dpt / 2 + 0.0004)), Mp @ V((sx * (w / 2 - 0.0055), y0 - Lf - 0.002, dpt / 2 + 0.0004))],
                                 [Z_] * 2, (0.0,)))
    for ang, w, h, dpt, sag in ((-34, 0.07, 0.085, 0.035, 0.0), (-62, 0.06, 0.075, 0.03, 0.0), (34, 0.065, 0.08, 0.035, 0.0),
                                (60, 0.07, 0.085, 0.035, 0.0), (150, 0.08, 0.07, 0.03, 0.0), (180, 0.10, 0.07, 0.03, 0.0), (-150, 0.08, 0.07, 0.03, 0.0)):
        p, d = on_belt(ang, 0.0); Mp = bh(p + d * (dpt / 2) - V((0, 0, h * 0.28)), d)
        pouch(Mp, w, h, dpt)
    # manómetro en la bolsa delantera izquierda
    p, d = on_belt(34, 0.036); Mg = bh(p + V((0, 0, 0.005)), d)
    br.cyl(Mg @ Matrix.Translation((0, 0, 0.006)), 0.024, 0.024, 0.012, 32)
    fc.cyl(Mg @ Matrix.Translation((0, 0, 0.0125)), 0.020, 0.020, 0.0012, 32)
    gl.cyl(Mg @ Matrix.Translation((0, 0, 0.0145)), 0.0205, 0.0205, 0.0015, 32)
    rd.box(Mg @ Matrix.Rotation(rad(40), 4, 'Z') @ Matrix.Translation((0, 0.008, 0.0135)), 0.0018, 0.017, 0.0008)
    for k in range(10):
        a = rad(-135 + 27 * k); ir.box(Mg @ Matrix.Translation((0.016 * sin(a), 0.016 * cos(a), 0.0132)) @ Matrix.Rotation(-a, 4, 'Z'), 0.0012, 0.0035, 0.0006)
    # herramientas en la funda delantera derecha
    p, d = on_belt(-34, 0.036)
    for i, dx in enumerate((-0.016, 0.0, 0.016)):
        Mt = basis(p + V((dx, 0, -0.01 - 0.01 * i)), V((0, 0, 1)), d)
        ir.cyl(Mt @ Matrix.Translation((0, 0, -0.02)), 0.0035, 0.0035, 0.10, 10)
        br.cyl(Mt @ Matrix.Translation((0, 0, 0.045)), 0.008, 0.007, 0.03, 12)
        ir.box(Mt @ Matrix.Translation((0, 0, -0.075)), 0.009, 0.003, 0.012)
    sk = [bvh_of(o, True) for o in skirts]
    def skirt_r(d, z):
        best = 0.0
        for bv in sk:
            h = bv.ray_cast(V((0, 0, z)) + d * 0.6, -d, 0.6)
            if h[0] is not None: best = max(best, (h[0] - V((0, 0, z))).length)
        return best
    for sgn in (1, -1):                                                    # bolsas largas de los muslos, sobre el faldón
        a = rad(sgn * 58); d = V((sin(a), -cos(a), 0)); zc_ = zc - 0.17
        rt, rb = skirt_r(d, zc_ + 0.08), skirt_r(d, zc_ - 0.08)
        up = (V((0, 0, 0.16)) - d * (rb - rt)).normalized(); n = up.cross(d.cross(up)).normalized()
        P = V((0, 0, zc_)) + d * ((rt + rb) / 2 + 0.019)
        Mp = basis(P, n, V((0, 0, 1)).cross(d))
        pouch(Mp, 0.068, 0.16, 0.034, 0.32)
        Ms = basis(V((0, 0, zc - 0.055)) + d * (skirt_r(d, zc - 0.055) + 0.004), d, V((0, 0, 1)).cross(d))
        dk.box(Ms, 0.024, 0.09, 0.005)
    belt.obj('Belt', M['dark'], smooth=True)
    dk.obj('Pouch_Flaps', M['dark'], smooth=True, bevel=0.0012, bevel_seg=2)
    pb.obj('Pouches', M['dark'], smooth=True, bevel=0.006, bevel_seg=4)
    br.obj('Belt_Brass', M['brass'], smooth=True, bevel=0.0006)
    ir.obj('Belt_Iron', M['iron'], smooth=False, bevel=0.0006)
    fc.obj('Gauge_Face', M['face'], smooth=True); gl.obj('Gauge_Glass', M['glass'], smooth=True); rd.obj('Gauge_Needle', M['red'])

# ----------------------------------------------------------------------------------------------- render de revisión
def cam_ortho(view):
    sc = bpy.context.scene; cam = common.camara('cam_ref'); cd = cam.data; cd.type = 'ORTHO'
    cd.ortho_scale = REF_H * PX; cd.clip_start, cd.clip_end = 0.01, 20
    zc = (REF_SOLE - REF_H / 2) * PX
    d = {'front': (V((0, -6, zc)), (rad(90), 0, 0)), 'side': (V((6, 0, zc)), (rad(90), 0, rad(90))),
         'back': (V((0, 6, zc)), (rad(90), 0, rad(180)))}[view]
    cam.location, cam.rotation_euler = d; sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = REF_W, REF_H
    return cam

def load_px(path, w=None, h=None):
    im = bpy.data.images.load(path, check_existing=False)
    if w and (im.size[0] != w or im.size[1] != h): im.scale(w, h)
    a = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32); im.pixels.foreach_get(a)
    a = a.reshape(im.size[1], im.size[0], 4); bpy.data.images.remove(im); return a

def save_px(px, path):
    h, w = px.shape[:2]; im = bpy.data.images.new('tmp_save', w, h, alpha=False); im.pixels.foreach_set(px.ravel())
    im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)

def compare(views, workbench=False, samples=32):
    """Para cada vista: concept | render | los dos superpuestos."""
    sc = bpy.context.scene
    if workbench:
        sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading
        sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_cavity = True
        sc.render.film_transparent = False
    else:
        K.setup_render(samples)
    rows = []
    for v in views:
        cam_ortho(v); p = os.path.join(OUT, 'r_%s.png' % v); sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        ref = load_px(os.path.join(REF, 'ref_%s.png' % v), REF_W, REF_H); r = load_px(p, REF_W, REF_H)
        ov = ref * 0.5 + r * 0.5; ov[:, :, 3] = 1
        rows.append(np.concatenate([ref, r, ov], axis=1))
    for v, row in zip(views, rows): save_px(row, os.path.join(OUT, 'cmp_%s.png' % v))
    common.ok('comparaciones: ' + ', '.join('cmp_%s.png' % v for v in views))

# ----------------------------------------------------------------------------------------------- principal
# ----------------------------------------------------------------------------------------------- pase de calidad (v4): ropa
def set_subsurf(ob, lv):
    for m in ob.modifiers:
        if m.type == 'SUBSURF': m.levels = m.render_levels = lv; return m
    m = ob.modifiers.new('Subdivision', 'SUBSURF'); m.levels = m.render_levels = lv; return m

def leather_edge(ob, w=0.0016, seg=2):
    """Canto redondeado del cuero (pieza con Solidify)."""
    bv = ob.modifiers.new('Edge', 'BEVEL'); bv.width = w; bv.segments = seg; bv.limit_method = 'ANGLE'; bv.angle_limit = rad(50)
    return bv

def folds(ob, name, center, axis, side, radius, wave, strength, side_lo=-0.2, side_hi=0.6, turb=3.0, rmax=0.09):
    """Arrugas en bandas (textura de madera en bandas con ruido) perpendiculares a «axis», alrededor de «center», solo por
    el lado «side»; un Displace tras la subdivisión, enmascarado con un grupo de vértices."""
    co, _ = mesh_arrays(ob); axis = V(axis).normalized(); vg = ob.vertex_groups.new(name=name)
    for i, p in enumerate(co):
        q = V(p) - center; s_ = q.dot(axis); r = q - axis * s_
        if r.length < 1e-6: continue
        w = math.exp(-(s_ / radius) ** 2) * sstep(side_lo, side_hi, r.normalized().dot(side)) * (1 - sstep(rmax * 0.75, rmax, r.length))
        if w > 0.02: vg.add([i], w, 'REPLACE')
    em = bpy.data.objects.new(name + '_Axis', None); K.COL.objects.link(em); em.location = center
    em.rotation_mode = 'QUATERNION'; em.rotation_quaternion = V((1, 1, 1)).normalized().rotation_difference(axis)
    sc = wave / (2 * pi / (10 * 3 ** 0.5)); em.scale = (sc, sc, sc); em.hide_render = True
    tx = bpy.data.textures.new(name, 'WOOD'); tx.wood_type = 'BANDNOISE'; tx.noise_basis_2 = 'SIN'; tx.turbulence = turb; tx.noise_scale = 0.8
    dp = ob.modifiers.new(name, 'DISPLACE'); dp.texture = tx; dp.texture_coords = 'OBJECT'; dp.texture_coords_object = em
    dp.strength = strength; dp.mid_level = 0.5; dp.vertex_group = name; dp.direction = 'NORMAL'
    return dp

class Seams:
    """Costuras: vivo de cuero (opcional) y una o dos filas de puntadas sobre una superficie."""
    def __init__(self): self.th, self.welt = Parts(), Parts()
    def line(self, pts, nrm, offs=(-0.0042, 0.0042), welt=True, step=0.0052, slen=0.0033, sw=0.0009, lift=0.0005):
        if len(pts) < 2: return
        n0 = len(pts); P = resample(pts, max(4, int(sum((pts[i + 1] - pts[i]).length for i in range(n0 - 1)) / 0.0025)))
        Nn = [nrm[min(n0 - 1, int(round(k / (len(P) - 1) * (n0 - 1))))] for k in range(len(P))]
        if welt: self.welt.add(*sweep_geom(P, Nn, K.prof_halfround(0.0034, 0.0009, 5), caps=True))
        for (j, t_, p) in along(P, step, 0.004, 0.004):
            k = min(len(P) - 2, j); tg = (P[k + 1] - P[k]).normalized(); n = Nn[k]; sd = n.cross(tg).normalized()
            for o in offs:
                c = p + sd * o + n * (lift + (0.0006 if welt and abs(o) < 0.003 else 0.0))
                self.th.add(*sweep_geom([c - tg * slen / 2, c + tg * slen / 2], [n, n], [(-sw / 2, 0.0), (0.0, sw * 0.55), (sw / 2, 0.0)], caps=True))
    def obj(self, M, welt_mat):
        self.th.obj('Stitches', M['thread'], smooth=True)
        if self.welt.bm.verts: self.welt.obj('Seam_Welts', welt_mat, smooth=True)

def snap_rays(bvh, rays, lift=0.0, inside=False):
    """Puntos de superficie a partir de rayos (origen, dirección); devuelve (puntos, normales hacia fuera).
    inside=True: los rayos salen de dentro de la prenda (la normal de fuera va con el rayo)."""
    P, N = [], []
    for o, d in rays:
        h = bvh.ray_cast(V(o), V(d).normalized(), 1.5)
        if h[0] is None: continue
        n = h[1] if (h[1].dot(V(d)) < 0) != inside else -h[1]
        P.append(h[0] + n * lift); N.append(n)
    return P, N

def fur_locks(M, n_total=400):
    """Borrego: mechones rizados (tubos cortos que se afinan y se curvan) repartidos por área sobre el rollo y las solapas."""
    rng = np.random.default_rng(7); dg = bpy.context.evaluated_depsgraph_get(); tris = []
    lap_n = V((0, -1, 0.35)).normalized()
    for nm in ('Collar_Fur', 'Collar_Lapels'):
        ob = bpy.data.objects[nm]; ev = ob.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles()
        co = [V(v.co) for v in me.vertices]
        for lt in me.loop_triangles:
            a, b, c = (co[i] for i in lt.vertices); n = (b - a).cross(c - a); ar = n.length / 2
            if ar < 1e-10: continue
            n.normalize(); m_ = (a + b + c) / 3
            if nm == 'Collar_Fur':
                rh = V((m_.x, m_.y - 0.01, 0)); rh = rh.normalized() if rh.length > 1e-6 else V((0, -1, 0))
                if n.z < -0.35 or n.dot(rh) < -0.45: continue                  # ni la cara de abajo ni la del cuello
            elif n.dot(lap_n) < 0.2: continue
            tris.append((a, b, c, n, ar))
        ev.to_mesh_clear()
    ar = np.array([t[4] for t in tris]); pick = rng.choice(len(tris), n_total, p=ar / ar.sum()); locks = Parts()
    for i in pick:
        a, b, c, n, _ = tris[i]; r1, r2 = rng.random(), rng.random(); s1 = r1 ** 0.5
        p = a * (1 - s1) + b * (s1 * (1 - r2)) + c * (s1 * r2)
        t1 = n.orthogonal().normalized(); t2 = n.cross(t1); g = rng.uniform(0, 2 * pi); tang = t1 * cos(g) + t2 * sin(g)
        dn = V((0, 0, -1)) - n * (-n.z); dn = dn.normalized() if dn.length > 1e-4 else tang
        flow = (tang * 0.65 + dn * 0.35).normalized(); curl = n.cross(flow).normalized() * (1 if rng.random() < 0.5 else -1)
        L = rng.uniform(0.0045, 0.0080); r0 = rng.uniform(0.0028, 0.0042); d0 = (n * 0.8 + flow * 0.6).normalized()
        ctrl = [p - n * 0.0018, p + d0 * L * 0.42, p + (d0 * 0.55 + flow * 0.5) * L * 0.85 + curl * L * 0.2,
                p + (flow * 0.85 + curl * 0.4) * L + n * L * 0.35]
        pts = catmull(ctrl, 2); k_ = len(pts) - 1
        locks.add(*sweep_geom(pts, transport_ups(pts, n), prof_circle(r0, 6), caps=True, scales=[lerp(1.0, 0.35, (k / k_) ** 1.6) for k in range(k_ + 1)]))
    locks.obj('Collar_Fur_Locks', M['fur'], smooth=True)

def detail_garments(B, M, L, coat, trousers, skirts, boots, gloves):
    # resolución: subdivisión 2 en la ropa (siluetas limpias de cerca)
    for ob in (coat, trousers, gloves): set_subsurf(ob, 2)
    set_subsurf(boots, 1); set_subsurf(bpy.data.objects['Turtleneck'], 1)
    curls = bpy.data.textures.new('Fur_Curls', 'VORONOI'); curls.distance_metric = 'DISTANCE'; curls.noise_scale = 0.0075
    curls.weight_1, curls.weight_2 = -1.0, 0.0; curls.noise_intensity = 1.0
    for nm in ('Collar_Fur', 'Collar_Lapels'):
        ob = bpy.data.objects[nm]
        for m in list(ob.modifiers):
            if m.type in ('SUBSURF', 'DISPLACE'): ob.modifiers.remove(m)
        if nm == 'Collar_Lapels':
            so = ob.modifiers['Solidify']; so.edge_crease_outer = 1.0; so.edge_crease_rim = 0.6
        set_subsurf(ob, 2)
        dp = ob.modifiers.new('Lumps', 'DISPLACE'); dp.texture = bpy.data.textures['Fur_Lumps']; dp.strength = 0.010 if nm == 'Collar_Fur' else 0.007; dp.mid_level = 0.5
        dc = ob.modifiers.new('Curls', 'DISPLACE'); dc.texture = curls; dc.strength = 0.0045; dc.mid_level = 0.25
    for ob in skirts + [bpy.data.objects['Coat_Bib']]: leather_edge(ob)
    # arrugas: dentro del codo, corva y cintura (encima del cinturón, por los lados y la espalda)
    fwd = V((0, -1, 0))
    for sgn in (1, -1):
        S, E, Wr = L[('shoulder', sgn)], L[('elbow', sgn)], L[('wrist', sgn)]; out = V((sgn, 0, 0))
        ax = ((E - S).normalized() + (Wr - E).normalized()).normalized(); sd = (fwd * 0.85 - out * 0.5); sd = (sd - ax * sd.dot(ax)).normalized()
        folds(coat, 'Folds_Elbow_%s' % ('L' if sgn > 0 else 'R'), E + ax * 0.01, ax, sd, 0.065, 0.021, 0.0045)
        Kn, A_, H_ = L[('knee', sgn)], L[('ankle', sgn)], L[('hip', sgn)]
        ax = ((Kn - H_).normalized() + (A_ - Kn).normalized()).normalized(); bk = V((0, 1, 0)); bk = (bk - ax * bk.dot(ax)).normalized()
        folds(trousers, 'Folds_Knee_%s' % ('L' if sgn > 0 else 'R'), Kn + ax * 0.01, ax, bk, 0.055, 0.024, 0.005, rmax=0.11)
    folds(coat, 'Folds_Waist', V((0, 0, 1.125)), V((0, 0, 1)), V((0, 1, 0)), 0.035, 0.028, 0.0035, side_lo=-0.75, side_hi=0.1, rmax=0.5)
    bpy.context.view_layer.update()
    # costuras con pespunte
    sm = Seams(); cb = bvh_of(coat, True)
    P, N = snap_rays(cb, [((0, 0.45, z), (0, -1, 0)) for z in np.linspace(1.49, 1.085, 40)]); sm.line(P, N)          # espalda
    for sgn in (1, -1):
        P, N = snap_rays(cb, [((0, 0.01, z), (sgn, 0, 0)) for z in np.linspace(1.27, 1.085, 18)], inside=True); sm.line(P, N)    # costados
        P, N = snap_rays(cb, [((sgn * (bib_w(z) + 0.024), -0.6, z), (0, 1, 0)) for z in np.linspace(1.43, 1.085, 30)])  # delanteros
        sm.line(P, N, offs=(0.0,), welt=True)
        S, E, Wr = L[('shoulder', sgn)], L[('elbow', sgn)], L[('wrist', sgn)]; out = V((sgn, 0, 0)); rays = []
        for s_ in np.linspace(0.0, 1.0, 46):                              # costura trasera de la manga, hombro → puño
            if s_ < 0.5: c = S.lerp(E, 0.10 + s_ / 0.5 * 0.90); a = (E - S).normalized()
            else: c = E.lerp(Wr, (s_ - 0.5) / 0.5 * 0.86); a = (Wr - E).normalized()
            d = V((0, 1, 0)) * 0.9 + out * 0.35; d = (d - a * d.dot(a)).normalized(); rays.append((c, d))
        P, N = snap_rays(cb, rays, inside=True); keep = [i for i, p in enumerate(P) if p.z > 1.005]
        sm.line([P[i] for i in keep], [N[i] for i in keep])
    for ob in skirts:                                                      # faldones: dobladillo y cantos
        co, _ = mesh_arrays(ob); nu = 23; rows = co.reshape(-1, nu, 3); sb = bvh_of(ob)
        def on_skirt(pts):
            P, N = [], []
            for p in pts:
                loc, n, _, _ = sb.find_nearest(V(p))
                if loc is not None: P.append(loc + n * 0.0002); N.append(n)
            return P, N
        hem = [V(rows[-1, i]).lerp(V(rows[-2, i]), 0.42) for i in range(nu)]
        sm.line(*on_skirt(hem), offs=(0.0,), welt=False)
        edges = {'FL': [0], 'FR': [nu - 1], 'BL': [nu - 1], 'BR': [0]}[ob.name[-2:]]
        for ci in edges:
            cj = 1 if ci == 0 else nu - 2; t_ = 0.012 / max(1e-6, np.linalg.norm(rows[2, cj] - rows[2, ci]))
            sm.line(*on_skirt([V(rows[j, ci]).lerp(V(rows[j, cj]), min(0.9, t_)) for j in range(1, len(rows) - 1)]), offs=(0.0,), welt=False)
    for P, N, offs in STITCH_EXTRA: sm.line([V(p) for p in P], [V(n) for n in N], offs=offs, welt=False)
    ge = bvh_of(gloves, True)                                             # guantes: costuras a los lados de los dedos
    for sgn, g in GLOVE.items():
        n_h = g['n_h']
        for J, is_thumb in g['chains']:
            J = list(J[1:4] if is_thumb else J[0:3]); J.append(J[-1] + (J[-1] - J[-2]) * 0.85)
            for sd_ in ((1,) if is_thumb else (-1, 1)):
                rays = []
                for q in range(len(J) - 1):
                    ax = (J[q + 1] - J[q]).normalized(); sdir = ax.cross(n_h).normalized() * sd_
                    for t_ in np.linspace(0, 1, 7)[:-1]: rays.append((J[q].lerp(J[q + 1], t_), sdir))
                P, N = snap_rays(ge, rays, inside=True)
                if len(P) > 4: sm.line(P[:-2], N[:-2], offs=(0.0,), welt=False, step=0.0040, slen=0.0024, sw=0.0007)
    sm.obj(M, M['coat'])
    fur_locks(M)

def build_all():
    common.vacia()
    K.COL = bpy.data.collections.new('Pilot_Body'); bpy.context.scene.collection.children.link(K.COL)
    body = load_body(); B = BodyData(body); M = make_materials()
    if arg('--probe'): exec(open(arg('--probe'), encoding='utf-8').read(), dict(globals(), B=B, M=M)); raise SystemExit
    body.hide_render = True; body.hide_viewport = True
    coat = build_coat(B, M); trousers = build_trousers(B, M)
    gloves = build_gloves(B, M); build_boots(B, M); build_turtleneck(B, M)
    skirts = build_skirt(B, M, coat, trousers); build_collar(B, M, coat); build_lapels(B, M, coat)
    boots = bpy.data.objects['Boots']; L = landmarks(B)
    if arg('--landmarks'):
        for k, v in sorted(L.items(), key=lambda kv: str(kv[0])): common.info('%s %s' % (k, tuple(round(c, 3) for c in v)))
    build_armour(B, M, L, coat, trousers, boots, gloves); build_bib(M, coat, trousers); build_belt(M, coat, skirts, trousers)
    detail_garments(B, M, L, coat, trousers, skirts, boots, gloves)
    common.info('triángulos (con modificadores): %d' % tris_eval(True))
    return body

def tris_eval(report=False):
    dg = bpy.context.evaluated_depsgraph_get(); n = 0; per = []
    for ob in K.COL.objects:
        if ob.type != 'MESH' or ob.hide_render: continue
        me = ob.evaluated_get(dg).to_mesh(); k = sum(len(p.vertices) - 2 for p in me.polygons); ob.evaluated_get(dg).to_mesh_clear()
        n += k; per.append((k, ob.name))
    if report: common.info('  ' + ', '.join('%s %d' % (nm, k) for k, nm in sorted(per, reverse=True)[:40]))
    return n

def shot(name, loc, target, lens=50, res=(800, 800)):
    sc = bpy.context.scene; cam = common.camara('cam_shot'); cd = cam.data; cd.type = 'PERSP'; cd.lens = lens
    cd.clip_start, cd.clip_end = 0.01, 20
    cam.location = V(loc); cam.rotation_euler = (V(target) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = res; p = os.path.join(OUT, 's_%s.png' % name); sc.render.filepath = p
    bpy.ops.render.render(write_still=True); return p

SHOTS = {
    'neck': ((0.35, -0.9, 1.65), (0.0, 0.0, 1.45), 60), 'shoulder': ((0.9, -0.6, 1.6), (0.2, 0.0, 1.35), 60),
    'q34': ((1.6, -2.4, 1.4), (0.0, 0.0, 0.95), 50), 'q34b': ((-1.5, 2.4, 1.4), (0.0, 0.0, 0.95), 50), 'arm_r': ((-1.05, -0.45, 1.25), (-0.36, -0.03, 1.10), 45), 'shin': ((0.32, -0.80, 0.45), (0.15, 0.0, 0.36), 60),
    'legs': ((0.6, -1.4, 0.5), (0.0, 0.0, 0.45), 55), 'back_side': ((0.95, 0.30, 1.40), (0.0, 0.10, 1.30), 45), 'side_l': ((1.15, 0.12, 1.48), (0.1, 0.02, 1.30), 45), 'back_up': ((0.55, 1.15, 1.35), (0.05, 0.0, 1.18), 45),
    'fp_l': ((0.66, 0.10, 1.40), (0.42, -0.08, 0.95), 40), 'hand_l': ((0.78, -0.30, 1.02), (0.43, -0.09, 0.93), 65),
    'arm_out': ((1.05, -0.45, 1.25), (0.36, -0.03, 1.10), 45), 'elbow': ((0.55, 0.75, 1.30), (0.33, 0.02, 1.15), 50), 'toe': ((0.45, -0.55, 0.22), (0.15, -0.08, 0.06), 50), 'belt': ((0.25, -1.0, 1.1), (0.0, 0.0, 1.0), 55),
}
body = build_all()
if arg('--post'): exec(open(arg('--post'), encoding='utf-8').read(), dict(globals())); raise SystemExit
if arg('--render') or arg('--quick'):
    compare(['front', 'side', 'back'], workbench=bool(arg('--quick')), samples=int(arg('--samples', 32)))
sh = arg('--shots')
if sh and sh is not True:
    if not (arg('--render') or arg('--quick')):
        if arg('--wb'):
            sc = bpy.context.scene; sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.light = 'STUDIO'
            sc.display.shading.color_type = 'MATERIAL'; sc.display.shading.show_cavity = True
        else: K.setup_render(int(arg('--samples', 32)))
    only = arg('--only')
    if only and only is not True:
        for ob in K.COL.objects: ob.hide_render = ob.name not in only.split(',')
    ps = [shot(n, *SHOTS[n]) for n in sh.split(',')]
    K.sheet(ps, os.path.join(OUT, 'shots.png'), 600, min(3, len(ps)))
if not arg('--nosave'):
    os.makedirs(os.path.dirname(BLEND), exist_ok=True)
    bpy.context.scene['build_hash'] = common.sello(__file__, K.__file__)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True); common.ok('guardado ' + BLEND)
