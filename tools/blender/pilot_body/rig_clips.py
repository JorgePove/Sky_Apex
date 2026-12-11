"""Clips del rig del piloto: idle, walk, run y ride (montado). Todos en el sitio, en bucle y a 30 fps.
Los pies se calculan desde el suelo (talón, planta y punta como pivotes), así que no resbalan a la velocidad de SPEED."""
import bpy, os
import numpy as np
from math import sin, cos, pi, radians as rad
from mathutils import Vector as V, Matrix
import common, rig_body as R, rig_poses as P
from rig_body import REST, SIDES, OUT

FPS = 30
GAIT = {  # n: fotogramas del ciclo; speed: m/s; duty: parte del ciclo con el pie en el suelo; front: cuánto por delante de la cadera cae el tobillo
    'walk': dict(n=32, speed=1.40, duty=0.62, front=0.36, hip=-0.052, bob=0.016, bob_at=0.30, sway=0.020, lean=3, yaw=5, roll=3, foot_x=0.105, toe_out=9, land=16, off=-48, rollup=0.40,
                 arm=(4, 20), elbow=(18, 9), curl=0.35, side=-11),
    'run': dict(n=21, speed=3.40, duty=0.36, front=0.30, hip=-0.075, bob=-0.034, bob_at=0.17, sway=0.010, lean=17, yaw=8, roll=3, foot_x=0.080, toe_out=6, land=6, off=-55, rollup=0.16,
                arm=(0, 36), elbow=(82, 12), curl=0.85, side=-7)}
SPEED = {k: g['speed'] for k, g in GAIT.items()}
def lerp(a, b, t): return a + (b - a) * t
def ss(a, b, x): t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)

def hermite(keys, t):
    """Curva suave por (t, valor) con pendientes finitas; fuera de los extremos, constante."""
    T = [k[0] for k in keys]; Y = [np.array(k[1], float) for k in keys]; i = max(0, min(len(T) - 2, int(np.searchsorted(T, t) - 1)))
    def m(j):
        if j == 0: return (Y[1] - Y[0]) / (T[1] - T[0])
        if j == len(T) - 1: return (Y[-1] - Y[-2]) / (T[-1] - T[-2])
        return (Y[j + 1] - Y[j - 1]) / (T[j + 1] - T[j - 1])
    h = T[i + 1] - T[i]; u = min(1, max(0, (t - T[i]) / h))
    return (2 * u ** 3 - 3 * u * u + 1) * Y[i] + (u ** 3 - 2 * u * u + u) * h * m(i) + (3 * u * u - 2 * u ** 3) * Y[i + 1] + (u ** 3 - u * u) * h * m(i + 1)

def foot_frame(s, L, out):
    """Giro que pone el pie recto hacia delante, con la punta out grados hacia fuera."""
    r = REST[L + 'Foot']; a = V((r[2].x - r[1].x, r[2].y - r[1].y, 0)).normalized(); b = V((s * sin(rad(out)), -cos(rad(out)), 0)); return a.rotation_difference(b).to_matrix(), b
def contact(s, L, pitch, G):
    """Tobillo respecto al punto del suelo bajo el pie plano (pitch + = punta arriba, gira en el talón; − = talón arriba, gira en la bola del pie)."""
    Y, d = foot_frame(s, L, G['toe_out']); ank = REST[L + 'Foot'][1]; ball = REST[L + 'Toes'][1]; lat = V((0, 0, 1)).cross(d)
    piv = V((0, 0, 0)) + d * -0.075 if pitch > 0 else d * (V((ball.x - ank.x, ball.y - ank.y, 0)).length) + V((0, 0, ball.z))     # la bola del pie gira en la articulación: la punta no se mueve
    Q = Matrix.Rotation(rad(-pitch), 3, lat); rel = V((0, 0, ank.z)) - piv
    return piv + Q @ rel, Q @ Y, Y
def stance(s, L, ph, G):
    d = G['duty']; travel = G['speed'] * G['n'] / FPS * d; f = G['front'] - travel * ph / d
    pit = G['land'] * (1 - ss(0, 0.09, ph)) if ph < G['rollup'] else G['off'] * ((ph - G['rollup']) / (d - G['rollup'])) ** 1.6
    a, Dg, Y = contact(s, L, pit, G); return V((s * G['foot_x'], -f, 0)) + a, pit
