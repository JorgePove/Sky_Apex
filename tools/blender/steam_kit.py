"""Herramientas comunes para modelar piezas por código (sacadas del casco del piloto): utilidades de geometría
(cajas, cilindros, remaches, barridos de perfiles), materiales gastados con texturas de ambientCG y render de revisión.

Uso:  import steam_kit as K;  K.COL = colección donde van los objetos nuevos."""
import bpy, bmesh, os, math
import numpy as np
from mathutils import Vector as V, Matrix
from math import sin, cos, pi, radians as rad
import common

COL = None                                         # colección de destino (la pone el script que importa)

def sstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t
def mx(v): return V((-v[0], v[1], v[2]))           # espejo en X

def link(ob, parent=None):
    (COL or bpy.context.scene.collection).objects.link(ob)
    if parent is not None: ob.parent = parent
    return ob

def basis(o, z, xhint=None):
    z = V(z).normalized()
    if xhint is None: xhint = V((1, 0, 0)) if abs(z.x) < 0.9 else V((0, 1, 0))
    x = V(xhint) - z * V(xhint).dot(z); x.normalize(); y = z.cross(x)
    M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = V(o); return M

def shade(me, smooth):
    me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons))

def finish_mesh(me, recalc=False, outward=None):
    if recalc or outward is not None:
        bm = bmesh.new(); bm.from_mesh(me)
        if recalc: bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if outward is not None:
            bm.normal_update()
            good = sum(1 for f in bm.faces if f.normal.dot(f.calc_center_median() - V(outward)) > 0)
            if good < len(bm.faces) / 2: bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
    me.update()

def mesh_obj(name, verts, faces, mats, parent=None, smooth=True, loop_uvs=None, mat_idx=None, outward=None, recalc=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    if loop_uvs is not None:
        uvl = me.uv_layers.new(name='UVMap'); uvl.data.foreach_set('uv', [c for uv in loop_uvs for c in uv])
    for m in mats: me.materials.append(m)
    if mat_idx is not None: me.polygons.foreach_set('material_index', mat_idx)
    finish_mesh(me, recalc, outward); shade(me, smooth)
    return link(bpy.data.objects.new(name, me), parent)

class Parts:
    """Acumula piezas en un bmesh y las convierte en un objeto."""
    def __init__(self): self.bm = bmesh.new()
    def box(self, M, sx, sy, sz):
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=M @ Matrix.Diagonal((sx, sy, sz, 1)))
    def cyl(self, M, r1, r2, depth, seg=16):
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r1, radius2=r2, depth=depth, matrix=M)
    def sphere(self, M, r, u=10, v=6):
        bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=v, radius=r, matrix=M)
    def rivet(self, p, n, r=0.0021):
        self.sphere(basis(p, n) @ Matrix.Diagonal((1, 1, 0.6, 1)), r, 8, 5)
    def add(self, verts, faces):
        bv = [self.bm.verts.new(V(v)) for v in verts]
        for f in faces:
            try: self.bm.faces.new([bv[i] for i in f])
            except ValueError: pass
    def prism(self, M, pts2d, z0, z1):
        """Prisma de contorno pts2d (en el plano XY local) entre z0 y z1 (eje Z local)."""
        n = len(pts2d)
        vs = [M @ V((x, y, z0)) for (x, y) in pts2d] + [M @ V((x, y, z1)) for (x, y) in pts2d]
        fs = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self.add(vs, fs)
    def obj(self, name, mats, parent=None, smooth=False, recalc=True, bevel=None, bevel_seg=2, harden=True):
        me = bpy.data.meshes.new(name); self.bm.to_mesh(me); self.bm.free()
        for m in (mats if isinstance(mats, (list, tuple)) else [mats]): me.materials.append(m)
        finish_mesh(me, recalc); shade(me, smooth)
        ob = link(bpy.data.objects.new(name, me), parent)
        if bevel:
            b = ob.modifiers.new('Bevel', 'BEVEL'); b.width = bevel; b.segments = bevel_seg; b.limit_method = 'ANGLE'
            b.angle_limit = rad(35)
            if harden:
                shade(me, True)
                try: b.harden_normals = True
                except Exception: pass
        return ob

def frames(pts, ups):
    out = []; n = len(pts)
    for i in range(n):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        u = V(ups[i]) - t * V(ups[i]).dot(t)
        if u.length < 1e-9: u = t.orthogonal()
        u.normalize(); out.append((t, u, t.cross(u)))
    return out

def transport_ups(pts, up0):
    ups = []; u = V(up0)
    for i in range(len(pts)):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = u - t * u.dot(t); u.normalize(); ups.append(u.copy())
    return ups

