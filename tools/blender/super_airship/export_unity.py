"""Prepara el superdirigible para Unity: construye el barco (build_ship.py) y lo saca ligero y por piezas en Proyectos\\super_airship_unity.

  node tools/blender/run.mjs tools/blender/super_airship/export_unity.py -- [--no-ao] [--no-export] [--save] [--collision]

  SuperAirship.fbx         el casco en seis trozos, el aparejo, las banderas, los motores, la gema, las llamas y la malla de choque
  SuperAirshipCannon.fbx   las piezas del cañón y de la esfera, cada una con el origen en su eje de giro
  SuperAirship.json        sitio y topes de cada cañón, motores, gema de proa y velas (filas de puntos y lo que va sujeto a las varas)
  SailEnergy.png           la textura de las velas

Opciones: --no-ao, sin el sombreado de los vértices (rápido); --no-export, sin escribir los FBX; --save, guarda super_airship_unity.blend para
revisarlo; --collision, solo la malla de choque, en collision.blend.

Cada pieza lleva sus niveles de detalle (_LOD0, _LOD1, _LOD2) y, el casco y los cañones, una malla de sombras (_Shadow). Los materiales van por su nombre: en Unity
los pone SuperAirshipBuilder. No se hornean texturas: el color sale de la posición, como en Blender. Lo único que se hornea va en el color de los vértices:
R = luz que llega de lejos (30 m) · G = rincones (3,5 m) · B = cuánto ondea (banderas) · A = 1 las que van con el viento, 0 el estandarte que cuelga.
Ejes: en Blender X = estribor, Y = proa, Z = arriba; en Unity X = estribor, Y = arriba, Z = proa (el JSON ya va en los de Unity)."""
import bpy, bmesh, json, os, shutil, sys, time
import numpy as np
from math import radians as rad
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import build_ship, kit, sails, turrets
from kit import S, TO_WORLD, P as PX

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = os.path.join(build_ship.PROJ, 'super_airship_unity')
T0 = time.time()
def log(*a): print('[%5.1f s]' % (time.time() - T0), *a, flush=True)

# trozos del casco a lo largo (m hacia proa): cada uno cambia de nivel de detalle por su cuenta
CUTS = (-235.0, -105.0, 60.0, 200.0, 330.0)
CHUNKS = ('Hull_Stern', 'Hull_Castle', 'Hull_Towers', 'Hull_Midship', 'Hull_Foredeck', 'Hull_Bow')
ENGINES = {'Engine_Stern_Turbines': 'Engine_Stern', 'Engine_Lower_Pods': 'Engine_Lower', 'Engine_Pod_Fins': 'Engine_Lower'}      # por pares: se separan por el lado
FLAMES = {'Engine_Turbine_Glow': 'Flame_Stern', 'Engine_Flames': 'Flame_Lower', 'Engine_Flames_Core': 'Flame_Lower'}
SINGLE = {'Engine_Side_Nacelles': 'Engine_Side', 'Rhomb_Crystal': 'Gem', 'Rhomb_Glow': 'Gem', 'Cannon_Muzzle_Flames': 'Flame_Bow', 'Flag_Cloth': 'Flags', 'Flag_Trims': 'Flags', 'Banner_Cloth': 'Flags', 'Banner_Trim': 'Flags'}
RIGGING = ('Spars_', 'Spar_', 'Sail_Crown', 'Mast')
SKIP = ('Sail_Main', 'Sail_Upper', 'Sail_Side', 'Sail_Glow_Edges')         # las velas van como tela en el JSON, con su ribete encendido
# niveles: (triángulos respecto al original, m de la pieza suelta más pequeña que se conserva, ángulo de arista viva)
LEVELS = {'Hull': ((.62, 0, 36), (.19, 1.3, 46), (.095, 3.6, 56)), 'Rigging': ((.62, 0, 36), (.17, 1.2, 46), (.07, 2.5, 56)), 'Flags': ((.7, 0, 36), (.22, 1.0, 46), (.07, 3.0, 60)),
          'Engine': ((.7, 0, 36), (.22, 1.0, 46), (.08, 2.5, 56)), 'Gem': ((1, 0, 30),), 'Flame': ((1, 0, 60),), 'Cannon': ((.72, 0, 36), (.17, .5, 46), (0, 0, 40))}
LIGHTS = ('ember', 'lamp', 'window', 'energy', 'gun_glow', 'crystal')         # las luces no se quitan aunque sean pequeñas: se ven de lejos
# lejos, los materiales de poca superficie se juntan con el que más se les parece
MERGE = {0: {'gold_hot': 'gold'}, 1: {'gold_hot': 'gold', 'navy': 'slate', 'teal': 'slate', 'interior': 'dark', 'glass': 'dark', 'window': 'lamp', 'brick': 'red'},
         2: {'gold_hot': 'gold', 'navy': 'dark', 'teal': 'dark', 'interior': 'dark', 'glass': 'dark', 'slate': 'dark', 'window': 'lamp', 'brick': 'red', 'terracotta': 'red', 'ledge': 'red', 'bronze': 'gold', 'canvas': 'white', 'bellows': 'ember', 'dome': 'ember', 'crystal': 'ember'}}
MERGE_CANNON = {0: {}, 1: {'bronze': 'gold', 'steel': 'slate', 'dark': 'slate', 'gun_crystal': 'gun_glow'}, 2: {'bronze': 'gold', 'steel': 'slate', 'dark': 'slate', 'gun_crystal': 'gun_glow'}}


