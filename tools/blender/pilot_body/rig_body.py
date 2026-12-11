"""Rig del cuerpo del piloto: esqueleto (nombres del Humanoid de Unity), pesos por capas, posturas y clips de prueba.
   Se lanza con rig_run.py; las posturas están en rig_poses.py y los clips en rig_clips.py.
Parte de pilot_body_baked.blend y guarda pilot_body_rigged.blend (carpeta de proyectos de Blender, fuera del repositorio).

Cómo se pesa (de dentro a fuera, para que las capas se muevan juntas y no se atraviesen):
  1. el cuerpo base, con «bone heat»;  2. abrigo, pantalón, guantes, botas y cuello, del cuerpo, suavizados;
  3. faldones, con sus propias cadenas;  4. armadura, cinturón y bolsas, rígidos (cada pieza, un hueso);
  5. costuras, remaches, hebillas y correas, de la prenda o pieza que tienen debajo."""
import bpy, os, sys
import numpy as np
from math import sin, cos, pi, radians as rad
from mathutils import Vector as V, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import common

ARGV = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(n, d=None):
    if n not in ARGV: return d
    i = ARGV.index(n); return ARGV[i + 1] if i + 1 < len(ARGV) and not ARGV[i + 1].startswith('--') else True
SRC = os.path.join(common.PROYECTOS, 'pilot_body_baked.blend'); OUT_BLEND = os.path.join(common.PROYECTOS, 'pilot_body_rigged.blend')
OUT = common.carpeta(common.SALIDA, 'pilot_body')
def sstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

# ----------------------------------------------------------------------------------------------- esqueleto
# Lado izquierdo del piloto = +X. Posiciones sacadas de las juntas del cuerpo base (grupos de caras), en metros.
CENTER = [('Hips', None, (0, 0.000, 0.955), (0, 0.004, 1.065)), ('Spine', 'Hips', (0, 0.004, 1.065), (0, 0.016, 1.190)),
          ('Chest', 'Spine', (0, 0.016, 1.190), (0, 0.022, 1.330)), ('UpperChest', 'Chest', (0, 0.022, 1.330), (0, 0.012, 1.512)),
          ('Neck', 'UpperChest', (0, 0.012, 1.512), (0, -0.030, 1.640)), ('Head', 'Neck', (0, -0.030, 1.640), (0, -0.050, 1.830)),
          ('Helmet', 'Head', (0, -0.060, 1.735), (0, -0.060, 1.835))]                       # origen del casco: medido contra la cabeza (1-2 cm de holgura arriba y detrás, orejas en sus almohadillas)
SIDE = [('Shoulder', 'UpperChest', (0.028, -0.010, 1.475), (0.172, 0.008, 1.447)), ('UpperArm', 'Shoulder', (0.172, 0.008, 1.447), (0.313, 0.001, 1.197)),
        ('LowerArm', 'UpperArm', (0.313, 0.001, 1.197), (0.400, -0.068, 0.975)), ('Hand', 'LowerArm', (0.400, -0.068, 0.975), (0.436, -0.106, 0.898)),
        ('UpperLeg', 'Hips', (0.098, -0.005, 0.925), (0.148, 0.018, 0.513)), ('LowerLeg', 'UpperLeg', (0.148, 0.018, 0.513), (0.183, 0.058, 0.098)),
        ('Foot', 'LowerLeg', (0.183, 0.058, 0.098), (0.237, -0.056, 0.036)), ('Toes', 'Foot', (0.237, -0.056, 0.036), (0.273, -0.132, 0.030))]
WRIST = (0.400, -0.068, 0.975)
def knuckle(p, k=0.16): return tuple(p[i] + (WRIST[i] - p[i]) * k for i in range(3))       # el nudillo queda por detrás de la piel entre los dedos
FINGER = {'Thumb': [(0.397, -0.095, 0.952), (0.391, -0.142, 0.932), (0.393, -0.168, 0.907), (0.392, -0.190, 0.893)],
          'Index': [knuckle((0.437, -0.139, 0.893)), (0.447, -0.157, 0.870), (0.447, -0.171, 0.845), (0.448, -0.182, 0.822)],
          'Middle': [knuckle((0.446, -0.118, 0.883)), (0.458, -0.131, 0.855), (0.460, -0.145, 0.823), (0.460, -0.158, 0.798)],
          'Ring': [knuckle((0.445, -0.094, 0.876)), (0.459, -0.105, 0.845), (0.456, -0.113, 0.817), (0.454, -0.122, 0.793)],
          'Little': [knuckle((0.437, -0.070, 0.872)), (0.449, -0.067, 0.843), (0.451, -0.066, 0.823), (0.451, -0.067, 0.802)]}
