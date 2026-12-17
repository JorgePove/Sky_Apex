"""Silla de montar, paso 3: láminas del piloto en postura de carreras, a tamaño x1, SIN silla, para que Gemini diseñe una a su medida (17-dic-2026).
  node tools/blender/run.mjs tools/blender/saddle/pose_sheets.py -- [--draft] [--only side,guide_top…] [--save] [--out carpeta]
Marcas de color, que el prompt explica: cian = puños, magenta = apoyo de los pies, amarillo = asiento. En las láminas guide_, en azul,
el volumen que puede ocupar la silla y, en rojo, la línea de visión del piloto: por delante, nada puede subir de ahí.
Dragón en la pose neutra de tyrant_saddle.blend; en la de 1.ª persona, planeando. Salen en source_assets/references/saddle/gemini_round_2/ (fuera de git)."""
import bpy, bmesh, os, sys
import numpy as np
from math import radians as rad, tan
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import race_pose as RP, fit_test as F
from race_pose import C, K, side

OUT = F.OUT = C.carpeta(F.opt('--out') or os.path.join(C.RAIZ, 'source_assets', 'references', 'saddle', 'gemini_round_2'))
DRAFT, ONLY = F.DRAFT, F.ONLY
SY, SZ = F.SEAT_Y, F.SEAT_Z; BAR = V((0, -F.NEW_BAR[0], F.NEW_BAR[1])); SIGHT = 32              # grados por debajo del horizonte que tienen que quedar libres
ROT = {'side': ((0, 0, 1), (1, 0, 0), (0, 1, 0)), 'front': ((1, 0, 0), (0, 0, -1), (0, 1, 0)), 'rear': ((-1, 0, 0), (0, 0, 1), (0, 1, 0)), 'top': ((0, -1, 0), (1, 0, 0), (0, 0, 1))}

# volumen libre (detrás del asiento, por debajo del abrigo; pasado el abrigo, la cola puede subir): y, alto por arriba, medio ancho (m, desde spine_02; la parte de abajo se apoya en la espalda)
FREE = ((-1.55, 0.88, 0.20), (-1.40, 0.97, 0.32), (-1.15, 1.13, 0.40), (-0.95, 1.22, 0.42), (-0.72, 1.17, 0.40), (-0.52, 1.10, 0.34), (-0.36, 1.00, 0.22), (-0.20, 0.94, 0.16),
        (0.00, 0.905, 0.15), (0.14, 0.905, 0.16), (0.26, 0.93, 0.17), (0.38, 0.94, 0.18), (0.52, 0.93, 0.17), (0.64, 1.02, 0.17), (0.82, 1.06, 0.13), (0.98, 1.00, 0.06))
PAD = ((-1.00, 0.20), (-0.85, 0.42), (-0.50, 0.50), (0.00, 0.46), (0.45, 0.48), (0.75, 0.40), (0.95, 0.18))


def flat(name, col, alpha=1.0, strength=0.75):
    """Color plano, para que se lea como una marca y no como un material."""
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    e = N.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*col, 1); e.inputs['Strength'].default_value = strength
    d = N.new('ShaderNodeBsdfDiffuse'); d.inputs['Color'].default_value = (*col, 1); a = N.new('ShaderNodeMixShader'); a.inputs[0].default_value = 0.45; L.new(d.outputs[0], a.inputs[1]); L.new(e.outputs[0], a.inputs[2])
    t = N.new('ShaderNodeBsdfTransparent'); x = N.new('ShaderNodeMixShader'); x.inputs[0].default_value = alpha; o = N.new('ShaderNodeOutputMaterial')
    L.new(t.outputs[0], x.inputs[1]); L.new(a.outputs[0], x.inputs[2]); L.new(x.outputs[0], o.inputs['Surface']); return m


def add(col, name, vs, fs, m, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in vs], [], fs); me.materials.append(m); me.update()
    if smooth: me.shade_smooth()
    o = bpy.data.objects.new(name, me); col.objects.link(o); o.visible_shadow = False; return o


def tube(col, name, a, b, r, m, n=24):
    p = [V(a), V(b)]; up = V((0, 0, 1)) if abs((p[1] - p[0]).normalized().z) < 0.9 else V((0, 1, 0)); vs, fs = K.sweep_geom(p, K.transport_ups(p, up), K.prof_circle(r, n))[:2]
    return add(col, name, vs, fs, m)


