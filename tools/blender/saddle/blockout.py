"""Silla de montar, paso 4: ¿cabe el piloto en el segundo concept de Gemini? (17-dic-2026)
  node tools/blender/run.mjs tools/blender/saddle/blockout.py -- [--draft] [--collide] [--only side,fp_adjusted…] [--save] [--out carpeta]
  Solo las hojas comparativas: -- --only none --sheets. Solo guardar la escena: -- --only none --save
Volumen provisional (no es el modelo final) calcado de las vistas de la silla sola, con esas mismas vistas proyectadas como textura.
El concept se dibujó encima de las láminas de pose_sheets.py y conserva su encuadre: cada vista son 672 x 378 px y 2,85 m de ancho, así que
sus píxeles se pasan a metros sin ajustar nada. Ejes: origen en spine_02, morro del dragón en -Y, Z arriba.
Dos variantes: «literal» (tal como está dibujada) y «adjusted»: manómetros 19 cm más adelante, para que entren en la pantalla en 1.ª persona; morro más corto
y más alto por debajo, para que libre el lomo (back_motion.py); asiento más estrecho entre los muslos, y correas que esquivan las alas.
Salen en source_assets/references/saddle/fit_test_2/ (fuera de git)."""
import bpy, os, sys
import numpy as np
from math import radians as rad, pi, sin, cos
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import race_pose as RP, fit_test as F, pose_sheets as PS
from race_pose import C, K

OUT = F.OUT = PS.OUT = C.carpeta(F.opt('--out') or os.path.join(C.RAIZ, 'source_assets', 'references', 'saddle', 'fit_test_2'))
CONCEPT = os.path.join(C.RAIZ, 'source_assets', 'references', 'saddle', 'concepts', 'saddle_concept_02_views_saddle_only.webp')
U = 2.85 / 672; CY, CZ = -0.32, 1.00                                                        # metros por píxel y centro de las vistas
DRAFT, ONLY = F.DRAFT, F.ONLY


# ------------------------------------------------------------------------------- de los recortes ampliados a metros (perfil: x3,3 desde (0, 100); planta: x3,3 desde (18, 0))
def sy(x): return CY + (x / 3.3 - 336) * U
def sz(y): return CZ - (y / 3.3 + 100 - 189) * U
def ty(x): return CY + (x / 3.3 + 18 - 336) * U
def tx(y): return (189 - y / 3.3) * U
def prof(pts): return np.array([(sy(x), sz(y)) for x, y in pts])
def at(t, y): return float(np.interp(y, t[:, 0], t[:, 1]))


CREST = prof(((250, 280), (330, 215), (430, 170), (525, 145), (625, 132), (715, 135)))       # la cresta del capó
EDGE = prof(((250, 283), (345, 293), (440, 265), (530, 250), (720, 250)))                    # su borde de abajo
FACE = prof(((65, 462), (160, 405), (215, 345), (250, 283), (345, 270), (530, 235), (740, 235), (850, 235), (960, 265), (1100, 312), (1125, 370), (1200, 430), (1640, 430)))      # morro y cubierta (bajo el asiento, escondida)
BOTTOM = prof(((65, 463), (260, 495), (510, 520), (555, 475), (640, 495), (770, 525), (1000, 570), (1150, 605), (1330, 632), (1500, 632), (1580, 540), (1640, 465)))
HALF = np.array(((-1.661, 0.004), (-1.53, 0.080), (-1.347, 0.191), (-1.155, 0.236), (-0.962, 0.215), (-0.769, 0.200), (-0.512, 0.195), (-0.40, 0.180), (-0.255, 0.150), (0.0, 0.125), (0.20, 0.115), (0.363, 0.07)))
SEAT_T = prof(((1113, 313), (1160, 318), (1230, 350), (1320, 380), (1400, 388), (1470, 365), (1530, 325), (1560, 328), (1650, 325), (1730, 300), (1790, 290), (1840, 312)))
SEAT_B = prof(((1113, 325), (1145, 420), (1200, 450), (1330, 475), (1450, 470), (1530, 455), (1700, 435), (1790, 395), (1840, 322)))
SEAT_W = np.array([(sy(x), w) for x, w in ((1113, 0.10), (1145, 0.143), (1220, 0.146), (1300, 0.128), (1400, 0.138), (1500, 0.155), (1700, 0.153), (1790, 0.125), (1840, 0.06))])
PAD = np.array(((-1.00, 0.06), (-0.90, 0.17), (-0.78, 0.236), (-0.692, 0.313), (-0.576, 0.429), (-0.448, 0.487), (-0.306, 0.493), (-0.062, 0.403), (0.131, 0.435), (0.336, 0.465), (0.516, 0.39), (0.593, 0.262), (0.67, 0.108), (0.70, 0.02)))
GAUGES = ((808, 623, 0.058), (715, 623, 0.045), (752, 547, 0.040), (752, 702, 0.040), (930, 625, 0.040), (1007, 625, 0.034), (873, 550, 0.040), (873, 703, 0.040))      # planta: centro y radio (los dos últimos, volantes)
GRIP_IN, GRIP_OUT = (p + V((0, F.SEAT_Y - F.NEW_BAR[0], F.SEAT_Z + F.NEW_BAR[1])) for p in (RP.GRIP_IN, RP.GRIP_OUT))
PEG = RP.TREAD + V((0, F.SEAT_Y, F.SEAT_Z))
CLEAR = np.array(((-1.60, 0.075), (-1.40, 0.070), (-1.20, 0.060), (-1.00, 0.055), (-0.75, 0.050), (-0.10, 0.045), (0.10, 0.04)))      # hueco entre el cuerpo y el lomo en reposo (la base mide 4 cm)
NOSE = 0.86                                                                                  # cuánto queda del largo del morro por delante de y -1,03


