"""Cuerpo del piloto para Unity: UV por grupos de textura, horneado de mapas PBR y materiales con esas imágenes.

Uso:  node tools/blender/run.mjs tools/blender/pilot_body/bake_body.py [-- --res 4096] [--samples 16] [--only Coat,Gear] [--radd 0.12]
      [--patch]  solo el arreglo de la manga izquierda, sobre las texturas que ya haya
      [--nobake]  solo UV y materiales con las imágenes que ya haya en disco
      [--shots neck,q34,...]  vistas de revisión con los materiales horneados (baked_shots.png)
      [--compare]  con --shots, cada vista también con los materiales procedurales (procedural | horneado)
Lee:     <BLENDER_PROYECTOS>/pilot_body.blend (lo guarda build_body.py)
Guarda:  <BLENDER_PROYECTOS>/pilot_body_textures/<Grupo>_BaseColor|Normal|Roughness|Metallic|MetallicSmoothness.png
         <BLENDER_PROYECTOS>/pilot_body_baked.blend: la malla final para Unity (modificadores aplicados), con sus UV y un
         material horneado por grupo

Grupos (un juego de texturas cada uno, por material):
  Coat   abrigo, pechera, faldones, vivos de las costuras, borrego y cuello alto
  Gear   pantalón, botas, guantes, cinturón, bolsas, correas, cordones, suelas y manguera
  Metal  latón, hierro, esferas y agujas
Sin hornear: las costuras (hilo de color liso) y los cristales.
Normal map en formato OpenGL (Y+), el que usa Unity. MetallicSmoothness = metálico en RGB y suavidad (1 - rugosidad)
en A, como el mapa «Metallic» del material Lit de URP.
"""
import bpy, os, sys, time
import numpy as np
from math import radians as rad

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common
import steam_kit as K

def arg(name, default=None):
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if name not in a: return default
    i = a.index(name)
    return a[i + 1] if i + 1 < len(a) and not a[i + 1].startswith('--') else True

RES, SAMPLES = int(arg('--res', 4096)), int(arg('--samples', 16))
BLEND = os.path.join(common.PROYECTOS, 'pilot_body.blend')
OUT_BLEND = os.path.join(common.PROYECTOS, arg('--out', 'pilot_body_baked.blend'))
TEXDIR = os.path.join(common.PROYECTOS, 'pilot_body_textures')
OUT = common.carpeta(common.SALIDA, 'pilot_body')

SETS = {
    'Coat': {'Coat_Leather', 'Bib_Leather', 'Fur_Sheepskin', 'Knit_Black'},
    'Gear': {'Leather_Dark', 'Leather_Boot', 'Glove_Leather', 'Trousers_Cloth', 'Rubber_Sole', 'Hose_Rubber'},
    'Metal': {'Brass', 'Steel_Worn', 'Iron_Dark', 'Gauge_Face', 'Needle_Red', 'Black'},
}
# más resolución en lo que se ve en 1.ª persona (brazos y guantes sujetando el manillar)
BOOST = {'Gloves': 2.0, 'Glove_Cuffs': 1.6, 'Glove_Plates_L': 1.6, 'Glove_Plates_R': 1.6, 'Glove_Studs': 1.4, 'Arm_Hoses': 1.5,
         'Arm_Hose_Fittings': 1.5, 'Wrist_Gauge': 1.5, 'Wrist_Gauge_Face': 2.0, 'Armour_L': 1.25, 'Armour_R': 1.25,
         'Collar_Fur_Locks': 0.5}                                          # los mechones, a la mitad: casi no se ven de cerca
# el grano del cuero y la tela (relieve de ~0,2 mm) no cabe en el normal map: ese relieve perdido se pasa a rugosidad
RADD = float(arg('--radd', 0.12))
RADD_MATS = {'Coat_Leather', 'Bib_Leather', 'Leather_Dark', 'Leather_Boot', 'Glove_Leather', 'Trousers_Cloth', 'Knit_Black',
             'Rubber_Sole', 'Hose_Rubber'}
KINDS = (('BaseColor', 'Base Color', 'sRGB'), ('Roughness', 'Roughness', 'Non-Color'), ('Metallic', 'Metallic', 'Non-Color'))

def base(name): return name.split('.')[0]