def marks():
    """Lo que el piloto toca: puños, apoyos de los pies y asiento."""
    col = bpy.data.collections.new('Marks'); bpy.context.scene.collection.children.link(col); at = V((0, SY, SZ))
    cy, mg, ye = flat('Mark_Hands', (0.0, 0.55, 0.75)), flat('Mark_Feet', (0.75, 0.0, 0.42)), flat('Mark_Seat', (0.85, 0.55, 0.0))
    for s in (1, -1):
        f = lambda p: V((p.x * s, p.y, p.z)) + at; tube(col, 'Mark_Grip', f(RP.GRIP_IN + BAR), f(RP.GRIP_OUT + BAR), 0.0175, cy); c = f(RP.TREAD); tube(col, 'Mark_Peg', c - V((0.07, 0, 0)), c + V((0.07, 0, 0)), 0.013, mg)
    xs = np.linspace(1085, 1385, 16); vs, fs = [], []; z = lambda x: float(np.interp(x, [p[0] for p in RP.TOP], [p[1] for p in RP.TOP]))
    for d in (0, 26):
        for x in xs:
            for k in range(13): u = k / 6 - 1; vs.append(side(x, z(x) + d + 14 * abs(u) ** 3, 125 * u) + at)
    n = len(xs) * 13
    for i in range(len(xs) - 1):
        for k in range(12): a = i * 13 + k; q = (a, a + 1, a + 14, a + 13); fs += [q, tuple(n + j for j in q[::-1])]
        for k in (0, 12): a = i * 13 + k; b = a + 13; fs.append((a, b, n + b, n + a))
    for i in (0, len(xs) - 1):
        for k in range(12): a = i * 13 + k; fs.append((a, a + 1, n + a + 1, n + a))
    add(col, 'Mark_Seat', vs, fs, ye); return col


def volume(back, eye):
    """El sitio que puede ocupar la silla, y la línea de visión."""
    col = bpy.data.collections.new('Guide'); bpy.context.scene.collection.children.link(col); blue, red = flat('Guide_Volume', (0.02, 0.22, 0.95), 0.42), flat('Guide_Sight', (0.9, 0.0, 0.0), 1, 1.2)
    n = 32; ys = np.linspace(FREE[0][0], FREE[-1][0], 60); t = np.array(FREE); vs, fs = [], []
    for y in ys:
        zt, w = np.interp(y, t[:, 0], t[:, 1]), np.interp(y, t[:, 0], t[:, 2]); zb = back(0, y) + 0.02; zm, h = (zt + zb) / 2, max(0.02, (zt - zb) / 2)
        for k in range(n): a = 2 * np.pi * k / n; c, s = np.cos(a), np.sin(a); vs.append(V((w * np.sign(c) * abs(c) ** 0.6, y, zm + h * np.sign(s) * abs(s) ** 0.6)))
    for i in range(len(ys) - 1):
        for k in range(n): q = (k + 1) % n; fs.append((i * n + k, i * n + q, (i + 1) * n + q, (i + 1) * n + k))
    fs += [tuple(range(n))[::-1], tuple((len(ys) - 1) * n + k for k in range(n))]; add(col, 'Guide_Body', vs, fs, blue)
    p = np.array(PAD); ys = np.linspace(p[0, 0], p[-1, 0], 40); vs, fs = [], []
    for y in ys:
        w = np.interp(y, p[:, 0], p[:, 1])
        for k in range(21): x = w * (k / 10 - 1); vs.append(V((x, y, back(x, y) + 0.035)))
    for i in range(len(ys) - 1):
        for k in range(20): a = i * 21 + k; fs.append((a, a + 1, a + 22, a + 21))
    add(col, 'Guide_Pad', vs, fs, blue); L = 1.25
    tube(col, 'Guide_Sight', eye, eye + V((0, -L, -L * tan(rad(SIGHT)))), 0.006, red); return col