# ================================================================================================ mallas como matrices
class Tri:
    """Triángulos: vértices (P), índices (T), material de cada uno (M, índice en NAMES) y UV por esquina, si las hay."""
    def __init__(self, P, T, M, UV=None): self.P, self.T, self.M, self.UV = P, T, M, UV
    def pick(self, mask):
        t = self.T[mask]; u, inv = np.unique(t, return_inverse=True)
        return Tri(self.P[u], inv.reshape(-1, 3), self.M[mask], None if self.UV is None else self.UV[mask])
    @property
    def n(self): return len(self.T)

NAMES = []
def mat_id(name):
    if name not in NAMES: NAMES.append(name)
    return NAMES.index(name)

def join(parts):
    b = 0; Ps, Ts, Ms, Us = [], [], [], []; uv = any(p.UV is not None for p in parts)
    for p in parts:
        Ps.append(p.P); Ts.append(p.T + b); Ms.append(p.M); b += len(p.P)
        if uv: Us.append(p.UV if p.UV is not None else np.zeros((p.n, 3, 2), np.float32))
    return Tri(np.concatenate(Ps), np.concatenate(Ts), np.concatenate(Ms), np.concatenate(Us) if uv else None)

def read(me, M=None):
    me.calc_loop_triangles(); n = len(me.loop_triangles); co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    if M is not None: A = np.array(M); co = (co @ A[:3, :3].T + A[:3, 3]).astype(np.float32)
    t = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('vertices', t); mi = np.empty(n, np.int32); me.loop_triangles.foreach_get('material_index', mi)
    ids = np.array([mat_id(m.name) if m else 0 for m in me.materials] or [0]); uv = None
    if len(me.uv_layers): l = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('loops', l); q = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get('uv', q); uv = q.reshape(-1, 2)[l].reshape(-1, 3, 2)
    return Tri(co, t.reshape(-1, 3), ids[np.minimum(mi, len(ids) - 1)], uv)

def mesh(name, g, materials=True):
    me = bpy.data.meshes.new(name); me.vertices.add(len(g.P)); me.vertices.foreach_set('co', g.P.astype(np.float32).ravel()); me.loops.add(g.n * 3); me.loops.foreach_set('vertex_index', g.T.astype(np.int32).ravel())
    me.polygons.add(g.n); me.polygons.foreach_set('loop_start', np.arange(0, g.n * 3, 3, dtype=np.int32))
    if materials:
        used = np.unique(g.M); idx = np.zeros(len(NAMES), np.int32); idx[used] = np.arange(len(used)); me.polygons.foreach_set('material_index', idx[g.M])
        for k in used: me.materials.append(bpy.data.materials.get(NAMES[k]) or bpy.data.materials.new(NAMES[k]))
    me.update(calc_edges=True)
    if g.UV is not None: me.uv_layers.new(name='UVMap').data.foreach_set('uv', g.UV.astype(np.float32).ravel())
    return me

def put(name, me):
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob

def drop(ob): me = ob.data; bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)

def islands(n, T):
    """Pieza suelta a la que pertenece cada vértice (componentes conexas)."""
    f = np.arange(n); u, v = np.r_[T[:, 0], T[:, 1]], np.r_[T[:, 1], T[:, 2]]
    while True:
        old = f.copy(); gf = f[f]; a, b = gf[u], gf[v]
        np.minimum.at(f, old[u], b); np.minimum.at(f, old[v], a); np.minimum.at(f, u, b); np.minimum.at(f, v, a); f = np.minimum(f, gf); f = f[f]
        if (f == old).all(): return f

def island_boxes(g):
    """Etiqueta por triángulo y caja de cada pieza suelta."""
    lab = np.unique(islands(len(g.P), g.T), return_inverse=True)[1]; k = lab.max() + 1; lo, hi = np.full((k, 3), 1e9), np.full((k, 3), -1e9)
    np.minimum.at(lo, lab, g.P); np.maximum.at(hi, lab, g.P); return lab[g.T[:, 0]], lo, hi

def areas(g): a, b, c = (g.P[g.T[:, i]] for i in range(3)); n = np.cross(b - a, c - a); l = np.linalg.norm(n, axis=1); return l / 2, n / np.maximum(l, 1e-12)[:, None]