PH = ('Proximal', 'Intermediate', 'Distal')
KNEE_OUT = 10                                                                              # grados que la rodilla mira hacia fuera
SKIRT = {'Front': ('F', -38), 'Side': ('B', 40), 'Back': ('B', 72)}                         # cadena → (panel, ángulo: 0 = costado, 90 = atrás)
SKIRT_Z = (1.045, 0.900, 0.755, 0.610)
SIDES = ((1, 'Left'), (-1, 'Right'))
REST = {}                                                                                  # hueso → (padre, cabeza, cola, eje X, conectado)

def mir(p, s): return V((p[0] * s, p[1], p[2]))
def skirt_point(sgn, panel, ang, z):
    """Punto del faldón (cara de fuera) a esa altura y en ese ángulo."""
    bv = BVH['Coat_Skirt_' + panel + ('L' if sgn > 0 else 'R')]
    d = V((sgn * cos(rad(ang)), sin(rad(ang)), 0)); zz = z
    while zz < 1.06:
        h = bv.ray_cast(V((0, 0, zz)) + d * 0.9, -d, 0.9)
        if h[0] is not None: return V((h[0].x, h[0].y, z))
        zz += 0.01
    return V((0, 0, z)) + d * 0.2

def build_rest():
    for n, p, h, t in CENTER: REST[n] = (p, V(h), V(t), V((1, 0, 0)), n != 'Hips')
    for s, L in SIDES:
        pos = {}
        for n, p, h, t in SIDE:
            h, t = mir(h, s), mir(t, s); pos[n] = (h, t, (t - h).normalized())
        elbow = pos['UpperArm'][2].cross(pos['LowerArm'][2]).normalized()                   # bisagra del codo: + dobla el antebrazo hacia delante
        fwd = V((s * sin(rad(KNEE_OUT)), -cos(rad(KNEE_OUT)), 0)); knee = V((0, 0, 1)).cross(fwd).normalized()
        foot = V((0, 0, 1)).cross(V((pos['Foot'][2].x, pos['Foot'][2].y, 0))).normalized()
        F = {k: [mir(p, s) for p in v] for k, v in FINGER.items()}
        across = (F['Index'][0] - F['Little'][0]).normalized()                              # del meñique al índice
        ax = {'Shoulder': V((0, 0, 1)).cross(pos['Shoulder'][2]), 'UpperArm': elbow, 'LowerArm': elbow, 'Hand': across,
              'UpperLeg': knee, 'LowerLeg': knee, 'Foot': foot, 'Toes': foot}
        for n, p, _, _ in SIDE:
            h, t, y = pos[n]; x = ax[n] - y * ax[n].dot(y)
            REST[L + n] = (p if p in ('UpperChest', 'Hips') else L + p, h, t, x.normalized(), n not in ('Shoulder', 'UpperLeg'))
        h = pos['LowerLeg'][0]; REST[L + 'KneePlate'] = (L + 'UpperLeg', h, h + fwd * 0.09, knee, False)      # rodillera: gira la mitad que la rodilla
        h = V((s * 0.195, -0.100, 1.075)); REST[L + 'Pouch'] = ('Hips', h, h - V((0, 0, 0.075)), V((1, 0, 0)), False)         # bolsa lateral del cinturón: la levanta el muslo
        for k, J in F.items():
            for q in range(3):
                d = (J[q + 1] - J[q]).normalized()
                x = across if k != 'Thumb' else (J[1] - J[0]).cross(J[2] - J[1]).normalized()
                x = (x - d * x.dot(d)).normalized()
                REST[L + k + PH[q]] = (L + 'Hand' if q == 0 else L + k + PH[q - 1], J[q], J[q + 1], x, q > 0)
        for c, (panel, ang) in SKIRT.items():
            P = [skirt_point(s, panel, ang, z) for z in SKIRT_Z]; out = V((s * cos(rad(ang)), sin(rad(ang)), 0))
            for q in range(3):
                d = (P[q + 1] - P[q]).normalized(); x = out.cross(V((0, 0, -1))); x = (x - d * x.dot(d)).normalized()
                REST['%sSkirt%s%d' % (L, c, q + 1)] = ('Hips' if q == 0 else '%sSkirt%s%d' % (L, c, q), P[q], P[q + 1], x, q > 0)