def slab(ob, y0, y1, name):
    """Rodaja del cuerpo del dragón entre dos planos, con el corte tapado: de frente y por detrás deja ver al piloto entero."""
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=2e-4); caps = []
    for y, s in ((y0, -1), (y1, 1)):
        g = bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=(0, y, 0), plane_no=(0, s, 0), clear_outer=True)
        f = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=[e for e in g['geom_cut'] if isinstance(e, bmesh.types.BMEdge)], normal=(0, s, 0)); caps += [q for q in f['geom'] if isinstance(q, bmesh.types.BMFace)]
    for q in caps: q.material_index = len(ob.data.materials); q.smooth = False
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in ob.data.materials: me.materials.append(m)
    me.materials.append(bpy.data.materials['Wing_Cut_Cap']); o = bpy.data.objects.new(name, me); bpy.data.collections['Neutral'].objects.link(o); return o


def neutral():
    """El Tyrant quieto, en la pose de enlace, entero y en las rodajas de las vistas de frente y por detrás."""
    from mathutils.bvhtree import BVHTree
    with bpy.data.libraries.load(os.path.join(C.PROYECTOS, 'tyrant_saddle.blend')) as (a, b): b.objects = ['Tyrant_Neutral', 'Tyrant_Wings_Cut']
    col = bpy.data.collections.new('Neutral'); bpy.context.scene.collection.children.link(col); full, cut = b.objects
    for o in (full, cut): col.objects.link(o); o.hide_render = True; o.hide_set(False)
    me = full.data; me.calc_loop_triangles(); p = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', p); bv = BVHTree.FromPolygons([tuple(x) for x in p.reshape(-1, 3)], [tuple(t.vertices) for t in me.loop_triangles])
    top = lambda x, y: (bv.ray_cast(V((x, y, 3)), V((0, 0, -1)))[0] or V((0, 0, -9))).z
    q = next(n for n in bpy.data.materials['Wing_Cut_Cap'].node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs; q['Base Color'].default_value = (0.030, 0.022, 0.020, 1); q['Specular IOR Level'].default_value = 0
    return {'full': full, 'cut': cut, 'front': slab(cut, -0.05, 1.05, 'Slab_Front'), 'rear': slab(cut, -1.60, 0.46, 'Slab_Rear')}, lambda x, y: max(top(x + d, y + e) for d in (-0.05, 0, 0.05) for e in (-0.05, 0, 0.05))


def backdrop(col=(0.62, 0.62, 0.62), strength=0.8):
    """Fondo gris claro liso; la luz ambiente va aparte."""
    w = bpy.data.worlds.new('Backdrop'); bpy.context.scene.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links
    amb = N['Background']; amb.inputs['Color'].default_value = (0.95, 0.97, 1, 1); amb.inputs['Strength'].default_value = strength
    bg = N.new('ShaderNodeBackground'); bg.inputs['Color'].default_value = (*col, 1); lp = N.new('ShaderNodeLightPath'); mix = N.new('ShaderNodeMixShader')
    L.new(lp.outputs['Is Camera Ray'], mix.inputs[0]); L.new(amb.outputs[0], mix.inputs[1]); L.new(bg.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], N['World Output'].inputs['Surface'])


def shot(name, dragon, view=None, at=None, look=None, lens=50, centre=(0, -0.15, 0.95), width=3.2, guide=False, res=(1920, 1080)):
    if ONLY and name not in ONLY: return
    for o in D.values(): o.hide_render = o is not D[dragon]
    bpy.data.collections['Guide'].hide_render = not guide
    skin = next(n for n in bpy.data.materials['Tyrant_Body'].node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); skin.inputs['Specular IOR Level'].default_value = 0 if view else 0.25   # de canto, las alas reflejan el fondo
    cam = C.camara('Cam_' + name); cd = cam.data; cd.clip_start, cd.clip_end = 0.05, 300
    if view: m = Matrix(ROT[view]); cam.location = V(centre) + m.col[2] * 60; cam.rotation_euler = m.to_euler(); cd.type = 'ORTHO'; cd.ortho_scale = width
    else: cam.location = V(at); cam.rotation_euler = (V(look) - V(at)).to_track_quat('-Z', 'Y').to_euler(); cd.type = 'PERSP'; cd.lens = lens
    k = 0.5 if DRAFT else 1; F.render(os.path.join(OUT, name + '.png'), int(res[0] * k), int(res[1] * k)); C.ok(name)


