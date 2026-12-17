"""Silla de montar, paso 2: el piloto en postura de carreras sobre el concept de Gemini (17-dic-2026), sin modelar la silla.
Lo usa fit_test.py. Aquí están las cotas leídas en el concept, un volumen provisional de la silla y la postura.

Ejes de la silla: origen en el asiento, bajo la cadera; X a su izquierda, Y hacia atrás (el morro, en -Y), Z arriba, metros.
Escala del concept: 1 px de la vista de perfil ampliada x4 = S metros. Con S = 0,001 las cotas son las de una moto de carreras."""
import bpy, os, sys
import numpy as np
from math import radians as rad, pi
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(HERE); sys.path[:0] = [TOOLS, os.path.join(TOOLS, 'pilot_body')]
import common as C, rig_body as R, rig_poses as P, steam_kit as K

S = 0.001
HIP_PX, SEAT_PX, MID_PX = 1230, 462, 743                                                   # perfil: x de la cadera e y del asiento; superior: eje de la silla
def side(x, y, lat=0.0): return V((lat * S, (x - HIP_PX) * S, (SEAT_PX - y) * S))
# cotas del concept (px de los recortes x4)
GRIP_IN, GRIP_OUT = side(352, 338, 190), side(450, 424, 372)                               # puño izquierdo, por dentro y por fuera
TREAD = side(1330, 862, 325)                                                               # pisa del estribo izquierdo (centro)
TOP = ((552, 372), (575, 348), (620, 342), (700, 352), (780, 385), (860, 438), (990, 458), (1100, 468), (1200, 466), (1290, 448), (1360, 405), (1405, 360), (1440, 343), (1480, 352))
LOW = ((552, 385), (575, 415), (620, 445), (700, 520), (780, 600), (860, 625), (990, 590), (1100, 525), (1200, 522), (1290, 515), (1360, 503), (1405, 478), (1440, 430), (1480, 365))
HALF = ((552, 55), (600, 92), (700, 98), (800, 92), (900, 78), (1000, 76), (1100, 95), (1200, 112), (1300, 128), (1400, 142), (1450, 130), (1480, 90))
BASE_W = ((375, 25), (410, 100), (450, 155), (600, 232), (700, 215), (800, 190), (900, 184), (1050, 215), (1250, 262), (1400, 262), (1500, 222), (1580, 130), (1625, 30))
BASE_C = ((375, 535), (600, 600), (850, 655), (1100, 688), (1400, 708), (1625, 726))        # la cresta de la base
BASE_E = ((375, 545), (450, 660), (520, 735), (700, 768), (860, 785), (1020, 822), (1200, 890), (1370, 900), (1500, 830), (1625, 735))      # su borde


def mat(name, col, metal=0.0, rough=0.6):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; m.diffuse_color = (*col, 1); b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    return m