def sweep_geom(pts, ups, prof, closed_prof=True, caps=True, scales=None):
    F = frames(pts, ups); m = len(prof); verts = []; faces = []
    for i, (p, (t, u, b)) in enumerate(zip(pts, F)):
        s = scales[i] if scales is not None else 1.0
        for (x, y) in prof: verts.append(p + b * (x * s) + u * (y * s))
    for i in range(len(pts) - 1):
        for j in range(m if closed_prof else m - 1):
            faces.append((i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j))
    if caps and closed_prof:
        faces.append(tuple(range(m))[::-1]); faces.append(tuple((len(pts) - 1) * m + j for j in range(m)))
    return verts, faces

def prof_circle(r, n=10): return [(r * cos(2 * pi * k / n), r * sin(2 * pi * k / n)) for k in range(n)]
def prof_rect(w, h0, h1, ch=0.0):
    a, b = w / 2, ch
    if ch <= 0: return [(-a, h0), (a, h0), (a, h1), (-a, h1)]
    return [(-a, h0), (a, h0), (a, h1 - b), (a - b, h1), (-a + b, h1), (-a, h1 - b)]
def prof_halfround(w, h, n=7):
    return [(-w / 2, -0.0005)] + [(-w / 2 * cos(pi * k / (n - 1)), h * sin(pi * k / (n - 1))) for k in range(n)] + [(w / 2, -0.0005)]

def catmull(ctrl, per=12):
    P = [V(c) for c in ctrl]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(per):
            t = k / per; t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-2]); return out

def along(pts, step, start=0.0, end_margin=0.0):
    """Índices/puntos repartidos cada «step» metros a lo largo de la polilínea."""
    d = [0.0]
    for i in range(1, len(pts)): d.append(d[-1] + (pts[i] - pts[i - 1]).length)
    out = []; s = start; L = d[-1] - end_margin; j = 0
    while s <= L + 1e-9:
        while j < len(d) - 2 and d[j + 1] < s: j += 1
        t = (s - d[j]) / max(1e-9, d[j + 1] - d[j]); out.append((j, t, pts[j].lerp(pts[j + 1], t))); s += step
    return out

def gear_geom(r_root, r_tip, teeth, thick, phase=0.0):
    """Engranaje en el plano YZ (eje X), centrado en el origen."""
    pts = []; da = 2 * pi / teeth
    for k in range(teeth):
        a0 = phase + k * da
        for f, r in ((-0.5, r_root), (-0.27, r_root), (-0.15, r_tip), (0.15, r_tip), (0.27, r_root)):
            a = a0 + f * da; pts.append((r * cos(a), r * sin(a)))
    n = len(pts)
    vs = [V((-thick / 2, y, z)) for y, z in pts] + [V((thick / 2, y, z)) for y, z in pts] + [V((-thick / 2, 0, 0)), V((thick / 2, 0, 0))]
    fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    fs += [(2 * n, (i + 1) % n, i) for i in range(n)] + [(2 * n + 1, n + i, n + (i + 1) % n) for i in range(n)]
    return vs, fs

# ----------------------------------------------------------------------------------------------- materiales
def sock(coll, ident):
    for s in coll:
        if s.identifier == ident: return s
    return coll[ident]