# ================================================================================================ niveles de detalle
def split_materials(g):
    """Los vértices que comparten dos materiales se duplican: así la reducción respeta la frontera."""
    key = g.T.astype(np.int64) * len(NAMES) + g.M[:, None]; u, inv = np.unique(key, return_inverse=True); return Tri(g.P[u // len(NAMES)], inv.reshape(-1, 3), g.M, g.UV)

def decimate(g, target):
    if target >= g.n * .985 or g.n < 40: return g
    ob = put('tmp', mesh('tmp', split_materials(g))); slot = np.unique(g.M); md = ob.modifiers.new('Decimate', 'DECIMATE'); md.ratio = target / g.n; md.use_collapse_triangulate = True
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); r = read(me); ev.to_mesh_clear(); drop(ob)
    a, _ = areas(r); return r.pick(a > 1e-7)

def simplify(g, target, small, merge):
    """Un nivel: quita las piezas sueltas menores que «small» (menos las luces y lo que hace de pared), junta materiales y reduce."""
    if small > 0:
        lab, lo, hi = island_boxes(g); a, _ = areas(g); size = np.linalg.norm(hi - lo, axis=1); k = len(size); lamp = np.zeros(k, bool); lamp[lab[np.isin(g.M, [mat_id(n) for n in LIGHTS])]] = True
        keep = (size >= small) | (np.bincount(lab, a, k) > .45 * small * small) | (lamp & (size > small * .3)); g = g.pick(keep[lab])
    if merge: m = np.array([mat_id(merge.get(n, n)) for n in list(NAMES)]); g = Tri(g.P, g.T, m[g.M], g.UV)
    return decimate(g, max(24, int(target)))

def refine(g, limit, area=45.0):
    """Parte las caras grandes para que el sombreado de los vértices tenga dónde apoyarse."""
    ob = mesh('tmp', g); bm = bmesh.new(); bm.from_mesh(ob); bpy.data.meshes.remove(ob); used = np.unique(g.M)
    for _ in range(6):
        ed = {e for f in bm.faces if f.calc_area() > area for e in f.edges if e.calc_length() > limit}
        if not ed: break
        bmesh.ops.subdivide_edges(bm, edges=list(ed), cuts=1); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    me = bpy.data.meshes.new('tmp'); bm.to_mesh(me); bm.free(); n = len(me.polygons); mi = np.empty(n, np.int32); me.polygons.foreach_get('material_index', mi); r = read(me); r.M = used[mi]; bpy.data.meshes.remove(me); return r

def slice_long(g):
    """Las piezas que cruzan varios trozos se cortan por los planos de CUTS; las pequeñas van enteras al trozo de su centro. Devuelve el trozo de cada triángulo."""
    lab, lo, hi = island_boxes(g); c = np.searchsorted(CUTS, (lo[:, 1] + hi[:, 1]) / 2); long_ = (np.searchsorted(CUTS, lo[:, 1] + 6) != np.searchsorted(CUTS, hi[:, 1] - 6)) & (hi[:, 1] - lo[:, 1] > 45)
    a = g.pick(~long_[lab]); ca = c[lab[~long_[lab]]]; b = g.pick(long_[lab]); used = np.unique(b.M); me = mesh('tmp', b); bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    for y in CUTS: bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-4, plane_co=(0, y, 0), plane_no=(0, 1, 0))
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3]); me = bpy.data.meshes.new('tmp'); bm.to_mesh(me); bm.free(); mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi); r = read(me); r.M = used[mi]; bpy.data.meshes.remove(me)
    cb = np.searchsorted(CUTS, r.P[r.T].mean(1)[:, 1]); return join([a, r]), np.concatenate([ca, cb])


# ================================================================================================ sombreado en los vértices
def corners(g, angle):
    """Malla final con sus aristas vivas y, por esquina, a qué grupo (vértice + normal) pertenece: el sombreado va por grupo para no partir vértices de más."""
    me = mesh('tmp', g); me.polygons.foreach_set('use_smooth', np.ones(g.n, bool)); me.set_sharp_from_angle(angle=rad(angle)); n = np.empty(g.n * 9, np.float32); me.corner_normals.foreach_get('vector', n)
    q = np.round(n.reshape(-1, 3) * 40).astype(np.int64) + 64; key = ((g.T.ravel().astype(np.int64) << 21) | (q[:, 0] << 14) | (q[:, 1] << 7) | q[:, 2]); u, inv = np.unique(key, return_inverse=True); return me, inv.reshape(-1, 3), len(u)

def samples(g, step, cap, seed=1):
    """Puntos repartidos por la superficie: triángulo, coordenadas baricéntricas, posición y normal."""
    a, nor = areas(g); k = np.clip(np.ceil(a / step), 1, cap).astype(int); t = np.repeat(np.arange(g.n), k); q = np.random.default_rng(seed).random((len(t), 2)); r = np.sqrt(q[:, 0]); b = np.column_stack([1 - r, r * (1 - q[:, 1]), r * q[:, 1]])
    b = b * .94 + .02; return t, b, np.einsum('ik,ikd->id', b, g.P[g.T[t]]), nor[t], a[t] / k[t]

