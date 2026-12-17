"""Silla de montar, paso 1: láminas de referencia del Tyrant en pose neutra para los concepts de la silla (17-dic-2026).
  node tools/blender/run.mjs tools/blender/saddle/build_reference.py -- [--quick] [--only 01,05] [--nosave] [--out carpeta]
Pose neutra = la de enlace del modelo (alas extendidas y planas, cuello y cola rectos): de perfil la espalda queda despejada.
Escala del juego: 34 m de envergadura en el fotograma del vuelo con las alas más abiertas (como TyrantAssetBuilder en Unity).
Origen en spine_02, el pivote del dragón en el juego; morro hacia -Y, arriba +Z, metros.
Guarda Proyectos/tyrant_saddle.blend (el dragón a escala, con sus texturas, y el piloto en la pose de montar): la base para
modelar la silla. Las láminas van a source_assets/references/saddle/ (fuera de git)."""
import bpy, bmesh, os, sys, argparse
from math import radians, tan, atan
import numpy as np
from mathutils import Vector as V, Matrix
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C

ap = argparse.ArgumentParser()
ap.add_argument('--quick', action='store_true'); ap.add_argument('--nosave', action='store_true')
ap.add_argument('--only', default=''); ap.add_argument('--out', default='')
A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

TYR = os.path.join(C.RAIZ, 'source_assets', 'models', 'drogon_pack', 'Drogon', 'BONUS - TyrantDragon', 'Dragon')
UNITY_TEX = os.path.join(os.path.dirname(C.RAIZ), 'sky_apex_unity', 'Assets', 'SkyApex', 'Textures', 'Dragons', 'Tyrant')
PILOT = os.path.join(C.PROYECTOS, 'pilot_body_rigged.blend')
OUT = C.carpeta(A.out or os.path.join(C.RAIZ, 'source_assets', 'references', 'saddle'))
WINGSPAN = 34.0
PILOT_AT = V((0, 0.10, 0.0))          # cadera del piloto (y); la altura sale de SEAT_Z
SEAT_Z = 0.90                         # altura del asiento (la entrepierna) sobre spine_02
HIP_TO_SEAT = 0.12                    # de la cadera a la entrepierna
FIRST_PERSON = V((0, -0.2, 2.2))      # la cámara de 1.ª persona de hoy (Tyrant.prefab, FirstPersonCamera)


