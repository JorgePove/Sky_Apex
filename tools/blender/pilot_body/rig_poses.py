"""Posturas y renders de prueba del rig del piloto (lo usa rig_run.py, después de rig_body.py)."""
import bpy, os
import numpy as np
from math import sin, cos, pi, radians as rad
from mathutils import Vector as V, Matrix
import common, rig_body as R
from rig_body import REST, SIDES, PH, OUT

def frame(y, x):
    """Base con Y a lo largo del hueso y X en su bisagra."""
    y = y.normalized(); x = (x - y * x.dot(y)).normalized(); return Matrix((x, y, x.cross(y))).transposed()

class Pose:
    """Postura en ejes del personaje: L[b] = giro de b respecto a su padre, en ejes del mundo en reposo;
    D[b] = giro total; pos[b] = dónde queda su cabeza."""
    def __init__(self, hips=(0, 0, 0)): self.L = {}; self.T = {}; self.hips = V(hips); self.D = {}; self.pos = {}
    def rot(self, b, axis, deg): self.L[b] = Matrix.Rotation(rad(deg), 3, V(axis)) @ self.L.get(b, Matrix.Identity(3)); return self
    def bend(self, b, deg): return self.rot(b, REST[b][3], deg)
    def solve(self):
        for b in REST:
            p, h = REST[b][0], REST[b][1]; l = self.L.get(b, Matrix.Identity(3))
            if p is None: self.D[b] = l; self.pos[b] = h + self.hips
            else: self.D[b] = self.D[p] @ l; self.pos[b] = self.pos[p] + self.D[p] @ (h - REST[p][1] + self.T.get(b, V((0, 0, 0))))
        return self
    def set_global(self, b, D): self.L[b] = self.D[REST[b][0]].transposed() @ D; self.solve()
    def ik(self, a, b, target, pole):
        """Brazo o pierna de dos huesos: la punta de b, en target; la rodilla o el codo, hacia pole."""
        self.solve(); ra, rb = REST[a], REST[b]; l1 = (ra[2] - ra[1]).length; l2 = (rb[2] - rb[1]).length; p = self.pos[a]; d = V(target) - p
        L = min(d.length, (l1 + l2) * 0.9995); d.normalize(); A = np.arccos(np.clip((l1 * l1 + L * L - l2 * l2) / (2 * l1 * L), -1, 1))
        pl = V(pole); pl = (pl - d * pl.dot(d)).normalized(); e = p + d * (l1 * cos(A)) + pl * (l1 * sin(A)); w = p + d * L
        rest_h = (ra[2] - ra[1]).cross(rb[2] - rb[1]); x = (e - p).cross(w - e)                # plano de la articulación
        if x.length < 1e-6: x = pl.cross(d)
        for q, r, u in ((a, ra, e - p), (b, rb, w - e)):
            x0 = r[3] if rest_h.dot(r[3]) > 0 else -r[3]
            self.set_global(q, frame(u, x) @ frame(r[2] - r[1], x0).transposed())
    def apply(self, rig, at=None, last={}):
        self.solve()
        for b in REST:
            B = rig.data.bones[b].matrix_local.to_3x3(); pb = rig.pose.bones[b]; pb.rotation_mode = 'QUATERNION'
            q = (B.transposed() @ self.L.get(b, Matrix.Identity(3)) @ B).to_quaternion()
            if at is not None and b in last and last[b].dot(q) < 0: q.negate()
            last[b] = q.copy(); pb.rotation_quaternion = q
            if b == 'Hips': pb.location = B.transposed() @ self.hips
            if b.endswith(MOVES): pb.location = B.transposed() @ self.T.get(b, V((0, 0, 0)))
            if at is not None:
                pb.keyframe_insert('rotation_quaternion', frame=at)
                if b == 'Hips' or b.endswith(MOVES): pb.keyframe_insert('location', frame=at)