def textures():
    """Las cuatro vistas de la silla, con el color de sus bordes extendido hacia fuera para que el fondo gris no manche el volumen."""
    a = F.pixels(CONCEPT)[..., :3]; out = {}
    for i, n in enumerate(('side', 'top', 'front', 'rear')):
        q = a[(i // 2) * 378:(i // 2) * 378 + 378, (i % 2) * 672:(i % 2) * 672 + 672].copy(); tone = np.median(q[:20, 20:200].reshape(-1, 3), 0)
        near = (np.abs(q - tone).max(-1) < 0.075); bg = np.zeros_like(near); bg[0], bg[-1], bg[:, 0], bg[:, -1] = near[0], near[-1], near[:, 0], near[:, -1]
        for _ in range(900):                                                                 # fondo = lo gris que se toca con el marco
            g = bg.copy(); g[1:] |= bg[:-1]; g[:-1] |= bg[1:]; g[:, 1:] |= bg[:, :-1]; g[:, :-1] |= bg[:, 1:]; g &= near
            if (g == bg).all(): break
            bg = g
        for _ in range(2): g = bg.copy(); g[1:] |= bg[:-1]; g[:-1] |= bg[1:]; g[:, 1:] |= bg[:, :-1]; g[:, :-1] |= bg[:, 1:]; bg = g
        ok = ~bg; q[~ok] = 0
        for _ in range(70):
            s, c = np.zeros_like(q), np.zeros(ok.shape, np.float32)
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)): r = np.roll(ok, (dy, dx), (0, 1)); s += np.roll(q, (dy, dx), (0, 1)) * r[..., None]; c += r
            new = ~ok & (c > 0); q[new] = s[new] / c[new][:, None]; ok |= new
        q[~ok] = (0.06, 0.04, 0.03); im = bpy.data.images.new('Concept_' + n, 672, 378); im.pixels.foreach_set(np.concatenate([q, np.ones((378, 672, 1), np.float32)], 2)[::-1].astype(np.float32).ravel()); im.pack()
        m = bpy.data.materials.new('Block_' + n); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = next(x for x in N if x.type == 'BSDF_PRINCIPLED'); t = N.new('ShaderNodeTexImage'); t.image = im; t.interpolation = 'Cubic'
        g = N.new('ShaderNodeGamma'); g.inputs[1].default_value = 1.25; L.new(t.outputs[0], g.inputs[0]); L.new(g.outputs[0], b.inputs['Base Color']); b.inputs['Roughness'].default_value = 0.55; b.inputs['Specular IOR Level'].default_value = 0.18; out[n] = m      # el dibujo ya trae su luz
    return out