def dragon():
    """El Tyrant en la pose de enlace, quieto, a la escala del juego y con las UV en el atlas 4 x 2 de Unity."""
    bpy.ops.import_scene.fbx(filepath=os.path.join(TYR, 'SKM_TyrantDragon.FBX'))
    sc = bpy.context.scene; arm = next(o for o in sc.objects if o.type == 'ARMATURE'); src = C.mallas(sc.objects)[0]
    acts, objs = set(bpy.data.actions), set(sc.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(TYR, 'Animations', 'TyrantDragon_Fly_VariantA.FBX'))
    fly = next(x for x in bpy.data.actions if x not in acts); extra = [o for o in sc.objects if o not in objs]
    arm.animation_data_create(); arm.animation_data.action = fly; arm.animation_data.action_slot = fly.slots[0]
    span = 0
    for f in range(int(fly.frame_range[0]), int(fly.frame_range[1]) + 1):
        sc.frame_set(f); mn, mx = C.caja([src]); span = max(span, mx.x - mn.x)
    k = WINGSPAN / span
    arm.animation_data_clear()
    for pb in arm.pose.bones: pb.matrix_basis.identity()
    bpy.context.view_layer.update()
    pivot = arm.matrix_world @ arm.pose.bones['spine_02'].head
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(src.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    me.transform(Matrix.Scale(k, 4) @ Matrix.Translation(-pivot) @ src.matrix_world); me.name = 'Tyrant_Neutral'
    for o in extra + [src, arm]: bpy.data.objects.remove(o, do_unlink=True)
    uvl = me.uv_layers[0].data; n = len(me.loops); uv = np.empty(n * 2, np.float32); uvl.foreach_get('uv', uv); uv = uv.reshape(n, 2)
    for p in me.polygons:
        if 'Body' not in me.materials[p.material_index].name: continue
        idx = list(p.loop_indices); t = min(max(int(np.floor(uv[idx, 0].mean())), 0), 4)
        uv[idx, 0] = (t % 4 + uv[idx, 0] - t) / 4; uv[idx, 1] = (t // 4 + uv[idx, 1]) / 2
    uvl.foreach_set('uv', uv.ravel())
    for i, m in enumerate(list(me.materials)): me.materials[i] = skin() if 'Body' in m.name else cornea() if 'Cornea' in m.name else eye()
    ob = bpy.data.objects.new('Tyrant_Neutral', me); col = bpy.data.collections.new('Dragon'); sc.collection.children.link(col); col.objects.link(ob)
    C.ok('dragón: envergadura del vuelo %.2f -> escala %.4f; %d triángulos; caja %s' % (span, k, C.triangulos([ob]), [tuple(round(x, 2) for x in v) for v in C.caja([ob])]))
    return ob


def cut_wings(ob, x=1.12):
    """Copia del dragón con las alas cortadas en x = ±1,12 m (tapadas): de perfil deja ver el costado, donde van las cinchas."""
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=2e-4); caps = []
    geom = lambda: list(bm.verts) + list(bm.edges) + list(bm.faces)
    for s in (1, -1):
        g = bmesh.ops.bisect_plane(bm, geom=geom(), plane_co=(s * x, 0, 0), plane_no=(s, 0, 0), clear_outer=True)
        rim = [e for e in g['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
        f = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=rim, normal=(s, 0, 0))
        caps += [x for x in f['geom'] if isinstance(x, bmesh.types.BMFace)]
    for x in caps: x.material_index = len(ob.data.materials); x.smooth = False
    C.info('tapas del corte de las alas: %d caras' % len(caps))
    me = bpy.data.meshes.new('Tyrant_Wings_Cut'); bm.to_mesh(me); bm.free()
    for m in ob.data.materials: me.materials.append(m)
    cap, _, b = new_mat('Wing_Cut_Cap'); b.inputs['Base Color'].default_value = (0.10, 0.035, 0.022, 1); b.inputs['Roughness'].default_value = 0.9; me.materials.append(cap)
    o = bpy.data.objects.new('Tyrant_Wings_Cut', me); bpy.data.collections['Dragon'].objects.link(o); o.hide_render = True; o.hide_set(True)
    return o


def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree, next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def skin():
    m, nt, b = new_mat('Tyrant_Body'); N, L = nt.nodes, nt.links
    col = N.new('ShaderNodeTexImage'); col.image = bpy.data.images.load(os.path.join(UNITY_TEX, 'Tyrant_BaseColor.png'))
    nor = N.new('ShaderNodeTexImage'); nor.image = bpy.data.images.load(os.path.join(UNITY_TEX, 'Tyrant_Normal.png')); nor.image.colorspace_settings.name = 'Non-Color'
    nm = N.new('ShaderNodeNormalMap')
    L.new(col.outputs['Color'], b.inputs['Base Color']); L.new(nor.outputs['Color'], nm.inputs['Color']); L.new(nm.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.6; b.inputs['Specular IOR Level'].default_value = 0.25
    return m


def eye():
    m, nt, b = new_mat('Tyrant_Eye'); b.inputs['Base Color'].default_value = (0.35, 0.12, 0.01, 1); b.inputs['Roughness'].default_value = 0.1; return m


def cornea():
    m, nt, b = new_mat('Tyrant_Cornea'); b.inputs['Alpha'].default_value = 0.08; b.inputs['Roughness'].default_value = 0.05; return m


def pilot():
    """El piloto riggeado en su pose de montar (clip «ride»), a su escala (1,80 m)."""
    with bpy.data.libraries.load(PILOT, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ('Pilot_Body', 'Pilot_Head', 'Pilot_Helmet')] + [c for c in src.collections if 'Rig' in c]
        dst.actions = ['ride']
    col = bpy.data.collections.new('Pilot'); bpy.context.scene.collection.children.link(col)
    for c in dst.collections:
        if c.name not in col.children: col.children.link(c)
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith('Pilot_Rig'))
    if not rig.users_collection: col.objects.link(rig)
    ride = dst.actions[0]
    rig.animation_data_create(); rig.animation_data.action = ride; rig.animation_data.action_slot = ride.slots[0]
    bpy.context.scene.frame_set(0)
    hips = next(b for b in rig.pose.bones if b.name in ('Hips', 'Pelvis'))
    bpy.context.view_layer.update()
    h = rig.matrix_world @ hips.head
    rig.location += V((0, PILOT_AT.y, SEAT_Z + HIP_TO_SEAT)) - V((0, h.y, h.z))
    bpy.context.view_layer.update()
    head = rig.matrix_world @ rig.pose.bones['Head'].head
    hb = rig.data.bones['Head']; eyes = rig.matrix_world @ rig.pose.bones['Head'].matrix @ hb.matrix_local.inverted() @ V((0, -0.13, 1.71))   # entre los ojos, de pie
    C.info('ojos del piloto: %s; cámara de 1.ª persona de hoy: %s' % (tuple(round(x, 2) for x in eyes), tuple(round(x, 2) for x in FIRST_PERSON)))
    C.ok('piloto: cadera %s, cabeza %s' % (tuple(round(x, 2) for x in rig.matrix_world @ hips.head), tuple(round(x, 2) for x in head)))
    return col


def studio():
    """Estudio neutro: fondo gris claro liso, ambiente suave y tres soles (la luz no depende de la distancia)."""
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'
    pr = bpy.context.preferences.addons['cycles'].preferences
    for dt in ('OPTIX', 'CUDA'):
        try:
            pr.compute_device_type = dt; pr.get_devices(); ds = [d for d in pr.devices if d.type == dt]
            if ds:
                for d in pr.devices: d.use = d.type == dt
                sc.cycles.device = 'GPU'; break
        except Exception: pass
    sc.cycles.samples = 32 if A.quick else 192; sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
    w = bpy.data.worlds.new('Studio'); sc.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links
    amb = N['Background']; amb.inputs['Color'].default_value = (0.95, 0.97, 1.0, 1); amb.inputs['Strength'].default_value = 0.9
    bg = N.new('ShaderNodeBackground'); bg.inputs['Color'].default_value = (0.62, 0.62, 0.62, 1)
    lp = N.new('ShaderNodeLightPath'); mix = N.new('ShaderNodeMixShader')
    L.new(lp.outputs['Is Camera Ray'], mix.inputs[0]); L.new(amb.outputs[0], mix.inputs[1]); L.new(bg.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], N['World Output'].inputs['Surface'])
    for name, d, e, ang in (('Key', (0.75, -0.55, 1.15), 4.2, 8), ('Fill', (0.6, 1.0, 0.35), 1.6, 25), ('Rim', (-1.0, 0.2, 0.7), 2.2, 12)):
        ld = bpy.data.lights.new(name, 'SUN'); ld.energy = e; ld.angle = radians(ang); lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo)
        lo.rotation_euler = V(d).to_track_quat('Z', 'Y').to_euler()


