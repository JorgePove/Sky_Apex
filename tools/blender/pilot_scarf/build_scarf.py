"""Bufanda blanca del piloto (21-dic-2026, petición de Jorge): la vuelta al cuello, las texturas de la tela y dónde nacen los dos extremos sueltos.
  node tools/blender/run.mjs tools/blender/pilot_scarf/build_scarf.py [-- --shots carpeta] [--notex] [--res 2048]
Los extremos no se modelan: son tela simulada en Unity (PilotScarf.cs), que parte de las filas de puntos sujetas que se calculan aquí.
Lee pilot_body_rigged.blend (no lo cambia) y deja en <BLENDER_PROYECTOS>:
  pilot_scarf.blend     la vuelta sola, en los ejes del piloto en reposo (Z arriba, mira a -Y, +X a su izquierda, metros)
  pilot_scarf.fbx       lo mismo para Unity, más el relleno que solo se ve en 1.ª persona (Pilot_Scarf_Fill): dos mallas rígidas, que van con el hueso UpperChest (el borrego y el cuello alto apenas se mueven respecto a él)
  pilot_scarf.json      las filas sujetas de los dos extremos y los volúmenes contra los que choca la tela, en los mismos ejes, cada uno con su hueso
  pilot_scarf_textures/ Scarf_BaseColor, Scarf_Normal (la trama, 8 cm por repetición) y Scarf_Wrinkles (arrugas pequeñas, 40 cm)
La forma sale de los cortes del cuello en las dos postura (de pie y de carreras): va entre el cuello alto y el borrego, por debajo del casco."""
import bpy, json, os, sys
import numpy as np
from math import radians as rad, pi
from mathutils import Vector as V
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(HERE); sys.path[:0] = [TOOLS, os.path.join(TOOLS, 'saddle')]
import common as C

ARG = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opt = lambda n, d=None: ARG[ARG.index(n) + 1] if n in ARG else d
RES = int(opt('--res', 2048)); AXIS_Y = -0.005                                               # el eje del cuello, en reposo
TILE = 0.08                                                                                  # m por repetición de la trama
BLEND, FBX, JSON = (os.path.join(C.PROYECTOS, 'pilot_scarf' + e) for e in ('.blend', '.fbx', '.json'))
TEX = os.path.join(C.PROYECTOS, 'pilot_scarf_textures')

# ---------------------------------------------------------------------------------------------- la vuelta al cuello
# Dos pasadas en espiral. Por ángulo (0 = delante, 90 = su derecha, 180 = atrás): radio y altura del centro, y medio ancho y medio alto (m)
LOW = {0: (0.112, 1.513, 0.031, 0.026), 30: (0.112, 1.526, 0.031, 0.026), 60: (0.110, 1.537, 0.031, 0.026), 90: (0.110, 1.573, 0.032, 0.025), 120: (0.110, 1.580, 0.034, 0.025),
       150: (0.092, 1.576, 0.031, 0.026), 180: (0.082, 1.572, 0.029, 0.027)}
TOP = {0: (0.099, 1.551, 0.027, 0.023), 30: (0.102, 1.562, 0.027, 0.023), 60: (0.098, 1.576, 0.027, 0.023), 90: (0.090, 1.599, 0.025, 0.020), 120: (0.086, 1.603, 0.026, 0.019),
       150: (0.073, 1.599, 0.024, 0.020), 180: (0.063, 1.594, 0.022, 0.021)}


def sst(a, b, x): t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def ring(tab, th):
    """Los cuatro valores de la tabla en el ángulo th (grados), con curva suave; la izquierda, espejo de la derecha."""
    a = np.abs((np.asarray(th, float) + 180) % 360 - 180); K = sorted(tab); Y = np.array([tab[k] for k in K]); i = np.clip(np.searchsorted(K, a, side='right') - 1, 0, len(K) - 2)
    t = (a - np.array(K)[i]) / 30.0; t = t[..., None]; p = lambda j: Y[np.abs(np.where(j > 6, 12 - j, j))]                     # (en los extremos, el espejo)
    y0, y1, y2, y3 = p(i - 1), p(i), p(i + 1), p(i + 2)
    return 0.5 * (2 * y1 + (y2 - y0) * t + (2 * y0 - 5 * y1 + 4 * y2 - y3) * t * t + (3 * y1 - y0 - 3 * y2 + y3) * t ** 3)


def wave(rng, n, x, per):
    """Ruido suave de una variable: suma de senos con periodos parecidos a per."""
    return sum(np.sin(2 * pi * (x / (per * rng.uniform(0.6, 1.7)) + rng.uniform())) * rng.uniform(0.5, 1) for _ in range(n)) / n ** 0.5