MOVES = ('SkirtFront1', 'KneePlate')                                                         # huesos que, además de girar, se desplazan
KNEE_IN = ((0, 10, 40, 70, 130), (0, 0.002, 0.023, 0.031, 0.055))                            # grados de rodilla → metros que se hunde la rodillera (al doblarse, la rodilla se aplana)
def follow(P):
    """Lo que se mueve solo: las rodilleras giran la mitad que la rodilla y se pegan a ella, y los faldones se apartan del muslo y caen por su
    peso (en el juego lo hará un componente de Unity con las mismas cuentas)."""
    P.solve(); up, X = V((0, 0, 1)), V((1, 0, 0)); I = Matrix.Identity(3).to_quaternion()
    for s, L in SIDES:
        q = P.L.get(L + 'LowerLeg', Matrix.Identity(3)).to_quaternion(); k = REST[L + 'KneePlate']; P.L[L + 'KneePlate'] = I.slerp(q, 0.5).to_matrix()
        P.T[L + 'KneePlate'] = P.L[L + 'KneePlate'] @ (k[1] - k[2]).normalized() * float(np.interp(np.degrees(q.angle), *KNEE_IN))
        r = REST[L + 'UpperLeg']; d0 = (r[2] - r[1]).normalized(); H = P.D['Hips']; d = (H.transposed() @ P.D[L + 'UpperLeg'] @ d0).normalized()
        sw = d0.rotation_difference(d); fwd = max(0.0, d0.y - d.y); back = max(0.0, d.y - d0.y); f, b = min(1, fwd / 0.25), min(1, back / 0.15)
        pitch = np.degrees(np.arctan2(-d.y, -d.z) - np.arctan2(-d0.y, -d0.z)); out = max(0.0, np.degrees(np.arcsin(np.clip(d.x * s, -1, 1)) - np.arcsin(d0.x * s)))
        F, B = max(pitch, 0), max(-pitch, 0); low = max(0.0, min(1.0, (F - 45) / 35))          # low = 1: el muslo ya va horizontal
        g = H.transposed().to_quaternion(); g = I.slerp(g, low * 0.8 + 0.15)                   # la tela cuelga a plomo aunque se incline la cadera
        P.L[L + 'SkirtFront1'] = I.slerp(sw, 0.97 * f + 0.25 * (1 - f)).to_matrix()
        o = sin(rad(out)) * min(1, F / 60); P.T[L + 'SkirtFront1'] = V((s * 0.105 * o, 0, 0.030 * o))                  # con las piernas abiertas, el muslo se va hacia fuera
        lift = 23 * min(1, F / 70); P.rot(L + 'SkirtFront1', X, -lift)      # salva el muslo y se vence hacia fuera
        P.rot(L + 'SkirtFront2', X, lift * 1.2 + F * 0.04).rot(L + 'SkirtFront2', d0, -s * 7 * low).rot(L + 'SkirtFront3', X, F * 0.12).rot(L + 'SkirtFront3', d0, -s * 9 * low)
        P.L[L + 'Pouch'] = I.slerp(P.L[L + 'SkirtFront1'].to_quaternion(), 0.85 * min(1, F / 25)).to_matrix()
        for c, kf, kb, ko in (('Side', 0.45, 0.65, 0.9), ('Back', 0.0, 1.05, 0.4)):
            P.L['%sSkirt%s1' % (L, c)] = g.to_matrix(); P.rot('%sSkirt%s1' % (L, c), X, B * kb - F * kf * (1 - low)); P.rot('%sSkirt%s1' % (L, c), (0, 1, 0), -s * out * ko * (1 - low * 0.75))
            P.rot('%sSkirt%s2' % (L, c), X, -B * 0.12)
    return P

def curl(P, L, k=1.0, thumb=1.0):
    """Cierra la mano: k = 1, puño alrededor de una barra de 3 cm."""
    for f in ('Index', 'Middle', 'Ring', 'Little'):
        for q, a in enumerate((58, 72, 42)): P.bend(L + f + PH[q], CURL[L] * a * k)
    for q, a in enumerate((12, 30, 30)): P.bend(L + 'Thumb' + PH[q], a * thumb * CURL_T[L])
