"""Hornea la silla definitiva y la deja lista para Unity (18-dic-2026).
  node tools/blender/run.mjs tools/blender/saddle/bake_saddle.py [-- --res 4096] [--samples 16] [--nobake]
Lee     <BLENDER_PROYECTOS>/saddle_hd.blend (detail_saddle.py): «Saddle_Hi» (alta) y «Saddle_Lo» (ligera).
Guarda  <BLENDER_PROYECTOS>/saddle_textures/Saddle_Hard|Saddle_Soft_BaseColor|Normal|Mask.png y Saddle_Hard_Emission.png
          (Mask: R metálico, G oclusión, A suavidad: sirve a la vez de mapa metálico y de oclusión en el Lit de URP; normales OpenGL)
        <BLENDER_PROYECTOS>/saddle_v2.fbx   una malla («TyrantSaddle»), ya en triángulos y con tangentes, dos materiales (Hard: metales y laca; Soft:
          cuero, borrego y tela) y tres UV: la de textura; «Attach» (u = pieza, v = cómo va sujeta, ver MODES) y «Follow» (cuánto sigue a la piel)
        <BLENDER_PROYECTOS>/saddle_v2.json  piezas, modos y los dos medidores (sitio, normal, «arriba», radio y fondo), para TyrantSaddleBuilder
        <BLENDER_PROYECTOS>/saddle_baked.blend  la ligera con sus texturas, para mirarla
Cómo: cada pieza se hornea con su grupo lejos de los demás (así ninguna se «imprime» en la de al lado); la sombra que se dan entre ellas se hornea
aparte, con la silla montada, y va en la oclusión."""
import bpy, os, sys, json, time
import numpy as np
from math import radians as rad, ceil
from mathutils import Vector as V
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import common as C, steam_kit as K

A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
arg = lambda k, d: type(d)(A[A.index(k) + 1]) if k in A else d
RES, SPP = arg('--res', 4096), arg('--samples', 16); P_ = lambda *a: os.path.join(C.PROYECTOS, *a); TEX = P_('saddle_textures'); os.makedirs(TEX, exist_ok=True)

# cómo va sujeta cada pieza; lo que no esté aquí, rígido (ver SaddleMount en Unity)
MODES = ('rigid', 'pad', 'shell', 'strap', 'tether')
PREFIX = (('Pad_', 'pad'), ('Strap_Front', 'tether'), ('Strap', 'strap'))
mode_of = lambda n: next((m for p, m in PREFIX if n.startswith(p)), 'rigid')
# cuánto sale el rayo por fuera de la ligera y cuánto busca hacia dentro (m), por clase de pieza
CLASSES = dict(fleece=(0.0165, 0.040), big=(0.0110, 0.034), small=(0.0055, 0.020))
class_of = lambda g: 'fleece' if g == 'fleece' else 'big' if g in ('hull', 'seat', 'pad', 'cowl1', 'cowl2', 'cowl3', 'cowl4', 'beak') else 'small'
SETS = ('hard', 'soft'); NAME = {'hard': 'Saddle_Hard', 'soft': 'Saddle_Soft'}


def pick(objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def uv_get(me): a = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get('uv', a); return a.reshape(-1, 2)


def density(me, uv):
    """Metros por unidad de UV de una malla (raíz de área real entre área en UV)."""
    me.calc_loop_triangles(); n = len(me.loop_triangles); t = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('loops', t); v = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('vertices', v); co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co)
    p, q = co.reshape(-1, 3)[v].reshape(-1, 3, 3).astype(float), uv[t].reshape(-1, 3, 2).astype(float); a3 = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum() / 2; e, f = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; return a3, np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]).sum() / 2