def saddle(parent, bar=(0, 0), back=None):
    """Volumen provisional de la silla: asiento, manillar, estribos, base y bastidor, calcados del concept. bar: cuánto se adelanta y se sube el manillar (m).
    back(x, y): altura de la espalda del dragón en ejes de la silla; con ella la base se apoya en la espalda en vez de seguir el arco del concept."""
    col = bpy.data.collections.new('Saddle_Proxy'); bpy.context.scene.collection.children.link(col); out = []
    leather, dark, brass, steel = mat('Proxy_Leather', (0.085, 0.026, 0.016), 0, 0.75), mat('Proxy_Leather_Dark', (0.055, 0.016, 0.011), 0, 0.85), mat('Proxy_Brass', (0.30, 0.17, 0.055), 1, 0.38), mat('Proxy_Steel', (0.06, 0.065, 0.075), 1, 0.4)
    def add(name, vs, fs, m, smooth=True):
        me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in vs], [], fs); me.materials.append(m); me.update()
        if smooth: me.shade_smooth()
        o = bpy.data.objects.new(name, me); col.objects.link(o); o.parent = parent; out.append(o); return o
    def tube(name, pts, r, m, n=16):
        vs, fs = K.sweep_geom([V(p) for p in pts], K.transport_ups([V(p) for p in pts], V((0, 0, 1)) if abs((V(pts[-1]) - V(pts[0])).normalized().z) < 0.9 else V((0, 1, 0))), K.prof_circle(r, n))[:2]
        return add(name, vs, fs, m)
    at = lambda T, x: float(np.interp(x, [p[0] for p in T], [p[1] for p in T]))
    # asiento: secciones redondeadas entre el perfil de arriba y el de abajo
    xs = np.linspace(553, 1479, 64); n = 28; vs, fs = [], []
    for x in xs:
        zt, zb, w = at(TOP, x), at(LOW, x), at(HALF, x); zm, h = (zt + zb) / 2, abs(zb - zt) / 2
        for k in range(n):
            a = 2 * pi * k / n; c, s = np.cos(a), np.sin(a); e = 0.62                        # superelipse: cantos redondos y lados rectos
            vs.append(side(x, zm - h * np.sign(s) * abs(s) ** e, w * np.sign(c) * abs(c) ** e))
    for i in range(len(xs) - 1):
        for k in range(n): q = (k + 1) % n; fs.append((i * n + k, i * n + q, (i + 1) * n + q, (i + 1) * n + k))
    fs += [tuple(range(n))[::-1], tuple((len(xs) - 1) * n + k for k in range(n))]
    add('Proxy_Seat', vs, fs, leather)
    # base: hoja curvada sobre la espalda
    xs = np.linspace(376, 1624, 70); m = 24; vs, fs = [], []; t = 14
    for top in (0, 1):
        for x in xs:
            zc, ze, w = at(BASE_C, x), at(BASE_E, x), at(BASE_W, x)
            for k in range(m + 1):
                u = 2 * k / m - 1; v = side(x, zc + (ze - zc) * abs(u) ** 2.2 + (t if top else 0), w * u * (0.93 if top else 1))
                if back: v.z = back(v.x, v.y) + (0.012 if top else 0.030)
                vs.append(v)
    N = len(xs) * (m + 1)
    for i in range(len(xs) - 1):
        for k in range(m):
            a = i * (m + 1) + k; q = (a, a + 1, a + m + 2, a + m + 1); fs += [q, tuple(N + j for j in q[::-1])]
    for k in (0, m):
        for i in range(len(xs) - 1): a = i * (m + 1) + k; b = a + m + 1; fs.append((a, b, N + b, N + a) if k == 0 else (b, a, N + a, N + b))
    add('Proxy_Base', vs, fs, dark)
    # manillar
    B = V((0, -bar[0], bar[1])); clamp = side(340, 308) + B
    tube('Proxy_Stem', [side(560, 392), side(450, 352) + B * 0.5, clamp], 0.016, steel)
    for s in (1, -1):
        f = lambda p: V((p.x * s, p.y, p.z)); gi, go = f(GRIP_IN + B), f(GRIP_OUT + B); d = (go - gi).normalized()
        tube('Proxy_Bar', K.catmull([clamp, f(side(322, 306, 60) + B), f(side(322, 312, 135) + B), gi, gi + d * 0.02], 8), 0.0125, steel)
        tube('Proxy_Grip', [gi, go], 0.0175, leather); tube('Proxy_Grip_Cap', [go - d * 0.004, go + d * 0.026], 0.021, brass); tube('Proxy_Grip_Ring', [gi - d * 0.03, gi], 0.022, brass)
        tube('Proxy_Brace', [f(side(1130, 590, 105)), f(side(1215, 655, 200)), f(side(1318, 702, 318))], 0.011, brass)
        # estribo: la pisa a lo ancho y el aro mirando al frente, para que entre la bota
        c = f(TREAD); w = 0.068; arc = [c + V((w * np.cos(a), 0, 0.012 + 0.150 * np.sin(a) ** 0.8)) for a in np.linspace(0, pi, 17)]
        tube('Proxy_Stirrup', arc, 0.007, brass); tube('Proxy_Tread', [c - V((w, 0, 0)), c + V((w, 0, 0))], 0.011, steel)
        tube('Proxy_Arm_F', [f(side(545, 385, 92)), f(side(700, 480, 128)), f(side(790, 600, 150)), f(side(826, 705, 168))], 0.012, brass)
        tube('Proxy_Arm_M', [f(side(1060, 545, 100)), f(side(905, 692, 165))], 0.011, steel); tube('Proxy_Arm_R', [f(side(1112, 575, 100)), f(side(1155, 750, 190))], 0.011, steel)
        tube('Proxy_Link', [f(side(905, 692, 168)), f(side(1155, 750, 192))], 0.012, brass)
    tube('Proxy_Gauge', [clamp + V((0, 0.010, -0.022)), clamp + V((0, -0.006, 0.026))], 0.036, brass, 28); tube('Proxy_Gauge_Glass', [clamp + V((0, -0.006, 0.026)), clamp + V((0, -0.0075, 0.030))], 0.029, mat('Proxy_Dial', (0.55, 0.47, 0.33), 0, 0.2), 28)
    tube('Proxy_Spring', [side(1215, 575), side(1370, 690)], 0.030, brass)
    return col, out


def rest_from(rig):
    """Tabla REST de rig_body a partir del esqueleto ya montado (hueso -> padre, cabeza, cola, eje X, conectado)."""
    R.REST.clear()
    def go(b): R.REST[b.name] = (b.parent.name if b.parent else None, b.head_local.copy(), b.tail_local.copy(), b.matrix_local.to_3x3().col[0].copy(), b.use_connect); [go(c) for c in b.children]
    for b in rig.data.bones:
        if b.parent is None: go(b)
    P.setup()


RACE = dict(hip_up=0.125, hip_back=-0.035, pelvis=38, spine=(9, 7, 3), look=-11, neck_up=44, shoulder=12, heel=34, toe_out=9, knee_out=0.02, elbow=(0.85, 0.50, -0.35), tail=(46, 12, 4), skirt=(10, 15, 12), bar=(0, 0))