def foot(s, L, ph, G, kind):
    """Tobillo y giro del pie en la fase ph (0 = apoya el talón)."""
    d = G['duty']
    if ph <= d: p, pit = stance(s, L, ph, G); toe = max(0, -pit)
    else:
        a, pa = stance(s, L, d, G); a0, _ = stance(s, L, d - 0.02, G); b, pb = stance(s, L, 0, G); b1, _ = stance(s, L, 0.02, G); x = b.x
        if kind == 'walk': mid = [(0.73, (x, 0.20, 0.200), -52), (0.84, (x, -0.12, 0.155), -18), (0.94, (x, -0.345, 0.150), 14)]
        else: mid = [(0.47, (x, 0.600, 0.400), -88), (0.58, (x, 0.360, 0.480), -84), (0.70, (x, -0.030, 0.360), -48), (0.82, (x, -0.300, 0.250), -12), (0.92, (x, -0.370, 0.170), 8)]
        ks = [(d - 0.02, a0), (d, a)] + [(t, q) for t, q, _ in mid] + [(1.0, b), (1.02, b1)]; p = V(hermite(ks, ph))
        pit = float(hermite([(d - 0.02, stance(s, L, d - 0.02, G)[1]), (d, pa)] + [(t, q) for t, _, q in mid] + [(1.0, pb), (1.02, pb)], ph)); toe = max(0, -pa) * (1 - ss(d, d + 0.14, ph))
    Y, dr = foot_frame(s, L, G['toe_out']); lat = V((0, 0, 1)).cross(dr); return p, Matrix.Rotation(rad(-pit), 3, lat) @ Y, toe, lat

MISS = []
def gait(kind, t):
    """Postura del ciclo en t (0–1); el pie izquierdo apoya en t = 0."""
    G = GAIT[kind]; w = 2 * pi * t; c = cos(w)
    q = P.Pose((G['sway'] * cos(w - 2 * pi * G['bob_at']), 0, G['hip'] + G['bob'] * cos(2 * w - 4 * pi * G['bob_at'])))
    q.rot('Hips', (0, 1, 0), -G['roll'] * cos(w - 2 * pi * G['bob_at'])).rot('Hips', (1, 0, 0), G['lean'] * 0.35).rot('Hips', (0, 0, 1), -G['yaw'] * c)
    for b, k in (('Spine', 0.3), ('Chest', 0.4), ('UpperChest', 0.3)):
        q.rot(b, (0, 1, 0), G['roll'] * k * cos(w - 2 * pi * G['bob_at'])).rot(b, (1, 0, 0), G['lean'] * 0.65 * k).rot(b, (0, 0, 1), G['yaw'] * 2.1 * k * c)
    q.rot('Neck', (1, 0, 0), -G['lean'] * 0.4).rot('Neck', (0, 0, 1), -G['yaw'] * 0.5 * c).rot('Head', (1, 0, 0), -G['lean'] * 0.3).rot('Head', (0, 0, 1), -G['yaw'] * 0.6 * c); q.solve()
    for s, L in SIDES:
        ph = (t + (0 if s > 0 else 0.5)) % 1.0; p, D, toe, lat = foot(s, L, ph, G, kind); a = q.pos[L + 'UpperLeg']
        l = sum((REST[L + b][2] - REST[L + b][1]).length for b in ('UpperLeg', 'LowerLeg')); MISS.append(max(0, (p - a).length - l))
        q.ik(L + 'UpperLeg', L + 'LowerLeg', p, (s * 0.10, -1, 0.05)); q.set_global(L + 'Foot', D)
        q.set_global(L + 'Toes', Matrix.Rotation(rad(-toe), 3, lat) @ D if toe else D)
        f = -cos(2 * pi * (ph - 0.02)); P.swing_arm(q, s, L, G['arm'][0] + G['arm'][1] * f, G['side'], G['elbow'][0] + G['elbow'][1] * f); P.curl(q, L, G['curl'], G['curl'])
        q.rot(L + 'Shoulder', (0, 0, 1), -s * 4 * f)
    return P.follow(q)

def idle(t):
    w = 2 * pi * t; b = sin(w); q = P.Pose((0.006 * sin(w), 0, -0.006 + 0.002 * b))
    q.rot('Spine', (1, 0, 0), 0.5 * b).rot('Chest', (1, 0, 0), -1.0 * b).rot('UpperChest', (1, 0, 0), -0.6 * b).rot('Head', (1, 0, 0), 1.0 * b).rot('Head', (0, 0, 1), 1.5 * sin(w)); q.solve()
    for s, L in SIDES:
        Y, d = foot_frame(s, L, 18); q.ik(L + 'UpperLeg', L + 'LowerLeg', (s * 0.145, 0.03, REST[L + 'Foot'][1].z), (s * 0.25, -1, 0)); q.set_global(L + 'Foot', Y)
        P.swing_arm(q, s, L, 2 + 0.8 * b, -8 + 0.6 * b, 14); P.curl(q, L, 0.32, 0.3); q.rot(L + 'Shoulder', (0, 1, 0), -s * 0.8 * b)
    return P.follow(q)