def shot(name, at, look, width=None, lens=50, res=(3072, 1728), up='Y', pilot_on=False, near=0.05, roll=0, matte=False, cut=False, fit=False):
    """width: ortográfica de ese ancho en metros; si no, perspectiva con esa focal. matte: la piel sin brillo (de canto,
    las alas reflejan el fondo y salen blancas). cut: el dragón con las alas cortadas junto al hombro."""
    sc = bpy.context.scene; cam = C.camara('Cam_' + name); cd = cam.data; at, look = V(at), V(look)
    cam.location = at; cam.rotation_euler = ((look - at).to_track_quat('-Z', up).to_matrix() @ Matrix.Rotation(radians(roll), 3, 'Z')).to_euler(); cd.clip_start = near; cd.clip_end = 500
    if width: cd.type = 'ORTHO'; cd.ortho_scale = width if res[0] >= res[1] else width * res[1] / res[0]
    else: cd.type = 'PERSP'; cd.lens = lens
    if fit:                                                                  # aleja la cámara hasta que quepa el dragón entero y lo centra (con el desplazamiento de la lente)
        me = bpy.data.objects['Tyrant_Neutral'].data; P = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)
        back = (at - look).normalized(); R = np.array(cam.rotation_euler.to_matrix()); ratio = res[1] / res[0]
        while True:
            q = (P - np.array(at)) @ R; u, v = (q[:, i] / -q[:, 2] * lens / cd.sensor_width for i in (0, 1))
            if q[:, 2].max() < 0 and np.ptp(u) < 0.94 and np.ptp(v) < 0.94 * ratio: break
            at = at + back * 0.25
        cam.location = at; cd.shift_x = float(u.max() + u.min()) / 2; cd.shift_y = float(v.max() + v.min()) / 2
    bpy.data.collections['Pilot'].hide_render = not pilot_on
    sk = next(n for n in bpy.data.materials['Tyrant_Body'].node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); sk.inputs['Specular IOR Level'].default_value = 0 if matte else 0.25
    for n in ('Tyrant_Neutral', 'Tyrant_Wings_Cut'): bpy.data.objects[n].hide_render = (n == 'Tyrant_Wings_Cut') != cut
    k = 0.4 if A.quick else 1
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = int(res[0] * k), int(res[1] * k), 100
    sc.render.image_settings.file_format = 'PNG'; sc.render.filepath = os.path.join(OUT, name + '.png')
    if A.only and name.split('_')[0] not in A.only.split(','): return
    bpy.ops.render.render(write_still=True); C.ok(name)