def wrap_geometry(ns=230, nf=60, seed=5):
    """La espiral: de TH0 da dos vueltas menos un poco, sube de la pasada de abajo a la de arriba, y los dos cabos quedan metidos entre las dos."""
    rng = np.random.default_rng(seed); TH0, TH1 = 70.0, 70.0 + 700.0
    s = np.linspace(0, 1, ns); th = TH0 + (TH1 - TH0) * s; k = sst(TH0 + 250, TH0 + 440, th)[:, None]
    c = ring(LOW, th) * (1 - k) + ring(TOP, th) * k
    end = sst(0, 0.05, s) * sst(0, 0.05, 1 - s); c[:, 2:] *= (0.35 + 0.65 * end)[:, None]     # los cabos, afilados
    c[:, 1] += (1 - sst(0, 0.05, s)) * 0.012 - (1 - sst(0, 0.06, 1 - s)) * 0.026              # y metidos hacia el centro del rollo
    L = rad(TH1 - TH0) * 0.1 * s                                                              # m a lo largo
    c[:, 0] += 0.0022 * wave(rng, 3, L, 0.13); c[:, 1] += 0.0026 * wave(rng, 3, L, 0.11)
    ph = np.linspace(0, 2 * pi, nf, endpoint=False); S, PH = np.meshgrid(L, ph, indexing='ij')
    # pliegues: crestas redondas y valles marcados que corren a lo largo, se tuercen despacio y se abren y se cierran
    drift = 0.55 * wave(rng, 4, L, 0.30) + 2.1 * L / L[-1]
    warp = sum(rng.uniform(0.10, 0.26) * np.sin(m * PH + 2 * pi * (S / (0.17 * rng.uniform(0.7, 1.6)) * rng.choice((-1, 1)) + rng.uniform())) for m in (1, 2, 3))
    f = 6 * PH / (2 * pi) + drift[:, None] + warp; ridge = np.abs(np.cos(pi * f)) ** 0.62
    depth = 0.20 + 0.10 * np.sin(2 * PH + 9 * S) * np.sin(23 * S + 1.0) + 0.05 * np.sin(3 * PH - 31 * S)
    fine = np.abs(np.cos(pi * (2 * f + 0.8 * np.sin(17 * S + PH)))) ** 0.7                     # pliegues pequeños entre los grandes
    R = 1.03 - depth * (1 - ridge) - 0.055 * (1 - fine) + 0.018 * np.sin(3 * PH + 60 * S) * np.sin(41 * S)
    rd = np.stack([-np.sin(np.radians(th)), -np.cos(np.radians(th)), np.zeros(ns)], 1); up = np.array([0, 0, 1.0])
    o = np.stack([np.zeros(ns), np.full(ns, AXIS_Y), c[:, 1]], 1) + rd * c[:, :1]
    P = o[:, None] + (c[:, 2:3] * np.cos(ph) * R)[..., None] * rd[:, None] + (c[:, 3:4] * np.sin(ph) * R)[..., None] * up
    return P, S, PH, c


def build_fill(nr=26, nt=120):
    """La tela que tapa la vuelta por dentro, SOLO para la 1.ª persona (Unity la enseña cuando esconde la cabeza): sin ella, al inclinarse el dragón se veía el
    hueco del cuello. Un disco con pliegues que giran hacia dentro, por encima del cuello alto (Turtleneck: su borde sube de 1,566 m delante a 1,604 detrás)."""
    th = np.linspace(0, 360, nt, endpoint=False); c = ring(TOP, th); t = np.linspace(0, 1, nr) ** 0.85; T, TH = np.meshgrid(t, np.radians(th), indexing='ij')
    r = T * c[:, 0]; x = -np.sin(TH) * r; y = AXIS_Y - np.cos(TH) * r; edge = sst(0.86, 1.0, T)
    f = 6 * TH / (2 * pi) + 1.2 * T + 0.30 * np.sin(2 * TH + 1.3) + 0.22 * np.sin(3 * TH - 2.0 + 3 * T); ridge = np.abs(np.cos(pi * f)) ** 0.7
    fine = np.abs(np.cos(pi * (2 * f + 0.6 * np.sin(5 * T + TH)))) ** 0.8
    inside = 1.588 + 0.31 * (y + 0.085) + (0.011 * ridge + 0.003 * fine) * sst(0.05, 0.40, T) + 0.004 * np.sin(4 * T + 2 * TH) * T
    z = inside * (1 - edge) + (c[:, 1] + 0.35 * c[:, 3]) * edge; vs = np.stack([x, y, z], -1).reshape(-1, 3); fs, uv = [], []
    for i in range(nr - 1):
        for j in range(nt):
            q = (j + 1) % nt; a = [i * nt + j, (i + 1) * nt + j, (i + 1) * nt + q, i * nt + q]; a = a[:3] if i == 0 else a   # (i = 0: el centro)
            fs.append(tuple(a)); uv += [(vs[k][0] / TILE, vs[k][1] / TILE) for k in a]
    return cloth_object('Pilot_Scarf_Fill', vs, fs, uv)