# ------------------------------------------------------------------------------- la ligera: UV, triángulos y una malla por juego de texturas
def prepare():
    sc = bpy.context.scene; lo = list(bpy.data.collections['Saddle_Lo'].objects); smart = [o for o in lo if o.get('smart')]; pieces = []
    for o in smart:
        if not o.data.uv_layers: o.data.uv_layers.new(name='UVMap')
    pick(smart); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=rad(60), island_margin=0.001, scale_to_bounds=False); bpy.ops.object.mode_set(mode='OBJECT')
    groups = sorted({o['group'] for o in lo}); w = int(ceil(len(groups) ** 0.5)); off = {g: np.array([(i % w) * 1.9, (i // w) * 3.0, 0.0]) for i, g in enumerate(groups)}
    for i, o in enumerate(lo):
        me = o.data; uv = uv_get(me); a3, a2 = density(me, uv); k = float(o.get('boost', 1.0)) * ((a3 / max(a2, 1e-12)) ** 0.5 if o.get('smart') else 1.0); me.uv_layers[0].data.foreach_set('uv', (uv * k).ravel().astype(np.float32)); me.uv_layers[0].name = 'UVMap'
        mode = mode_of(o.name); n = len(me.loops); co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); c = co.reshape(-1, 3).mean(0); pieces.append(dict(name=o.name, mode=mode, centre=[round(float(x), 4) for x in c]))
        me.uv_layers.new(name='Attach').data.foreach_set('uv', np.tile(np.array([i, MODES.index(mode)], np.float32), n)); fa = me.attributes.get('Follow'); f = np.zeros(len(me.vertices), np.float32)
        if fa: fa.data.foreach_get('value', f); me.attributes.remove(fa)                                                       # (antes de crear la UV: con el nombre ocupado, saldría «Follow.001»)
        elif mode == 'tether': raise SystemExit('%s: sin «Follow»' % o.name)
        li = np.empty(n, np.int32); me.loops.foreach_get('vertex_index', li); me.uv_layers.new(name='Follow').data.foreach_set('uv', np.stack([f[li], 0 * f[li]], 1).ravel())
        x = off[o['group']]; a = me.attributes.new('Explode', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', np.tile(x.astype(np.float32), len(me.vertices))); a = me.attributes.new('Class', 'INT', 'FACE'); a.data.foreach_set('value', np.full(len(me.polygons), list(CLASSES).index(class_of(o['group'])), np.int32))
        me.materials.clear()
    out = {}; by = {s: [o for o in lo if o['set'] == s] for s in SETS}
    for s in SETS:
        pick(by[s]); bpy.ops.object.join(); o = bpy.context.view_layer.objects.active; o.name = o.data.name = NAME[s]; t0 = time.time()
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.quads_convert_to_tris(quad_method='BEAUTY', ngon_method='BEAUTY'); bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=0.0014, shape_method='CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT'); o.data.uv_layers.active_index = 0; o.data.uv_layers[0].active_render = True
        uv = uv_get(o.data); a3, a2 = density(o.data, uv); out[s] = o; C.ok('%s: %d triángulos, %.2f m², UV al %.0f %%, %.0f píxeles por metro (en %.0f s); caja %s %s' % (NAME[s], C.triangulos([o]), a3, a2 * 100, RES * (a2 / a3) ** 0.5, time.time() - t0, uv.min(0).round(3), uv.max(0).round(3)))
    for o in bpy.data.collections['Saddle_Hi'].objects: o.location = off[o['group']]
    return out, pieces


def merge_high():
    """La alta, en pocas mallas: Blender lanza el rayo de cada píxel contra cada objeto, y con 600 no acababa nunca. Clave: (grupos con blando, clase)."""
    t0 = time.time(); hi = list(bpy.data.collections['Saddle_Hi'].objects); mod = [o for o in hi if o.modifiers]; pick(mod); bpy.ops.object.convert(target='MESH'); bpy.context.view_layer.update(); by = {}
    for o in hi: by.setdefault((tuple(s for s in SETS if o['group'] in GROUPS[s]), class_of(o['group'])), []).append(o)
    out = {}
    for k, objs in by.items(): pick(objs); bpy.ops.object.join(); o = bpy.context.view_layer.objects.active; o.name = 'Hi_%s_%s' % ('_'.join(k[0]), k[1]); out[k] = o; C.info('%s: %d piezas, %d triángulos (%.0f s)' % (o.name, len(objs), C.triangulos([o]), time.time() - t0))
    return out


# ------------------------------------------------------------------------------- horneado
def image(name, res, cs='Non-Color', fl=False): im = bpy.data.images.new(name, res, res, alpha=True, float_buffer=fl); im.colorspace_settings.name = cs; im.generated_color = (0, 0, 0, 0); return im
def pixels(im): a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a); return a.reshape(im.size[1], im.size[0], 4)


def principled(m): return next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)


class Channel:
    """Cada material de la alta, con lo que toque en emisión: color, (rugosidad, metálico, 1) o brillo."""
    def __init__(self, kind): self.kind = kind; self.undo = []
    def __enter__(self):
        for m in bpy.data.materials:
            if not m.use_nodes or not principled(m): continue
            nt = m.node_tree; P = principled(m); O = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output); old = O.inputs['Surface'].links[0].from_socket; em = nt.nodes.new('ShaderNodeEmission'); new = [em]
            def feed(sock, to): nt.links.new(sock.links[0].from_socket, to) if sock.links else setattr(to, 'default_value', sock.default_value)
            if self.kind == 'color': feed(P.inputs['Base Color'], em.inputs['Color'])
            elif self.kind == 'glow':
                if m.name.startswith(('Lamp_Amber', 'Furnace_Ember')): feed(P.inputs['Emission Color'], em.inputs['Color'])
                else: em.inputs['Color'].default_value = (0, 0, 0, 1)
            else: c = nt.nodes.new('ShaderNodeCombineColor'); new.append(c); feed(P.inputs['Roughness'], c.inputs[0]); feed(P.inputs['Metallic'], c.inputs[1]); c.inputs[2].default_value = 1.0; nt.links.new(c.outputs[0], em.inputs['Color'])
            nt.links.new(em.outputs[0], O.inputs['Surface']); self.undo.append((nt, old, O, new))
    def __exit__(self, *a):
        for nt, old, O, new in self.undo: nt.links.new(old, O.inputs['Surface']); [nt.nodes.remove(n) for n in new]


