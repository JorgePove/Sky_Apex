"""Silla de montar, paso 2: ¿cabe el piloto en la silla de Gemini? (17-dic-2026)
  node tools/blender/run.mjs tools/blender/saddle/fit_test.py -- [--draft] [--only side,front…] [--save] [--out carpeta]
Pone al piloto en postura de carreras (race_pose.py) y lo superpone al concept."""
import bpy, os, sys
import numpy as np
from math import radians as rad
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import race_pose as RP
from race_pose import C, R, P, S, side
def GRIP(end, s): p = RP.GRIP_OUT if end == 'out' else RP.GRIP_IN; return V((p.x * s, p.y, p.z))

ARG = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opt = lambda n, d='': ARG[ARG.index(n) + 1] if n in ARG else d
DRAFT = '--draft' in ARG; ONLY = [x for x in opt('--only').split(',') if x]
OUT = C.carpeta(opt('--out') or os.path.join(C.RAIZ, 'source_assets', 'references', 'saddle', 'fit_test'))
CONCEPT = os.path.join(C.RAIZ, 'source_assets', 'references', 'saddle', 'concepts', 'saddle_concept_gemini_01.webp')


def load(bar=(0, 0)):
    """Piloto riggeado (con el casco de la visera nueva), la silla provisional y el dragón."""
    import rig_clips
    bpy.ops.wm.open_mainfile(filepath=os.path.join(C.PROYECTOS, 'pilot_body_rigged.blend')); sc = bpy.context.scene
    rig = bpy.data.objects['Pilot_Rig']; RP.rest_from(rig)
    if rig.animation_data: rig.animation_data_clear()
    for o in list(bpy.data.collections['Pilot_Helmet'].all_objects): bpy.data.objects.remove(o)
    bpy.data.collections.remove(bpy.data.collections['Pilot_Helmet'])
    P.Pose().apply(rig); rig_clips.helmet(rig)
    for o in bpy.data.objects:
        if o.name.startswith('Ref_') or o.type == 'LIGHT': o.hide_render = True
    seat = bpy.data.objects.new('Saddle_Rig', None); sc.collection.objects.link(seat)
    proxy, _ = RP.saddle(seat, bar); rig.parent = seat
    return rig, seat, proxy


def studio(samples):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; pr = bpy.context.preferences.addons['cycles'].preferences
    for dt in ('OPTIX', 'CUDA'):
        pr.compute_device_type = dt; pr.get_devices(); ds = [d for d in pr.devices if d.type == dt]
        if ds:
            for d in pr.devices: d.use = d.type == dt
            sc.cycles.device = 'GPU'; break
    sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'; sc.view_settings.exposure = 0
    w = bpy.data.worlds.new('Studio'); sc.world = w; w.use_nodes = True; b = w.node_tree.nodes['Background']; b.inputs['Color'].default_value = (0.95, 0.97, 1, 1); b.inputs['Strength'].default_value = 0.5
    for n, d, e, a in (('Key', (0.6, -0.5, 1.2), 3.2, 8), ('Fill', (0.7, 1.0, 0.35), 1.4, 25), ('Rim', (-1.0, 0.2, 0.7), 2.0, 12)):
        ld = bpy.data.lights.new(n, 'SUN'); ld.energy = e; ld.angle = rad(a); o = bpy.data.objects.new(n, ld); sc.collection.objects.link(o); o.rotation_euler = V(d).to_track_quat('Z', 'Y').to_euler()


def workbench():
    sc = bpy.context.scene; sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'TEXTURE'; sh.show_cavity = True; sc.display.render_aa = '8'
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.exposure = 1.2


def pixels(path):
    im = bpy.data.images.load(path, check_existing=False); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(h, w, 4)[::-1]


def save(a, path):
    h, w = a.shape[:2]; im = bpy.data.images.new('o', w, h, alpha=False); im.pixels.foreach_set(a[::-1].astype(np.float32).ravel()); im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)