def race_pose(o=RACE, scale=1.0):
    """Postura de piloto de carreras en ejes de la silla. Devuelve la postura y dónde va el origen del rig. scale: tamaño del piloto respecto a la silla."""
    H = V((0, o['hip_back'], o['hip_up'])) / 1.0; hips = R.REST['Hips'][1]; origin = H - hips * scale
    rig = lambda p: (V(p) - origin) / scale                                                   # de la silla al rig
    X = (1, 0, 0); p = P.Pose(); p.rot('Hips', X, o['pelvis'])
    for b, a in zip(('Spine', 'Chest', 'UpperChest'), o['spine']): p.rot(b, X, a)
    for s, L in R.SIDES: p.rot(L + 'Shoulder', (0, 0, 1), -s * o['shoulder'])
    p.solve(); rep = {}; GI, GO = (g + V((0, -o['bar'][0], o['bar'][1])) for g in (GRIP_IN, GRIP_OUT))
    for s, L in R.SIDES:
        m = lambda q: V((q.x * s, q.y, q.z))
        # pie: la bola sobre la pisa, talón arriba
        r, tb = R.REST[L + 'Foot'], R.REST[L + 'Toes']; flat = V((r[2].x - r[1].x, r[2].y - r[1].y, 0)); out = V((s * np.sin(rad(o['toe_out'])), -np.cos(rad(o['toe_out'])), 0))
        D = Matrix.Rotation(rad(o['heel']), 3, 'X') @ flat.rotation_difference(out).to_matrix()
        sole = V((r[2].x, r[2].y, 0)); ball = rig(m(TREAD) + V((0, 0, 0.011))); ankle = ball - D @ (sole - r[1])
        p.ik(L + 'UpperLeg', L + 'LowerLeg', ankle, (s * o['knee_out'], -1, 0.35)); p.set_global(L + 'Foot', D); p.rot(L + 'Toes', X, -o['heel'] * 0.55)
        rep[L + 'knee'] = p.pos[L + 'LowerLeg'].copy(); rep[L + 'leg'] = ((ankle - p.pos[L + 'UpperLeg']).length / ((R.REST[L + 'UpperLeg'][2] - R.REST[L + 'UpperLeg'][1]).length + (R.REST[L + 'LowerLeg'][2] - R.REST[L + 'LowerLeg'][1]).length))
        # mano: cerrada alrededor del puño, con la muñeca casi recta
        a = (m(GO) - m(GI)).normalized(); c = rig(m(GI).lerp(m(GO), 0.47)); f = V((-s * 0.05, -0.93, -0.34)); f = (f - a * f.dot(a)).normalized(); h = R.REST[L + 'Hand']
        D = P.frame(f, -a) @ P.frame(h[2] - h[1], h[3]).transposed(); e = o['elbow']
        p.ik(L + 'UpperArm', L + 'LowerArm', c - D @ P.PALM[L], (s * e[0], e[1], e[2])); p.set_global(L + 'Hand', D); P.curl(p, L)
        w = c - D @ P.PALM[L]; rep[L + 'arm'] = (w - p.pos[L + 'UpperArm']).length / ((R.REST[L + 'UpperArm'][2] - R.REST[L + 'UpperArm'][1]).length + (R.REST[L + 'LowerArm'][2] - R.REST[L + 'LowerArm'][1]).length)
    up = P.LOOK['up']; P.LOOK['up'] = o['neck_up']; P.look(p, 0, o['look']); P.LOOK['up'] = up; P.follow(p)
    if any(o['skirt']):                                                                      # el faldón de delante cae por fuera del muslo
        for s, L in R.SIDES:
            for q, a in enumerate(o['skirt']): p.solve(); n = '%sSkirtFront%d' % (L, q + 1); p.set_global(n, Matrix.Rotation(rad(s * a), 3, 'Y') @ p.D[n])
    for s, L in R.SIDES:                                                                     # los faldones de atrás, levantados por el viento sobre la cola del asiento
        for q, a in enumerate(o['tail']): p.rot('%sSkirtBack%d' % (L, q + 1), X, a); p.rot('%sSkirtSide%d' % (L, q + 1), X, a * 0.55) if q < 2 else None
    p.solve(); rep['eyes'] = origin + (p.pos['Head'] + p.D['Head'] @ (V((0, -0.13, 1.71)) - R.REST['Head'][1])) * scale
    u = (p.pos['Neck'] - p.pos['Hips']); rep['torso'] = float(np.degrees(np.arctan2(u.z, -u.y))); rep['gaze'] = float(np.degrees(np.arcsin((p.D['Head'] @ V((0, -1, 0))).z)))
    g = GI.lerp(GO, 0.47) - rep['eyes']; rep['hands_down'] = float(np.degrees(np.arctan2(-g.z, -g.y)))      # cuánto hay que mirar hacia abajo para verse las manos
    return p, origin, rep