def occlusion(points, normals, occluders):
    """Luz que llega a cada punto (R: 30 m, G: 3,5 m), con Cycles: un triángulo diminuto en cada punto que emite lo que ve su nodo de oclusión."""
    sc = bpy.context.scene; n = len(points); ref = np.where(np.abs(normals[:, 2:3]) < .9, [[0, 0, 1.0]], [[1.0, 0, 0]]); x = np.cross(ref, normals); x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9); y = np.cross(normals, x); o = points + normals * .035; e = .012
    P = np.stack([o + x * e, o + y * e, o - (x + y) * e], 1).reshape(-1, 3); probe = put('Probe', mesh('Probe', Tri(P, np.arange(n * 3).reshape(-1, 3), np.zeros(n, int)), False)); m = bpy.data.materials.new('Probe'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out, em, cb = nt.nodes.new('ShaderNodeOutputMaterial'), nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeCombineColor')
    for k, d in ((0, 30.0), (1, 3.5)): ao = nt.nodes.new('ShaderNodeAmbientOcclusion'); ao.samples = 12; ao.inputs['Distance'].default_value = d; nt.links.new(ao.outputs['AO'], cb.inputs[k])
    nt.links.new(cb.outputs[0], em.inputs['Color']); nt.links.new(em.outputs[0], out.inputs['Surface']); probe.data.materials.append(m); probe.data.color_attributes.new('Light', 'FLOAT_COLOR', 'CORNER'); probe.data.color_attributes.active_color_index = 0
    occ = put('Occluders', mesh('Occluders', occluders, False)); sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 2; sc.cycles.use_denoising = False; sc.render.threads_mode = 'FIXED'; sc.render.threads = max(2, (os.cpu_count() or 4) - 3)
    for ob in bpy.context.selected_objects: ob.select_set(False)
    probe.select_set(True); bpy.context.view_layer.objects.active = probe; bpy.ops.object.bake(type='EMIT', target='VERTEX_COLORS'); c = np.empty(n * 12, np.float32); probe.data.color_attributes['Light'].data.foreach_get('color', c); drop(probe); drop(occ); return np.nan_to_num(c.reshape(n, 3, 4)[:, :, :2].mean(1))

def fit(gid, ng, t, b, val, w, lam=.06, steps=36):
    """Valor de cada grupo que mejor reproduce las muestras al interpolar (mínimos cuadrados con gradiente conjugado)."""
    G = gid[t]; out = np.empty((ng, val.shape[1])); W = w[:, None] * b; mean_w = np.average(w); tri_w = np.bincount(t, w, len(gid)) * lam + mean_w * lam * .2
    def A(x):
        r = (x[G] * b).sum(1); y = np.bincount(G.ravel(), (W * r[:, None]).ravel(), ng); q = x[gid]; return y + np.bincount(gid.ravel(), ((q - q.mean(1, keepdims=True)) * tri_w[:, None]).ravel(), ng) + 1e-6 * mean_w * x
    D = np.bincount(G.ravel(), (W * b).ravel(), ng) + np.bincount(gid.ravel(), np.repeat(tri_w * 2 / 3, 3), ng) + 1e-6 * mean_w
    for c in range(val.shape[1]):
        rhs = np.bincount(G.ravel(), (W * val[:, c:c + 1]).ravel(), ng); x = np.full(ng, np.average(val[:, c], weights=w)); r = rhs - A(x); z = r / D; p = z.copy(); rz = r @ z
        for _ in range(steps):
            q = A(p); al = rz / max(1e-30, p @ q); x += al * p; r -= al * q; z = r / D; n = r @ z
            if n < 1e-12: break
            p = z + p * (n / rz); rz = n
        out[:, c] = x
    return np.clip(out, 0, 1)

def nearest_light(src, light, pts):
    """Sombreado de otro nivel: el del punto más cercano del primero."""
    bvh = BVHTree.FromPolygons(src.P.tolist(), src.T.tolist(), all_triangles=True); loc = np.empty((len(pts), 3)); f = np.empty(len(pts), int)
    for i, p in enumerate(pts.tolist()): q, _, k, _ = bvh.find_nearest(p); loc[i] = q; f[i] = k
    a, b, c = (src.P[src.T[f, k]].astype(float) for k in range(3)); v0, v1, v2 = b - a, c - a, loc - a; d = lambda x, y: (x * y).sum(1); d00, d01, d11, d20, d21 = d(v0, v0), d(v0, v1), d(v1, v1), d(v2, v0), d(v2, v1); den = np.maximum(d00 * d11 - d01 * d01, 1e-12)
    v, w = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den; B = np.clip(np.column_stack([1 - v - w, v, w]), 0, 1); B /= B.sum(1, keepdims=True); return (light[f] * B[:, :, None]).sum(1)


# ================================================================================================ piezas
def collect():
    """Reparte los objetos del barco en piezas."""
    dg = bpy.context.evaluated_depsgraph_get(); parts, solid, thin = {}, [], []; side = lambda g: g.P[g.T].mean(1)[:, 0] > 0
    for ob in list(bpy.data.objects):
        if ob.type != 'MESH' or ob.name in SKIP or (ob.name.startswith('Turret_') and ob.name != 'Turret_Balconies'): continue
        ev = ob.evaluated_get(dg); me = ev.to_mesh(); g = read(me, ob.matrix_world); ev.to_mesh_clear(); n = ob.name; add = lambda k, x: parts.setdefault(k, []).append((n, x))
        if n in ENGINES or n in FLAMES: s = side(g); k = ENGINES.get(n) or FLAMES[n]; add(k + 'Starboard', g.pick(s)); add(k + 'Port', g.pick(~s))
        elif n in SINGLE: add(SINGLE[n], g)
        elif n.startswith(RIGGING): add('Rigging', g)
        else: add('Hull', g)
        if n in ('Fin_Canvas', 'Keel_Fin'): thin.append(g)
        elif not n.startswith(('Spar', 'Sail_', 'Flag_', 'Banner_', 'Stern_Ropes', 'Fin_', 'Keel_Fin')) and n not in FLAMES and n != 'Cannon_Muzzle_Flames': solid.append(g)
    return parts, solid, thin

def flag_weights(items):
    """Cuánto ondea cada vértice: 0 en el asta (o la verga) y 1 en la punta. Los vivos siguen a la tela que tienen al lado."""
    kd_p, kd_w, kd_a = [], [], []
    for n, g in items:
        if n not in ('Flag_Cloth', 'Banner_Cloth'): continue
        lab, lo, hi = island_boxes(g); v = np.zeros(len(g.P), int); v[g.T.ravel()] = np.repeat(lab, 3); hang = n == 'Banner_Cloth'; ax = 2 if hang else 1
        kd_p.append(g.P); kd_w.append((hi[v, ax] - g.P[:, ax]) / (hi[v, ax] - lo[v, ax])); kd_a.append(np.full(len(g.P), 0.0 if hang else 1.0))
    P, W, A = np.concatenate(kd_p), np.concatenate(kd_w), np.concatenate(kd_a); kd = KDTree(len(P)); [kd.insert(p, i) for i, p in enumerate(P.tolist())]; kd.balance()
    return lambda pts: (lambda i: np.column_stack([W[i], A[i]]))(np.array([kd.find(p)[1] for p in pts.tolist()]))

def cannon_parts():
    names = {'Turret_Base': 'Cannon_Base', 'Turret_Fork': 'Cannon_Fork', 'Turret_Gun': 'Cannon_Gun', 'Turret_Ball_Ring': 'Cannon_BallRing', 'Turret_Ball': 'Cannon_Ball'}; return {v: read(bpy.data.meshes[k]) for k, v in names.items()}

def cannon_far():
    """El cañón y la esfera vistos de lejos (más de 1 km), hechos a mano con cuatro formas: reducidos solos se deshacían."""
    from kit import Geo, V, Matrix, cbox, revolve; tz, tb, side = turrets.tz, turrets.tb, turrets.side; D, G, E = 0, 1, 2; z0 = turrets.PIVOT; T = lambda x, y, z: Matrix.Translation((x, y, z))
    b = tz([(21.2, -8), (21.2, 3.2), (20.0, 5.2), (.01, 5.2)], D, 12); b.join(tz([(21.0, .8), (21.9, 1.6), (21.0, 2.6)], G, 12))
    f = tz([(19.2, 5.2), (19.4, 8.2), (.01, 8.3)], D, 12)
    for sg in (1, -1): f.join(cbox(T(sg * 15.2, 0, (7.8 + z0 + 6) / 2), 3.5, 15, z0 - 1.8, 0, D)); f.join(revolve([(7.4, 16.5), (7.2, 18.6), (.01, 18.6)], 8, (0, 0, z0), (sg, 0, 0), (0, 1, 0), m=G)); f.join(cbox(T(sg * 15.4, -13.6, 20.5), 7.6, 7.6, 20, 0, D))
    def tube_(b0): g = tb([(b0 + 14.6, 6.4), (b0 + 51, 6.4)], E, 8); g.join(tb([(b0 + 43.6, 8.0), (b0 + 43.9, 8.6), (b0 + 50.2, 8.6), (b0 + 50.4, 7.6), (b0 + 58.8, 7.4), (b0 + 59.2, 5.8)], G, 8)); g.join(tb([(b0 + 58.6, 6.2), (b0 + turrets.TIP, .02)], E, 8)); [g.join(cbox(T(sg * 9.0, b0 + 37.8, 0), 2.6, 48.8, 5.8, 0, D)) for sg in (1, -1)]; return g
    g = tube_(0); g.join(tb([(-30.0, .01), (-29.6, 7.4), (-23.6, 10.4), (-16, 11.8), (-11.4, 11.6)], D, 10)); g.join(tb([(-5.2, 10.6), (8.2, 10.6)], D, 10)); g.join(tb([(-11.4, 11.4), (-11.2, 12.6), (-5.4, 12.6), (-5.2, 10.5)], G, 10)); g.join(tb([(8.2, 10.5), (8.4, 12.1), (14.4, 12.1), (14.8, 6.4)], G, 10))
    for y, r in ((5.9, 12.7), (-13.2, 13.3)): g.join(cbox(T(0, y - .6, r + 4.6), 3.6, 3.6, 9.6, 0, D)); g.join(cbox(T(0, y + 4.6, r + 10.6), 3.0, 11, 3.0, 0, G))
    ring = tz([(33.6, -28), (39.0, -25.6), (39.6, -19.6), (35.2, -16.8)], G, 16); R = turrets.R_BALL; k = [-90, -58, -32, -8, 12, 30, 50, 90]; pr = [(max(.02, R * np.cos(rad(t))), R * np.sin(rad(t))) for t in k]; ball = revolve(pr, 14, (0, 0, 0), (0, 0, 1), (0, 1, 0), m=lambda i: 3 if i in (1, 3, 5) else D); ball.join(tube_(turrets.BALL_OUT)); ball.join(tb([(32.0, 21.0), (35.5, 20.6), (37.6, 13.0)], G, 12))
    names = ('slate', 'gold', 'gun_glow', 'steel'); out = {}
    for n, q in (('Cannon_Base', b), ('Cannon_Fork', f), ('Cannon_Gun', g), ('Cannon_BallRing', ring), ('Cannon_Ball', ball)):
        P = np.array([v[:] for v in q.v], np.float32) * S; T3 = [(p[0], p[i], p[i + 1], m) for p, m in zip(q.f, q.m) for i in range(1, len(p) - 1)]; A = np.array(T3); r = Tri(P, A[:, :3], np.array([mat_id(names[m]) for m in A[:, 3]])); a, _ = areas(r); out[n] = r.pick(a > 1e-6)
    return out

def unity(p): return [round(float(p[0]), 4), round(float(p[2]), 4), round(float(p[1]), 4)]

def describe(parts):
    """Lo que Unity necesita saber además de las mallas."""
    can = []
    for n, (a, s, h), up, fwd, yaw, pitch, rest in turrets.SPOTS:
        for sg in ((1, -1) if s else (1,)):
            o = bpy.data.objects[n + ('' if not s else '_Starboard' if sg > 0 else '_Port')]; R = o.matrix_world.to_3x3()
            can.append(dict(name=o.name.replace('Turret_', 'Cannon_'), ball=n.endswith('Sphere'), position=unity(o.matrix_world.translation), up=unity(R @ kit.V((0, 0, 1))), forward=unity(R @ kit.V((0, 1, 0))), free=yaw is None,
                            yawMin=-o['yaw_max'], yawMax=-o['yaw_min'], pitchMin=o['pitch_min'], pitchMax=o['pitch_max'], restYaw=float(-rest[0] * sg), restPitch=float(rest[1])))     # en Unity el giro positivo va a la derecha
    box = lambda it: (np.concatenate([g.P for _, g in it]).min(0), np.concatenate([g.P for _, g in it]).max(0)); eng = []
    for k in ('Engine_SternStarboard', 'Engine_SternPort', 'Engine_LowerStarboard', 'Engine_LowerPort'):
        body = [(n, g) for n, g in parts[k] if n != 'Engine_Pod_Fins']; lo, hi = box(body); fl, fh = box(parts[k.replace('Engine_', 'Flame_')]); eng.append(dict(name=k, min=unity(lo), max=unity(hi), flameMin=unity(fl), flameMax=unity(fh)))
    lo, hi = box([(n, g) for n, g in parts['Gem'] if n == 'Rhomb_Crystal']); fr = [g for n, g in parts['Hull'] if n == 'Rhomb_Frame'][0]
    gem = dict(min=unity(lo), max=unity(hi), tip=[0.0, round(float((lo[2] + hi[2]) / 2), 4), round(float(hi[1]), 4)], frameMin=unity(fr.P.min(0)), frameMax=unity(fr.P.max(0)))
    sheets = []
    for name, rows, uv in MEMBRANES:                                       # u = 0 y 1 van sujetos a las varas; bajo la corona dorada, también el borde de fuera
        nv, nu = len(rows), len(rows[0]); q = np.array([[TO_WORLD @ p for p in r] for r in rows]).reshape(-1, 3); u = np.array(uv).reshape(-1, 2); pin = np.zeros((nv, nu), int); pin[:, 0] = pin[:, -1] = 1
        if name == 'Sail_Main_1': pin[-1, [i for i in range(nu) if rows[-1][i].x <= 168 + 6]] = 1
        for sg, suf in ((1, 'Starboard'), (-1, 'Port')): p = q * [sg, 1, 1]; sheets.append(dict(name=name + '_' + suf, columns=nu, rows=nv, points=[round(float(c), 3) for v in p for c in (v[0], v[2], v[1])], uv=[round(float(c), 5) for c in u.ravel()], pinned=pin.ravel().tolist()))
    return dict(length=1000.0, gunPivot=round(turrets.PIVOT * S, 4), gunTip=round(turrets.TIP * S, 4), ballTip=round((turrets.TIP + turrets.BALL_OUT) * S, 4), ballRadius=round(turrets.R_BALL * S, 4), cannons=can, engines=eng, gem=gem, sails=sheets)


# ================================================================================================ malla de choque
def solid_mesh(g, skin, h=3.0, target=7000):
    """Envolvente cerrada del barco: celdas de h m, huecos menores de unos 12 m tapados y palos finos fuera; superficie pegada a la visible (skin), suavizada y reducida."""
    a, _ = areas(g); g = g.pick(a > 1e-6); T = g.P[g.T].astype(float); ed = np.linalg.norm(T - np.roll(T, 1, 1), axis=2).max(1); k = np.maximum(1, np.ceil(ed / h * 1.6)).astype(int); pad = 6; org = T.reshape(-1, 3).min(0) - pad * h; dim = np.ceil((T.reshape(-1, 3).max(0) - org) / h).astype(int) + pad; occ = np.zeros(dim, bool)
    for n in np.unique(k):
        I = np.nonzero(k == n)[0]; ij = np.array([(i, j) for i in range(n + 1) for j in range(n + 1 - i)], float) / n; b = np.column_stack([1 - ij.sum(1), ij]); C = max(1, 3000000 // len(b))
        for s in range(0, len(I), C): q = np.floor((np.einsum('bk,nkd->nbd', b, T[I[s:s + C]]).reshape(-1, 3) - org) / h).astype(int); occ[q[:, 0], q[:, 1], q[:, 2]] = True
    def spread(m, r):                                                       # dilatación esférica aproximada (6 y 18 vecinos alternos)
        for i in range(r):
            o = m.copy()
            for ax in range(3): x = np.moveaxis(m, ax, 0); y = np.moveaxis(o, ax, 0); y[1:] |= x[:-1]; y[:-1] |= x[1:]
            if i % 2:
                for ax in range(3): x = np.moveaxis(o.copy(), ax, 0); y = np.moveaxis(o, ax, 0); y[1:] |= x[:-1]; y[:-1] |= x[1:]
            m = o
        return m
    def outside(block):
        ext = np.zeros(dim, bool); ext[0] = True; free = ~block; ext &= free
        while True:
            old = ext.sum()
            for ax in range(3):
                for flip in (False, True):
                    e, f = np.moveaxis(ext, ax, 0), np.moveaxis(free, ax, 0)
                    if flip: e, f = e[::-1], f[::-1]
                    idx = np.arange(e.shape[0], dtype=np.int16).reshape(-1, 1, 1); no = np.int16(-1); lb = np.maximum.accumulate(np.where(f, no, idx), 0); le = np.maximum.accumulate(np.where(e, idx, no), 0); e |= f & (le > lb)
            if ext.sum() == old: return ext
    body = ~spread(outside(spread(occ, 2)), 2); body = spread(~spread(~body, 1), 1) & body | (body & occ & spread(~spread(~body, 1), 1))
    f = body.astype(np.float32)
    for _ in range(2):
        for ax in range(3): x = np.moveaxis(f, ax, 0); y = x.copy(); y[1:-1] = (x[:-2] + 2 * x[1:-1] + x[2:]) / 4; x[:] = y
    f -= .42; s = f > 0; q = lambda A, i, j, k: A[i:A.shape[0] - 1 + i, j:A.shape[1] - 1 + j, k:A.shape[2] - 1 + k]; cnt = sum(q(s, i, j, k).astype(int) for i in (0, 1) for j in (0, 1) for k in (0, 1)); mix = (cnt > 0) & (cnt < 8); vid = np.full(mix.shape, -1); vid[mix] = np.arange(mix.sum()); acc = np.zeros((*mix.shape, 3), np.float32); num = np.zeros(mix.shape, np.float32)
    for ax in range(3):
        for u in (0, 1):
            for v in (0, 1): c0 = [u, v]; c0.insert(ax, 0); c1 = list(c0); c1[ax] = 1; a0, a1 = q(f, *c0), q(f, *c1); x = (a0 > 0) != (a1 > 0); t = np.where(x, a0 / np.where(x, a0 - a1, 1), 0); p = [np.full(mix.shape, float(c)) for c in c0]; p[ax] = t; acc += np.stack(p, -1) * x[..., None]; num += x
    P = (np.argwhere(mix) + acc[mix] / num[mix][:, None] + .5) * h + org; F = []
    for ax in range(3):
        o1, o2 = [i for i in range(3) if i != ax]; A = np.moveaxis(s, (ax, o1, o2), (0, 1, 2)); I = np.moveaxis(vid, (ax, o1, o2), (0, 1, 2)); x = A[:-1, 1:-1, 1:-1] != A[1:, 1:-1, 1:-1]; i, j, k_ = np.nonzero(x); quad = np.stack([I[i, j, k_], I[i, j + 1, k_], I[i, j + 1, k_ + 1], I[i, j, k_ + 1]], 1); inside = A[:-1, 1:-1, 1:-1][x]; fl = inside if ax != 1 else ~inside; quad[~fl] = quad[~fl][:, ::-1]; F.append(quad)
    Q = np.concatenate(F); T_ = np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]]); r = Tri(P.astype(np.float32), T_, np.zeros(len(T_), int)); lab, lo, hi = island_boxes(r); r = r.pick((np.linalg.norm(hi - lo, axis=1) > 90)[lab])
    vol = np.einsum('ij,ij->i', r.P[r.T[:, 0]], np.cross(r.P[r.T[:, 1]], r.P[r.T[:, 2]])).sum() / 6
    if vol < 0: r.T = r.T[:, ::-1]
    q = np.array([skin.find_nearest(p)[0] for p in r.P.tolist()]); d = np.linalg.norm(q - r.P, axis=1); x = r.P + (q - r.P) * np.minimum(1, 4.0 / np.maximum(d, 1e-6))[:, None]; e = np.concatenate([r.T[:, [0, 1]], r.T[:, [1, 2]], r.T[:, [2, 0]]]); deg = np.maximum(np.bincount(e[:, 0], minlength=len(x)), 1)
    for _ in range(3): x = x * .5 + .5 * np.column_stack([np.bincount(e[:, 0], x[e[:, 1], c], len(x)) for c in range(3)]) / deg[:, None]
    r.P = x.astype(np.float32); n0 = r.n; ob = put('tmp', mesh('tmp', r, False)); md = ob.modifiers.new('Decimate', 'DECIMATE'); md.ratio = target / r.n; md.use_collapse_triangulate = True; ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); r = read(me); ev.to_mesh_clear(); drop(ob); log('choque: %d celdas, %d -> %d triángulos, volumen %.2f hm3' % (body.sum(), n0, r.n, abs(vol) / 1e6)); return r