def build_armature():
    ad = bpy.data.armatures.new('Pilot_Rig'); ob = bpy.data.objects.new('Pilot_Rig', ad); bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
    for n, (p, h, t, x, con) in REST.items():
        b = ad.edit_bones.new(n); b.head, b.tail = h, t; b.align_roll(x.cross((t - h).normalized()))
        if p: b.parent = ad.edit_bones[p]; b.use_connect = con and (ad.edit_bones[p].tail - h).length < 1e-5
    bpy.ops.object.mode_set(mode='OBJECT')
    cols = {'Body': 'THEME04', 'Fingers': 'THEME03', 'Skirt': 'THEME01'}                     # Skirt: los que se mueven solos (faldones, bolsas y rodilleras)
    for c in cols: ad.collections.new(c)
    for b in ad.bones:
        c = 'Skirt' if any(k in b.name for k in ('Skirt', 'Pouch', 'KneePlate')) else 'Fingers' if any(f in b.name for f in FINGER) else 'Body'
        ad.collections[c].assign(b); b.color.palette = cols[c]
    ob.show_in_front = True; ad.display_type = 'STICK'
    return ob

# ----------------------------------------------------------------------------------------------- pesos
BONES = []; IX = {}; BVH = {}; TRI = {}; CO = {}; WT = {}
def coords(ob):
    a = np.empty(len(ob.data.vertices) * 3, np.float32); ob.data.vertices.foreach_get('co', a); return a.reshape(-1, 3).astype(np.float64)
def tris(ob):
    me = ob.data; me.calc_loop_triangles(); t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', t); return t.reshape(-1, 3)
def normals(ob):
    a = np.empty(len(ob.data.vertices) * 3, np.float32); ob.data.vertex_normals.foreach_get('vector', a); return a.reshape(-1, 3)
def prep(ob):
    CO[ob.name] = coords(ob); TRI[ob.name] = tris(ob); BVH[ob.name] = BVHTree.FromPolygons(CO[ob.name].tolist(), TRI[ob.name].tolist())
def edges(ob):
    e = np.empty(len(ob.data.edges) * 2, np.int32); ob.data.edges.foreach_get('vertices', e); return e.reshape(-1, 2)

def islands(ob):
    """Trozos sueltos de la malla: etiqueta por vértice."""
    e = edges(ob); n = len(ob.data.vertices); lab = np.arange(n)
    while True:
        m = np.minimum(lab[e[:, 0]], lab[e[:, 1]]); new = lab.copy()
        np.minimum.at(new, e[:, 0], m); np.minimum.at(new, e[:, 1], m); new = new[new]
        if (new == lab).all(): break
        lab = new
    return np.unique(lab, return_inverse=True)[1]

class Host:
    """Superficie con pesos (una o varias mallas) de la que otras copian: punto más cercano, con interpolación en el triángulo."""
    def __init__(self, names, keep=None):
        P, T, W, n = [], [], [], 0
        for k in names: t = TRI[k] if keep is None else TRI[k][keep(k)[TRI[k]].all(1)]; P.append(CO[k]); T.append(t + n); W.append(WT[k]); n += len(CO[k])
        self.P, self.T, self.W = np.vstack(P), np.vstack(T), np.vstack(W); self.bvh = BVHTree.FromPolygons(self.P.tolist(), self.T.tolist())
    def sample(self, Q, N=None, maxd=0.05):
        idx = np.zeros(len(Q), np.int64); hit = np.zeros((len(Q), 3))
        for i, q in enumerate(Q):
            loc, nrm, k, d = self.bvh.find_nearest(q)
            if N is not None and nrm.dot(V(N[i])) < 0.1:                                     # otra cara (el costado visto desde la manga): busca una que mire igual
                c = [(x[3] + 0.04 * max(0.0, 0.5 - x[1].dot(V(N[i]))), x) for x in self.bvh.find_nearest_range(q, d + maxd)]
                if c: loc, nrm, k, d = min(c, key=lambda y: y[0])[1]
            idx[i] = k; hit[i] = loc
        t = self.T[idx]; a, b, c = (self.P[t[:, j]] for j in range(3)); v0, v1, v2 = b - a, c - a, hit - a
        d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1); d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
        den = np.maximum(d00 * d11 - d01 * d01, 1e-18); v = (d11 * d20 - d01 * d21) / den; w = (d00 * d21 - d01 * d20) / den
        bc = np.clip(np.stack([1 - v - w, v, w], 1), 0, 1); bc /= bc.sum(1, keepdims=True)
        return (self.W[t] * bc[..., None]).sum(1)