def set_objects():
    groups = {k: [] for k in SETS}
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.hide_render or not ob.material_slots: continue
        names = {base(s.material.name) for s in ob.material_slots if s.material}
        for k, ms in SETS.items():
            if names & ms:
                if not names <= ms: common.info('!! %s mezcla materiales de grupos distintos: %s' % (ob.name, names))
                groups[k].append(ob)
    inside = {ob for v in groups.values() for ob in v}
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and not ob.hide_render and ob not in inside:
            common.info('  sin hornear: %s %s' % (ob.name, sorted({base(s.material.name) for s in ob.material_slots if s.material})))
    return groups

def edit_mode(objs):
    bpy.ops.object.mode_set(mode='OBJECT') if bpy.context.object and bpy.context.object.mode != 'OBJECT' else None
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objs: ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')

def unwrap(objs):
    """Smart UV en la malla base (los modificadores heredan las UV), misma densidad en todo el grupo, más en lo de
    1.ª persona, y todo empaquetado en un solo cuadrado 0-1."""
    t0 = time.time(); bpy.context.scene.tool_settings.use_uv_select_sync = True
    for ob in objs:                                                       # un solo mapa UV (algunas piezas traían otro)
        uvl = [u.name for u in ob.data.uv_layers]
        if len(uvl) > 1: common.info('  %s tenía %d mapas UV' % (ob.name, len(uvl)))
        for n in uvl:
            if n != 'UVSrc': ob.data.uv_layers.remove(ob.data.uv_layers[n])   # UVSrc: la que usa un material procedural (casco)
        u = ob.data.uv_layers.new(name='UVMap'); u.active = u.active_render = True
    edit_mode(objs)
    bpy.ops.uv.smart_project(angle_limit=rad(60), island_margin=0.0, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    for ob in objs:
        k = BOOST.get(ob.name)
        if k:
            uv = ob.data.uv_layers.active.data; a = np.empty(len(uv) * 2); uv.foreach_get('uv', a); uv.foreach_set('uv', a * k)
    edit_mode(objs)
    bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=0.0015, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    common.info('  UV: %d objetos en %.0f s' % (len(objs), time.time() - t0))

DUMMY = 'BAKE_DUMMY'

def dummy_material():
    """Material de descarte: las caras que no deben hornearse (capa interior y canto de Solidify) escriben en su imagen."""
    m = bpy.data.materials.get(DUMMY)
    if m: return m
    m = bpy.data.materials.new(DUMMY); m.use_nodes = True; nt = m.node_tree
    n = nt.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.new(DUMMY, 64, 64); nt.nodes.active = n
    return m

def apply_modifiers(objs):
    """Deja cada objeto con su malla final (la que irá a Unity), con las UV de la malla base. De cada Solidify, la capa que
    no se ve (y el canto) pasa al material de descarte para no pisar en el horneado a la cara de fuera, que comparte UV."""
    t0 = time.time(); dm = dummy_material()
    for ob in objs:
        sol = [m for m in ob.modifiers if m.type == 'SOLIDIFY' and m.show_render]
        if sol:
            n = len(ob.material_slots)
            for _ in range(n): ob.data.materials.append(dm)            # índices k → k + n: todos al de descarte
            for m in sol:
                m.material_offset_rim = n
                if m.offset > 0:                                          # la capa nueva queda fuera: se hornea esa
                    m.material_offset = -n
                    for pl in ob.data.polygons: pl.material_index += n
                else: m.material_offset = n
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in objs:
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        old = ob.data; ob.modifiers.clear(); ob.data = me
        if old.users == 0: bpy.data.meshes.remove(old)
    common.info('  modificadores aplicados en %.0f s' % (time.time() - t0))

def single_slot(ob, mat):
    """Un solo material (el horneado) para todo el objeto."""
    ob.data.materials.clear(); ob.data.materials.append(mat)
    ix = np.zeros(len(ob.data.polygons), np.int32); ob.data.polygons.foreach_set('material_index', ix); ob.data.update()

def principled(m):
    return next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)