CURL = {'Left': 1, 'Right': 1}; CURL_T = {'Left': 1, 'Right': 1}; PALM = {}; BACK = {}

def setup():
    """Sentidos de cierre y centro de la palma de cada mano, sacados del esqueleto."""
    for s, L in SIDES:
        y = (REST[L + 'Hand'][2] - REST[L + 'Hand'][1]).normalized(); x = REST[L + 'Hand'][3]
        i, r = REST[L + 'MiddleProximal'][1], REST[L + 'RingProximal'][1]; pal = y.cross(x).normalized()
        if pal.x * s > 0: pal = -pal                                                          # la palma mira al cuerpo
        PALM[L] = (i + r) / 2 - REST[L + 'Hand'][1] + pal * 0.032 + y * 0.016; BACK[L] = -pal
        d = REST[L + 'MiddleProximal'][2] - REST[L + 'MiddleProximal'][1]
        CURL[L] = 1 if (Matrix.Rotation(0.5, 3, REST[L + 'MiddleProximal'][3]) @ d - d).dot(pal) > 0 else -1
        t = REST[L + 'ThumbIntermediate']; d = t[2] - t[1]; to = REST[L + 'IndexIntermediate'][1] - t[1]
        CURL_T[L] = 1 if (Matrix.Rotation(0.5, 3, t[3]) @ d - d).dot(to) > 0 else -1

def swing_arm(P, s, L, fwd, side, elbow):
    """Brazo suelto: fwd = hacia delante, side = separa del cuerpo (desde los brazos en A), elbow = dobla."""
    P.rot(L + 'UpperArm', (0, 1, 0), -s * side).rot(L + 'UpperArm', (1, 0, 0), -fwd); P.bend(L + 'LowerArm', elbow)

LOOK = dict(yaw=42, up=35, down=-8)                                                         # hasta dónde gira la cabeza respecto al pecho sin que el casco se clave en las solapas
def look(P, yaw, pitch, twist=0):
    """Mira hacia yaw (+ = su izquierda) y pitch (+ = arriba), en grados y respecto al horizonte: el cuello hace algo menos de la mitad y la cabeza
    el resto. Al girar mucho sube un poco la barbilla, para que la boquilla del casco pase por encima de la solapa. twist = lo que gira el pecho."""
    for b, k in (('Spine', 0.3), ('Chest', 0.4), ('UpperChest', 0.3)): P.rot(b, (0, 0, 1), twist * k)
    P.solve(); C = P.D['UpperChest']; lean = -np.degrees(np.arcsin((C @ V((0, -1, 0))).z)); yaw = float(np.clip(yaw, -LOOK['yaw'], LOOK['yaw']))      # con el pecho inclinado hacia delante hay más sitio debajo
    pitch = min(max(pitch + lean, float(np.interp(abs(yaw), (25, 35, 42), (LOOK['down'], 7, 17)))), LOOK['up']) - lean
    T = Matrix.Rotation(rad(yaw + twist), 3, 'Z') @ Matrix.Rotation(rad(-pitch), 3, 'X')
    P.set_global('Neck', C.to_quaternion().slerp(T.to_quaternion(), 0.45).to_matrix()); P.set_global('Head', T); return P.solve()

# ----------------------------------------------------------------------------------------------- sentado
BAR = {'y': -0.47, 'z': 1.10, 'half': 0.25}                                                # manillar provisional (la cadera, a 0,955)
STIRRUP = (0.330, -0.130, 0.470)                                                           # tobillo
def sit_pose(lean=16):
    P = Pose(); P.rot('Hips', (1, 0, 0), 3)
    for b, k in (('Spine', 0.45), ('Chest', 0.35), ('UpperChest', 0.2), ('Neck', -0.45), ('Head', -0.55)): P.rot(b, (1, 0, 0), lean * k)
    P.solve()
    for s, L in SIDES:
        P.ik(L + 'UpperLeg', L + 'LowerLeg', (s * STIRRUP[0], STIRRUP[1], STIRRUP[2]), (s * 0.35, -1, 0.5))
        r = REST[L + 'Foot']; a = V((r[2].x - r[1].x, r[2].y - r[1].y, 0)); P.set_global(L + 'Foot', a.rotation_difference(V((s * 0.30, -1, 0))).to_matrix())
        hand_on_bar(P, s, L)
    return follow(P)