def cloth_object(name, vs, fs, uv):
    import bmesh
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in vs], [], fs); me.update()
    lay = me.uv_layers.new(name='UVMap'); lay.data.foreach_set('uv', np.array(uv, np.float32).ravel()); me.shade_smooth()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob


def build_wrap():
    P, S, PH, c = wrap_geometry(); ns, nf = P.shape[:2]; vs = P.reshape(-1, 3); fs, uv = [], []
    per = 0.17                                                                                # contorno de un pliegue abierto: la trama no se estira al arrugarse
    for i in range(ns - 1):
        for j in range(nf):
            q = (j + 1) % nf; fs.append((i * nf + j, i * nf + q, (i + 1) * nf + q, (i + 1) * nf + j))
            uv += [(x / TILE, y / TILE) for x, y in ((j / nf * per, S[i, 0]), ((j + 1) / nf * per, S[i, 0]), ((j + 1) / nf * per, S[i + 1, 0]), (j / nf * per, S[i + 1, 0]))]
    for i, rev in ((0, False), (ns - 1, True)):
        f = [i * nf + j for j in range(nf)]; f = f if rev else f[::-1]; fs.append(tuple(f)); uv += [(0.1 * np.cos(2 * pi * j / nf), 0.1 * np.sin(2 * pi * j / nf)) for j in range(nf)]
    return cloth_object('Pilot_Scarf_Wrap', vs, fs, uv)


# ---------------------------------------------------------------------------------------------- de dónde salen los extremos y contra qué choca la tela
def polar(th, r, z): a = rad(th); return np.array([-np.sin(a) * r, AXIS_Y - np.cos(a) * r, z])


def strip(th, path, widths, pleat, cols, full, length):
    """Filas sujetas de un extremo: salen de debajo de la vuelta en el ángulo th, por los puntos (r, z) de path, fruncidas (zigzag de pleat metros)."""
    a = rad(th); side = np.array([np.cos(a), -np.sin(a), 0.0]); rows = []
    for k, ((r, z), w) in enumerate(zip(path, widths)):
        c = polar(th, r, z); q = polar(th, *path[min(k + 1, len(path) - 1)]) - polar(th, *path[max(k - 1, 0)]); q /= np.linalg.norm(q); n = np.cross(side, q); n *= np.sign(n[2]) or 1
        rows.append([[round(float(x), 5) for x in c + side * w * (j / (cols - 1) - 0.5) + n * pleat[k] * (1 if j % 2 == 0 else -1)] for j in range(cols)])
    out = polar(th, *path[-1]) - polar(th, *path[-2]); out /= np.linalg.norm(out)
    return dict(columns=cols, width=full, length=length, rows=[v for r in rows for x in r for v in x], pinned=len(rows), direction=[round(float(x), 4) for x in out])


def info():
    long = strip(125, ((0.082, 1.588), (0.108, 1.606), (0.136, 1.614), (0.166, 1.614)), (0.085, 0.092, 0.102, 0.115), (0.007, 0.010, 0.012, 0.013), 9, 0.27, 2.4)
    short = strip(-17, ((0.100, 1.510), (0.126, 1.524), (0.148, 1.514)), (0.080, 0.084, 0.092), (0.006, 0.009, 0.010), 9, 0.24, 0.50)
    cap = lambda bone, a, b, ra, rb=None: dict(bone=bone, a=list(a), b=list(b), ra=ra, rb=ra if rb is None else rb)
    cs = []
    for s, L in ((1, 'Left'), (-1, 'Right')):
        cs += [cap('UpperChest', (s * 0.070, -0.020, 1.395), (s * 0.068, -0.020, 1.250), 0.190, 0.186), cap('Spine', (s * 0.062, -0.012, 1.200), (s * 0.058, -0.005, 1.060), 0.180, 0.172),
               cap('Hips', (s * 0.070, 0.0, 1.010), (s * 0.085, 0.0, 0.920), 0.180, 0.170),
               cap(L + 'Shoulder', (s * 0.215, 0.004, 1.425), (s * 0.245, 0.004, 1.395), 0.118, 0.105)]
        # el borrego: un aro de cápsulas por detrás y por los lados, y las solapas
        ring_ = [(60, 0.128, 1.514, 0.030), (90, 0.180, 1.553, 0.043), (120, 0.187, 1.541, 0.045), (150, 0.150, 1.537, 0.045), (180, 0.132, 1.539, 0.045)]
        for p, q in zip(ring_, ring_[1:]): cs.append(cap('UpperChest', polar(-s * p[0], *p[1:3]), polar(-s * q[0], *q[1:3]), p[3], q[3]))
        cs.append(cap('UpperChest', polar(-s * 35, 0.120, 1.512), polar(-s * 40, 0.185, 1.470), 0.020, 0.020))
    cs += [cap('Head', (0, -0.030, 1.800), (0, -0.045, 1.760), 0.168, 0.160)]
    for c in cs: c['a'] = [round(float(x), 4) for x in c['a']]; c['b'] = [round(float(x), 4) for x in c['b']]
    return dict(bone='UpperChest', strips=[dict(name='Long', **long), dict(name='Short', **short)], capsules=cs)