def collision(solid, thin, ref):
    skin = BVHTree.FromPolygons(ref.P.tolist(), ref.T.tolist(), all_triangles=True); col = solid_mesh(join(solid), skin); fin = join(thin); fin.M[:] = 0; q = samples(col, 1e9, 1)[2][::3]; d = np.array([skin.find_nearest(p)[3] for p in q.tolist()]); w = q[d.argmax()]
    log('choque a la superficie visible: media %.1f m, 95 %% %.1f m, máx %.1f m en (%.0f, %.0f, %.0f)' % (d.mean(), np.percentile(d, 95), d.max(), *w)); return join([col, decimate(fin, 420)])


# ================================================================================================ salida
MEMBRANES = []
def record_sails():
    """Apunta las filas de puntos de cada membrana según las construye sails.py."""
    add, emit = sails.Sail.add, sails.Sail.emit
    def add2(self, rows, u0=0.0, v0=0.0): self.__dict__.setdefault('sheets', []).append([[p.copy() for p in r] for r in rows]); return add(self, rows, u0, v0)
    def emit2(self, name):
        i = 0
        for k, rows in enumerate(self.sheets): n = len(rows) * len(rows[0]); MEMBRANES.append(('%s_%d' % (name, k + 1), rows, [tuple(q) for q in self.uv[i:i + n]])); i += n
        return emit(self, name)
    sails.Sail.add, sails.Sail.emit = add2, emit2

