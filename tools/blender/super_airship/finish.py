"""Cierre del .blend: cámaras de las cuatro láminas (con la lámina de fondo, para superponerla), luces, cielo, resplandor y la vista 3D lista
para abrir el archivo y mirarlo sin tocar nada."""
import bpy, os
import kit, review
from kit import P, TO_WORLD

CAMS = (('persp', 'Cam_Perspective'), ('side', 'Cam_Side'), ('front', 'Cam_Front'), ('top', 'Cam_Top'))


def _review():
    c = bpy.data.collections.get('Review')
    if c is None: c = bpy.data.collections.new('Review'); bpy.context.scene.collection.children.link(c)
    return c


def cameras():
    """Una cámara por lámina. La imagen va de fondo y oculta: se enciende en la cámara, en «Background Images»."""
    col = _review()
    for v, name in CAMS:
        W, H = review.set_view(v); src = bpy.data.objects['ReviewCam']; cam = bpy.data.objects.new(name, src.data.copy()); cam.data.name = name; cam.matrix_world = src.matrix_world.copy(); col.objects.link(cam); cd = cam.data
        if cd.type == 'PERSP': cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 36.0 * H / W                      # el barco cabe entero en 16:9
        f = os.path.join(review.REFS, review.VIEWS[v][0])
        if os.path.exists(f): bg = cd.background_images.new(); bg.image = bpy.data.images.load(f, check_existing=True); bg.alpha = 0.5; bg.display_depth = 'FRONT'; bg.frame_method = 'FIT'; cd.show_background_images = False
    s = bpy.data.objects['ReviewCam']; d = s.data; bpy.data.objects.remove(s); bpy.data.cameras.remove(d); bpy.context.scene.camera = bpy.data.objects['Cam_Perspective']


def glow(strength=0.5, size=0.55, threshold=0.92):
    """Resplandor de las luces en el compositor."""
    sc = bpy.context.scene; ng = bpy.data.node_groups.new('Glow', 'CompositorNodeTree'); ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl, gl, out = ng.nodes.new('CompositorNodeRLayers'), ng.nodes.new('CompositorNodeGlare'), ng.nodes.new('NodeGroupOutput'); rl.location, gl.location, out.location = (-300, 0), (0, 0), (300, 0)
    for k, v in (('Type', 'Bloom'), ('Quality', 'High'), ('Threshold', threshold), ('Smoothness', 0.25), ('Strength', strength), ('Size', size), ('Saturation', 1.0)):
        s = gl.inputs.get(k)
        if s is not None:
            try: s.default_value = v
            except Exception as e: print('resplandor:', k, e)
    ng.links.new(rl.outputs['Image'], gl.inputs['Image']); ng.links.new(gl.outputs['Image'], out.inputs[0]); sc.compositing_node_group = ng


def viewport():
    """Encuadre de la lámina en perspectiva y recorte para un barco de 1 km. La pestaña Layout abre con materiales, luces y resplandor
    (Material Preview con las luces y el cielo de la escena: Blender pasa Rendered a Solid al abrir); las demás, en sólido, más ligero para moverse."""
    cam = bpy.data.objects['Cam_Perspective']; lit = {s.name for w in bpy.data.workspaces if w.name == 'Layout' for s in w.screens}
    for scr in bpy.data.screens:
        for ar in scr.areas:
            if ar.type != 'VIEW_3D': continue
            for sp in ar.spaces:
                if sp.type != 'VIEW_3D': continue
                sp.clip_start, sp.clip_end = 1.0, 20000.0; sh = sp.shading; sh.type = 'SOLID'; sh.use_compositor = 'ALWAYS'; sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_cavity = True; sh.cavity_type = 'BOTH'; ov = sp.overlay; ov.show_floor = ov.show_axis_x = ov.show_axis_y = ov.show_relationship_lines = False
                sh.use_scene_lights = sh.use_scene_world = True
                if scr.name in lit: sh.type = 'MATERIAL'
                r = sp.region_3d
                if r: r.view_perspective = 'PERSP'; r.view_location = TO_WORLD @ P(960, 0, 40); r.view_distance = 1250; r.view_rotation = cam.matrix_world.to_quaternion()


def prepare():
    sc = bpy.context.scene; review.engine('eevee', 64); cameras(); col = _review()
    for n in ('Sun', 'Rim'):
        o = bpy.data.objects.get(n)
        if o:
            for c in list(o.users_collection): c.objects.unlink(o)
            col.objects.link(o)
    r = sc.render; r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100; r.use_border = r.use_crop_to_border = False; r.filepath = '//super_airship_'
    glow(); viewport()
    for im in bpy.data.images:                                              # la textura de las velas viaja dentro del archivo
        if im.name.startswith('sail_energy') and not im.packed_file: im.pack()
    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