def hand_on_bar(P, s, L):
    """Mano cerrada alrededor del manillar, con la palma sobre la barra y la muñeca recta."""
    r = REST[L + 'Hand']; D = frame(V((-s * 0.10, -0.95, -0.28)), V((-s, 0.08, 0))) @ frame(r[2] - r[1], r[3]).transposed()
    P.ik(L + 'UpperArm', L + 'LowerArm', V((s * BAR['half'], BAR['y'], BAR['z'])) - D @ PALM[L], (s * 0.55, 0.35, -0.75)); P.set_global(L + 'Hand', D); curl(P, L)

# ----------------------------------------------------------------------------------------------- posturas de prueba
def pose_test(name):
    P = Pose()
    if name == 'arms': swing_arm(P, 1, 'Left', 0, 60, 0); swing_arm(P, -1, 'Right', 85, 5, 60)
    elif name == 'fist':
        for s, L in SIDES: curl(P, L)
    elif name == 'stride':
        P.rot('LeftUpperLeg', (1, 0, 0), -28).rot('LeftLowerLeg', (1, 0, 0), 8).rot('RightUpperLeg', (1, 0, 0), 18).rot('RightLowerLeg', (1, 0, 0), 22)
        swing_arm(P, 1, 'Left', -22, -12, 14); swing_arm(P, -1, 'Right', 24, -12, 18)
    elif name == 'sprint':
        P.rot('LeftUpperLeg', (1, 0, 0), -68).rot('LeftLowerLeg', (1, 0, 0), 85).rot('RightUpperLeg', (1, 0, 0), 22).rot('RightLowerLeg', (1, 0, 0), 25)
        swing_arm(P, 1, 'Left', -42, -10, 80); swing_arm(P, -1, 'Right', 35, -10, 85); P.rot('Spine', (1, 0, 0), 10)
    elif name == 'sit': return sit_pose()
    elif name != 'rest': raise SystemExit('postura desconocida: ' + name)
    return follow(P)

# ----------------------------------------------------------------------------------------------- renders
def stage():
    sc = bpy.context.scene; sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'TEXTURE'; sh.show_cavity = True
    sc.display.render_aa = '8'; sc.view_settings.view_transform = 'Standard'; sc.view_settings.exposure = 1.3
    if sc.world is None: sc.world = bpy.data.worlds.new('w')
    sc.world.color = (0.14, 0.15, 0.17); bpy.data.objects['Body_Base'].hide_render = True

def props():
    """Silla, manillar y estribos provisionales, solo para ver la postura."""
    def add(op, name, col, **k):
        op(**k); o = bpy.context.active_object; o.name = name; m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.diffuse_color = (*col, 1); o.data.materials.append(m); return o
    mo = bpy.ops.mesh; out = [add(mo.primitive_cylinder_add, 'Prop_Bar', (0.25, 0.25, 0.27), radius=0.015, depth=0.74, location=(0, BAR['y'], BAR['z']), rotation=(0, pi / 2, 0)),
        add(mo.primitive_cylinder_add, 'Prop_Stem', (0.25, 0.25, 0.27), radius=0.02, depth=0.42, location=(0, BAR['y'] - 0.03, BAR['z'] - 0.21), rotation=(rad(8), 0, 0))]
    o = add(mo.primitive_uv_sphere_add, 'Prop_Saddle', (0.16, 0.09, 0.06), radius=1, location=(0, -0.02, 0.640), segments=48, ring_count=24); o.scale = (0.185, 0.42, 0.215); out.append(o)
    for s in (1, -1): out.append(add(mo.primitive_cube_add, 'Prop_Stirrup', (0.25, 0.25, 0.27), size=1, location=(s * (STIRRUP[0] + 0.045), STIRRUP[1] - 0.115, STIRRUP[2] - 0.110))); out[-1].scale = (0.13, 0.05, 0.016)
    return out