def concept(x0, y0, x1, y1, k=4):
    im = bpy.data.images.load(CONCEPT, check_existing=False); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4)[::-1][y0:y1, x0:x1]
    r = bpy.data.images.new('c', x1 - x0, y1 - y0, alpha=False); r.pixels.foreach_set(a[::-1].ravel()); r.scale((x1 - x0) * k, (y1 - y0) * k); b = np.empty((y1 - y0) * k * (x1 - x0) * k * 4, np.float32); r.pixels.foreach_get(b)
    return b.reshape((y1 - y0) * k, (x1 - x0) * k, 4)[::-1].copy()


def render(path, w, h, transparent=False):
    sc = bpy.context.scene; sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100; sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA' if transparent else 'RGB'; sc.render.filepath = path; bpy.ops.render.render(write_still=True)


def overlay(name, crop, pad, scale, ref_px, ref, direction, drop=0.0):
    """Pone el piloto encima de una vista del concept. crop: recorte (px); pad: (izq, arr, der, aba) en px x4; scale: cuántas veces más grande
    está dibujada que la de perfil; ref_px y ref: el mismo punto en el recorte x4 y en la silla; direction: desde dónde se mira.
    drop: cuánto baja el asiento que tapa al piloto, donde el dibujo lo pone más bajo que en el perfil."""
    if ONLY and name not in ONLY: return
    bg = concept(*crop); h, w = bg.shape[:2]; l, t, r, b = pad; tone = np.median(bg[40:200, 60:400].reshape(-1, 4), axis=0); cv = np.ones((h + t + b, w + l + r, 4), np.float32) * tone
    cv[t + 8:t + h - 8, l + 8:l + w - 8] = bg[8:-8, 8:-8]; Hc, Wc = cv.shape[:2]; mm = S / scale
    cam = C.camara('Cam_' + name); d = V(direction).normalized(); rot = d.to_track_quat('Z', 'Y').to_matrix() if abs(d.z) < 0.9 else Matrix(((0, -1, 0), (1, 0, 0), (0, 0, 1)))      # superior: el morro a la izquierda
    ex, ey = rot.col[0], rot.col[1]; seat = bpy.data.objects['Saddle_Rig'].matrix_world
    cx, cy = Wc / 2 - (ref_px[0] + l), (ref_px[1] + t) - Hc / 2; cam.location = seat @ (V(ref) + ex * cx * mm + ey * cy * mm) + d * 20; cam.rotation_euler = rot.to_euler()
    cd = cam.data; cd.type = 'ORTHO'; cd.ortho_scale = max(Wc, Hc) * mm; cd.clip_start, cd.clip_end = 0.1, 100
    tmp = os.path.join(OUT, '_' + name + '.png'); seat_ = bpy.data.objects['Proxy_Seat']; seat_.location.z = -drop; cv = over(cv, tmp, tone); seat_.location.z = 0
    save(cv, os.path.join(OUT, name + '.png')); C.ok(name)


def over(bg, tmp, tone):
    """El piloto sobre el dibujo. La silla provisional tapa lo que queda detrás; donde el dibujo tiene fondo y no silla, se ve el piloto."""
    h, w = bg.shape[:2]; proxy = bpy.data.collections['Saddle_Proxy']; hold(True); render(tmp, w, h, True); hold(False); a = pixels(tmp)
    proxy.hide_render = True; render(tmp, w, h, True); proxy.hide_render = False; b = pixels(tmp); os.remove(tmp)
    m = (np.abs(bg[..., :3] - tone[:3]).max(-1) < 0.05).astype(np.float32); q = m.copy()
    for dy in (-3, 0, 3):
        for dx in (-3, 0, 3): q = np.maximum(q, np.roll(m, (dy, dx), (0, 1)))                # tres píxeles más, para el borde difuminado del dibujo
    a = a * (1 - q[..., None]) + b * q[..., None]; k = a[..., 3:4]; out = np.ones_like(bg); out[..., :3] = a[..., :3] * k + bg[..., :3] * (1 - k); return out


def hold(on):
    """La silla provisional, invisible pero tapando (se ve la de Gemini por su hueco)."""
    for o in bpy.data.collections['Saddle_Proxy'].objects: o.is_holdout = on