def output(m):
    outs = [n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL']
    return next((n for n in outs if n.is_active_output), outs[0] if outs else None)

def emit_channel(m, socket, add=0.0):
    """La entrada «socket» del Principled pasa a emisión (para hornear su valor tal cual, más «add»); devuelve cómo deshacerlo."""
    nt = m.node_tree; P, O = principled(m), output(m); old = O.inputs['Surface'].links[0].from_socket if O.inputs['Surface'].links else None
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = 1.0; inp = P.inputs[socket]; extra = []
    src = inp.links[0].from_socket if inp.links else None
    if add and src is not None:
        ad = nt.nodes.new('ShaderNodeMath'); ad.operation = 'ADD'; ad.use_clamp = True; ad.inputs[1].default_value = add
        nt.links.new(src, ad.inputs[0]); src = ad.outputs[0]; extra.append(ad)
    if src is not None: nt.links.new(src, em.inputs['Color'])
    else:
        v = inp.default_value
        if add: v = min(1.0, v + add)
        em.inputs['Color'].default_value = tuple(v) if hasattr(v, '__len__') else (v, v, v, 1.0)
    nt.links.new(em.outputs['Emission'], O.inputs['Surface'])
    def undo():
        if old is not None: nt.links.new(old, O.inputs['Surface'])
        for x in [em] + extra: nt.nodes.remove(x)
    return undo

def white_emit(m):
    """Superficie blanca (para hornear la máscara de qué téxeles ocupa cada isla); devuelve cómo deshacerlo."""
    nt = m.node_tree; O = output(m); old = O.inputs['Surface'].links[0].from_socket if O.inputs['Surface'].links else None
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (1, 1, 1, 1)
    nt.links.new(em.outputs['Emission'], O.inputs['Surface'])
    def undo():
        if old is not None: nt.links.new(old, O.inputs['Surface'])
        nt.nodes.remove(em)
    return undo

def push_pull(a, mask):
    """Rellena los téxeles vacíos (fuera de las islas) con la media de los de alrededor, a todas las escalas: así el
    margen no pisa islas vecinas (el margen de Blender se hace objeto a objeto) y los mipmaps no traen negro."""
    levels = [(a, mask)]
    while levels[-1][0].shape[0] > 1:
        x, m = levels[-1]; h = x.shape[0] // 2
        xm = (x * m[..., None]).reshape(h, 2, h, 2, -1).sum((1, 3)); mm = m.reshape(h, 2, h, 2).sum((1, 3))
        levels.append((xm / np.maximum(mm, 1e-6)[..., None], (mm > 0).astype(np.float32)))
    up = levels[-1][0]
    for x, m in reversed(levels[:-1]):
        up = np.repeat(np.repeat(up, 2, 0), 2, 1); up = np.where(m[..., None] > 0, x, up)
    return up

def dilate(a, mask, iters):
    """Extiende cada isla desde su propio borde, píxel a píxel (media de los vecinos ya rellenos): los téxeles del borde
    y los huecos entre islas toman el valor de la isla más cercana, sin mezclar islas como haría push_pull."""
    a = a.copy(); m = mask.astype(bool).copy(); h, w = m.shape
    for _ in range(iters):
        ap = np.pad(a * m[..., None], ((1, 1), (1, 1), (0, 0))); mp = np.pad(m.astype(np.float32), 1)
        s = np.zeros_like(a); c = np.zeros((h, w), np.float32)
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                if dy == 1 and dx == 1: continue
                s += ap[dy:dy + h, dx:dx + w]; c += mp[dy:dy + h, dx:dx + w]
        new = (~m) & (c > 0)
        if not new.any(): break
        a[new] = s[new] / c[new][:, None]; m |= new
    return a, m.astype(np.float32)

def fill_img(im, mask):
    w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a)
    a, m = dilate(a.reshape(h, w, 4), mask, max(4, RES // 512))         # 8 píxeles a 4K
    a = push_pull(a, m); a[..., 3] = 1.0; im.pixels.foreach_set(a.ravel()); return a

def save_img(im, path):
    im.filepath_raw = path; im.file_format = 'PNG'; im.save(); return path

def bake_set(name, objs):
    t0 = time.time()
    mats = sorted({s.material for ob in objs for s in ob.material_slots if s.material and s.material.name != DUMMY}, key=lambda m: m.name)
    imgs = {}
    for kind, _, cs in KINDS + (('Normal', None, 'Non-Color'),):
        im = bpy.data.images.new('%s_%s' % (name, kind), RES, RES, alpha=False); im.colorspace_settings.name = cs; imgs[kind] = im
    tn = {}
    for m in mats:
        nt = m.node_tree; n = nt.nodes.new('ShaderNodeTexImage'); n.name = 'BAKE_TARGET'
        for x in nt.nodes: x.select = False
        n.select = True; nt.nodes.active = n; tn[m] = n
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objs: ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    sc = bpy.context.scene; bk = sc.render.bake; bk.margin = 0; bk.use_clear = True; bk.target = 'IMAGE_TEXTURES'
    # máscara: qué téxeles cubren las islas (sin margen; el relleno se hace después, de una vez, con push_pull)
    mk = bpy.data.images.new('%s_Mask' % name, RES, RES, alpha=False); mk.colorspace_settings.name = 'Non-Color'
    for m in mats: tn[m].image = mk
    undo = [white_emit(m) for m in mats]; sc.cycles.samples = 1; bpy.ops.object.bake(type='EMIT')
    for u in undo: u()
    a = np.empty(RES * RES * 4, np.float32); mk.pixels.foreach_get(a); mask = (a.reshape(RES, RES, 4)[..., 0] > 0.5).astype(np.float32)
    common.info('  %s: islas en el %.0f %% de la textura' % (name, 100 * mask.mean())); bpy.data.images.remove(mk)
    paths = {}; px = {}
    for kind, sock, _ in KINDS:
        for m in mats: tn[m].image = imgs[kind]
        undo = [emit_channel(m, sock, RADD if kind == 'Roughness' and base(m.name) in RADD_MATS else 0.0) for m in mats]
        sc.cycles.samples = {'BaseColor': SAMPLES, 'Roughness': SAMPLES, 'Metallic': 1}[kind]     # la suciedad (AO) necesita muestras
        bpy.ops.object.bake(type='EMIT')
        for u in undo: u()
        px[kind] = fill_img(imgs[kind], mask)
        paths[kind] = save_img(imgs[kind], os.path.join(TEXDIR, '%s_%s.png' % (name, kind)))
        common.info('  %s %s (%.0f s)' % (name, kind, time.time() - t0))
    for m in mats: tn[m].image = imgs['Normal']
    sc.cycles.samples = 4; bk.normal_space = 'TANGENT'
    bpy.ops.object.bake(type='NORMAL'); fill_img(imgs['Normal'], mask)
    paths['Normal'] = save_img(imgs['Normal'], os.path.join(TEXDIR, '%s_Normal.png' % name))
    for m in mats: m.node_tree.nodes.remove(tn[m])
    # metálico + suavidad para URP (RGB = metálico, A = 1 - rugosidad)
    ms = px['Metallic'].reshape(-1, 4).copy(); ms[:, 3] = 1.0 - px['Roughness'].reshape(-1, 4)[:, 0]
    im = bpy.data.images.new('%s_MetallicSmoothness' % name, RES, RES, alpha=True); im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(ms.ravel()); paths['MetallicSmoothness'] = save_img(im, os.path.join(TEXDIR, '%s_MetallicSmoothness.png' % name))
    common.ok('%s horneado en %.0f s' % (name, time.time() - t0))
    return paths

def baked_material(name):
    m = bpy.data.materials.new(name + '_Baked'); m.use_nodes = True; nt = m.node_tree; P = principled(m); L = nt.links
    def tex(kind, cs, x):
        p = os.path.join(TEXDIR, '%s_%s.png' % (name, kind))
        if not os.path.exists(p): return None
        im = bpy.data.images.load(p, check_existing=True); im.colorspace_settings.name = cs
        n = nt.nodes.new('ShaderNodeTexImage'); n.image = im; n.location = (x, 0); return n
    c = tex('BaseColor', 'sRGB', -600); r = tex('Roughness', 'Non-Color', -600); mt = tex('Metallic', 'Non-Color', -600); nm = tex('Normal', 'Non-Color', -900)
    if c:
        L.new(c.outputs['Color'], P.inputs['Base Color'])
        for x in nt.nodes: x.select = False
        c.select = True; nt.nodes.active = c                              # la que enseña el modo Solid con color «Texture»
        px = np.empty(len(c.image.pixels), np.float32); c.image.pixels.foreach_get(px); v = px.reshape(-1, 4)[::97, :3].mean(0) ** 2.2
        m.diffuse_color = (*[float(x) for x in v], 1)
    if r: L.new(r.outputs['Color'], P.inputs['Roughness'])
    if mt: L.new(mt.outputs['Color'], P.inputs['Metallic'])
    if nm:
        nn = nt.nodes.new('ShaderNodeNormalMap'); nn.location = (-300, -400); L.new(nm.outputs['Color'], nn.inputs['Color'])
        L.new(nn.outputs['Normal'], P.inputs['Normal'])
    return m

def render_setup(samples):
    """K.setup_render añade sus luces cada vez: se quitan antes las que haya, para no iluminar dos o tres veces."""
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']: bpy.data.objects.remove(o)
    K.setup_render(samples)

def check_source():
    """El .blend tiene que salir del build_body.py actual: si alguien guardó encima una versión vieja, no se hornea."""
    here = os.path.dirname(os.path.abspath(__file__)); want = common.sello(os.path.join(here, 'build_body.py'), K.__file__)
    if bpy.context.scene.get('build_hash') != want or bpy.data.version[:2] != bpy.app.version[:2]:
        t = 'pilot_body.blend no sale del build_body.py actual (guardado con Blender %d.%d): reconstruir antes de hornear' % bpy.data.version[:2]
        common.aviso(t)
        if not arg('--force'): raise SystemExit(1)

def tidy_file():
    """El .blend que abre Jorge: sin cámaras, luces ni ejes de las arrugas, rutas relativas y las vistas 3D con texturas."""
    for o in [o for o in bpy.data.objects if o.type in {'LIGHT', 'CAMERA', 'EMPTY'}]: bpy.data.objects.remove(o)
    bpy.data.orphans_purge(do_recursive=True)
    for im in bpy.data.images:
        if im.filepath and os.path.dirname(bpy.path.abspath(im.filepath)) == TEXDIR: im.filepath = bpy.path.relpath(bpy.path.abspath(im.filepath))
    for sc in bpy.data.screens:
        for sp in (sp for a in sc.areas for sp in a.spaces if sp.type == 'VIEW_3D'):
            sp.shading.color_type = 'TEXTURE'; sp.shading.type = 'MATERIAL'
    bpy.ops.object.select_all(action='DESELECT')

def patch_sleeve():
    """Manga izquierda, por encima del codo: unas caras salían horneadas como si estuvieran tapadas (manchas oscuras con aristas). Se copia
    ese trozo de la manga derecha, que es simétrica y está limpia, fundiendo el borde."""
    from mathutils import Vector as V
    from mathutils.bvhtree import BVHTree
    me = bpy.data.objects['Coat'].data; me.calc_loop_triangles(); co = np.array([v.co[:] for v in me.vertices]); uv = np.array([l.uv[:] for l in me.uv_layers.active.data]); T = me.loop_triangles
    tv = np.array([t.vertices[:] for t in T]); tl = np.array([t.loops[:] for t in T]); bv = BVHTree.FromPolygons(co.tolist(), tv.tolist()); C, R3 = np.array((0.305, -0.06, 1.238)), np.array((0.075, 0.060, 0.062)); P, X, Y = [], [], []
    for i in np.where((np.abs((co[tv].mean(1) - C) / R3) < 1.2).all(1))[0]:
        u = uv[tl[i]] * RES; M = np.array([u[0] - u[2], u[1] - u[2]]).T
        if abs(np.linalg.det(M)) < 1e-6: continue
        lo, hi = np.floor(u.min(0) - 2).astype(int), np.ceil(u.max(0) + 2).astype(int); x, y = (a.ravel() for a in np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1)))
        b = np.linalg.solve(M, (np.stack([x + .5, y + .5], 1) - u[2]).T).T; b = np.concatenate([b, 1 - b.sum(1, keepdims=True)], 1); h = 1.5 / max(1.0, np.sqrt(abs(np.linalg.det(M)))); k = (b > -h).all(1)      # 1,5 píxeles más allá del borde
        P.append(b[k] @ co[tv[i]]); X.append(x[k]); Y.append(y[k])
    P, X, Y = np.concatenate(P), np.concatenate(X), np.concatenate(Y); w = np.clip((1 - np.sqrt((((P - C) / R3) ** 2).sum(1))) / 0.18, 0, 1); k = w > 0; P, X, Y, w = P[k], X[k], Y[k], w[k]; q = np.empty((len(P), 2))
    for n, p in enumerate(P):
        loc, _, i, _ = bv.find_nearest(V((-p[0], p[1], p[2]))); a, b, c = co[tv[i]]; n0 = np.cross(b - a, c - a); d = (n0 @ n0); l = np.array(loc); g = np.array([np.cross(c - b, l - b) @ n0, np.cross(a - c, l - c) @ n0, np.cross(b - a, l - a) @ n0]) / d; q[n] = g @ uv[tl[i]]
    qx, qy = np.clip((q * RES).astype(int), 0, RES - 1).T
    for kind, ch in (('BaseColor', (0, 1, 2)), ('Roughness', (0, 1, 2)), ('MetallicSmoothness', (3,))):
        f = os.path.join(TEXDIR, 'Coat_%s.png' % kind); im = bpy.data.images.load(f); im.colorspace_settings.name = 'Non-Color' if kind != 'BaseColor' else 'sRGB'; a = np.empty(RES * RES * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(RES, RES, 4); s = a[qy, qx].copy()
        for c in ch: a[Y, X, c] = a[Y, X, c] * (1 - w) + s[:, c] * w
        im.pixels.foreach_set(a.ravel()); save_img(im, f); bpy.data.images.remove(im)
    common.ok('manga izquierda: %d téxeles copiados de la derecha' % len(P))

SHOTS = {
    'front': ((0.0, -4.2, 1.0), (0.0, 0.0, 0.95), 50), 'q34': ((1.6, -2.4, 1.4), (0.0, 0.0, 0.95), 50),
    'neck': ((0.35, -0.9, 1.65), (0.0, 0.0, 1.45), 60), 'belt': ((0.25, -1.0, 1.1), (0.0, 0.0, 1.0), 55),
    'hand_l': ((0.78, -0.30, 1.02), (0.43, -0.09, 0.93), 65), 'fp_l': ((0.66, 0.10, 1.40), (0.42, -0.08, 0.95), 40),
    'back_up': ((0.55, 1.15, 1.35), (0.05, 0.0, 1.18), 45), 'shin': ((0.32, -0.80, 0.45), (0.15, 0.0, 0.36), 60),
    'toe': ((0.45, -0.55, 0.22), (0.15, -0.08, 0.06), 50),
    'back_side': ((0.95, 0.30, 1.40), (0.0, 0.10, 1.30), 45), 'side': ((3.4, 0.0, 1.0), (0.0, 0.0, 0.93), 50),
    'side_l': ((1.15, 0.12, 1.48), (0.1, 0.02, 1.30), 45),
}

def shot(name, loc, target, lens, pre='b'):
    from mathutils import Vector as V
    sc = bpy.context.scene; cam = common.camara('cam_baked'); cam.data.lens = lens; cam.data.clip_start = 0.01
    cam.location = V(loc); cam.rotation_euler = (V(target) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.camera = cam
    sc.render.resolution_x = sc.render.resolution_y = 800; p = os.path.join(OUT, '%s_%s.png' % (pre, name)); sc.render.filepath = p
    bpy.ops.render.render(write_still=True); return p

# ------------------------------------------------------------------------------------------------------------ principal
def main():
    if arg('--patch'): bpy.ops.wm.open_mainfile(filepath=OUT_BLEND); return patch_sleeve()                  # solo el arreglo de la manga, sobre las texturas que ya hay
    bpy.ops.wm.open_mainfile(filepath=BLEND); check_source()
    sh = arg('--shots'); sh = sh.split(',') if sh and sh is not True else []
    RS = int(arg('--rsamples', 48))
    if sh and arg('--compare'):                                               # las mismas vistas con los materiales procedurales
        render_setup(RS); before = [shot(n, *SHOTS[n], pre='p') for n in sh]
    render_setup(SAMPLES)
    os.makedirs(TEXDIR, exist_ok=True)
    groups = set_objects(); only = arg('--only')
    for name, objs in groups.items():
        if only and only is not True and name not in only.split(','): continue
        common.info('%s: %d objetos' % (name, len(objs)))
        unwrap(objs); apply_modifiers(objs)
        if not arg('--nobake'): bake_set(name, objs)
        bm = baked_material(name)
        for ob in objs: single_slot(ob, bm)
    if not arg('--nobake') and (not only or 'Coat' in str(only)): patch_sleeve()
    tidy_file(); vis = [o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render]
    common.info('triángulos: %d; con modificadores sin aplicar: %s' % (common.triangulos(vis), [o.name for o in vis if o.modifiers]))
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True); common.ok('guardado ' + OUT_BLEND)
    if sh:
        render_setup(RS)
        ps = [shot(n, *SHOTS[n]) for n in sh]
        if arg('--compare'): ps = [x for pair in zip(before, ps) for x in pair]     # procedural | horneado, por filas
        K.sheet(ps, os.path.join(OUT, 'baked_shots.png'), 600, 2 if arg('--compare') else min(3, len(ps)))
        common.ok('vistas: baked_shots.png')

if not globals().get('BAKE_NO_MAIN'): main()
