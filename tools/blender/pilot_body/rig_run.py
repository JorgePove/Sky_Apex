"""Monta el rig del piloto y lo prueba.
   node tools/blender/run.mjs tools/blender/pilot_body/rig_run.py -- [--nosave] [--islands] [--test sit,stride,…] [--views front,side]
     [--strips walk:side,run:front]   tira de momentos de cada clip
     [--videos walk:q34:3,ride:side:1]  vídeo seguido: clip, vista y vueltas
     [--export]   pilot_body.fbx (modelo en reposo) y pilot_body_clips.fbx, en la carpeta de proyectos de Blender"""
import bpy, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import common, rig_body as R, rig_poses as P, rig_clips as C

bpy.ops.wm.open_mainfile(filepath=R.SRC)
R.tuck()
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
    for n, v, k in [x.split(':') for x in str(R.arg('--videos')).split(',')]: fr += C.video(rig, n, v, int(k))
    C.movie(fr, os.path.join(R.OUT, 'rig_clips.mp4'))
    for o in hm: bpy.data.objects.remove(o)
def finish():
    """Deja el archivo listo para abrir: en reposo, con el esqueleto a la vista y sin restos de las pruebas."""
    rig.animation_data.action = None; P.Pose().apply(rig); bpy.context.scene.frame_set(0)
    for o in [o for o in bpy.data.objects if o.type in {'CAMERA', 'LIGHT'} or o.name.startswith('Prop_')]: bpy.data.objects.remove(o)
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
    """Dos FBX para Unity: el modelo (una malla, un material por atlas) en reposo y, aparte, los clips. No cambia el .blend."""
    ms = [o for o in bpy.data.objects if o.type == 'MESH' and o.name != 'Body_Base']; cp = []
    for o in ms: c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c); cp.append(c)
    bpy.ops.object.select_all(action='DESELECT')
    for c in cp: c.select_set(True)
    body = next(c for c in cp if c.name.startswith('Coat.')); bpy.context.view_layer.objects.active = body; bpy.ops.object.join(); body.name = body.data.name = 'Pilot_Body'
    common.info('FBX: %d triángulos, materiales %s' % (common.triangulos([body]), [m.material.name for m in body.material_slots]))
    fbx(os.path.join(folder, 'pilot_body.fbx'), [rig, body], False); bpy.data.objects.remove(body)
    e = bpy.data.objects.new('Pilot_Body', None); bpy.context.scene.collection.objects.link(e)          # sin un segundo nodo, Unity se come la raíz y el avatar del modelo no casa
    fbx(os.path.join(folder, 'pilot_body_clips.fbx'), [rig, e], True); bpy.data.objects.remove(e)
if not R.arg('--nosave') or R.arg('--export'): finish()
if not R.arg('--nosave'): bpy.ops.wm.save_as_mainfile(filepath=R.OUT_BLEND, compress=True); common.ok('guardado ' + R.OUT_BLEND)
if R.arg('--export'): export(common.PROYECTOS)