def norm(W): s = W.sum(1, keepdims=True); return W / np.where(s > 1e-9, s, 1)
def smooth(ob, W, k, lam=0.6):
    e = edges(ob); n = len(W); deg = np.maximum(np.bincount(e.ravel(), minlength=n), 1)[:, None]
    for _ in range(k):
        S = np.zeros_like(W); np.add.at(S, e[:, 0], W[e[:, 1]]); np.add.at(S, e[:, 1], W[e[:, 0]]); W = W * (1 - lam) + S / deg * lam
    return norm(W)
def per_island(ob, W):
    """Cada trozo suelto, rígido: el mismo peso en todos sus vértices."""
    l = islands(ob); S = np.zeros((l.max() + 1, W.shape[1])); np.add.at(S, l, W); return norm(S)[l]
def only(W, names):
    m = np.zeros(W.shape[1], bool); m[[IX[n] for n in names]] = True; return norm(W * m)
def one(n, bone): W = np.zeros((n, len(BONES))); W[:, IX[bone]] = 1; return W
def move(W, a, b, f=1.0):
    """Pasa una parte (f) del peso de los huesos a al hueso b."""
    W = W.copy(); f = np.broadcast_to(f, (len(W),))
    for x in a: d = W[:, IX[x]] * f; W[:, IX[x]] -= d; W[:, IX[b]] += d
    return W

def body_weights(rig):
    """Bone heat sobre el cuerpo base, sin los huesos del faldón."""
    ob = bpy.data.objects['Body_Base']; ob.hide_viewport = False; ob.hide_set(False)
    for b in rig.data.bones: b.use_deform = not any(k in b.name for k in ('Skirt', 'KneePlate', 'Pouch', 'Helmet'))
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); rig.select_set(True); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    for b in rig.data.bones: b.use_deform = True
    W = np.zeros((len(ob.data.vertices), len(BONES))); names = [g.name for g in ob.vertex_groups]
    for v in ob.data.vertices:
        for g in v.groups: W[v.index, IX[names[g.group]]] = g.weight
    if (W.sum(1) < 1e-4).any(): common.aviso('cuerpo: %d vértices sin peso' % (W.sum(1) < 1e-4).sum())
    W = norm(W); fs = np.zeros(len(ob.data.polygons), np.int32); ob.data.attributes['.sculpt_face_set'].data.foreach_get('value', fs)
    tor = np.zeros(len(W), bool); tor[[v for p in ob.data.polygons if fs[p.index] in (1, 18, 19) for v in p.vertices]] = True
    for _, L in SIDES:                                                                       # las costillas no siguen al brazo, solo lo de alrededor del hombro
        f = sstep(1.08, 1.42, CO['Body_Base'][tor, 2]); W[tor, IX[L + 'UpperArm']] *= f; W[tor, IX[L + 'LowerArm']] *= f * 0.4; W[tor, IX[L + 'Hand']] = 0
    return smooth(ob, norm(W), 6)

def tuck(depth=0.024):
    """Hunde el costado del muslo, siempre tapado por el faldón: sentado, el pantalón y su correa lo atravesaban junto a la bolsa."""
    for k in ('Trousers', 'Straps', 'Body_Base'):
        ob = bpy.data.objects[k]
        n = len(ob.data.vertices); q = np.empty(n * 3, np.float32); ob.data.vertices.foreach_get('co', q); q = q.reshape(-1, 3).astype(float)
        hip = np.degrees(np.arctan2(q[:, 1], np.abs(q[:, 0]))); f = sstep(-58, -40, hip) * (1 - sstep(-6, 14, hip)) * sstep(0.71, 0.79, q[:, 2]) * (1 - sstep(0.87, 0.95, q[:, 2]))
        s = np.where(q[:, 0] > 0, 1.0, -1.0); c = np.stack([s * 0.105, np.full(n, -0.005)], 1); d = c - q[:, :2]; r = np.linalg.norm(d, axis=1) + 1e-9      # hacia el eje del muslo
        f *= sstep(0.05, 0.08, r); q[:, :2] += d / r[:, None] * (depth * f)[:, None]; ob.data.vertices.foreach_set('co', q.astype(np.float32).ravel()); ob.data.update()
        if f.any(): common.info('hundido bajo el faldón: %-14s %4d vértices' % (k, (f > 0.01).sum()))

def load_head():
    """Cabeza, cuello y ojos (head_build.py)."""
    with bpy.data.libraries.load(os.path.join(common.PROYECTOS, 'pilot_head.blend')) as (a, b): b.objects = ['Head', 'Eyes']
    for o, n in zip(b.objects, ('Pilot_Head', 'Pilot_Eyes')): bpy.context.scene.collection.objects.link(o); o.name = o.data.name = n

