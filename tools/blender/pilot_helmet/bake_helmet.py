"""Casco del piloto para Unity: malla final, UV, mapas PBR horneados, visera y piñones que giran y mangueras con huesos.

Uso:  node tools/blender/run.mjs tools/blender/pilot_helmet/bake_helmet.py [-- --res 4096] [--samples 16] [--only Helmet_Metal]
      [--nobake]  sin hornear, con las imágenes que ya haya en disco
      [--export]  solo repasa y exporta el pilot_helmet_baked.blend que ya haya
      [--shots side,q34 [--compare]]  vistas de revisión (helmet_baked.png); con --compare, también las del casco sin hornear
Lee:     <BLENDER_PROYECTOS>/pilot_helmet.blend (lo guarda build_helmet.py)
Guarda:  <BLENDER_PROYECTOS>/pilot_helmet_textures/Helmet_Leather_*.png y Helmet_Metal_*.png
         <BLENDER_PROYECTOS>/pilot_helmet_baked.blend y pilot_helmet.fbx

Árbol (mismo origen que el casco: el eje de la visera):
  Pilot_Helmet            raíz; en Blender, la propiedad «visor_open» (0-1) abre la visera
    Helmet_Body           todo lo fijo
    Visor_Pivot           gira en X: -58 grados = visera abierta
      Visor_Frame, Visor_Glass
    Gear_Pinion_L, _R     giran en X al revés y 14/8 más deprisa
    Hose_Rig              huesos Hose_L_0…6 y Hose_R_0…6 (sueltos, de la orejera a la boquilla; el primero y el último van fijos al casco)
      Helmet_Hoses        mangueras, pesadas a esos huesos
Cristal de la visera: con la textura de visor_wear.py (rayaduras y manchas); su segunda UV lleva lo lejos que está el marco y qué cara es la de dentro.
Sin hornear: cristales, luz ámbar e hilo de las costuras (materiales lisos, se crean en Unity).
"""
import ast, bpy, os, re, sys
import numpy as np
from math import radians as rad
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); TB = os.path.dirname(HERE); sys.path.insert(0, TB)
import common
def load(path, **env): g = dict(env, __file__=path, __name__='lib'); exec(compile(open(path, encoding='utf-8').read(), path, 'exec'), g); return g
B = load(os.path.join(TB, 'pilot_body', 'bake_body.py'), BAKE_NO_MAIN=True); arg = B['arg']
TEX = os.path.join(common.PROYECTOS, 'pilot_helmet_textures'); OUT_BLEND = os.path.join(common.PROYECTOS, 'pilot_helmet_baked.blend'); FBX = os.path.join(common.PROYECTOS, 'pilot_helmet.fbx')
B['TEXDIR'] = TEX; B['OUT'] = common.carpeta(common.SALIDA, 'pilot_helmet'); B['BOOST'] = {'Side_Grille_L': 1.8, 'Side_Grille_R': 1.8, 'Gauge_Face': 2.0, 'Gauge_Marks': 2.0, 'Gauge_Needle': 2.0, 'Gauge_Brass': 1.4}
B['SETS'] = {'Helmet_Leather': {'Leather', 'Leather_Dark', 'Leather_Quilted', 'Leather_Pad', 'Hose'},
             'Helmet_Metal': {'Brass', 'Steel_Worn', 'Iron_Dark', 'Copper', 'Gauge_Face', 'Needle_Red', 'Black', 'Mesh_Grille'}}
B['RADD_MATS'] = {'Leather', 'Leather_Dark', 'Leather_Quilted', 'Leather_Pad', 'Hose'}
B['SHOTS'] = {'side': ((1.1, -0.02, -0.04), (0, -0.02, -0.04), 70), 'q34': ((0.75, -0.95, 0.25), (0, -0.02, -0.04), 85), 'back': ((-0.65, 0.95, 0.35), (0, 0.0, -0.03), 85),
              'front': ((0, -1.2, -0.02), (0, 0, -0.05), 80), 'near': ((0.42, -0.26, 0.06), (0.10, -0.02, -0.03), 60), 'inside': ((0.02, -0.06, -0.60), (0, 0.0, 0.0), 45)}
HOSE_N = 7                                                                                   # huesos por manguera
D = None                                                                                     # bpy.data.objects, una vez abierto el archivo