def target_material(name): m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.name = 'TARGET'; m.node_tree.nodes.active = n; n.select = True; return m


def exploded(o, s):
    """La ligera en sus sitios separados, una malla por clase de pieza."""
    out = {}; me = o.data; cls = np.empty(len(me.polygons), np.int32); me.attributes['Class'].data.foreach_get('value', cls)
    for k, c in enumerate(CLASSES):
        if not (cls == k).any(): continue
        q = o.copy(); q.data = me.copy(); bpy.context.scene.collection.objects.link(q); q.name = 'Bake_%s_%s' % (s, c); d = q.data; e = np.empty(len(d.vertices) * 3, np.float32); d.attributes['Explode'].data.foreach_get('vector', e); co = np.empty_like(e); d.vertices.foreach_get('co', co); d.vertices.foreach_set('co', co + e)
        import bmesh; bm = bmesh.new(); bm.from_mesh(d); L = bm.faces.layers.int['Class']; bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[L] != k], context='FACES'); bm.to_mesh(d); bm.free(); d.materials.clear(); d.materials.append(o.data.materials[0]); out[c] = q
    return out


def dilate(a, m, it):
    """Extiende lo horneado hacia fuera de las islas, píxel a píxel, con la media de los vecinos ya llenos."""
    a = a.copy(); m = m.copy(); h, w = m.shape
    for _ in range(it):
        s = np.zeros_like(a); c = np.zeros((h, w), np.float32); am = a * m[..., None]; mf = m.astype(np.float32)
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)): s += np.roll(am, d, ax); c += np.roll(mf, d, ax)
        new = ~m & (c > 0)
        if not new.any(): break
        a[new] = s[new] / c[new][:, None]; m |= new
    return a, m


def fill(a, m, it=24):
    """Rellena con la isla más cercana y, lo que quede lejos, con la media de la zona (para que los mipmaps no traigan negro)."""
    a, m = dilate(a, m, it); lv = [(a, m.astype(np.float32))]
    while lv[-1][0].shape[0] > 1: x, k = lv[-1]; h = x.shape[0] // 2; xm = (x * k[..., None]).reshape(h, 2, h, 2, -1).sum((1, 3)); mm = k.reshape(h, 2, h, 2).sum((1, 3)); lv.append((xm / np.maximum(mm, 1e-6)[..., None], (mm > 0).astype(np.float32)))
    up = lv[-1][0]
    for x, k in reversed(lv[:-1]): up = np.repeat(np.repeat(up, 2, 0), 2, 1); up = np.where(k[..., None] > 0, x, up)
    return up


