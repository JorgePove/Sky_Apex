"""Cámaras y renders de revisión: las cuatro vistas de las láminas (con la misma cámara que el dibujo, ajustada por mínimos cuadrados) y
primeros planos. compare() pone cada recorte del modelo junto al mismo recorte de la referencia."""
import bpy, os, math
import numpy as np
from math import radians as rad, sin, cos
from mathutils import Vector as V, Matrix
import kit
from kit import P, S, TO_WORLD

REFS = os.path.join(os.environ.get('SKY_PROYECTO', os.getcwd()), 'source_assets', 'references', 'super_airship')
SKY = (0.075, 0.147, 0.262)
VIEWS = {'side': ('ref_side.jpg', 2000, 1125), 'top': ('ref_top.jpg', 2000, 1125), 'front': ('ref_front.jpg', 2000, 2000), 'persp': ('ref_perspective.webp', 1024, 753)}


def _cam(right, up, fwd, loc, ortho=None, lens=None, shift=(0, 0)):
    sc = bpy.context.scene; cam = bpy.data.objects.get('ReviewCam')
    if cam is None: cam = bpy.data.objects.new('ReviewCam', bpy.data.cameras.new('ReviewCam')); sc.collection.objects.link(cam)
    M = Matrix((right, up, -fwd)).transposed().to_4x4(); M.translation = loc; cam.matrix_world = M; cd = cam.data; cd.sensor_fit = 'HORIZONTAL'; cd.sensor_width = 36.0
    if ortho: cd.type = 'ORTHO'; cd.ortho_scale = ortho
    else: cd.type = 'PERSP'; cd.lens = lens
    cd.shift_x, cd.shift_y = shift; cd.clip_start, cd.clip_end = 1.0, 20000.0; sc.camera = cam; return cam


def set_view(view):
    """Coloca la cámara de una de las láminas. Devuelve (ancho, alto) en px de la lámina."""
    f, W, H = VIEWS[view]
    if view == 'side':                                                 # ortográfica, girada 5,2° hacia proa y 2° hacia abajo, como el dibujo
        y, p = math.asin(0.09), math.asin(0.035); r = V((-sin(y), cos(y), 0)); fw = V((-cos(y) * cos(p), -sin(y) * cos(p), -sin(p))); u = r.cross(fw)
        c = P(1000 + 0, 0, 620 - H / 2); _cam(r, u, fw, TO_WORLD @ c - fw * 3000, ortho=W * S)
    elif view == 'top':
        _cam(V((0, 1, 0)), V((-1, 0, 0)), V((0, 0, -1)), TO_WORLD @ P(1000 - 4, 0.5, 0) + V((0, 0, 3000)), ortho=W * S)
    elif view == 'front':
        p = 0.109867576; fw = V((0, -cos(p), -sin(p))); r = V((-1, 0, 0)); u = r.cross(fw)
        _cam(r, u, fw, TO_WORLD @ P(6994.07, 0, 790.67), lens=11959.9 / W * 36, shift=(0, (885.2 - H / 2) / W))
    elif view == 'persp':
        yaw, pit, roll = -2.42872, -0.4647, 0.0401; fw = V((cos(pit) * cos(yaw), cos(pit) * sin(yaw), sin(pit))); r = fw.cross(V((0, 0, 1))).normalized(); u = r.cross(fw)
        r, u = r * cos(roll) + u * sin(roll), u * cos(roll) - r * sin(roll); _cam(r, u, fw, TO_WORLD @ V((1777.917, 2544.125, 1177.9)), lens=1464.83 / W * 36)
    return W, H


def look(target, direction, dist, lens=50, up=(0, 0, 1), ortho=None):
    """Primer plano: mira a target (a, s, h) desde «direction» (en ejes s, a, h) a dist px."""
    fw = -V(direction).normalized(); r = fw.cross(V(up)).normalized(); u = r.cross(fw); c = TO_WORLD @ P(*target); _cam(r, u, fw, c - fw * dist * S, lens=lens, ortho=ortho * S if ortho else None)