def game_mesh():
    """Malla final con los modificadores aplicados. La calota y los cojines de la cresta, sin la subdivisión extra (con 5 mm por cara ya son lisos)."""
    for n in ('Shell', 'Spine_Pads'): next(m for m in D[n].modifiers if m.type == 'SUBSURF').levels = 0
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    for ob in [o for o in D if o.type == 'MESH']:
        if ob.modifiers: me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); ob.modifiers.clear(); ob.data = me
        if any(s.material and s.material.name == 'Mesh_Grille' for s in ob.material_slots): ob.data.uv_layers.active.name = 'UVSrc'
    nt = bpy.data.materials['Mesh_Grille'].node_tree; tc = next(n for n in nt.nodes if n.type == 'TEX_COORD'); u = nt.nodes.new('ShaderNodeUVMap'); u.uv_map = 'UVSrc'
    for l in [l for l in nt.links if l.from_node == tc and l.from_socket.name == 'UV']: nt.links.new(u.outputs['UV'], l.to_socket)

def mark_inner():
    """Cristal de la visera: en la segunda UV, y = 1 en la cara de dentro (la que ve el piloto); el juego no le pone los reflejos del cielo."""
    me = D['Visor_Glass'].data; uv = me.uv_layers['Wear'].data; c = V((0.0, -0.060, -0.040)); n = 0
    for p in me.polygons:
        inner = p.normal.dot(p.center - c) < 0; n += inner
        for i in p.loop_indices: uv[i].uv.y = float(inner)
    common.info('cristal: %d de %d caras, las de dentro' % (n, len(me.polygons)))

def join(names, name, parent):
    obs = [D[n] for n in names]; bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]; bpy.ops.object.join(); o = obs[0]; o.name = o.data.name = name; return o

def hoses(root, col):
    """Cadena de huesos sueltos por manguera, con pesos suaves entre vecinos: en Unity bastará con mover cada hueso a su punto."""
    HOSE = ast.literal_eval(re.search(r'^HOSE = (.*)$', open(os.path.join(HERE, 'build_helmet.py'), encoding='utf-8').read(), re.M).group(1)); ob = D['Helmet_Hoses']; arm = bpy.data.armatures.new('Hose_Rig'); rg = bpy.data.objects.new('Hose_Rig', arm); col.objects.link(rg); rg.parent = root
    bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = rg; rg.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
    me = ob.data; co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); names = []; W = {}
    for sgn, s in ((1, 'L'), (-1, 'R')):
        p = np.array([q[:] for q in B['K'].catmull([V((sgn * x, y, z)) for x, y, z in HOSE], 32)]); d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); t = np.linspace(0, d[-1], HOSE_N); K = np.stack([np.interp(t, d, p[:, k]) for k in range(3)], 1)
        for i in range(HOSE_N):
            b = arm.edit_bones.new('Hose_%s_%d' % (s, i)); b.head = V(K[i]); b.tail = V(K[i] + (K[i + 1] - K[i] if i < HOSE_N - 1 else K[i] - K[i - 1])); b.align_roll(V((0, 0, 1))); names.append(b.name)
        v = np.where(co[:, 0] * sgn > 0)[0]; near = np.array([np.argmin(((p - c) ** 2).sum(1)) for c in co[v]]); u = d[near] / d[-1] * (HOSE_N - 1); i0 = np.clip(np.floor(u).astype(int), 0, HOSE_N - 2); f = u - i0; f = f * f * (3 - 2 * f)
        for k in range(HOSE_N): w = np.where(i0 == k, 1 - f, 0) + np.where(i0 + 1 == k, f, 0); W['Hose_%s_%d' % (s, k)] = (v, w)
    bpy.ops.object.mode_set(mode='OBJECT'); arm.display_type = 'STICK'
    for n in names:
        g = ob.vertex_groups.new(name=n); v, w = W[n]
        for i, x in zip(v, w):
            if x > 0.002: g.add([int(i)], float(x), 'REPLACE')
    ob.parent = rg; ob.matrix_parent_inverse = Matrix(); m = ob.modifiers.new('Armature', 'ARMATURE'); m.object = rg