# ---------------------------------------------------------------------------------------------- texturas de la tela
def tiled_noise(n, lo, hi, seed, power=1.0):
    """Ruido que se repite sin costuras con las frecuencias (ciclos por repetición) entre lo y hi, de -1 a 1."""
    rng = np.random.default_rng(seed); f = np.fft.fftfreq(n, 1 / n); F = np.hypot(*np.meshgrid(f, f, indexing='ij')); m = (F >= lo) & (F <= hi)
    a = np.fft.ifft2(np.where(m, np.exp(2j * pi * rng.random((n, n))) / np.maximum(F, 1) ** power, 0)).real; return a / np.abs(a).max()


def normal_map(h, metres):
    """Mapa de normales (OpenGL, el de Unity) de una altura en metros que ocupa metres de lado y se repite."""
    n = h.shape[0]; d = metres / n; gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * d); gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * d)
    N = np.stack([-gx, -gy, np.ones_like(h)], -1); return N / np.linalg.norm(N, axis=-1, keepdims=True) * 0.5 + 0.5


def save(name, rgb):
    """rgb con la fila 0 abajo (v = 0)."""
    n = rgb.shape[0]; a = np.ones((n, n, 4), np.float32); a[..., :3] = rgb; im = bpy.data.images.new(name, n, n, alpha=False); im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(a.ravel()); im.filepath_raw = os.path.join(TEX, name + '.png'); im.file_format = 'PNG'; im.save(); C.ok('%s.png (%d)' % (name, n))


def textures(n):
    """Lana fina tejida en sarga: hilos de 1 mm que pasan por encima de dos y por debajo de dos, un poco irregulares."""
    C.carpeta(TEX); T = 80; u, v = np.meshgrid((np.arange(n) + 0.5) / n, (np.arange(n) + 0.5) / n)
    u2 = u + 0.0022 * tiled_noise(n, 2, 14, 1); v2 = v + 0.0022 * tiled_noise(n, 2, 14, 2)    # hilos algo torcidos
    x, y = u2 * T, v2 * T; ix, iy = np.floor(x).astype(int), np.floor(y).astype(int); fx, fy = x - ix - 0.5, y - iy - 0.5
    over = ((ix + iy) % 4) < 2                                                                # el hilo de la urdimbre va por encima
    arc = lambda t: np.sqrt(np.clip(1 - (2 * t) ** 2, 0, 1))
    along_w = np.sin(pi * (((y + ix) % 4) / 2)); along_f = np.sin(pi * (((x + iy - 2) % 4) / 2))
    hw = arc(fx * 0.96) * (0.62 + 0.38 * np.clip(along_w, 0, 1)); hf = arc(fy * 0.96) * (0.62 + 0.38 * np.clip(along_f, 0, 1)); h = np.where(over, hw, hf)
    rng = np.random.default_rng(4); tw, tf = 1 + 0.10 * rng.normal(size=T), 1 + 0.10 * rng.normal(size=T); tone = np.where(over, tw[ix % T], tf[iy % T])
    fuzz = tiled_noise(n, 90, 420, 6, 0.4); H = h * (0.85 + 0.15 * tone) + 0.10 * fuzz
    save('Scarf_Normal', normal_map(H * 0.00042, TILE))
    cloudy = tiled_noise(n, 1, 6, 8); ao = 0.74 + 0.26 * np.clip(h, 0, 1); lum = ao * (1 + 0.03 * (tone - 1) / 0.1 * 0.6 + 0.03 * fuzz + 0.012 * cloudy)
    col = np.array([0.905, 0.890, 0.862]) * np.clip(lum, 0, 1.08)[..., None]; save('Scarf_BaseColor', np.clip(col, 0, 1))
    m = n // 2; a = tiled_noise(m, 2, 9, 11, 1.2); b = tiled_noise(m, 3, 14, 12, 1.2); c = tiled_noise(m, 1, 5, 13)                                   # arrugas: crestas finas donde el ruido cruza cero
    w = (1 - np.abs(a)) ** 9 * (0.4 + 0.6 * sst(-0.2, 0.6, c)) + 0.6 * (1 - np.abs(b)) ** 12 * sst(-0.5, 0.4, -c); w = np.fft.ifft2(np.fft.fft2(w) * np.exp(-(np.hypot(*np.meshgrid(np.fft.fftfreq(m, 1 / m), np.fft.fftfreq(m, 1 / m), indexing='ij')) / 60) ** 2)).real
    save('Scarf_Wrinkles', normal_map(w * 0.0045, 0.40))