def export(path, objs):
    for o in bpy.context.selected_objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH'}, apply_scale_options='FBX_SCALE_ALL', axis_forward='Z', axis_up='Y', bake_space_transform=True, mesh_smooth_type='OFF', use_tspace=False, colors_type='LINEAR', path_mode='STRIP', bake_anim=False)
    log('FBX: %s (%.1f MB)' % (path, os.path.getsize(path) / 1e6))

def level_name(k, i, n): return k if n == 1 else '%s_LOD%d' % (k, i)

def main():
    record_sails(); build_ship.construct({}); os.makedirs(OUT, exist_ok=True); parts, solid, thin = collect()
    if '--collision' in ARGS: c = collision(solid, thin, join(solid)); put('Collision', mesh('Collision', c, False)); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'collision.blend')); return          # solo la malla de choque, para probarla
    info = describe(parts); wave = flag_weights(parts['Flags']); cannon = cannon_parts(); base = {k: join([g for _, g in v]) for k, v in parts.items()}
    log('piezas:', ', '.join('%s %d' % (k, g.n) for k, g in base.items())); hull, chunk = slice_long(base.pop('Hull')); base.update({n: hull.pick(chunk == i) for i, n in enumerate(CHUNKS)})
    for ob in list(bpy.data.objects): bpy.data.objects.remove(ob)
    kind = lambda k: k.split('_')[0]; lods = {}; far = cannon_far()
    for k, g in {**base, **cannon}.items():
        lv = LEVELS[kind(k)]; mg = MERGE_CANNON if kind(k) == 'Cannon' else MERGE; r = []
        for i, (q, sm, _) in enumerate(lv): r.append(far[k] if i == 2 and k in far else simplify(r[-1] if r else g, g.n * q, sm, mg.get(i)))
        if kind(k) == 'Hull': r = [refine(x, 12.0) if i == 0 else refine(x, 24.0, 150.0) if i == 1 else x for i, x in enumerate(r)]
        lods[k] = r
    tot = lambda pre, i: sum(r[min(i, len(r) - 1)].n for k, r in lods.items() if (kind(k) == 'Cannon') == pre); log('barco LOD0 %d · LOD1 %d · LOD2 %d' % tuple(tot(False, i) for i in range(3))); log('cañón', {k: [x.n for x in r] for k, r in lods.items() if kind(k) == 'Cannon'})
    shade(lods, wave)
    ship, guns = [], []
    for k, r in lods.items():
        for i, g in enumerate(r): (guns if kind(k) == 'Cannon' else ship).append(put(level_name(k, i, len(r)), g.final))
        if kind(k) in ('Hull', 'Rigging', 'Engine'): s = simplify(r[1], base[k].n * LEVELS[kind(k)][1][0] * .7, 2.2, None); s.M[:] = 0; ship.append(put(k + '_Shadow', mesh(k + '_Shadow', s, False)))
        if kind(k) == 'Cannon': guns.append(put(k + '_Shadow', mesh(k + '_Shadow', Tri(r[2].P, r[2].T, np.zeros_like(r[2].M)), False)))          # la del nivel lejano, de un solo material
    col = collision(solid, thin, join([r[0] for k, r in lods.items() if kind(k) in ('Hull', 'Engine')] + [g for n, g in parts['Rigging'] if n.startswith('Mast')])); ship.append(put('Collision', mesh('Collision', col, False))); log('sombras: %d triángulos' % sum(len(o.data.polygons) for o in ship if o.name.endswith('_Shadow')))
    if '--save' in ARGS: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'super_airship_unity.blend'), compress=True); log('guardado el .blend de revisión')
    if '--no-export' not in ARGS:
        export(os.path.join(OUT, 'SuperAirship.fbx'), ship); export(os.path.join(OUT, 'SuperAirshipCannon.fbx'), guns)
        with open(os.path.join(OUT, 'SuperAirship.json'), 'w', encoding='utf-8', newline='\n') as f: json.dump(info, f, ensure_ascii=False, separators=(',', ':'))
        shutil.copyfile(os.path.join(build_ship.PROJ, 'super_airship_textures', 'sail_energy.png'), os.path.join(OUT, 'SailEnergy.png')); log('JSON: %d cañones, %d motores, %d velas' % (len(info['cannons']), len(info['engines']), len(info['sails'])))