def finalize():
    """Último repaso, guardar y exportar."""
    for o in [o for o in D if o.type == 'MESH' and min(o.scale) < 0]:                          # el piñón derecho estaba en espejo: en Unity, mejor sin escala negativa
        o.data.transform(Matrix.Diagonal(o.scale).to_4x4()); o.data.flip_normals() if np.prod(o.scale) < 0 else None; o.scale = (1, 1, 1); common.info('%s: espejo aplicado' % o.name)
    h = D['Helmet_Hoses']; h.parent = D['Hose_Rig']; h.matrix_parent_inverse = Matrix()      # hija de su esqueleto: colgada de la raíz, el FBX llegaba a Unity con las mangueras giradas 90 grados
    ms = [o for o in D if o.type == 'MESH']
    for o in ms: common.info('%-14s %6d triángulos, %s' % (o.name, common.triangulos([o]), [m.name for m in o.data.materials]))
    common.info('total: %d triángulos' % common.triangulos(ms)); bpy.ops.object.select_all(action='DESELECT'); bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True); common.ok('guardado ' + OUT_BLEND)
    # --- FBX (sin los drivers de la visera: en Unity se gira Visor_Pivot)
    for o in D: o.select_set(True)
    bpy.context.view_layer.objects.active = D['Pilot_Helmet']
    bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={'ARMATURE', 'MESH', 'EMPTY'}, apply_scale_options='FBX_SCALE_ALL', axis_forward='-Z', axis_up='Y', add_leaf_bones=False,
        use_armature_deform_only=True, mesh_smooth_type='OFF', use_tspace=False, path_mode='STRIP', bake_anim=False); common.ok('FBX: %s (%.1f MB)' % (FBX, os.path.getsize(FBX) / 1e6))

def main():
    global D
    if arg('--export'): bpy.ops.wm.open_mainfile(filepath=OUT_BLEND); D = bpy.data.objects; return finalize()
    bpy.ops.wm.open_mainfile(filepath=os.path.join(common.PROYECTOS, 'pilot_helmet.blend')); D = bpy.data.objects; os.makedirs(TEX, exist_ok=True)
    for o in [o for o in D if o.name.startswith('Ref_') or o.type in {'CAMERA', 'LIGHT'}]: D.remove(o)
    root = D['Pilot_Helmet']; root['visor_open'] = 0.0; col = bpy.data.collections['Pilot_Helmet']; sh = arg('--shots'); sh = sh.split(',') if isinstance(sh, str) else []; before = []
    if sh and arg('--compare'): B['render_setup'](48); before = [B['shot'](n, *B['SHOTS'][n], pre='p') for n in sh]
    game_mesh(); mark_inner(); B['render_setup'](B['SAMPLES']); only = arg('--only')
    for name, obs in B['set_objects']().items():
        common.info('%s: %d objetos' % (name, len(obs))); B['unwrap'](obs)
        if not arg('--nobake') and (not isinstance(only, str) or name in only.split(',')): B['bake_set'](name, obs)
        bm = B['baked_material'](name)
        for o in obs: B['single_slot'](o, bm)
    for o in D:
        if o.type == 'MESH' and 'UVSrc' in o.data.uv_layers: o.data.uv_layers.remove(o.data.uv_layers['UVSrc'])
    # --- piezas: lo fijo, lo que gira y las mangueras
    for o in D:
        if o.type == 'MESH' and not o.data.uv_layers: o.data.uv_layers.new(name='UVMap')
    piv = D['Visor_Pivot']; vis = [o.name for o in D if o.type == 'MESH' and o.parent == piv and o.name != 'Visor_Glass']; join(sorted(vis, key=lambda n: n != 'Visor_Frame'), 'Visor_Frame', piv)
    D['Hoses'].name = 'Helmet_Hoses'; fix = [o.name for o in D if o.type == 'MESH' and o.parent == root and not o.name.startswith('Gear_Pinion') and o.name != 'Helmet_Hoses']
    join(sorted(fix, key=lambda n: n != 'Shell'), 'Helmet_Body', root); hoses(root, col)
    for o in [o for o in D if o.type in {'CAMERA', 'LIGHT'}]: D.remove(o)
    bpy.data.orphans_purge(do_recursive=True)
    for im in bpy.data.images:
        if im.filepath and os.path.dirname(bpy.path.abspath(im.filepath)) == TEX: im.filepath = bpy.path.relpath(bpy.path.abspath(im.filepath), start=common.PROYECTOS)
    for sc in bpy.data.screens:
        for sp in (sp for a in sc.areas for sp in a.spaces if sp.type == 'VIEW_3D'): sp.shading.color_type = 'TEXTURE'; sp.shading.type = 'MATERIAL'
    finalize()
    if sh:
        B['render_setup'](48); ps = [B['shot'](n, *B['SHOTS'][n]) for n in sh]
        if before: ps = before + ps
        B['K'].sheet(ps, os.path.join(B['OUT'], 'helmet_baked.png'), 600, len(sh)); common.ok('vistas: helmet_baked.png')
main()