def uv(view, p):
    """Posición en el dibujo de un punto de la silla."""
    if view == 'front': p = V((p.x, p.y, float(np.interp(p.z, (0.71, 0.784, 1.018, 1.204), (0.50, 0.516, 0.828, 1.168)))))      # de frente, Gemini lo dibujó 15-20 cm más bajo que de perfil
    x, y = {'side': (p.y - CY, p.z - CZ), 'top': (p.y - CY, -p.x), 'front': (p.x, p.z - CZ), 'rear': (-p.x, p.z - CZ)}[view]; return 0.5 + x / (672 * U), 0.5 + y / (378 * U)


def warp(y, shift):
    """Del volumen al dibujo: el capó se acorta y los manómetros se adelantan (shift, m)."""
    return float(np.interp(y, (-1.424, -0.826 - shift, -0.50 - shift, -0.312), (-1.424, -0.826, -0.50, -0.312))) if -1.424 < y < -0.312 else y


def fit(p, back, clear=CLEAR):
    """El ajuste del morro y de la panza, después de leer el dibujo: el morro se acorta, lo de abajo sube hasta librar el lomo
    (back: su altura en reposo; clear: el hueco que se deja) y lo de arriba sube un poco, solo por delante."""
    y = -1.03 + (p.y + 1.03) * NOSE if p.y < -1.03 else p.y
    if p.y > 0.1: return V(p)
    zb, zt, w = at(BOTTOM, p.y), max(at(FACE, p.y), at(CREST, p.y) if p.y < -0.82 else 0), at(HALF, p.y); up = max(0.0, max(back(x, y) for x in np.linspace(-w, w, 5)) + at(clear, y) - zb) * min(1, max(0, (0.1 - p.y) / 0.25))
    t = max(0.0, min(1.0, (p.z - zb) / max(0.05, zt - zb))); return V((p.x, y, p.z + up * (1 - t) + 0.055 * t * float(np.interp(y, (-1.25, -0.95), (1, 0)))))


class Block:
    def __init__(self, tex, shift):
        self.tex, self.shift = tex, shift; self.col = bpy.data.collections.new('Saddle_Block'); bpy.context.scene.collection.children.link(self.col); self.out = []

    def warp(self, y): return warp(y, self.shift)

    def fit(self, p): return fit(p, self.back)

    def add(self, name, vs, fs, views=None, mat=None, smooth=False, warp=(), move=None):
        """views: None = según hacia dónde mire cada cara. warp: en qué vistas se aplica el ajuste. move: función que lleva un punto al sitio del dibujo donde se lee."""
        me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in vs], [], fs); me.update()
        o = bpy.data.objects.new(name, me); self.col.objects.link(o); self.out.append(o)
        if mat: me.materials.append(mat)
        else:
            import bmesh
            bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); me.update()
            ks = ('side', 'top', 'front', 'rear'); [me.materials.append(self.tex[k]) for k in ks]; l = me.uv_layers.new(name='Concept')
            for f in me.polygons:
                n = f.normal; v = views or ('top' if n.z > 0.62 else 'front' if n.y < -0.72 else 'rear' if n.y > 0.72 else 'side'); f.material_index = ks.index(v)
                for i in f.loop_indices:
                    p = (move or (lambda q: q))(me.vertices[me.loops[i].vertex_index].co); p = V((p.x, self.warp(p.y), p.z)) if v in warp else p; l.data[i].uv = uv(v, p)
        if self.shift and name.startswith(('Block_Nose', 'Block_Core', 'Block_Plate', 'Block_Lamp', 'Block_Pipe', 'Block_Hose', 'Block_Cyl', 'Block_Furnace')):
            for v in me.vertices: v.co = self.fit(v.co.copy())
            me.update()
        if smooth: me.shade_smooth()
        return o

    def loft(self, name, ys, section, **k):
        """Piel entre secciones: section(y) da media sección (x >= 0) de arriba a abajo; se refleja."""
        vs, fs, n = [], [], None
        for y in ys:
            h = section(y); r = [V((x, y, z)) for x, z in h] + [V((-x, y, z)) for x, z in h[::-1] if x > 1e-6]; n = len(r); vs += r
        for i in range(len(ys) - 1):
            for j in range(n): q = (j + 1) % n; fs.append((i * n + j, i * n + q, (i + 1) * n + q, (i + 1) * n + j))
        fs += [tuple(range(n))[::-1], tuple((len(ys) - 1) * n + j for j in range(n))]; return self.add(name, vs, fs, **k)

    def tube(self, name, pts, r, n=16, **k):
        p = [V(x) for x in pts]; up = V((0, 0, 1)) if abs((p[-1] - p[0]).normalized().z) < 0.9 else V((0, 1, 0)); vs, fs = K.sweep_geom(p, K.transport_ups(p, up), K.prof_circle(r, n))[:2]
        return self.add(name, vs, fs, smooth=True, **k)