def view(name, at, look, lens=50, res=(1600, 1200), ortho=None):
    if ONLY and name not in ONLY: return
    cam = C.camara('Cam_' + name); cam.location = V(at); cam.rotation_euler = (V(look) - V(at)).to_track_quat('-Z', 'Y').to_euler(); cd = cam.data; cd.clip_start, cd.clip_end = 0.01, 300
    cd.type = 'ORTHO' if ortho else 'PERSP'; cd.lens = lens
    if ortho: cd.ortho_scale = ortho
    render(os.path.join(OUT, name + '.png'), *res); C.ok(name)


# ------------------------------------------------------------------------------- sobre el dibujo de la silla puesta en el dragón
MARKS = (((422, 527), GRIP('out', 1)), ((705, 441), GRIP('out', -1)), ((541, 437), side(340, 296)), ((600, 488), side(590, 343)), ((878, 655), side(1480, 352)),
         ((905, 792), side(1330, 862, -325)), ((905, 850), side(1625, 728)), ((545, 515), side(400, 540)), ((672, 612), side(1010, 458)))


def fit_camera(marks, w, h):
    """Cámara (sitio, giro y focal) que mejor pone esos puntos de la silla sobre los del dibujo: mínimos cuadrados (Levenberg-Marquardt)."""
    A = np.array([p for p, _ in marks], float); B = np.array([tuple(q) for _, q in marks])
    def proj(v):
        from mathutils import Euler
        M = np.array(Euler(v[3:6]).to_matrix()); q = (B - v[:3]) @ M; f = np.exp(v[6]); return np.stack([w / 2 + f * q[:, 0] / -q[:, 2], h / 2 - f * q[:, 1] / -q[:, 2]], 1)
    best = None
    for start in ((1.9, 2.2, 1.6), (1.4, 2.6, 1.4), (2.4, 1.6, 2.0)):
        e = (V((0, -0.2, 0)) - V(start)).to_track_quat('-Z', 'Y').to_euler(); v = np.array([*start, *e, np.log(1400)]); lam = 1e-2; err = lambda u: (proj(u) - A).ravel(); r0 = err(v)
        for _ in range(400):
            J = np.stack([(err(v + d) - r0) / 1e-5 for d in np.eye(7) * 1e-5], 1); H = J.T @ J; step = np.linalg.solve(H + lam * np.diag(np.diag(H)), -J.T @ r0); r1 = err(v + step)
            if r1 @ r1 < r0 @ r0: v, r0, lam = v + step, r1, lam * 0.5
            else: lam *= 3
            if lam > 1e12: break
        if best is None or r0 @ r0 < best[1] @ best[1]: best = (v, r0)
    v, r0 = best; C.info('cámara del dibujo en 3/4: sitio %s, error medio %.1f px, por punto %s' % (np.round(v[:3], 2), np.sqrt((r0 ** 2).mean()), np.round(np.hypot(*r0.reshape(-1, 2).T))))
    return v


def overlay34(name='concept_on_dragon'):
    if ONLY and name not in ONLY: return
    k = 2; bg = concept(768, 10, 1334, 746, k); h, w = bg.shape[:2]; v = fit_camera(MARKS, w, h); m = bpy.data.objects['Saddle_Rig'].matrix_world
    cam = C.camara('Cam_' + name); cam.location = m @ V(v[:3]); cam.rotation_euler = v[3:6]; cd = cam.data; cd.type = 'PERSP'; cd.clip_start, cd.clip_end = 0.05, 100
    cd.sensor_fit = 'HORIZONTAL'; cd.lens = np.exp(v[6]) / w * cd.sensor_width; tmp = os.path.join(OUT, '_' + name + '.png'); bg = over(bg, tmp, np.median(bg[40:200, 60:400].reshape(-1, 4), axis=0))
    save(bg, os.path.join(OUT, name + '.png')); C.ok(name)