def save(name, a, cs='Non-Color'):
    im = image(name, a.shape[0], cs); im.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel()); im.filepath_raw = os.path.join(TEX, name + '.png'); im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)


def bake(lo):
    sc = bpy.context.scene; K.setup_render(SPP); sc.render.engine = 'CYCLES'; sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False; bk = sc.render.bake; bk.margin = 0; bk.target = 'IMAGE_TEXTURES'; sc.render.use_persistent_data = True; hi = merge_high()
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']: bpy.data.objects.remove(o)
    for s in SETS: lo[s].data.materials.clear(); lo[s].data.materials.append(target_material('Target_' + s))
    maps = {}
    for s in SETS:
        t0 = time.time(); parts = exploded(lo[s], s); tn = lo[s].data.materials[0].node_tree.nodes['TARGET']; R = maps[s] = {}; im = {}
        for o in lo.values(): o.hide_render = True
        for kind in ('color', 'rmh', 'normal', 'ao') + (('glow',) if s == 'hard' else ()): im[kind] = image('%s_%s' % (s, kind), RES, 'sRGB' if kind in ('color', 'glow') else 'Non-Color')
        for c, q in parts.items():
            for k, o in hi.items(): o.hide_render = not (k[1] == c and s in k[0])
            src = [o for o in hi.values() if not o.hide_render]; pick([q] + src); bpy.context.view_layer.objects.active = q; ext, ray = CLASSES[c]; args = dict(use_selected_to_active=True, use_cage=True, cage_extrusion=ext, max_ray_distance=ray, use_clear=False, margin=0)
            for o in parts.values(): o.hide_render = o is not q
            for kind in im:
                tn.image = im[kind]; sc.cycles.samples = {'color': SPP, 'rmh': SPP, 'normal': 8, 'ao': 48, 'glow': 4}[kind]; sc.world.light_settings.distance = 0.02
                if kind == 'normal': bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', **args)
                elif kind == 'ao': bpy.ops.object.bake(type='AO', **args)
                else:
                    with Channel(kind): bpy.ops.object.bake(type='EMIT', **args)
                print('     %s %s %s: %.0f s' % (s, c, kind, time.time() - t0), flush=True)
            C.info('%s · %s: %d piezas en alta (%.0f s)' % (NAME[s], c, len(src), time.time() - t0))
        R.update({k: pixels(i) for k, i in im.items()}); [bpy.data.images.remove(i) for i in im.values()]; [bpy.data.objects.remove(q) for q in parts.values()]
    # la sombra entre piezas, con la silla montada
    for o in hi.values(): o.hide_render = True
    t0 = time.time(); pick(list(lo.values())); sc.cycles.samples = 64; sc.world.light_settings.distance = 0.30
    for s in SETS: lo[s].hide_render = False; i = image(s + '_montada', RES); lo[s].data.materials[0].node_tree.nodes['TARGET'].image = i
    bpy.ops.object.bake(type='AO', use_selected_to_active=False, use_clear=True, margin=0)
    for s in SETS: i = lo[s].data.materials[0].node_tree.nodes['TARGET'].image; maps[s]['montada'] = pixels(i); bpy.data.images.remove(i)
    C.info('oclusión de la silla montada (%.0f s)' % (time.time() - t0))
    for s in SETS:
        R = maps[s]; isl = R['montada'][..., 3] > 0.5; hit = R['rmh'][..., 2] > 0.5; C.info('%s: islas en el %.0f %%; sin encontrar la alta, el %.2f %%' % (NAME[s], 100 * isl.mean(), 100 * (isl & ~hit).sum() / isl.sum()))
        one = lambda a: np.concatenate([a[..., :3], np.ones_like(a[..., :1])], -1); col = fill(one(R['color']), hit); save(NAME[s] + '_BaseColor', col, 'sRGB'); nm = R['normal'].copy(); nm = fill(one(nm), hit); save(NAME[s] + '_Normal', nm)
        rm, ao, mo = fill(one(R['rmh']), hit), fill(one(R['ao']), hit), fill(one(R['montada']), isl); occ = np.clip(ao[..., 0], 0, 1) * np.clip(0.12 + 0.88 * mo[..., 0], 0, 1); save(NAME[s] + '_Mask', np.stack([rm[..., 1], occ, np.zeros_like(occ), 1 - rm[..., 0]], -1))
        if 'glow' in R: g = fill(one(R['glow']), hit); n = RES // 2; g = g.reshape(n, 2, n, 2, 4).mean((1, 3)); save(NAME[s] + '_Emission', g, 'sRGB')
        C.ok('%s: texturas guardadas' % NAME[s])