def build(back, shift=0.0, rest=None):
    """Monta el volumen. back(x, y): altura de la espalda del dragón (rest: en reposo, la que da forma al cuerpo rígido). shift: cuánto se adelantan los manómetros (m)."""
    old = bpy.data.collections.get('Saddle_Block')
    if old:
        for o in list(old.objects): bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(old)
    tex = {n: bpy.data.materials.get('Block_' + n) for n in ('side', 'top', 'front', 'rear')}; B = Block(tex if all(tex.values()) else textures(), shift); mir = lambda p, s: V((p[0] * s, p[1], p[2]))
    brass, steel, grip, lamp = RP.mat('Proxy_Brass', (0.30, 0.17, 0.055), 1, 0.38), RP.mat('Proxy_Steel', (0.06, 0.065, 0.075), 1, 0.4), RP.mat('Block_Grip', (0.085, 0.032, 0.020), 0, 0.7), RP.mat('Block_Lamp', (0.9, 0.35, 0.04), 0, 0.3)
    q = next(n for n in lamp.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs; q['Emission Color'].default_value = (1, 0.36, 0.05, 1); q['Emission Strength'].default_value = 2.2
    B.back = rest or back; cend = -0.826 - shift                                                                    # dónde acaba el capó
    # morro y cuerpo
    rise = lambda y: 0.115 * max(0.0, 1 - abs(y - cend) / 0.36) if shift and y > cend else 0      # el salpicadero sube hacia el capó
    def body(y):
        zt, zb, w = at(FACE, B.warp(y)) + rise(y) if y > cend else at(FACE, y), at(BOTTOM, y), at(HALF, y); h = max(zt - zb, 0.004)
        if y < -1.03: return ((0, zt), (w * 0.60, zt - h * 0.02), (w * 0.94, zt - h * 0.22), (w, zb + h * 0.35), (w * 0.97, zb), (0, zb))
        return ((0, zt), (w * 0.58, zt - h * 0.015), (w * 0.88, zt - h * 0.14), (w, zt - h * 0.42), (w * 0.97, zb + h * 0.22), (w * 0.80, zb), (0, zb))
    B.loft('Block_Nose', [y for y in np.linspace(-1.661, -1.031, 26)], body); B.loft('Block_Core', list(np.linspace(-1.029, 0.363, 60)), body, warp=('top',))
    # capó: cuatro placas solapadas más la del frente, cada una con su borde de atrás levantado
    ends = [-1.424, -1.18, -1.07, -0.942, -0.826]; inv = lambda y: float(np.interp(y, (-1.424, -0.826), (-1.424, cend)))
    for i in range(4):
        a, b = inv(ends[i]), inv(ends[i + 1])
        def plate(y, a=a, b=b):
            t = (y - a) / (b - a); iy = B.warp(y); k = float(np.interp(iy, (-1.424, -1.38, -1.28, -1.15, -0.826), (0.10, 0.40, 0.78, 0.96, 1))); zr, ze = at(CREST, iy) + 0.018 * t - 0.004, at(EDGE, iy) - 0.004; f = 1 + 0.07 * t
            return ((0, zr), (0.137 * k * f, zr - (zr - ze) * 0.40), (0.205 * k * f, ze), (0.185 * k * f, ze - 0.004), (0.118 * k * f, zr - (zr - ze) * 0.40 - 0.02), (0, zr - 0.022))
        B.loft('Block_Plate%d' % (i + 1), list(np.linspace(a, b, 8)), plate, warp=('top', 'side'))
    # asiento
    ys = np.linspace(SEAT_T[0, 0], SEAT_T[-1, 0], 60); n = 28; vs, fs = [], []
    for y in ys:
        zt, zb, w = at(SEAT_T, y), at(SEAT_B, y), at(SEAT_W, y) - (0.028 * max(0, 1 - abs(y + 0.02) / 0.24) if shift else 0); zm, h = (zt + zb) / 2, (zt - zb) / 2
        for j in range(n): a = 2 * pi * j / n; c, s = cos(a), sin(a); vs.append(V((w * np.sign(c) * abs(c) ** 0.6, y, zm + h * np.sign(s) * abs(s) ** 0.6)))
    for i in range(len(ys) - 1):
        for j in range(n): r = (j + 1) % n; fs.append((i * n + j, i * n + r, (i + 1) * n + r, (i + 1) * n + j))
    fs += [tuple(range(n))[::-1], tuple((len(ys) - 1) * n + j for j in range(n))]; B.add('Block_Seat', vs, fs, smooth=True)
    # base: se amolda a la espalda
    ys = np.linspace(PAD[0, 0], PAD[-1, 0], 70); m = 30; vs, fs = [], []
    for lift in (0.004, 0.040):
        for y in ys:
            w = at(PAD, y)
            for j in range(m + 1): x = w * (2 * j / m - 1); vs.append(V((x, y, back(x, y) + lift)))
    N = len(ys) * (m + 1)
    for i in range(len(ys) - 1):
        for j in range(m): a = i * (m + 1) + j; r = (a, a + 1, a + m + 2, a + m + 1); fs += [tuple(N + k for k in r), r[::-1]]
        for j in (0, m): a = i * (m + 1) + j; b = a + m + 1; fs.append((a, b, N + b, N + a))
    for i in (0, len(ys) - 1): fs += [(i * (m + 1) + j, i * (m + 1) + j + 1, N + i * (m + 1) + j + 1, N + i * (m + 1) + j) for j in range(m)]
    o = B.add('Block_Pad', vs, fs, mat=RP.mat('Block_Leather', (0.070, 0.022, 0.015), 0, 0.7), smooth=True); o.data.materials.append(RP.mat('Block_Shearling', (0.50, 0.41, 0.29), 0, 1.0))
    for f in o.data.polygons:
        c = f.center
        if abs(c.x) > at(PAD, c.y) - 0.035 or c.y < PAD[0, 0] + 0.04 or c.y > PAD[-1, 0] - 0.05: f.material_index = 1
    for s in (1, -1):
        # puño, brazo con palanca y rueda
        gi, go = mir(GRIP_IN, s), mir(GRIP_OUT, s); d = (go - gi).normalized(); hub = V((s * 0.205, sy(800), sz(360)))
        B.tube('Block_Grip', [gi, go], 0.0175, mat=grip); B.tube('Block_Grip_Cap', [go - d * 0.004, go + d * 0.026], 0.021, mat=brass); B.tube('Block_Grip_Ring', [gi - d * 0.03, gi], 0.023, mat=brass)
        elbow = gi - d * 0.035 + V((0, 0.005, -0.012)); B.tube('Block_Arm', K.catmull([hub + V((s * 0.03, 0, 0)), hub.lerp(elbow, 0.45) + V((s * 0.02, 0, -0.01)), elbow, gi], 8), 0.013, mat=brass)
        B.tube('Block_Hub', [hub - V((s * 0.03, 0, 0)), hub + V((s * 0.018, 0, 0))], 0.080, 32, views='side')
        lv = gi + d * 0.012; fw = V((0, -0.055, -0.03)); B.tube('Block_Lever', K.catmull([lv + fw * 0.3, lv + fw + d * 0.03, lv + fw * 1.15 + d * 0.10, lv + fw * 1.1 + d * 0.17], 8), 0.006, mat=brass)
        # faros, tubos, rejilla del horno, mangueras y cilindros
        for y0, y1, zc, x, r in ((365, 495, 327, 0.200, 0.047), (395, 560, 440, 0.232, 0.050)):
            p0, p1 = V((s * x, sy(y0), sz(zc))), V((s * x, sy(y1), sz(zc))); B.tube('Block_Lamp_Body', [p0 + V((0, 0.02, 0)), p1], r, 24, views='side'); B.tube('Block_Lamp', [p0, p0 + V((0, 0.021, 0))], r * 0.86, 24, mat=lamp)
        for a, b, z in ((550, 665, 415), (560, 755, 468)): B.tube('Block_Pipe', [V((s * 0.222, sy(a), sz(z - 2))), V((s * 0.218, sy(b), sz(z + 2)))], 0.015, views='side')
        y0, y1, z0, z1 = sy(935), sy(1130), sz(535), sz(375); w0, w1 = at(HALF, y0), at(HALF, y1); B.add('Block_Furnace', [V((s * x, y, z)) for x, y, z in ((w0, y0, z0), (w1, y1, z0), (w1, y1, z1), (w0, y0, z1), (w0 + 0.022, y0 + 0.03, z0 + 0.03), (w1 + 0.022, y1 - 0.03, z0 + 0.03), (w1 + 0.022, y1 - 0.03, z1 - 0.03), (w0 + 0.022, y0 + 0.03, z1 - 0.03))],
              [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], views='side')
        for a in (((885, 435), (980, 500), (1110, 553)), ((850, 475), (940, 540), (1110, 572))): B.tube('Block_Hose', K.catmull([V((s * x, sy(p[0]), sz(p[1]))) for p, x in zip(a, (0.205, 0.235, 0.235))], 8), 0.020, views='side')
        B.tube('Block_Cylinder', [V((s * 0.238, sy(1118), sz(566))), V((s * 0.238, sy(1345), sz(574)))], 0.050, 24, views='side'); B.tube('Block_Cylinder_Small', [V((s * 0.165, sy(1165), sz(495))), V((s * 0.165, sy(1285), sz(498)))], 0.026, views='side')
        # apoyo del pie, con su brazo, y muelle
        p = mir(PEG, s); B.tube('Block_Peg', [p - V((0.06, 0, 0)), p + V((0.06, 0, 0))], 0.013, mat=steel); e = V((s * 0.245, 0.27, 0.64)); B.tube('Block_Peg_Arm', K.catmull([V((s * 0.11, 0.19, 0.64)), e, V((s * 0.25, 0.25, 0.55)), p - V((s * 0.065, 0, 0))], 8), 0.011, mat=brass)
        zs = np.linspace(back(0.093, 0.43) + 0.035, at(SEAT_B, 0.43), 90); B.tube('Block_Spring', [V((s * 0.093 + 0.034 * cos(i * 0.62), 0.43 + 0.034 * sin(i * 0.62), z)) for i, z in enumerate(zs)], 0.0055, 8, mat=steel)
        # correas, por donde las dibuja el concept
        drawn = [[V((ty(x), tx(y), 0)) for x, y in q] for q in (((960, 400), (930, 180), (850, 20)), ((1590, 480), (1645, 250), (1720, 160)))]
        for c in ([[V((-0.62, 0.30, 0)), V((-1.15, 0.52, 0)), V((-1.85, 0.80, 0))], [V((0.36, 0.28, 0)), V((0.56, 0.50, 0)), V((0.62, 0.80, 0))]] if shift else drawn):      # (y, x)
            c = list(c); pts = [c[0].lerp(c[1], t) for t in np.linspace(0, 1, 9)] + [c[1].lerp(c[2], t) for t in np.linspace(0, 1, 9)[1:]]; pts = [V((s * p.y, p.x, 0)) for p in pts]; vs, fs = [], []
            for i, p in enumerate(pts):
                t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); u = V((-t.y, t.x, 0)) * 0.038
                for e in (-1, 0, 1): x = p + u * e; vs.append(V((x.x, x.y, back(x.x, x.y) + (0.052 if abs(x.x) < at(PAD, x.y) else 0.02))))
            for i in range(len(pts) - 1): fs += [(i * 3, i * 3 + 1, i * 3 + 4, i * 3 + 3), (i * 3 + 1, i * 3 + 2, i * 3 + 5, i * 3 + 4)]
            B.add('Block_Strap', vs, fs, mat=RP.mat('Proxy_Leather_Dark', (0.055, 0.016, 0.011), 0, 0.85), smooth=True)
    # manómetros: inclinados hacia los ojos; la esfera se lee de la planta del concept
    for i, (px, py, r) in enumerate(GAUGES):
        y0, x = ty(px), tx(py); y = float(np.interp(y0, (-0.826, -0.50, -0.312), (-0.826 - shift, -0.50 - shift, -0.312))); tilt = rad(38 if shift else 28) * (1 if i < 6 else 0.3); n = V((0, sin(tilt), cos(tilt))); z = at(FACE, B.warp(y)) + rise(y)
        c = V((x, y, z)) + n * (0.018 + (r * (0.80 if shift else 0.45) if i < 4 else 0)); B.tube('Block_Gauge', [c - n * (0.09 if shift and i < 4 else 0.05 if i < 6 else 0.01), c], r, 28, mat=brass)
        a = n.cross(V((1, 0, 0))).normalized(); ring = [c + n * 0.002 + (V((1, 0, 0)) * cos(t) + a * sin(t)) * r * 0.86 for t in np.linspace(0, 2 * pi, 33)[:-1]]; o = B.add('Block_Dial', ring, [tuple(range(32))], views='top')
        l = o.data.uv_layers['Concept']
        for k, li in enumerate(o.data.polygons[0].loop_indices): q = ring[o.data.loops[li].vertex_index] - c; l.data[li].uv = uv('top', V((x + q.x, y0 + q.dot(a) * (1 if a.y > 0 else -1), 0)))
    return B