# ---------------------------------------------------------------------------------------------- revisión, con el piloto en las dos posturas
def shots(out):
    import race_pose as RP, fit_test as F
    rig, seat, _ = F.load(F.NEW_BAR); F.OUT = C.carpeta(out); ob = build_wrap(); m = bpy.data.materials.new('Cloth'); m.diffuse_color = (0.93, 0.92, 0.89, 1); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (0.78, 0.76, 0.72, 1); b.inputs['Roughness'].default_value = 0.9; ob.data.materials.append(m)
    ob.parent = rig; ob.parent_type = 'BONE'; ob.parent_bone = 'UpperChest'; bone = rig.data.bones['UpperChest']
    from mathutils import Matrix
    ob.matrix_parent_inverse = (Matrix.Translation(V((0, bone.length, 0)))).inverted() @ bone.matrix_local.inverted()
    # las filas sujetas, como cintas, para ver por dónde salen los extremos
    for st in info()['strips']:
        n = st['columns']; f = st['rows']; p = [tuple(f[i:i + 3]) for i in range(0, len(f), 3)]; me = bpy.data.meshes.new(st['name']); me.from_pydata(p, [], [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(st['pinned'] - 1) for j in range(n - 1)])
        me.materials.append(m); o = bpy.data.objects.new(st['name'], me); bpy.context.scene.collection.objects.link(o); o.parent = rig; o.parent_type = 'BONE'; o.parent_bone = 'UpperChest'; o.matrix_parent_inverse = ob.matrix_parent_inverse
    for o in bpy.data.collections['Saddle_Proxy'].objects: o.hide_render = True
    F.studio(48); cams = (('front', (0, -1, 0.15)), ('q34', (-0.8, -1, 0.4)), ('left', (0.9, -0.6, 0.3)), ('right', (-1, 0, 0.25)), ('backr', (-0.75, 1, 0.75)), ('top', (-0.05, 0.4, 1)))
    P = RP.P; P.Pose().apply(rig); bpy.context.view_layer.update(); c = V((0, 0, 1.56))
    for n, d in cams: F.view('rest_' + n, c + V(d).normalized() * 0.95, c, 60, (700, 600))
    pose, origin, _ = RP.race_pose(dict(RP.RACE, bar=F.NEW_BAR)); rig.location = origin; pose.apply(rig); bpy.context.view_layer.update(); c = rig.matrix_world @ rig.pose.bones['Neck'].head
    for n, d in cams: F.view('ride_' + n, c + V(d).normalized() * 0.95, c, 60, (700, 600))


def main():
    if opt('--shots'): return shots(opt('--shots'))
    C.vacia(); obs = [build_wrap(), build_fill()]; m = bpy.data.materials.new('Pilot_Scarf'); m.diffuse_color = (0.9, 0.89, 0.86, 1)
    for ob in obs: ob.data.materials.append(m); C.info('%s: %d triángulos' % (ob.name, C.triangulos([ob])))
    d = info()
    with open(JSON, 'w', encoding='utf-8') as f: json.dump(d, f, indent=1)
    C.ok('JSON: %s (%d volúmenes)' % (JSON, len(d['capsules'])))
    if '--notex' not in ARG: textures(RES)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND); bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={'MESH'}, apply_scale_options='FBX_SCALE_ALL', axis_forward='-Z', axis_up='Y', mesh_smooth_type='OFF', use_tspace=False, path_mode='STRIP', bake_anim=False)
    C.ok('FBX: %s (%.1f MB)' % (FBX, os.path.getsize(FBX) / 1e6))


if __name__ == '__main__':
    main()