# ------------------------------------------------------------------------------- el dragón en vuelo y la 1.ª persona
TYR = os.path.join(C.RAIZ, 'source_assets', 'models', 'drogon_pack', 'Drogon', 'BONUS - TyrantDragon', 'Dragon')
SCALE, GLIDE = 0.7238, 33                                                                   # escala del juego y fotograma del vuelo con las alas casi horizontales
GAME_CAM, GAME_PITCH, FOV = V((0, 0.5, 2.5)), 11, 90                                         # FirstPersonCamera del Tyrant, ajustada por Jorge (Unity: 0, 2,5, -0,5; giro X 11)


def dragon(frame=GLIDE):
    """El Tyrant de tyrant_saddle.blend (con sus texturas), en un fotograma del vuelo y con spine_02 en el origen. Devuelve la altura de su espalda."""
    from mathutils.bvhtree import BVHTree
    sc = bpy.context.scene
    with bpy.data.libraries.load(os.path.join(C.PROYECTOS, 'tyrant_saddle.blend')) as (a, b): b.objects = ['Tyrant_Neutral']
    ob = b.objects[0]; col = bpy.data.collections.new('Dragon'); sc.collection.children.link(col); col.objects.link(ob); before = set(sc.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(TYR, 'SKM_TyrantDragon.FBX')); new = [o for o in sc.objects if o not in before]
    arm = next(o for o in new if o.type == 'ARMATURE'); src = max((o for o in new if o.type == 'MESH'), key=lambda o: len(o.data.vertices)); acts = set(bpy.data.actions)
    bpy.ops.import_scene.fbx(filepath=os.path.join(TYR, 'Animations', 'TyrantDragon_Fly_VariantA.FBX')); fly = next(x for x in bpy.data.actions if x not in acts)
    arm.animation_data_create(); arm.animation_data.action = fly; arm.animation_data.action_slot = fly.slots[0]; sc.frame_set(frame)
    e = src.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; p = np.empty(len(e.vertices) * 3, np.float32); e.vertices.foreach_get('co', p); M = np.array(src.matrix_world)
    p = ((p.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]) - np.array(arm.matrix_world @ arm.pose.bones['spine_02'].head)) * SCALE; me = ob.data
    if 'custom_normal' in me.attributes: me.attributes.remove(me.attributes['custom_normal'])
    me.vertices.foreach_set('co', p.astype(np.float32).ravel()); me.update(); me.shade_smooth()
    for o in [o for o in sc.objects if o not in before]: bpy.data.objects.remove(o, do_unlink=True)
    for im in bpy.data.images: im.filepath = bpy.path.abspath(im.filepath, library=im.library) if im.filepath else im.filepath
    me.calc_loop_triangles(); bv = BVHTree.FromPolygons([tuple(x) for x in p], [tuple(t.vertices) for t in me.loop_triangles])
    def top(x, y): h = bv.ray_cast(V((x, y, 3)), V((0, 0, -1)))[0]; return h.z if h else -9
    ob.name = 'Tyrant_Glide'; return lambda x, y: max(top(x + dx, y + dy) for dx in (-0.05, 0, 0.05) for dy in (-0.05, 0, 0.05))