def mathn(nt, op, a, b=None, clamp=False):
    n = nt.nodes.new('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
    for i, x in enumerate((a, b)):
        if x is None: continue
        if isinstance(x, (int, float)): n.inputs[i].default_value = x
        else: nt.links.new(x, n.inputs[i])
    return n.outputs[0]

TEX = os.path.join(common.PROYECTOS, 'textures', 'ambientcg')   # texturas CC0 de ambientCG (fuera del repo)

def timg(nt, vec, tid, kind, uv=False):
    f = os.path.join(TEX, tid, '%s_2K-JPG_%s.jpg' % (tid, kind))
    if not os.path.exists(f): return None
    im = bpy.data.images.load(f, check_existing=True)
    if kind != 'Color': im.colorspace_settings.name = 'Non-Color'
    n = nt.nodes.new('ShaderNodeTexImage'); n.image = im
    if not uv: n.projection = 'BOX'; n.projection_blend = 0.3
    nt.links.new(vec, n.inputs['Vector']); return n.outputs['Color']

def mat_pbr(name, c1, c2=None, metal=0.0, r1=0.5, r2=None, scale=25.0, ramp=(0.35, 0.65), bump=0.0, bscale=150.0,
            emis=None, estr=0.0, detail=6.0, spec=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links; P = N.get('Principled BSDF')
    P.inputs['Metallic'].default_value = metal; P.inputs['Base Color'].default_value = (*c1, 1); P.inputs['Roughness'].default_value = r1
    m.diffuse_color = (*c1, 1); m.metallic = metal; m.roughness = r1
    tc = N.new('ShaderNodeTexCoord')
    if c2 is not None or r2 is not None:
        nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = detail
        L.new(tc.outputs['Object'], nz.inputs['Vector'])
        cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position = ramp[0]; cr.color_ramp.elements[1].position = ramp[1]
        L.new(nz.outputs['Fac'], cr.inputs['Fac'])
        if c2 is not None:
            mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'
            L.new(cr.outputs['Color'], sock(mix.inputs, 'Factor_Float'))
            sock(mix.inputs, 'A_Color').default_value = (*c1, 1); sock(mix.inputs, 'B_Color').default_value = (*c2, 1)
            L.new(sock(mix.outputs, 'Result_Color'), P.inputs['Base Color'])
        if r2 is not None:
            mr = N.new('ShaderNodeMapRange'); L.new(cr.outputs['Color'], mr.inputs['Value'])
            mr.inputs['To Min'].default_value = r1; mr.inputs['To Max'].default_value = r2
            L.new(mr.outputs['Result'], P.inputs['Roughness'])
    if bump > 0:
        nb = N.new('ShaderNodeTexNoise'); nb.inputs['Scale'].default_value = bscale; nb.inputs['Detail'].default_value = 4.0
        L.new(tc.outputs['Object'], nb.inputs['Vector'])
        bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.0005
        L.new(nb.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], P.inputs['Normal'])
    if spec is not None: P.inputs['Specular IOR Level'].default_value = spec
    if emis is not None:
        P.inputs['Emission Color'].default_value = (*emis, 1); P.inputs['Emission Strength'].default_value = estr
    return m

def mat_worn(name, base, wear=None, grime=(0.02, 0.012, 0.008), metal=0.0, rough=(0.5, 0.4, 0.75), mscale=18.0,
             stretch=(1, 1, 1), wear_ramp=(0.45, 0.8), ao=0.012, grime_k=1.0, bump=0.0, bscale=220.0, grain=0.0,
             gscale=900.0, spec=None, rust=None, rust_ramp=(0.6, 0.7), rust_scale=9.0, rust_metal=0.0, emis=None, estr=0.0,
             tex=None, tscale=6.0, tint=(1.0, 1.0, 1.0), tbump=0.6, twear=0.3, trough=0.7, tbw=False):
    """Material gastado: manchas de desgaste (ruido), suciedad en los recovecos (oclusión ambiental), óxido o pátina
    opcional y relieve fino (ruido + grano de Voronoi). Funciona en Cycles y en EEVEE."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links; P = N.get('Principled BSDF')
    P.inputs['Metallic'].default_value = metal; P.inputs['Roughness'].default_value = rough[0]
    P.inputs['Base Color'].default_value = (*base, 1)
    m.diffuse_color = (*base, 1); m.metallic = metal; m.roughness = rough[0]
    if spec is not None: P.inputs['Specular IOR Level'].default_value = spec
    tc = N.new('ShaderNodeTexCoord')
    mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = stretch; L.new(tc.outputs['Object'], mp.inputs['Vector'])
    def mix_col(fac, a, b):
        x = N.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.clamp_factor = True
        L.new(fac, sock(x.inputs, 'Factor_Float'))
        for ident, v in (('A_Color', a), ('B_Color', b)):
            if isinstance(v, tuple): sock(x.inputs, ident).default_value = (*v, 1)
            else: L.new(v, sock(x.inputs, ident))
        return sock(x.outputs, 'Result_Color')
    def mix_f(fac, a, b):
        x = N.new('ShaderNodeMix'); x.data_type = 'FLOAT'; x.clamp_factor = True
        L.new(fac, sock(x.inputs, 'Factor_Float'))
        for ident, v in (('A_Float', a), ('B_Float', b)):
            if isinstance(v, (int, float)): sock(x.inputs, ident).default_value = v
            else: L.new(v, sock(x.inputs, ident))
        return sock(x.outputs, 'Result_Float')
    def remap(src, a, b):
        r = N.new('ShaderNodeMapRange'); L.new(src, r.inputs['Value'])
        r.inputs['From Min'].default_value = a; r.inputs['From Max'].default_value = b; r.clamp = True
        return r.outputs['Result']
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = mscale; nz.inputs['Detail'].default_value = 8.0
    nz.inputs['Roughness'].default_value = 0.62; L.new(mp.outputs['Vector'], nz.inputs['Vector'])
    wm = remap(nz.outputs['Fac'], *wear_ramp)
    col = mix_col(wm, base, wear) if wear is not None else base
    rgh = mix_f(wm, rough[0], rough[1]); met = metal
    tv = None
    if tex is not None and os.path.isdir(os.path.join(TEX, tex)):      # textura de ambientCG (proyección en caja)
        mt = N.new('ShaderNodeMapping'); mt.inputs['Scale'].default_value = (tscale, tscale, tscale)
        L.new(tc.outputs['Object'], mt.inputs['Vector']); tv = mt.outputs['Vector']
        tm = N.new('ShaderNodeMix'); tm.data_type = 'RGBA'; tm.blend_type = 'MULTIPLY'; sock(tm.inputs, 'Factor_Float').default_value = 1.0
        tc_ = timg(nt, tv, tex, 'Color')
        if tbw:                                                      # solo la luminancia (para teñir una textura de otro color)
            bw = N.new('ShaderNodeRGBToBW'); L.new(tc_, bw.inputs['Color']); tc_ = bw.outputs['Val']
        L.new(tc_, sock(tm.inputs, 'A_Color')); sock(tm.inputs, 'B_Color').default_value = (*tint, 1)
        tcol = sock(tm.outputs, 'Result_Color')
        col = mix_col(mathn(nt, 'MULTIPLY', wm, twear), tcol, wear) if wear is not None else tcol
        tr = timg(nt, tv, tex, 'Roughness')
        if tr is not None: rgh = mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', rgh, 1.0 - trough), mathn(nt, 'MULTIPLY', tr, trough))
        grain = 0.0; bump *= 0.3
    if rust is not None:
        nr = N.new('ShaderNodeTexNoise'); nr.inputs['Scale'].default_value = rust_scale; nr.inputs['Detail'].default_value = 10.0
        nr.inputs['Roughness'].default_value = 0.7; L.new(tc.outputs['Object'], nr.inputs['Vector'])
        rm = remap(nr.outputs['Fac'], *rust_ramp)
        col = mix_col(rm, col, rust); rgh = mix_f(rm, rgh, 0.85); met = mix_f(rm, metal, rust_metal)
    ao_n = N.new('ShaderNodeAmbientOcclusion'); ao_n.inputs['Distance'].default_value = ao
    try: ao_n.samples = 16
    except Exception: pass
    g = remap(ao_n.outputs['AO'], 1.0, 1.0 - 0.55 / max(0.2, grime_k))
    col = mix_col(g, col, grime); rgh = mix_f(g, rgh, rough[2])
    if isinstance(col, tuple): P.inputs['Base Color'].default_value = (*col, 1)
    else: L.new(col, P.inputs['Base Color'])
    L.new(rgh, P.inputs['Roughness'])
    if isinstance(met, (int, float)): P.inputs['Metallic'].default_value = met
    else: L.new(met, P.inputs['Metallic'])
    h = None
    if tv is not None and tbump > 0:
        td = timg(nt, tv, tex, 'Displacement')
        if td is not None: h = mathn(nt, 'MULTIPLY', td, tbump)
    if bump > 0 or grain > 0 or h is not None:
        if bump > 0:
            nb = N.new('ShaderNodeTexNoise'); nb.inputs['Scale'].default_value = bscale; nb.inputs['Detail'].default_value = 6.0
            L.new(tc.outputs['Object'], nb.inputs['Vector']); hb = mathn(nt, 'MULTIPLY', nb.outputs['Fac'], bump)
            h = hb if h is None else mathn(nt, 'ADD', h, hb)
        if grain > 0:
            vo = N.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = gscale
            L.new(tc.outputs['Object'], vo.inputs['Vector'])
            gv = mathn(nt, 'MULTIPLY', vo.outputs['Distance'], grain)
            h = gv if h is None else mathn(nt, 'ADD', h, gv)
        bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 1.0; bp.inputs['Distance'].default_value = 0.0006
        L.new(h, bp.inputs['Height']); L.new(bp.outputs['Normal'], P.inputs['Normal'])
    if emis is not None:
        P.inputs['Emission Color'].default_value = (*emis, 1); P.inputs['Emission Strength'].default_value = estr
    return m

def mat_glass(name, tint=(0.62, 0.78, 0.84), frac=0.07, fres=0.45):
    """Cristal: mezcla de transparente y un dieléctrico azulado (refleja con Fresnel, sin espejo metálico)."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear()
    out = N.new('ShaderNodeOutputMaterial'); mix = N.new('ShaderNodeMixShader')
    tr = N.new('ShaderNodeBsdfTransparent'); tr.inputs['Color'].default_value = (0.90, 0.97, 1.0, 1)
    gl = N.new('ShaderNodeBsdfPrincipled'); gl.inputs['Base Color'].default_value = (*tint, 1)
    gl.inputs['Metallic'].default_value = 0.0; gl.inputs['Roughness'].default_value = 0.05
    gl.inputs['Specular IOR Level'].default_value = 0.8
    fr = N.new('ShaderNodeFresnel'); fr.inputs['IOR'].default_value = 1.5
    fac = mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', fr.outputs[0], fres), frac, clamp=True)
    L.new(fac, mix.inputs[0]); L.new(tr.outputs[0], mix.inputs[1]); L.new(gl.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs['Surface'])
    m.diffuse_color = (*tint, 0.3)
    for at, val in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
        try: setattr(m, at, val); break
        except Exception: pass
    m.use_backface_culling = False
    return m

def resample(pts, n):
    """n puntos repartidos por igual a lo largo de la polilínea."""
    d = [0.0]
    for i in range(1, len(pts)): d.append(d[-1] + (pts[i] - pts[i - 1]).length)
    out = []; j = 0
    for k in range(n):
        s = d[-1] * k / (n - 1)
        while j < len(d) - 2 and d[j + 1] < s: j += 1
        t = (s - d[j]) / max(1e-9, d[j + 1] - d[j]); out.append(pts[j].lerp(pts[j + 1], t))
    return out


def setup_render(samples):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'
    try:
        pr = bpy.context.preferences.addons['cycles'].preferences
        for dt in ('OPTIX', 'CUDA'):
            try:
                pr.compute_device_type = dt; pr.get_devices()
                ds = [d for d in pr.devices if d.type == dt]
                if ds:
                    for d in pr.devices: d.use = d.type == dt
                    sc.cycles.device = 'GPU'; break
            except Exception: pass
    except Exception: pass
    sc.cycles.samples = samples; sc.cycles.use_denoising = True
    try: sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception: pass
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
    sc.render.film_transparent = False
    w = bpy.data.worlds.new('Studio'); sc.world = w; w.use_nodes = True
    nt = w.node_tree; N, L = nt.nodes, nt.links
    bg = N['Background']; env = N.new('ShaderNodeTexEnvironment')
    d = bpy.utils.system_resource('DATAFILES', path=os.path.join('studiolights', 'world'))
    for f in ('interior.exr', 'studio.exr', 'city.exr', 'forest.exr'):
        if os.path.exists(os.path.join(d, f)): env.image = bpy.data.images.load(os.path.join(d, f)); break
    L.new(env.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = 0.42
    lp = N.new('ShaderNodeLightPath'); white = N.new('ShaderNodeBackground'); white.inputs['Color'].default_value = (0.92, 0.92, 0.92, 1)
    mix = N.new('ShaderNodeMixShader'); out = N['World Output']
    L.new(lp.outputs['Is Camera Ray'], mix.inputs[0]); L.new(bg.outputs[0], mix.inputs[1]); L.new(white.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs['Surface'])
    for nm, loc, en, size in (('Key', (-0.9, -1.1, 1.1), 45, 0.7), ('Fill', (1.2, -0.7, 0.2), 16, 1.0), ('Rim', (0.4, 1.3, 0.9), 30, 0.8),
                              ('Rim_L', (-1.2, 0.6, 0.3), 14, 0.8)):
        ld = bpy.data.lights.new(nm, 'AREA'); ld.energy = en; ld.size = size
        lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo); lo.location = loc
        lo.rotation_euler = (V((0, 0, -0.04)) - V(loc)).to_track_quat('-Z', 'Y').to_euler()

def sheet(pairs, out, cell=400, cols=4):
    """pairs: lista de rutas (referencia, render...) que se juntan en una rejilla de cell×cell."""
    imgs = []
    for p in pairs:
        im = bpy.data.images.load(p, check_existing=False); im.scale(cell, cell); imgs.append(im)
    rows = (len(imgs) + cols - 1) // cols
    px = np.ones((rows * cell, cols * cell, 4), dtype=np.float32)
    for k, im in enumerate(imgs):
        a = np.empty(cell * cell * 4, dtype=np.float32); im.pixels.foreach_get(a); a = a.reshape(cell, cell, 4)
        r, c = divmod(k, cols); px[(rows - 1 - r) * cell:(rows - r) * cell, c * cell:(c + 1) * cell] = a
    res = bpy.data.images.new('sheet', cols * cell, rows * cell, alpha=False); res.pixels.foreach_set(px.ravel())
    res.filepath_raw = out; res.file_format = 'PNG'; res.save()
    for im in imgs: bpy.data.images.remove(im)
    bpy.data.images.remove(res)
    return out