def shade(lods, wave):
    """Pone en cada malla las aristas vivas y el color de los vértices."""
    bake = '--no-ao' not in ARGS; kind = lambda k: k.split('_')[0]; lit = [k for k in lods if kind(k) != 'Flame']; ship = [k for k in lit if kind(k) != 'Cannon']; smp = {k: samples(lods[k][0], .9 if kind(k) == 'Cannon' else 5.0, 16) for k in lit}; val = {}
    if bake:
        for keys, scenes in ((ship, [ship]), ([k for k in lit if kind(k) == 'Cannon'], [[k] for k in lit if kind(k) == 'Cannon'])):
            for group in scenes:
                v = occlusion(np.concatenate([smp[k][2] for k in group]), np.concatenate([smp[k][3] for k in group]), join([Tri(lods[k][0].P, lods[k][0].T, lods[k][0].M) for k in group])); i = 0
                for k in group: n = len(smp[k][0]); val[k] = v[i:i + n]; i += n
        log('sombreado: %d puntos' % sum(len(v) for v in val.values()))
    for k, r in lods.items():
        lv = LEVELS[kind(k)]; light = None
        for i, g in enumerate(r):
            me, gid, ng = corners(g, lv[i][2]); col = np.ones((g.n * 3, 4), np.float32); col[:, 2] = 0
            if k in val:
                if i == 0: t, b, _, _, w = smp[k]; v = val[k]
                else: t, b, pts, _, w = samples(g, 12.0, 6); v = nearest_light(r[0], light, pts)
                x = fit(gid, ng, t, b, v, w * np.where(v[:, 1] < .04, .02, 1.0) + 1e-5)[gid]; col[:, :2] = x.reshape(-1, 2)          # lo enterrado en otra pieza no cuenta
                if i == 0: light = x
            if k == 'Flags': col[:, 2:] = wave(g.P)[g.T.ravel()]
            me.color_attributes.new('Light', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', col.ravel()); me.color_attributes.active_color_index = 0; me.color_attributes.render_color_index = 0; me.name = level_name(k, i, len(r)); g.final = me
    log('mallas listas')

if __name__ == '__main__': main()