def neck_fit():
    """Ciñe el cuello alto al cuello: el original se midió contra la barbilla y por delante se abría en pico. Aros inclinados
    como el cuello: el borde queda a 1,56 m delante, bajo la barbilla, y a 1,60 m en la nuca."""
    b = bpy.data.objects['Body_Base']; B = coords(b); bv = BVHTree.FromPolygons(B.tolist(), tris(b).tolist()); ob = bpy.data.objects['Turtleneck']; q = coords(ob).astype(float); Z = np.linspace(1.47, 1.61, 29); cy = []
    for z in Z: m = (np.abs(B[:, 2] - z) < 0.012) & (np.abs(B[:, 0]) < 0.085) & (B[:, 1] > -0.11) & (B[:, 1] < 0.10); cy.append((B[m, 1].min() + B[m, 1].max()) / 2)
    y0 = np.interp(q[:, 2], Z, cy); a = np.arctan2(q[:, 0], -(q[:, 1] - y0)); r = np.hypot(q[:, 0], q[:, 1] - y0); u = np.clip((q[:, 2] - 1.485) / 0.115, 0, 1.02)
    off = np.array([r[i] - r[(np.abs(q[:, 2] - q[i, 2]) < 0.0035) & (np.abs(np.angle(np.exp(1j * (a - a[i])))) < 0.06)].mean() for i in range(len(q))]).clip(-0.003, 0.003)                    # cara de fuera o de dentro
    nu, na = 14, 72; U = np.linspace(0, 1.02, nu); A = np.arange(na) * 2 * pi / na; cyn = lambda t: -0.010 - 0.028 * t; czn = lambda t: 1.485 + 0.0965 * t; R = np.zeros((nu, na)); dz = lambda t, an: -0.34 * t * np.cos(an)
    for i, t in enumerate(U):
        for k, an in enumerate(A):
            d = V((sin(an), -cos(an), dz(t, an))); n = d.length; h = bv.ray_cast(V((0, cyn(t), czn(t))), d / n, 0.4); R[i, k] = h[3] / n if h[0] is not None else 0.07
        for _ in range(3): R[i] = (np.roll(R[i], 1) + R[i] + np.roll(R[i], -1)) / 3
    R += 0.0055 + 0.0020 * sstep(0.9, 1.0, U)[:, None]; fi = u / U[-1] * (nu - 1); i0 = np.clip(np.floor(fi).astype(int), 0, nu - 2); f = fi - i0; fk = (a % (2 * pi)) / (2 * pi) * na; k0 = np.floor(fk).astype(int) % na; k1 = (k0 + 1) % na; g = fk - np.floor(fk)
    rn = (R[i0, k0] * (1 - g) + R[i0, k1] * g) * (1 - f) + (R[i0 + 1, k0] * (1 - g) + R[i0 + 1, k1] * g) * f + off; new = np.stack([np.sin(a) * rn, cyn(u) - np.cos(a) * rn, czn(u) + dz(u, a) * rn], 1); w = sstep(0.0, 0.40, u)[:, None]
    new = q * (1 - w) + new * w
    for i in np.where(u > 0.3)[0]:                                                           # y pegado a la piel hasta el borde: por delante seguía abriéndose 1 cm
        p, n, _, _ = bv.find_nearest(new[i]); d = (V(new[i]) - p).dot(n); t = 0.0042 + off[i]; k = float(sstep(0.3, 0.6, u[i]))
        if d > t: new[i] = np.array(V(new[i]) * (1 - k) + (p + n * t) * k)
    ob.data.vertices.foreach_set('co', new.astype(np.float32).ravel()); ob.data.update()

def lapel_lift(depth=0.0042):
    """Separa del abrigo la punta de las solapas: con los brazos adelantados se hundían en él hasta 2,7 mm y asomaban agujeros."""
    c = bpy.data.objects['Coat']; bv = BVHTree.FromPolygons(coords(c).tolist(), tris(c).tolist())
    for k in ('Collar_Lapels', 'Collar_Fur_Locks'):
        ob = bpy.data.objects[k]; q = coords(ob).astype(float); f = (1 - sstep(1.475, 1.530, q[:, 2])) * (q[:, 1] < 0.02)
        for i in np.where(f > 0)[0]: q[i] += np.array(bv.find_nearest(q[i])[1]) * depth * f[i]
        ob.data.vertices.foreach_set('co', q.astype(np.float32).ravel()); ob.data.update()