def engine(kind='wb', samples=32, bg=SKY):
    sc = bpy.context.scene; sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'; sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
    if sc.world is None: sc.world = bpy.data.worlds.new('Sky')
    w = sc.world; w.color = bg
    if kind == 'wb':
        sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_cavity = True; sh.cavity_type = 'BOTH'
        sh.cavity_ridge_factor = 1.0; sh.cavity_valley_factor = 1.0; sh.curvature_ridge_factor = 0.8; sh.curvature_valley_factor = 0.8; sh.show_shadows = False; sh.show_backface_culling = False
        sh.show_object_outline = False; sc.display.render_aa = '8'; return
    w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links; N.clear(); out = N.new('ShaderNodeOutputWorld'); mx = N.new('ShaderNodeMixShader'); lp = N.new('ShaderNodeLightPath')
    b0, b1 = N.new('ShaderNodeBackground'), N.new('ShaderNodeBackground'); b1.inputs[0].default_value = (*bg, 1); tc = N.new('ShaderNodeTexCoord'); sx = N.new('ShaderNodeSeparateXYZ'); cr = N.new('ShaderNodeValToRGB')
    L.new(tc.outputs['Generated'], sx.inputs[0]); mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = -1; L.new(sx.outputs[2], mr.inputs['Value']); L.new(mr.outputs[0], cr.inputs[0])
    e = cr.color_ramp.elements; e[0].color = (0.16, 0.17, 0.24, 1); e[1].color = (0.85, 0.92, 1.05, 1); x = e.new(0.5); x.color = (0.42, 0.5, 0.64, 1); L.new(cr.outputs[0], b0.inputs[0]); b0.inputs[1].default_value = 0.85
    L.new(lp.outputs['Is Camera Ray'], mx.inputs[0]); L.new(b0.outputs[0], mx.inputs[1]); L.new(b1.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0])
    if bpy.data.objects.get('Sun') is None:
        for nm, d, en, col, ang in (('Sun', (0.62, 0.5, 1.0), 3.0, (1.0, 0.95, 0.88), 4), ('Rim', (-0.7, -0.6, 0.35), 0.9, (0.75, 0.85, 1.0), 12)):
            l = bpy.data.lights.new(nm, 'SUN'); l.energy = en; l.color = col; l.angle = rad(ang); o = bpy.data.objects.new(nm, l); sc.collection.objects.link(o); o.rotation_euler = V(d).to_track_quat('Z', 'Y').to_euler()
    if kind == 'eevee':
        sc.render.engine = 'BLENDER_EEVEE'
        for a, v in (('taa_render_samples', samples), ('use_shadows', True), ('use_raytracing', False)):
            try: setattr(sc.eevee, a, v)
            except Exception: pass
    else:
        sc.render.engine = 'CYCLES'
        try:
            pr = bpy.context.preferences.addons['cycles'].preferences
            for dt in ('OPTIX', 'CUDA'):
                pr.compute_device_type = dt; pr.get_devices()
                if any(d.type == dt for d in pr.devices):
                    for d in pr.devices: d.use = d.type == dt
                    sc.cycles.device = 'GPU'; break
        except Exception: pass
        sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 24
        sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.03


def render(path, W, H, crop=None, scale=1.0):
    """Renderiza la vista actual; crop = (x0, y0, x1, y1) en px de la lámina; scale: aumento."""
    r = bpy.context.scene.render; r.resolution_x, r.resolution_y = int(W * scale), int(H * scale); r.resolution_percentage = 100
    if crop:
        r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x = crop[0] / W, crop[2] / W; r.border_min_y, r.border_max_y = 1 - crop[3] / H, 1 - crop[1] / H
    else: r.use_border = r.use_crop_to_border = False
    r.filepath = path; bpy.ops.render.render(write_still=True); r.use_border = r.use_crop_to_border = False; return path


def _load(path):
    im = bpy.data.images.load(path, check_existing=False); w, h = im.size; a = np.empty(w * h * 4, dtype=np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(h, w, 4)[::-1].copy()

def _save(a, path):
    h, w = a.shape[:2]; im = bpy.data.images.new('tmp', w, h, alpha=False); im.pixels.foreach_set(a[::-1].astype(np.float32).ravel()); im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)

def _fit(a, w, h):
    ys = np.clip(np.linspace(0, a.shape[0] - 1, h), 0, a.shape[0] - 1); xs = np.clip(np.linspace(0, a.shape[1] - 1, w), 0, a.shape[1] - 1)
    y0, x0 = np.floor(ys).astype(int), np.floor(xs).astype(int); y1, x1 = np.minimum(y0 + 1, a.shape[0] - 1), np.minimum(x0 + 1, a.shape[1] - 1); fy, fx = (ys - y0)[:, None, None], (xs - x0)[None, :, None]
    return (a[y0][:, x0] * (1 - fx) + a[y0][:, x1] * fx) * (1 - fy) + (a[y1][:, x0] * (1 - fx) + a[y1][:, x1] * fx) * fy


def compare(view, out, crop=None, scale=1.0, mode='stack'):
    """Render de la vista junto a la referencia: stack (referencia arriba, modelo abajo), side (izquierda y derecha) o blend (mezcla)."""
    f, W, H = VIEWS[view]; set_view(view); tmp = out + '.tmp.png'; render(tmp, W, H, crop, scale); a = _load(tmp); os.remove(tmp); ref = _load(os.path.join(REFS, f))
    if crop: ref = ref[max(0, crop[1]):crop[3], max(0, crop[0]):crop[2]]
    ref = _fit(ref, a.shape[1], a.shape[0]); ref[..., 3] = 1; a[..., 3] = 1
    if mode == 'blend': o = ref * 0.5 + a * 0.5
    else:
        bar = np.ones((6, a.shape[1], 4), np.float32) if mode == 'stack' else np.ones((a.shape[0], 6, 4), np.float32); o = np.concatenate([ref, bar, a], axis=0 if mode == 'stack' else 1)
    _save(o, out); return out