# ------------------------------------------------------------------------------- resultado
def baked_material(s):
    m = bpy.data.materials.new(NAME[s]); m.use_nodes = True; nt = m.node_tree; P = principled(m); L = nt.links
    def tex(k, cs): p = os.path.join(TEX, '%s_%s.png' % (NAME[s], k)); n = nt.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(p); n.image.colorspace_settings.name = cs; n.image.alpha_mode = 'CHANNEL_PACKED'; return n
    c, k, n = tex('BaseColor', 'sRGB'), tex('Mask', 'Non-Color'), tex('Normal', 'Non-Color'); sp = nt.nodes.new('ShaderNodeSeparateColor'); L.new(k.outputs['Color'], sp.inputs[0]); L.new(sp.outputs[0], P.inputs['Metallic']); L.new(K.mathn(nt, 'SUBTRACT', 1.0, k.outputs['Alpha']), P.inputs['Roughness']); L.new(c.outputs['Color'], P.inputs['Base Color'])
    nn = nt.nodes.new('ShaderNodeNormalMap'); L.new(n.outputs['Color'], nn.inputs['Color']); L.new(nn.outputs['Normal'], P.inputs['Normal'])
    if s == 'hard': e = tex('Emission', 'sRGB'); L.new(e.outputs['Color'], P.inputs['Emission Color']); P.inputs['Emission Strength'].default_value = 3.0
    for x in nt.nodes: x.select = False
    c.select = True; nt.nodes.active = c; return m


def export(lo, pieces, gauges):
    for s in SETS:
        me = lo[s].data; lo[s].hide_render = False; me.materials.clear(); me.materials.append(baked_material(s))
        for a in ('Explode', 'Class'): me.attributes.remove(me.attributes[a])
    pick([lo['hard'], lo['soft']]); bpy.ops.object.join(); o = bpy.context.view_layer.objects.active; o.name = o.data.name = 'TyrantSaddle'; n = C.triangulos([o])
    bpy.ops.export_scene.fbx(filepath=P_('saddle_v2.fbx'), use_selection=True, object_types={'MESH'}, apply_scale_options='FBX_SCALE_ALL', axis_forward='-Z', axis_up='Y', mesh_smooth_type='OFF', use_tspace=True, path_mode='STRIP', bake_anim=False); C.ok('FBX: %d piezas, %d triángulos, materiales %s (%.1f MB)' % (len(pieces), n, [m.name for m in o.data.materials], os.path.getsize(P_('saddle_v2.fbx')) / 1e6))
    old = json.load(open(P_('saddle_v1.json'), encoding='utf-8')); co = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', co); co = co.reshape(-1, 3); r = lambda a: [round(float(x), 5) for x in a]
    for g in gauges: g.update(centre=r(g['centre']), normal=r(g['normal']), up=r(g['up']))
    info = dict(fbx='saddle_v2.fbx', axes=old['axes'], modes=list(MODES), pieces=pieces, gauges=gauges, saddle_min=r(co.min(0)), saddle_max=r(co.max(0)), tyrant=old['tyrant'])
    with open(P_('saddle_v2.json'), 'w', encoding='utf-8') as f: json.dump(info, f, ensure_ascii=False, indent=1)
    return o


bpy.ops.wm.open_mainfile(filepath=P_('saddle_hd.blend')); gauges = json.loads(bpy.context.scene['gauges'])
GROUPS = {s: {o['group'] for o in bpy.data.collections['Saddle_Lo'].objects if o['set'] == s} for s in SETS}                 # (grupos con piezas de los dos juegos: la alta entera en los dos)
lo, pieces = prepare()
if '--nobake' not in A: bake(lo)
for o in list(bpy.data.collections['Saddle_Hi'].objects): bpy.data.objects.remove(o)
o = export(lo, pieces, gauges); bpy.data.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=P_('saddle_baked.blend'), compress=True); C.ok('guardado saddle_baked.blend')