def fur_dent(depth=0.011):
    """El borrego, aplastado por los lados donde pasan las mangueras del casco, para que no lo atraviesen al girar la cabeza."""
    for k in ('Collar_Fur', 'Collar_Fur_Locks'):
        ob = bpy.data.objects[k]; q = coords(ob).astype(float); x, y = np.abs(q[:, 0]), q[:, 1] + 0.015; r = np.hypot(x, y); a = np.degrees(np.arctan2(-y, x))
        f = sstep(0.085, 0.115, r) * (1 - sstep(0.165, 0.195, r)) * sstep(-40, -5, a) * (1 - sstep(62, 85, a)) * sstep(1.515, 1.575, q[:, 2]); q[:, 2] -= depth * f
        ob.data.vertices.foreach_set('co', q.astype(np.float32).ravel()); ob.data.update()

def neck_weights(P):
    """Cabeza rígida por encima de la línea barbilla-nuca; por debajo, el cuello se reparte hasta el pecho."""
    d = (P[:, 2] - (1.580 + (P[:, 1] + 0.098) * 0.55)) / 1.14; h = sstep(-0.034, 0.008, d); c = 1 - sstep(1.492, 1.548, P[:, 2] - 0.25 * (P[:, 1] + 0.02)); W = np.zeros((len(P), len(BONES)))
    W[:, IX['Head']] = h; W[:, IX['UpperChest']] = (1 - h) * c; W[:, IX['Neck']] = (1 - h) * (1 - c); return W

def skirt_weights(ob):
    """Arriba, la cadera; hacia abajo, los tres huesos de su cadena (en el panel trasero, dos cadenas mezcladas por ángulo)."""
    P = CO[ob.name]; s = 1 if ob.name.endswith('L') else -1; L = 'Left' if s > 0 else 'Right'; W = np.zeros((len(P), len(BONES)))
    ang = np.degrees(np.arctan2(P[:, 1], P[:, 0] * s)); ch = [c for c, (p, a) in SKIRT.items() if p == ob.name[-2]]
    if len(ch) == 1: mix = {ch[0]: np.ones(len(P))}
    else: f = sstep(SKIRT[ch[0]][1], SKIRT[ch[1]][1], ang); mix = {ch[0]: 1 - f, ch[1]: f}
    z = P[:, 2]; hw = 0.045
    lv = [sstep(-hw, hw, SKIRT_Z[q] - z) for q in range(3)]; lv[0] = sstep(-0.015, 0.06, SKIRT_Z[0] - z)
    if 'Front' in ch: r = sstep(-40, 5, ang); lv[0] = sstep(-0.015 + 0.03 * r, 0.06 + 0.14 * r, SKIRT_Z[0] - z)      # el borde de atrás, más sujeto al cinturón
    W[:, IX['Hips']] = 1 - lv[0]
    for c, m in mix.items():
        for q, w in enumerate((lv[0] - lv[1], lv[1] - lv[2], lv[2])): W[:, IX['%sSkirt%s%d' % (L, c, q + 1)]] = m * w.clip(0)
    return norm(W)

def nearest_bone(P, names):
    best, bd = None, 9
    for n in names:
        _, h, t, _, _ = REST[n]; d = t - h; u = max(0, min(1, (V(P) - h).dot(d) / d.length_squared)); q = (V(P) - h - d * u).length
        if q < bd: best, bd = n, q
    return best

