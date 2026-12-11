"""Monta el rig del piloto y lo prueba.
   node tools/blender/run.mjs tools/blender/pilot_body/rig_run.py -- [--nosave] [--islands] [--test sit,stride,…] [--views front,side]
     [--strips walk:side,run:front]   tira de momentos de cada clip
     [--videos walk:q34:3,ride:side:1:b]  vídeo seguido: clip, vista y vueltas (con :b, sin casco)
     [--export]   pilot_body.fbx (modelo en reposo) y pilot_body_clips.fbx, en la carpeta de proyectos de Blender"""
import bpy, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import common, rig_body as R, rig_poses as P, rig_clips as C

bpy.ops.wm.open_mainfile(filepath=R.SRC)
R.load_head(); R.tuck(); R.neck_fit(); R.lapel_lift(); R.fur_dent()
for o in bpy.data.objects:
    if o.name.startswith('Coat_Skirt'): R.prep(o)
R.build_rest(); rig = R.build_armature(); R.BONES.extend(R.REST); R.IX.update({b: i for i, b in enumerate(R.BONES)})
R.weights(rig); R.apply_weights(rig); P.setup()
if R.arg('--test'): P.test(rig, R.arg('--test').split(','), str(R.arg('--views', 'front,side,back,q34')).split(','), cols=int(R.arg('--cols', 0)))
C.make(rig); C.slide(rig)
if R.arg('--strips'):
    hm = C.helmet(rig); ps = []
    for n, v in [x.split(':') for x in str(R.arg('--strips')).split(',')]: ps += C.strip(rig, n, v)
    P.sheet(ps, os.path.join(R.OUT, 'rig_strips.png'), 6)
    for o in hm: bpy.data.objects.remove(o)
if R.arg('--post'): exec(open(R.arg('--post'), encoding='utf-8').read())
if R.arg('--videos'):
    hm = C.helmet(rig); fr = []
    for x in str(R.arg('--videos')).split(','):
        n, v, k, *bare = x.split(':')
        for o in hm: o.hide_render = bool(bare)
        fr += C.video(rig, n, v, int(k), '_b' if bare else '')
    C.movie(fr, os.path.join(R.OUT, 'rig_clips.mp4'))
    for o in hm: bpy.data.objects.remove(o)
def finish():
    """Deja el archivo listo para abrir: en reposo, con el esqueleto a la vista y sin restos de las pruebas."""
    rig.animation_data.action = None; P.Pose().apply(rig); bpy.context.scene.frame_set(0)
    for o in [o for o in bpy.data.objects if o.type in {'CAMERA', 'LIGHT'} or o.name.startswith('Prop_')]: bpy.data.objects.remove(o)
    for c in [c for c in bpy.data.collections if c.name.startswith('Pilot_Helmet')]: bpy.data.collections.remove(c)      # la que dejan vacía los vídeos
    C.helmet(rig); bpy.context.view_layer.update()                               # el casco puesto, en su colección (Pilot_Helmet): con el ojo se quita y se pone
    b = bpy.data.objects['Body_Base']; b.hide_render = True; b.hide_set(True); bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = rig; rig.select_set(True); sc = bpy.context.scene; sc.frame_start, sc.frame_end = 0, 90
def fbx(path, obs, clips):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = rig
    for tr in rig.animation_data.nla_tracks: tr.mute = not clips
    P.Pose().apply(rig); bpy.context.view_layer.update()
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'ARMATURE', 'MESH', 'EMPTY'}, apply_scale_options='FBX_SCALE_ALL', axis_forward='-Z', axis_up='Y', add_leaf_bones=False,
        use_armature_deform_only=True, mesh_smooth_type='OFF', use_tspace=False, path_mode='STRIP', bake_anim=clips, bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0)
    for tr in rig.animation_data.nla_tracks: tr.mute = True
    common.ok('FBX: %s (%.1f MB)' % (path, os.path.getsize(path) / 1e6))
def export(folder):
    """Dos FBX para Unity: el modelo en reposo (el traje y la cabeza en mallas aparte, para poder ocultarla en 1.ª persona) y los clips. No cambia el .blend."""
    heads = ['Pilot_Head', 'Pilot_Eyes']; out = []
    def joined(names, first, name):
        cp = []
        for n in names: o = bpy.data.objects[n]; c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c); cp.append(c)
        bpy.ops.object.select_all(action='DESELECT')
        for c in cp: c.select_set(True)
        b = cp[names.index(first)]; bpy.context.view_layer.objects.active = b; bpy.ops.object.join(); b.name = b.data.name = name
        common.info('FBX: %s, %d triángulos, materiales %s' % (name, common.triangulos([b]), [m.material.name for m in b.material_slots])); return b
    for n in heads: bpy.data.objects[n].name = n + '_src'
    out = [joined([n for n in R.WT if n not in heads + ['Body_Base']], 'Coat', 'Pilot_Body'), joined([n + '_src' for n in heads], heads[0] + '_src', 'Pilot_Head')]
    fbx(os.path.join(folder, 'pilot_body.fbx'), [rig] + out, False)
    for o in out: bpy.data.objects.remove(o)
    out = [bpy.data.objects.new(n, None) for n in ('Pilot_Body', 'Pilot_Head')]                          # los mismos nodos que el modelo: si no, Unity no casa el avatar
    for e in out: bpy.context.scene.collection.objects.link(e)
    fbx(os.path.join(folder, 'pilot_body_clips.fbx'), [rig] + out, True)
if not R.arg('--nosave') or R.arg('--export'): finish()
if not R.arg('--nosave'): bpy.ops.wm.save_as_mainfile(filepath=R.OUT_BLEND, compress=True); common.ok('guardado ' + R.OUT_BLEND)
if R.arg('--export'): export(common.PROYECTOS)