def sheet(name, names):
    """Cuatro láminas en una, a la misma escala."""
    f = [os.path.join(OUT, n + '.png') for n in names]
    if not all(os.path.exists(x) for x in f): return
    a = [F.pixels(x) for x in f]; F.save(np.concatenate([np.concatenate(a[:2], 1), np.concatenate(a[2:], 1)], 0), os.path.join(OUT, name + '.png')); C.ok(name)


def style(name, w=1280, h=900, gap=20):
    """Las seis referencias de estilo de Jorge en una hoja, para no pasar del límite de imágenes de Gemini."""
    d = os.path.join(C.RAIZ, 'source_assets', 'references', 'saddle', 'style_refs'); f = sorted(x for x in os.listdir(d) if x.startswith('ref_')) if os.path.isdir(d) else []
    if len(f) != 6 or ONLY: return
    cv = np.ones((2 * h + 3 * gap, 3 * w + 4 * gap, 4), np.float32)
    for i, x in enumerate(f):
        im = bpy.data.images.load(os.path.join(d, x), check_existing=False); k = min(w / im.size[0], h / im.size[1]); a, b = int(im.size[0] * k), int(im.size[1] * k); im.scale(a, b); p = np.empty(a * b * 4, np.float32); im.pixels.foreach_get(p)
        y, q = gap + (i // 3) * (h + gap) + (h - b) // 2, gap + (i % 3) * (w + gap) + (w - a) // 2; cv[y:y + b, q:q + a] = p.reshape(b, a, 4)[::-1]
    cv[..., 3] = 1; F.save(cv, os.path.join(OUT, name + '.png')); C.ok(name)


if __name__ == '__main__':
    o = dict(RP.RACE, bar=F.NEW_BAR); rig, seat, _ = F.load(o['bar'])
    for x in list(bpy.data.collections['Saddle_Proxy'].objects): bpy.data.objects.remove(x, do_unlink=True)
    seat.location = (0, SY, SZ); pose, origin, rep = RP.race_pose(o); rig.location = origin; pose.apply(rig); bpy.context.view_layer.update(); eye = seat.matrix_world @ rep['eyes']
    F.studio(24 if DRAFT else 128); backdrop(); marks(); D, back = neutral(); volume(back, eye); W = dict(centre=(0, -0.32, 1.00), width=2.85)
    shot('side', 'cut', 'side', **W); shot('top', 'full', 'top', **W); shot('front', 'front', 'front', **W); shot('rear', 'rear', 'rear', **W)
    P34 = dict(at=(2.9, -3.3, 2.5), look=(0, -0.22, 0.88), lens=45); R34 = dict(at=(2.8, 3.1, 2.5), look=(0, -0.12, 0.85), lens=45)
    shot('front_quarter', 'full', **P34); shot('rear_quarter', 'full', **R34)
    shot('guide_side', 'cut', 'side', guide=True, **W); shot('guide_top', 'full', 'top', guide=True, **W); shot('guide_front', 'front', 'front', guide=True, **W); shot('guide_quarter', 'full', guide=True, **P34)
    sheet('sheet_views', ('side', 'top', 'front', 'rear')); sheet('sheet_guide', ('guide_side', 'guide_top', 'guide_front', 'guide_quarter'))
    if not ONLY or 'first_person' in ONLY:
        for x in D.values(): x.hide_render = True
        bpy.data.collections['Guide'].hide_render = True; F.dragon(); F.sky(); F.ONLY = []; F.first_person('first_person', eye + F.CAM_BACK, res=(960, 540) if DRAFT else (1920, 1080))
        if '--check' in F.ARG: bpy.data.collections['Guide'].hide_render = False; F.first_person('check_first_person_volume', eye + F.CAM_BACK, res=(960, 540))
    style('sheet_style')
    if not ONLY:                                                                             # las seis que se suben a Gemini, en el orden en que las nombra el prompt
        import shutil
        up = C.carpeta(OUT, 'upload')
        for i, n in enumerate(('sheet_views', 'sheet_guide', 'front_quarter', 'rear_quarter', 'first_person', 'sheet_style')):
            if os.path.exists(os.path.join(OUT, n + '.png')): shutil.copy(os.path.join(OUT, n + '.png'), os.path.join(up, '%d_%s.png' % (i + 1, n)))
    if '--save' in F.ARG: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(C.PROYECTOS, 'saddle_pose_sheets.blend'))