def ride(t):
    w = 2 * pi * t; q = P.sit_pose(16 + 0.9 * sin(w)); q.rot('Head', (0, 0, 1), 2 * sin(w)); q.solve()
    for s, L in SIDES:                                                                       # los bajos del abrigo, con el aire
        for c, k in (('Side', 1.0), ('Back', 1.4), ('Front', 0.4)):
            q.rot('%sSkirt%s2' % (L, c), (1, 0, 0), k * (3 + 3 * sin(3 * w + s))).rot('%sSkirt%s3' % (L, c), (1, 0, 0), k * (4 + 5 * sin(3 * w + s - 1.1)))
    return q.solve()

LOOKS = ((0, (0, 0)), (0.05, (0, 0)), (0.17, (1, 8)), (0.30, (1, 8)), (0.46, (-1, 8)), (0.59, (-1, 8)), (0.70, (0, 30)), (0.78, (0, 30)), (0.89, (0, -25)), (0.94, (0, -25)), (1, (0, 0)))
def looking(base, t, twist):
    """El clip base, mirando a un lado, al otro, arriba y abajo."""
    i = next(k for k in range(len(LOOKS) - 1) if t <= LOOKS[k + 1][0]); (a, p), (b, q) = LOOKS[i], LOOKS[i + 1]; u = ss(a, b, t); y, x = (lerp(p[k], q[k], u) for k in (0, 1))
    return P.look(base((t * 2) % 1.0), y * P.LOOK['yaw'], x, y * twist)

CLIPS = {'idle': (90, idle), 'walk': (GAIT['walk']['n'], lambda t: gait('walk', t)), 'run': (GAIT['run']['n'], lambda t: gait('run', t)), 'ride': (90, ride),
         'idle_look': (180, lambda t: looking(idle, t, 14)), 'ride_look': (180, lambda t: looking(ride, t, 0))}
def make(rig):
    """Una acción por clip, guardada en su pista de la NLA (así la exporta el FBX)."""
    ad = rig.animation_data_create(); bpy.context.scene.render.fps = FPS
    for name, (n, f) in CLIPS.items():
        act = bpy.data.actions.new(name); act.use_fake_user = True; ad.action = act; MISS.clear()
        for i in range(n + 1): f((i % n) / n).apply(rig, at=i)                                # el último fotograma repite el primero: bucle exacto
        act.use_frame_range = True; act.frame_start, act.frame_end = 0, n; act.use_cyclic = True
        ad.action = None; tr = ad.nla_tracks.new(); tr.name = name; tr.strips.new(name, 0, act).extrapolation = 'NOTHING'; tr.mute = True
        common.info('clip %-5s %3d fotogramas%s' % (name, n, '' if not MISS else ', %.1f m/s, pierna corta como mucho %.1f cm' % (SPEED[name], max(MISS) * 100)))
    P.Pose().apply(rig)

def play(rig, name): ad = rig.animation_data; ad.action = bpy.data.actions[name]; ad.action_slot = ad.action.slots[0]

def slide(rig):
    """Cuánto resbala cada pie: el punto de apoyo frente al suelo que se mueve."""
    sc = bpy.context.scene
    for name, G in GAIT.items():
        play(rig, name); n = G['n']; v = G['speed'] / FPS; worst = []
        for s, L in SIDES:
            prev = None
            for i in range(n + 1):
                sc.frame_set(i); ph = (i / n + (0 if s > 0 else 0.5)) % 1; b = rig.pose.bones[L + 'Toes'].head.copy()
                if 0.09 < ph < G['duty']:
                    if prev is not None: worst.append(((b - prev) - V((0, v, 0))).length)
                    prev = b
                else: prev = None
        common.info('%s: el pie resbala como mucho %.1f mm por fotograma' % (name, max(worst) * 1000))