def weights(rig):
    O = {o.name: o for o in bpy.data.objects if o.type == 'MESH'}
    for k in O:
        if k not in BVH: prep(O[k])
    skirts_ = [k for k in O if k.startswith('Coat_Skirt')]
    WT['Body_Base'] = body_weights(rig); body = Host(['Body_Base'])
    # --- prendas, del cuerpo
    bo = bpy.data.objects['Body_Base']; fs = np.zeros(len(bo.data.polygons), np.int32); bo.data.attributes['.sculpt_face_set'].data.foreach_get('value', fs)
    arm_v = np.zeros((len(CO['Body_Base']), 1)); arm_v[[v for p in bo.data.polygons if fs[p.index] in (9, 10, 11, 12, 20, 21) for v in p.vertices]] = 1
    keep, body.W = body.W, arm_v; sleeve = body.sample(CO['Coat'], normals(O['Coat']))[:, 0] > 0.3; body.W = keep
    tor_v = arm_v[:, 0] < 0.5; torso = Host(['Body_Base'], lambda k: tor_v)
    iters = {'Coat': 24, 'Trousers': 6, 'Gloves': 3, 'Boots': 5, 'Turtleneck': 4}
    for k, it in iters.items():
        W = body.sample(CO[k], normals(O[k])); P = CO[k]
        if k == 'Coat':
            W[~sleeve] = torso.sample(P[~sleeve])
            f = (1 - sstep(1.075, 1.165, P[:, 2])) * (np.abs(P[:, 0]) < 0.24)               # la cintura, con el cinturón
            W = W * (1 - f)[:, None]; W[:, IX['Hips']] += f
            W = move(W, ['LeftUpperLeg', 'RightUpperLeg'], 'Hips'); W = move(W, ['Neck', 'Head'], 'UpperChest')
            a = [IX[L + b] for _, L in SIDES for b in ('Shoulder', 'UpperArm', 'LowerArm')]
            W[:, a] *= sstep(0.02, 0.13, np.abs(P[:, 0]))[:, None]                          # los brazos no tiran del centro del pecho ni de la espalda
        if k == 'Trousers':
            f = sstep(0.99, 1.04, P[:, 2]); W = W * (1 - f)[:, None]; W[:, IX['Hips']] += f
        if k == 'Turtleneck': W = neck_weights(P)
        WT[k] = smooth(O[k], norm(W), it)
    for k in skirts_: WT[k] = skirt_weights(O[k])
    # --- borrego: con el pecho y los hombros, nunca con el brazo
    coat = Host(['Coat'])
    for k in ('Collar_Fur', 'Collar_Lapels'):
        W = coat.sample(CO[k]); W0 = W.copy(); low = (1 - sstep(1.43, 1.50, CO[k][:, 2]))[:, None]      # la punta de la solapa, pegada al abrigo: si no, se hunde en él al adelantar los brazos
        for L in ('Left', 'Right'): W = move(W, [L + 'UpperArm', L + 'LowerArm'], L + 'Shoulder')
        f = np.clip(np.abs(CO[k][:, 0]) / 0.16, 0, 1) * 0.6
        for L in ('Left', 'Right'): W = move(W, [L + 'Shoulder'], 'UpperChest', 1 - f)
        WT[k] = smooth(O[k], norm(smooth(O[k], norm(W), 15) * (1 - low) + W0 * low), 6)
    WT['Collar_Fur_Locks'] = per_island(O['Collar_Fur_Locks'], Host(['Collar_Fur', 'Collar_Lapels']).sample(CO['Collar_Fur_Locks']))
    WT['Coat_Bib'] = coat.sample(CO['Coat_Bib'])
    WT['Pilot_Head'] = neck_weights(CO['Pilot_Head']); WT['Pilot_Eyes'] = one(len(CO['Pilot_Eyes']), 'Head')
    # --- cinturón y bolsas: cadera; las que cuelgan del faldón, con él
    for k in ('Belt', 'Belt_Iron', 'Gauge_Face', 'Gauge_Glass', 'Gauge_Needle'): WT[k] = one(len(CO[k]), 'Hips')
    skirts = Host(skirts_); l = islands(O['Pouches']); W = one(len(l), 'Hips')
    for i in range(l.max() + 1):
        m = l == i
        c = CO['Pouches'][m].mean(0); L = 'Left' if c[0] > 0 else 'Right'
        if CO['Pouches'][m][:, 2].max() < 0.99: W[m] = norm(only(skirts.sample(CO['Pouches'][m]), [L + 'SkirtFront1', L + 'SkirtFront2']).mean(0, keepdims=True))
        elif abs(c[0]) > 0.17 and c[1] < 0: W[m] = 0; W[m, IX[L + 'Pouch']] = 1
    WT['Pouches'] = W
    # --- armadura: cada pieza, un hueso
    for s, L in SIDES:
        for k in ('Armour_' + L[0], 'Armour_Faceted_' + L[0], 'Glove_Plates_' + L[0]):
            l = islands(O[k]); W = np.zeros((len(l), len(BONES)))
            for i in range(l.max() + 1):
                m = l == i; c = (CO[k][m].min(0) + CO[k][m].max(0)) / 2
                if k.startswith('Glove'): b = nearest_bone(c, [L + 'Hand'] + [L + f + q for f in FINGER for q in PH])
                elif c[2] > 1.24: b = L + 'UpperArm'
                elif c[2] > 0.85: b = L + 'LowerArm'
                elif c[2] > 0.5: b = L + ('UpperLeg' if abs(c[0]) > 0.2 else 'KneePlate')      # la rodillera; sus discos laterales, en el eje, van con el muslo
                elif c[2] > 0.2: b = L + 'LowerLeg'
                else: b = L + 'Toes'
                W[m, IX[b]] = 1
                if arg('--islands'): common.info('%-18s %3d v%5d %s → %s' % (k, i, m.sum(), np.round(c, 3), b))
            WT[k] = W
    # --- lo que va encima de otra cosa
    base = list(iters) + ['Coat_Bib'] + skirts_; g1 = Host(base)
    for k in ('Straps', 'Glove_Cuffs', 'Boot_Laces', 'Boot_Lacing_Strips', 'Boot_Soles', 'Boot_Welts', 'Elbow_Patches', 'Seam_Welts', 'Coat_Stitches'): WT[k] = g1.sample(CO[k])
    # correas y costuras: cada una toma los pesos de la zona que tiene pegada (en la axila y la entrepierna, lo más cercano engaña)
    aw = sum(WT['Coat'][:, IX[L + b]] for _, L in SIDES for b in ('UpperArm', 'LowerArm', 'Hand')); x = {k: CO[k][:, 0] for k in ('Coat', 'Trousers', 'Boots', 'Gloves')}
    leg = lambda k, L: sum(WT[k][:, IX[L + b]] for b in ('UpperLeg', 'LowerLeg', 'Foot', 'Toes'))
    zones = [Host(['Coat'], lambda k: (aw < 0.75) & (np.abs(x[k]) < 0.24))] + [h for s, L in SIDES for h in
             (Host(['Coat', 'Gloves'], lambda k: (x[k] * s > 0) & ((k == 'Gloves') | (sleeve if k == 'Coat' else True))), Host(['Trousers', 'Boots'], lambda k: leg(k, L) > leg(k, 'Right' if s > 0 else 'Left')))]
    for k in ('Straps', 'Seam_Welts'):
        l = islands(O[k])
        for i in range(l.max() + 1):
            m = np.where(l == i)[0]; q = CO[k][m[:: max(1, len(m) // 40)]]
            h = min(zones, key=lambda h: np.mean([h.bvh.find_nearest(p)[3] for p in q])); WT[k][m] = h.sample(CO[k][m])
    WT['Arm_Hoses'] = smooth(O['Arm_Hoses'], body.sample(CO['Arm_Hoses']), 60)
    WT['Pouch_Flaps'] = per_island(O['Pouch_Flaps'], Host(['Pouches']).sample(CO['Pouch_Flaps']))
    for k in ('Wrist_Gauge', 'Wrist_Gauge_Face', 'Wrist_Gauge_Glass', 'Wrist_Gauge_Needle', 'Wrist_Gauge_Ticks'):
        W = np.zeros((len(CO[k]), len(BONES))); W[CO[k][:, 0] > 0, IX['LeftLowerArm']] = 1; W[CO[k][:, 0] <= 0, IX['RightLowerArm']] = 1; WT[k] = W
    arm = ['Armour_L', 'Armour_R', 'Armour_Faceted_L', 'Armour_Faceted_R', 'Glove_Plates_L', 'Glove_Plates_R']
    g2 = Host(base + arm + ['Belt', 'Pouches', 'Pouch_Flaps', 'Straps', 'Glove_Cuffs', 'Elbow_Patches', 'Arm_Hoses'])
    WT['Armour_Trims'] = per_island(O['Armour_Trims'], Host(arm).sample(CO['Armour_Trims']))
    for k in ('Armour_Rivets', 'Arm_Hose_Fittings', 'Buckles', 'Coat_Buttons', 'Glove_Studs', 'Stitches'): WT[k] = per_island(O[k], g2.sample(CO[k]))
    WT['Belt_Brass'] = per_island(O['Belt_Brass'], Host(['Belt', 'Pouches', 'Pouch_Flaps']).sample(CO['Belt_Brass']))
    miss = [k for k in O if k not in WT]
    if miss: raise SystemExit('sin pesos: %s' % miss)

def apply_weights(rig):
    n4 = 0
    for k, W in WT.items():
        ob = bpy.data.objects[k]                                                              # cuatro huesos por vértice: se resta el quinto, para que el recorte no marque un pliegue
        W = norm((W - np.sort(W, axis=1)[:, -5][:, None]).clip(0)); W[W < 0.004] = 0; W = norm(W); n4 = max(n4, (W > 0).sum(1).max()); WT[k] = W
        ob.vertex_groups.clear()
        for b in range(len(BONES)):
            i = np.where(W[:, b] > 0)[0]
            if not len(i): continue
            g = ob.vertex_groups.new(name=BONES[b]); q = np.round(W[i, b], 3)
            for w in np.unique(q): g.add(i[q == w].tolist(), float(w), 'REPLACE')
        for m in [m for m in ob.modifiers if m.type == 'ARMATURE']: ob.modifiers.remove(m)
        m = ob.modifiers.new('Armature', 'ARMATURE'); m.object = rig; ob.parent = rig; ob.matrix_parent_inverse = Matrix()
    common.info('%d mallas pesadas, %d huesos, %d influencias como mucho' % (len(WT), len(BONES), n4))