def collide(B, skip=('Pad', 'Strap', 'Grip', 'Lever', 'Peg', 'Dial')):
    """Qué partes del piloto se meten en la silla y cuántos cm (sin contar lo que agarra o pisa)."""
    dg = bpy.context.evaluated_depsgraph_get(); trees = []
    for o in B.out:
        if any(s in o.name for s in skip): continue
        me = o.data; me.calc_loop_triangles(); trees.append((o.name.split('.')[0], BVHTree.FromPolygons([tuple(v.co) for v in me.vertices], [tuple(t.vertices) for t in me.loop_triangles])))
    res = {}
    for o in bpy.data.objects:
        if o.type != 'MESH' or o.hide_render or not (o.name.startswith(('Pilot_', 'Helmet_', 'Visor_', 'Gear_')) or o.parent and 'Pilot' in o.parent.name): continue
        e = o.evaluated_get(dg); me = e.data; p = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', p); M = np.array(e.matrix_world); p = p.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        for v in p[::2]:
            if not (-1.7 < v[1] < 0.7 and v[2] < 1.35 and abs(v[0]) < 0.35): continue
            for n, t in trees:
                h = t.find_nearest(V(v), 0.12)
                if h[0] is None: continue
                d = (V(v) - h[0]).dot(h[1])
                if d < -0.004 and t.ray_cast(V(v), V((0.13, 0.21, 0.97)))[0]:
                    c = 0; a = V(v)                                                          # dentro = número impar de cruces
                    for _ in range(12):
                        r = t.ray_cast(a, V((0.13, 0.21, 0.97)))
                        if r[0] is None: break
                        c += 1; a = r[0] + V((0.13, 0.21, 0.97)) * 1e-4
                    if c % 2: k = (o.name, n); q = res.get(k, (0, 0, None)); res[k] = (q[0] + 1, max(q[1], -d), tuple(round(float(x), 2) for x in v) if -d > q[1] else q[2])
    for (a, b), (n, d, w) in sorted(res.items(), key=lambda x: -x[1][1]): C.info('choque: %-22s en %-20s %5d vértices, hasta %.1f cm, en %s' % (a, b, n, d * 100, w))
    return res