C.vacia()
cut_wings(dragon()); pilot(); studio()
BACK = V((0, -0.15, 0.35))                                                  # centro de la zona de la silla
# Cuerpo entero (la cabeza a la izquierda en el perfil y hacia arriba en la vista superior)
shot('01_full_side_ortho', (60, 3.94, -0.6), (0, 3.94, -0.6), width=21.6, matte=True)
shot('02_full_top_ortho', (0, 3.94, 60), (0, 3.94, 0), width=37.5, res=(3072, 1843), roll=180)
shot('03_full_front_quarter', (13, -17, 10), (0, 2.6, -0.4), lens=50, fit=True)
shot('04_full_back_quarter', (12, 19, 11), (0, 3.2, -0.6), lens=50, fit=True)
# Zona de la silla (05 y 06, alineadas y a la misma escala: 5,6 m de ancho)
shot('05_back_side_ortho', (60, BACK.y, 0.0), (0, BACK.y, 0.0), width=5.6, matte=True)
shot('06_back_top_ortho', (0, BACK.y, 60), (0, BACK.y, 0), width=5.6, roll=90)
shot('07_back_front_quarter', (3.6, -3.9, 2.9), (0, -0.15, 0.2), lens=40)
shot('08_back_rear_quarter', (3.4, 3.8, 2.7), (0, -0.25, 0.2), lens=40)
shot('09_back_from_behind', (0, 4.3, 2.3), (0, -0.6, 0.35), lens=35)
shot('10_back_side_ortho_wings_cut', (60, BACK.y, 0.0), (0, BACK.y, 0.0), width=5.6, matte=True, cut=True)
# Con el piloto, para la escala
shot('11_scale_side_ortho', (60, BACK.y, 0.6), (0, BACK.y, 0.6), width=5.6, pilot_on=True, matte=True)
shot('12_scale_front_quarter', (3.9, -4.2, 3.0), (0, -0.1, 0.75), lens=40, pilot_on=True)
shot('13_scale_rear_quarter', (3.6, 4.0, 2.9), (0, -0.2, 0.75), lens=40, pilot_on=True)
shot('14_scale_full_side_ortho', (60, 3.94, -0.3), (0, 3.94, -0.3), width=21.6, pilot_on=True, matte=True)
if not A.nosave:
    bpy.data.collections['Pilot'].hide_render = False
    for s in (a.spaces.active for w in bpy.data.window_managers for win in w.windows for a in win.screen.areas if a.type == 'VIEW_3D'): s.shading.type = 'MATERIAL'
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(C.PROYECTOS, 'tyrant_saddle.blend')); C.ok('guardado tyrant_saddle.blend')