def cut(ob, x=0.70):
    """Copia del dragón sin el ala de este lado (el corte, tapado): de perfil deja ver la silla."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=2e-4)
    g = bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=(x, 0, 0), plane_no=(1, 0, 0), clear_outer=True)
    f = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=[e for e in g['geom_cut'] if isinstance(e, bmesh.types.BMEdge)], normal=(1, 0, 0))
    for q in f['geom']:
        if isinstance(q, bmesh.types.BMFace): q.material_index = len(ob.data.materials); q.smooth = False
    me = bpy.data.meshes.new('Tyrant_Glide_Cut'); bm.to_mesh(me); bm.free()
    for m in ob.data.materials: me.materials.append(m)
    me.materials.append(RP.mat('Proxy_Cut', (0.060, 0.022, 0.016), 0, 0.95)); o = bpy.data.objects.new('Tyrant_Glide_Cut', me); bpy.data.collections['Dragon'].objects.link(o); return o


def sky():
    """Cielo con horizonte y un sol, para juzgar lo que se ve en 1.ª persona."""
    sc = bpy.context.scene; w = bpy.data.worlds.new('Sky'); sc.world = w; w.use_nodes = True; nt = w.node_tree; N, L = nt.nodes, nt.links
    tc = N.new('ShaderNodeTexCoord'); sp = N.new('ShaderNodeSeparateXYZ'); cr = N.new('ShaderNodeValToRGB'); mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = -1; e = cr.color_ramp.elements
    e[0].position = 0.0; e[0].color = (0.035, 0.10, 0.15, 1); e[1].position = 1.0; e[1].color = (0.10, 0.26, 0.70, 1)
    for p, c in ((0.495, (0.20, 0.33, 0.40, 1)), (0.503, (0.78, 0.86, 0.95, 1)), (0.64, (0.30, 0.54, 0.92, 1))): x = e.new(p); x.color = c
    L.new(tc.outputs['Generated'], sp.inputs[0]); L.new(sp.outputs['Z'], mr.inputs['Value']); L.new(mr.outputs[0], cr.inputs[0]); L.new(cr.outputs[0], N['Background'].inputs[0])
    for n, en, d in (('Key', 4.0, (0.5, 0.35, 1.1)), ('Fill', 0.9, (-0.6, -0.8, 0.5)), ('Rim', 0.6, (-1, 0.2, 0.6))): o = bpy.data.objects[n]; o.data.energy = en; o.rotation_euler = V(d).to_track_quat('Z', 'Y').to_euler()


def head(show):
    """Cabeza y casco a la vista o no (en 1.ª persona el juego oculta la cabeza)."""
    for o in bpy.data.objects:
        if o.name.startswith(HEAD): o.hide_render = not show
HEAD = ('Helmet_', 'Visor_', 'Gear_Pinion', 'Pilot_Head', 'Pilot_Eyes')


def first_person(name, at, pitch=GAME_PITCH, show_head=False, helmet=False, res=(1920, 1080)):
    """La pantalla del juego: 16:9, 90 grados en vertical. helmet: el casco, centrado en la cámara como en Unity (marcos al 45 %)."""
    if ONLY and name not in ONLY: return
    cam = C.camara('Cam_' + name); cam.location = V(at); cam.rotation_euler = (rad(90 - pitch), 0, rad(180)); cd = cam.data; cd.type = 'PERSP'; cd.sensor_fit = 'VERTICAL'; cd.angle = rad(FOV); cd.clip_start, cd.clip_end = 0.02, 500
    f = os.path.join(OUT, name + '.png'); head(show_head); render(f, *res)
    if helmet:
        a = pixels(f); root = next(o for o in bpy.data.objects if o.name.startswith('Pilot_Helmet') and o.type == 'EMPTY'); keep = root.matrix_world.copy(); par = root.parent, root.parent_type, root.parent_bone; root.parent = None
        E = V((0, -0.0796 - 0.026, -0.0239 - 0.006)); root.matrix_world = Matrix.Translation(cam.location) @ Matrix.Rotation(rad(pitch), 4, 'X') @ Matrix.Translation(-E); head(True)
        for o in bpy.data.objects: o.hide_render = True if o.name.startswith(('Visor_Glass', 'Pilot_Head', 'Pilot_Eyes')) else o.hide_render
        render(f, *res); b = pixels(f); root.parent, root.parent_type, root.parent_bone = par; root.matrix_world = keep; save(a * 0.55 + b * 0.45, f)
    head(True); C.ok(name)


SEAT_Y, SEAT_Z = 0.10, 0.90                                                                 # dónde va el asiento sobre la espalda: 11 cm más alto que en el concept, para que los pies libren el lomo


def mount(rig, seat, o, back, k=1.0, z=SEAT_Z, y=SEAT_Y):
    """Monta piloto y silla en el dragón. k: cuántas veces más grandes que una persona de 1,80 m."""
    for x in list(bpy.data.collections['Saddle_Proxy'].objects): bpy.data.objects.remove(x, do_unlink=True)
    bpy.data.collections.remove(bpy.data.collections['Saddle_Proxy']); seat.location = (0, y, z); seat.scale = (k, k, k)
    RP.saddle(seat, o['bar'], lambda a, b: (back(a * k, b * k + y) - z) / k); pose, origin, rep = RP.race_pose(o); rig.location = origin; pose.apply(rig); bpy.context.view_layer.update()
    eye = seat.matrix_world @ rep['eyes']; C.info('k %.2f: ojos a (%.2f, %.2f), torso %.0f grados, mirada %.0f, brazo %.2f, manos %.0f grados por debajo de la mirada horizontal' % (k, eye.y, eye.z, rep['torso'], rep['gaze'], rep['Leftarm'], rep['hands_down'])); return eye


NEW_BAR = (0.10, 0.17)                                                                      # el manillar, 10 cm más adelante y 17 más alto: las manos entran en pantalla
CAM_BACK = V((0, 0.10, 0.06))                                                               # margen de la cámara respecto a los ojos: un poco atrás y arriba


if __name__ == '__main__':
    o = dict(RP.RACE); o.update(eval('dict(%s)' % opt('--pose'))); rig, seat, proxy = load(o['bar'])
    pose, origin, rep = RP.race_pose(o); rig.location = origin; pose.apply(rig); bpy.context.view_layer.update()
    for k, v in rep.items(): C.info('%-10s %s' % (k, tuple(round(x, 3) for x in v) if hasattr(v, 'x') else round(v, 3)))
    C.info('piezas sueltas: %s' % [x.name for x in bpy.context.scene.collection.objects])
    studio(32 if DRAFT else 96); RES = (960, 540) if DRAFT else (1920, 1080); BIG = (1000, 750) if DRAFT else (2000, 1500)
    if '--wb' in ARG: workbench()
    overlay('01_concept_side', (10, 10, 440, 373), (0, 520, 0, 0), 1.0, (340, 308), side(340, 308), (1, 0, 0))
    overlay('02_concept_front', (450, 10, 757, 373), (0, 590, 0, 0), 1.18, (616, 262), side(340, 308), (0, -1, 0))
    overlay('03_concept_rear', (450, 383, 757, 746), (0, 640, 0, 0), 1.18, (616, 200), side(340, 308), (0, 1, 0), drop=0.105)
    overlay('04_concept_top', (10, 383, 440, 746), (0, 0, 0, 0), 1.0, (340, 743), side(340, 308), (0, 0, 1))
    overlay34('05_concept_on_dragon')
    if not any(x[:2] > '05' for x in ONLY or ['99']): sys.exit()
    back = dragon(); sky() if '--wb' not in ARG else None; o2 = dict(o, bar=NEW_BAR)
    eye = mount(rig, seat, o, back); first_person('06_fp_current_camera', GAME_CAM, show_head=True, res=RES); first_person('07_fp_concept_handlebar', eye + CAM_BACK, res=RES)
    eye = mount(rig, seat, o2, back); at = eye + CAM_BACK; first_person('08_fp_raised_handlebar', at, res=RES); first_person('09_fp_raised_handlebar_helmet', at, helmet=True, res=RES)
    c = V((0, -0.2, 1.0)); view('10_on_dragon_front', c + V((3.0, -3.6, 1.5)), c, 45, BIG); view('11_on_dragon_rear', c + V((3.0, 3.6, 1.7)), c, 45, BIG); full = bpy.data.objects['Tyrant_Glide']; half = cut(full); full.hide_render = True
    view('12_on_dragon_side', (30, -0.3, 1.0), (0, -0.3, 1.0), res=BIG, ortho=3.4); full.hide_render = False; half.hide_render = True
    for n, k in (('a', 1.0), ('b', 1.3), ('c', 1.6)):                                          # tamaños: piloto y silla juntos
        eye = mount(rig, seat, o2, back, k, 0.55 + (SEAT_Z - 0.55) * k, SEAT_Y + (k - 1) * 0.45); c = V((0, 0.2, 0.8))
        view('13%s_size_x%.1f' % (n, k), c + V((5.2, 6.4, 3.4)), c, 45, BIG); first_person('14%s_fp_size_x%.1f' % (n, k), eye + CAM_BACK * k, res=RES)
    mount(rig, seat, o2, back)
    if '--save' in ARG: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(C.PROYECTOS, 'saddle_fit_test.blend'))