VIEWS = {'bust': ((0.85, -1.75, 1.72), (0, -0.03, 1.50)), 'front': ((0.0, -3.6, 1.05), (0, 0, 0.93)), 'side': ((3.6, 0, 1.05), (0, 0, 0.93)), 'back': ((-1.6, 3.2, 1.25), (0, 0, 0.93)), 'q34': ((1.9, -2.9, 1.45), (0, 0, 0.93)),
         'q34r': ((-1.9, -2.9, 1.45), (0, 0, 0.93)), 'hands': ((0.55, -1.15, 1.45), (0.12, -0.42, 1.08)), 'hand_l': ((1.0, -0.75, 0.95), (0.43, -0.1, 0.9)), 'knee': ((1.1, -1.5, 0.95), (0.2, -0.2, 0.62)),
         'shoulder': ((0.9, -0.95, 1.65), (0.15, -0.05, 1.35)), 'waist': ((0.5, -1.7, 1.25), (0, -0.1, 0.98)), 'fp': ((0, -0.09, 1.69), (0, -0.48, 1.03)),
         'back_c': ((0.5, 1.7, 1.45), (0, 0.05, 1.25)), 'knee_s': ((1.5, -0.35, 0.75), (0.2, -0.25, 0.65)), 'hip_s': ((1.6, -0.3, 1.15), (0.1, -0.1, 0.92)), 'seam': ((0.12, 1.0, 1.50), (0.0, 0.1, 1.36)), 'boot': ((1.0, -0.95, 0.62), (0.31, -0.20, 0.42)), 'grip': ((0.75, -0.95, 1.30), (0.27, -0.42, 1.10)), 'grip_u': ((0.45, -1.05, 0.95), (0.25, -0.45, 1.08)), 'arm_s': ((1.45, -0.5, 1.35), (0.25, -0.15, 1.25))}
def shoot(name, view, res=(640, 800)):
    sc = bpy.context.scene; loc, target = VIEWS[view]; cam = common.camara('cam_rig'); cam.data.lens = 18 if view == 'fp' else 50; cam.data.clip_start = 0.01
    cam.location = V(loc); cam.rotation_euler = (V(target) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); p = os.path.join(OUT, 'r_%s_%s.png' % (name, view))
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.filepath = p; bpy.ops.render.render(write_still=True); return p
def sheet(paths, out, cols):
    ims = []
    for p in paths:
        im = bpy.data.images.load(p); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); ims.append(a.reshape(h, w, 4)[::-1]); bpy.data.images.remove(im)
    h, w = ims[0].shape[:2]; rows = (len(ims) + cols - 1) // cols; S = np.ones((rows * h, cols * w, 4), np.float32)
    for i, a in enumerate(ims): S[(i // cols) * h:(i // cols + 1) * h, (i % cols) * w:(i % cols + 1) * w] = a
    im = bpy.data.images.new('sheet', cols * w, rows * h); im.pixels.foreach_set(S[::-1].ravel()); im.filepath_raw = out; im.file_format = 'PNG'; im.save(); common.ok('vistas: ' + out)

def test(rig, names, views, out='rig_test.png', cols=None):
    stage(); ps = []
    for n in names:
        pose_test(n).apply(rig); pr = props() if n == 'sit' else []; bpy.context.view_layer.update()
        ps += [shoot(n, v) for v in views]
        for o in pr: bpy.data.objects.remove(o)
    sheet(ps, os.path.join(OUT, out), cols or len(views)); Pose().apply(rig)
