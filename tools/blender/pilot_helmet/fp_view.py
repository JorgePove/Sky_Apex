"""Vista desde dentro del casco (1.ª persona) de un pilot_helmet*.blend: render y cuánto de la pantalla tapa cada cosa.

Uso:  node tools/blender/run.mjs tools/blender/pilot_helmet/fp_view.py -- <archivo.blend> <salida.png> [--open 1] [--eyes 0,-0.0796,-0.0239]
      [--fov 72] [--samples 48] [--norender]
La cámara es la de Unity (PilotCamera): los ojos del piloto + 1 cm, 72° en vertical, 16:9 y mirando al frente."""
import bpy, os, sys
import numpy as np
from math import radians as rad, tan
from mathutils import Vector as V
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common

A = sys.argv[sys.argv.index('--') + 1:]
def opt(n, d): return A[A.index(n) + 1] if n in A else d
EYES = V([float(x) for x in opt('--eyes', '0,-0.0796,-0.0239').split(',')]); FOV = float(opt('--fov', 72))
bpy.ops.wm.open_mainfile(filepath=A[0]); D = bpy.data.objects; sc = bpy.context.scene
D['Pilot_Helmet']['visor_open'] = float(opt('--open', 0)); D['Pilot_Helmet'].update_tag(); sc.frame_set(1)
for o in list(D):
    if o.type == 'LIGHT' or o.name.startswith('Ref_'): D.remove(o)

# --- cuánto tapa: un rayo por punto de una rejilla de 320 x 180
GLASS = ('Visor_Glass',); n = {}; W, H = 320, 180; t = tan(rad(FOV / 2)); centre = [0, 0]
for o in D:
    if o.name in GLASS: o.hide_viewport = True
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
for j in range(H):
    for i in range(W):
        x, z = (2 * (i + 0.5) / W - 1), (1 - 2 * (j + 0.5) / H)
        d = V((-x * t * 16 / 9, -1.0, z * t)).normalized()
        hit, _, _, _, ob, _ = sc.ray_cast(dg, EYES, d)
        k = 'visera' if hit and ob.name.startswith('Visor_') else ('casco' if hit else 'libre'); n[k] = n.get(k, 0) + 1
        if abs(x) < 0.5 and abs(z) < 0.5: centre[0] += 1; centre[1] += k == 'visera'
tot = W * H
common.info('pantalla: visera %.1f %%, resto del casco %.1f %%, libre %.1f %%; en la mitad central, la visera tapa el %.1f %%' % (
    100 * n.get('visera', 0) / tot, 100 * n.get('casco', 0) / tot, 100 * n.get('libre', 0) / tot, 100 * centre[1] / centre[0]))
for o in D:
    if o.name in GLASS: o.hide_viewport = False
if '--norender' in A: sys.exit()

# --- render con un cielo sencillo
sc.render.engine = 'CYCLES'; sc.cycles.samples = int(opt('--samples', 48)); sc.cycles.use_denoising = True
try:
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
    for q in pr.devices: q.use = q.type == 'OPTIX'
    sc.cycles.device = 'GPU'
except Exception as e: common.aviso(str(e))
w = bpy.data.worlds.new('Sky'); sc.world = w; w.use_nodes = True; nt = w.node_tree; N, L = nt.nodes, nt.links
tc = N.new('ShaderNodeTexCoord'); sp = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sp.inputs[0])
cr = N.new('ShaderNodeValToRGB'); e = cr.color_ramp.elements
e[0].position = 0.0; e[0].color = (0.07, 0.11, 0.07, 1); e[1].position = 1.0; e[1].color = (0.10, 0.26, 0.70, 1)
for p, c in ((0.497, (0.22, 0.30, 0.22, 1)), (0.503, (0.78, 0.86, 0.95, 1)), (0.64, (0.30, 0.54, 0.92, 1))): x = e.new(p); x.color = c
mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = -1
L.new(sp.outputs['Z'], mr.inputs['Value']); L.new(mr.outputs[0], cr.inputs[0]); L.new(cr.outputs[0], N['Background'].inputs[0])
cam = bpy.data.cameras.new('fp'); co = D.new('fp', cam); sc.collection.objects.link(co); sc.camera = co
co.location = EYES; co.rotation_euler = (rad(90), 0, rad(180))
cam.sensor_fit = 'VERTICAL'; cam.angle = rad(FOV); cam.clip_start = 0.01; cam.clip_end = 100
sc.view_settings.view_transform = 'Standard'; sc.render.resolution_x = 1280; sc.render.resolution_y = 720; sc.render.resolution_percentage = 100
sc.render.filepath = os.path.abspath(A[1]); sc.render.image_settings.file_format = 'PNG'
bpy.ops.render.render(write_still=True); common.ok('vista -> ' + A[1])