def compare(name, files):                                                                # una columna o dos de láminas, para comparar
    a = []
    for f in files:
        im = bpy.data.images.load(f, check_existing=False); im.scale(1920, 1080); q = np.empty(1920 * 1080 * 4, np.float32); im.pixels.foreach_get(q); a.append(q.reshape(1080, 1920, 4)[::-1]); bpy.data.images.remove(im)
    bar = np.ones((1080, 16, 4), np.float32); rows = [np.concatenate((a[i], bar, a[i + 1]), 1) for i in range(0, len(a), 2)]; F.save(np.concatenate([x for q in rows for x in (q, np.ones((16, q.shape[1], 4), np.float32))][:-1], 0), os.path.join(OUT, name + '.png')); C.ok(name)


def sheets():
    f = lambda n: os.path.join(OUT, n + '.png'); compare('sheet_first_person', (os.path.join(os.path.dirname(CONCEPT), 'saddle_concept_02_first_person.webp'), f('fp_literal'), f('fp_adjusted'), f('fp_adjusted_helmet'))); compare('sheet_side', (f('side_literal'), f('side')))


if __name__ == '__main__':
    if '--sheets' in F.ARG and ONLY == ['none'] and '--save' not in F.ARG: sheets(); sys.exit()
    rig, seat, _ = F.load(F.NEW_BAR)
    for x in list(bpy.data.collections['Saddle_Proxy'].objects): bpy.data.objects.remove(x, do_unlink=True)
    o = dict(RP.RACE, bar=F.NEW_BAR); o.update(eval('dict(%s)' % F.opt('--pose'))); seat.location = (0, PS.SY, PS.SZ); pose, origin, rep = RP.race_pose(o); rig.location = origin; pose.apply(rig); bpy.context.view_layer.update(); eye = seat.matrix_world @ rep['eyes']
    F.studio(24 if DRAFT else 128); PS.backdrop(); PS.D, back = PS.neutral(); PS.D['front'] = PS.slab(PS.D['cut'], -0.92, 1.05, 'Slab_Shoulders'); bpy.context.scene.collection.children.link(bpy.data.collections.new('Guide')); W = dict(centre=(0, CY, CZ), width=2.85)
    SHIFT = float(F.opt('--shift', '0.19')); B = build(back, SHIFT)
    if '--collide' in F.ARG:
        collide(B); low = lambda y: min((v.co.z for o in B.out if o.name.startswith(('Block_Nose', 'Block_Core')) for v in o.data.vertices if abs(v.co.y - y) < 0.02), default=9); C.info('hueco bajo el cuerpo (cm, en reposo): ' + ' '.join('y%.2f:%+.0f' % (y, 100 * (low(y) - max(back(x, y) for x in np.linspace(-at(HALF, y), at(HALF, y), 7)))) for y in (-1.6, -1.5, -1.4, -1.3, -1.2, -1.1, -1.0, -0.9, -0.75, -0.6, -0.45, -0.3, -0.1, 0.1, 0.2)))
    P34 = dict(at=(2.9, -3.3, 2.5), look=(0, -0.22, 0.88), lens=45); R34 = dict(at=(2.8, 3.1, 2.5), look=(0, -0.12, 0.85), lens=45)
    if not ONLY or 'side_literal' in ONLY:
        L = build(back, 0.0); C.info('--- tal como está dibujada'); collide(L); PS.shot('side_literal', 'cut', 'side', **W); B = build(back, SHIFT); C.info('--- ajustada')
    PS.shot('side', 'cut', 'side', **W); PS.shot('top', 'full', 'top', **W); PS.shot('front', 'front', 'front', **W); PS.shot('rear', 'rear', 'rear', **W); PS.shot('front_quarter', 'full', **P34); PS.shot('rear_quarter', 'full', **R34)
    if not ONLY: PS.sheet('sheet_views', ('side', 'top', 'front', 'rear'))
    if not ONLY or any(x.startswith('fp') for x in ONLY):
        for x in PS.D.values(): x.hide_render = True
        g = F.dragon(); F.sky(); RES = (960, 540) if DRAFT else (1920, 1080); at_ = eye + F.CAM_BACK; C.info('cámara en %s' % (tuple(round(x, 3) for x in at_),))
        B = build(g, 0.0); F.first_person('fp_literal', at_, res=RES); B = build(g, SHIFT, back); F.first_person('fp_adjusted', at_, res=RES); F.first_person('fp_adjusted_helmet', at_, helmet=True, res=RES)
    if not ONLY or '--sheets' in F.ARG: sheets()
    if '--save' in F.ARG: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(C.PROYECTOS, 'saddle_blockout.blend'))