# ----------------------------------------------------------------------------------------------- vídeos de revisión
def helmet(rig):
    """Casco horneado (pilot_helmet_baked.blend), colgado de su hueso."""
    f = os.path.join(common.PROYECTOS, 'pilot_helmet_baked.blend')
    if not os.path.exists(f): return []
    with bpy.data.libraries.load(f) as (a, b): b.collections = ['Pilot_Helmet']
    col = b.collections[0]; bpy.context.scene.collection.children.link(col); obs = list(col.all_objects); root = next(o for o in obs if o.name.startswith('Pilot_Helmet') and o.type == 'EMPTY')
    root.parent = rig; root.parent_type = 'BONE'; root.parent_bone = 'Helmet'
    b = rig.data.bones['Helmet']; root.matrix_parent_inverse = Matrix(); root.matrix_basis = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted() @ Matrix.Translation(REST['Helmet'][1])
    bpy.context.view_layer.update(); return obs                                              # respecto al hueso en reposo: con matrix_world dependía de la postura del momento y el casco quedaba atrás

def stripes(name):
    """Distancia entre rayas: cabe un número justo en cada vuelta, para que el vídeo también haga bucle."""
    if name not in GAIT: return 0.5
    d = SPEED[name] * GAIT[name]['n'] / FPS; return d / round(d / 0.5)
def floor(name):
    """Suelo rayado cada 25 cm que pasa a la velocidad del paso."""
    me = bpy.data.meshes.new('Prop_Floor'); vs, fs = [], []; p = stripes(name)
    for i in range(-12, 13):
        y = i * p; k = len(vs); vs += [(-1.2, y, 0), (1.2, y, 0), (1.2, y + p / 2, 0), (-1.2, y + p / 2, 0)]; fs.append((k, k + 1, k + 2, k + 3))
    me.from_pydata(vs, [], fs); o = bpy.data.objects.new('Prop_Floor', me); m = bpy.data.materials.new('Prop_Floor'); m.diffuse_color = (0.22, 0.23, 0.25, 1); me.materials.append(m)
    bpy.context.scene.collection.objects.link(o); return o

def video(rig, name, view, loops, tag='', res=(720, 900)):
    sc = bpy.context.scene; P.stage(); sc.display.render_aa = '5'; sc.display.shading.show_cavity = False; loc, target = P.VIEWS[view]; cam = common.camara('cam_rig'); cam.data.lens = 50
    cam.location = V(loc); cam.rotation_euler = (V(target) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); play(rig, name); n = CLIPS[name][0]
    fl = floor(name) if not name.startswith('ride') else None; pr = P.props() if name.startswith('ride') else []; d = common.carpeta(OUT, 'video'); fr = []
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.image_settings.file_format = 'PNG'
    step = 2 if n > 60 else 1                                                                # los clips lentos, a 15 fps
    for i in range(0, n, step):
        sc.frame_set(i % n)
        if fl: fl.location.y = (i * SPEED.get(name, 0) / FPS) % stripes(name)
        p = os.path.join(d, '%s_%s%s_%03d.png' % (name, view, tag, i)); sc.render.filepath = p; bpy.ops.render.render(write_still=True); fr += [p] * step
    for o in pr + ([fl] if fl else []): bpy.data.objects.remove(o)
    return fr * loops

def movie(fr, out):
    """Une los fotogramas en un MP4 con el editor de vídeo de Blender."""
    sc = bpy.data.scenes.new('mp4'); im = bpy.data.images.load(fr[0]); w, h = im.size; bpy.data.images.remove(im); se = sc.sequence_editor_create()
    st = se.strips.new_image('f', fr[0], 1, 1)
    for f in fr[1:]: st.elements.append(os.path.basename(f))
    sc.frame_start, sc.frame_end = 1, len(fr); sc.render.fps = FPS; sc.render.resolution_x, sc.render.resolution_y = w, h; sc.view_settings.view_transform = 'Standard'
    im = sc.render.image_settings; im.media_type = 'VIDEO'; im.file_format = 'FFMPEG'; ff = sc.render.ffmpeg; ff.format = 'MPEG4'; ff.codec = 'H264'; ff.constant_rate_factor = 'HIGH'
    sc.render.filepath = out; bpy.ops.render.render(animation=True, scene=sc.name); bpy.data.scenes.remove(sc); common.ok('vídeo: ' + out)

def strip(rig, name, view, k=6, res=(420, 620)):
    """Hoja con k momentos del clip, para revisarlo de un vistazo."""
    sc = bpy.context.scene; P.stage(); play(rig, name); n = CLIPS[name][0]; fl = floor(name) if not name.startswith('ride') else None; pr = P.props() if name.startswith('ride') else []; ps = []
    for i in range(k):
        f = int(round(i * n / k)); sc.frame_set(f)
        if fl: fl.location.y = (f * SPEED.get(name, 0) / FPS) % stripes(name)
        ps.append(P.shoot('%s_%d' % (name, i), view, res))
    for o in pr + ([fl] if fl else []): bpy.data.objects.remove(o)
    return ps
