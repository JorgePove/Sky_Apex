"""Casco de los pilotos de dragón (steampunk), modelado por código a partir de las láminas de
source_assets/references/pilot_helmet (abierto y cerrado; frente, perfil, detrás y arriba).

Uso:  node tools/blender/run.mjs tools/blender/pilot_helmet/build_helmet.py [-- --render closed,open] [--check] [--nosave] [--samples 32]
Guarda:  <BLENDER_PROYECTOS>/pilot_helmet.blend   (la visera se mueve con la propiedad «visor_open» de Pilot_Helmet: 0 = cerrada, 1 = abierta)
Renders: tools/blender/output/pilot_helmet/

Ejes: Z arriba, el casco mira a -Y, +X = lado izquierdo del piloto (el del reloj). Unidades: metros.
El origen es el eje de la visera (el centro de los engranajes laterales)."""
import bpy, bmesh, os, sys, math
import numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
from math import sin, cos, pi, radians as rad, degrees as deg

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default=None):
    if name in ARGS:
        i = ARGS.index(name)
        return ARGS[i + 1] if i + 1 < len(ARGS) and not ARGS[i + 1].startswith('--') else True
    return default

OUT = common.carpeta(common.SALIDA, 'pilot_helmet')
REF = os.path.join(common.RAIZ, 'source_assets', 'references', 'pilot_helmet')
BLEND = os.path.join(common.PROYECTOS, 'pilot_helmet.blend')
if isinstance(arg('--out'), str): BLEND = os.path.abspath(arg('--out'))            # otro .blend, para probar sin tocar el bueno
EYES, EYES_FOV = (0.0, -0.0796, -0.0239), 72.0   # los ojos del piloto dentro del casco y el campo de visión vertical (PilotCamera, en Unity)
OPEN_DEG = 58.0                     # giro de la visera abierta (hacia arriba)

def sstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t
def mx(v): return V((-v[0], v[1], v[2]))           # espejo en X

# ----------------------------------------------------------------------------------------------- forma de la calota
C = V((0.0, 0.005, -0.010))
RA, RBF, RBB, RCT, RCB = 0.122, 0.142, 0.150, 0.149, 0.150      # semiejes: ancho, frente, nuca, arriba, abajo
PIV = V((0.0, 0.0, 0.0))

def _radii(q): return RA, (RBF if q.y < 0 else RBB), (RCT if q.z > 0 else RCB)
def dome_F(p):
    q = p - C; a, b, c = _radii(q); return (q.x / a) ** 2 + (q.y / b) ** 2 + (q.z / c) ** 2
def dome_n(p):
    q = p - C; a, b, c = _radii(q); return V((q.x / a ** 2, q.y / b ** 2, q.z / c ** 2)).normalized()
def dome_pt(phi, th, off=0.0):
    """phi: acimut (0 = frente, +90 = +X, 180 = nuca); th: ángulo desde arriba. En radianes."""
    d = V((sin(th) * sin(phi), -sin(th) * cos(phi), cos(th)))
    a, b, c = RA, (RBF if d.y < 0 else RBB), (RCT if d.z > 0 else RCB)
    p = C + V((a * d.x, b * d.y, c * d.z)); n = dome_n(p)
    return p + n * off, n
def ray_dome(o, d, off=0.0):
    d = d.normalized(); lo, hi = 0.0, 0.6
    for _ in range(46):
        m = 0.5 * (lo + hi)
        if dome_F(o + d * m) < 1: lo = m
        else: hi = m
    p = o + d * lo; n = dome_n(p)
    return p + n * off, n
def G(gam, psi, off=0.0):
    """Parametrización «alrededor del eje de la visera»: gam = ángulo de cabeceo (0 = frente, 90 = arriba, 180 = nuca),
    psi = ángulo lateral (0 = plano medio, +90 = engranaje del lado +X). Grados."""
    g, s = rad(gam), rad(psi)
    return ray_dome(PIV, V((sin(s), -cos(s) * cos(g), cos(s) * sin(g))), off)
def toward(target, off=0.0): return ray_dome(C, V(target) - C, off)

# Borde inferior de la calota (en grados): abertura de la cara delante, por debajo de las orejeras a los lados, nuca detrás
PH_OPEN, PH_BL, TH_OPEN, TH_SIDE, TH_BACK = 50.0, 14.0, 76.0, 140.0, 128.0
def th_max(phi_deg):
    a = abs((phi_deg + 180.0) % 360.0 - 180.0)
    bottom = TH_SIDE + (TH_BACK - TH_SIDE) * sstep(105, 180, a)
    top = TH_OPEN + 9.0 * min(1.0, a / PH_OPEN) ** 2
    return top + (bottom - top) * sstep(PH_OPEN, PH_OPEN + PH_BL, a)

# ----------------------------------------------------------------------------------------------- utilidades de malla
COL = None
def link(ob, parent=None):
    COL.objects.link(ob)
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

def mat_quilt(name, base=(0.11, 0.065, 0.045), seam=(0.035, 0.022, 0.016), cell=0.026):
    """Forro acolchado en rombos (usa la UV en metros de la calota)."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links; P = N.get('Principled BSDF')
    P.inputs['Roughness'].default_value = 0.6; m.diffuse_color = (*base, 1)
    tc = N.new('ShaderNodeTexCoord')
    if os.path.isdir(os.path.join(TEX, 'Leather034C')):
        mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (7.8, 7.8, 7.8)
        L.new(tc.outputs['Object'], mp.inputs['Vector']); v = mp.outputs['Vector']
        tm = N.new('ShaderNodeMix'); tm.data_type = 'RGBA'; tm.blend_type = 'MULTIPLY'; sock(tm.inputs, 'Factor_Float').default_value = 1.0
        L.new(timg(nt, v, 'Leather034C', 'Color'), sock(tm.inputs, 'A_Color')); sock(tm.inputs, 'B_Color').default_value = (1.4, 1.1, 0.95, 1)
        L.new(sock(tm.outputs, 'Result_Color'), P.inputs['Base Color'])
        L.new(timg(nt, v, 'Leather034C', 'Roughness'), P.inputs['Roughness'])
        bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 1.0; bp.inputs['Distance'].default_value = 0.004
        L.new(timg(nt, v, 'Leather034C', 'Displacement'), bp.inputs['Height']); L.new(bp.outputs['Normal'], P.inputs['Normal'])
        return m
    sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['UV'], sep.inputs[0])
    k = pi / cell
    a = mathn(nt, 'ABSOLUTE', mathn(nt, 'SINE', mathn(nt, 'MULTIPLY', mathn(nt, 'ADD', sep.outputs[0], sep.outputs[1]), k)))
    b = mathn(nt, 'ABSOLUTE', mathn(nt, 'SINE', mathn(nt, 'MULTIPLY', mathn(nt, 'SUBTRACT', sep.outputs[0], sep.outputs[1]), k)))
    h = mathn(nt, 'POWER', mathn(nt, 'MULTIPLY', a, b), 0.45)
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    L.new(h, sock(mix.inputs, 'Factor_Float'))
    sock(mix.inputs, 'A_Color').default_value = (*seam, 1); sock(mix.inputs, 'B_Color').default_value = (*base, 1)
    L.new(sock(mix.outputs, 'Result_Color'), P.inputs['Base Color'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.8; bp.inputs['Distance'].default_value = 0.004
    L.new(h, bp.inputs['Height']); L.new(bp.outputs['Normal'], P.inputs['Normal'])
    return m

def mat_worn(name, base, wear=None, grime=(0.02, 0.012, 0.008), metal=0.0, rough=(0.5, 0.4, 0.75), mscale=18.0,
             stretch=(1, 1, 1), wear_ramp=(0.45, 0.8), ao=0.012, grime_k=1.0, bump=0.0, bscale=220.0, grain=0.0,
             gscale=900.0, spec=None, rust=None, rust_ramp=(0.6, 0.7), rust_scale=9.0, rust_metal=0.0, emis=None, estr=0.0,
             tex=None, tscale=6.0, tint=(1.0, 1.0, 1.0), tbump=0.6, twear=0.3, trough=0.7):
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
        L.new(timg(nt, tv, tex, 'Color'), sock(tm.inputs, 'A_Color')); sock(tm.inputs, 'B_Color').default_value = (*tint, 1)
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

def mat_mesh(name, cell=0.0042):
    """Rejilla de malla romboidal (usa la UV en metros)."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links; P = N.get('Principled BSDF')
    m.diffuse_color = (0.05, 0.045, 0.04, 1)
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['UV'], sep.inputs[0])
    k = pi / cell
    a = mathn(nt, 'ABSOLUTE', mathn(nt, 'SINE', mathn(nt, 'MULTIPLY', mathn(nt, 'ADD', sep.outputs[0], sep.outputs[1]), k)))
    b = mathn(nt, 'ABSOLUTE', mathn(nt, 'SINE', mathn(nt, 'MULTIPLY', mathn(nt, 'SUBTRACT', sep.outputs[0], sep.outputs[1]), k)))
    def wire(s):
        r = N.new('ShaderNodeMapRange'); L.new(s, r.inputs['Value'])
        r.inputs['From Min'].default_value = 0.16; r.inputs['From Max'].default_value = 0.36
        r.inputs['To Min'].default_value = 1.0; r.inputs['To Max'].default_value = 0.0
        return r.outputs['Result']
    w = mathn(nt, 'MAXIMUM', wire(a), wire(b))
    x = N.new('ShaderNodeMix'); x.data_type = 'RGBA'
    L.new(w, sock(x.inputs, 'Factor_Float'))
    sock(x.inputs, 'A_Color').default_value = (0.004, 0.003, 0.003, 1); sock(x.inputs, 'B_Color').default_value = (0.16, 0.12, 0.07, 1)
    L.new(sock(x.outputs, 'Result_Color'), P.inputs['Base Color'])
    L.new(w, P.inputs['Metallic'])
    rr = N.new('ShaderNodeMapRange'); L.new(w, rr.inputs['Value']); rr.inputs['To Min'].default_value = 0.9; rr.inputs['To Max'].default_value = 0.42
    L.new(rr.outputs['Result'], P.inputs['Roughness'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.9; bp.inputs['Distance'].default_value = 0.0012
    L.new(w, bp.inputs['Height']); L.new(bp.outputs['Normal'], P.inputs['Normal'])
    return m

def mat_glass(name, tint=(0.92, 0.92, 0.92), frac=0.0, fres=0.30, wear=None):
    """Cristal: mezcla de transparente y un dieléctrico sin color (refleja con Fresnel, sin espejo metálico). wear: textura de rayaduras (R) y manchas (G)."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear()
    out = N.new('ShaderNodeOutputMaterial'); mix = N.new('ShaderNodeMixShader')
    tr = N.new('ShaderNodeBsdfTransparent'); tr.inputs['Color'].default_value = (1, 1, 1, 1)
    gl = N.new('ShaderNodeBsdfPrincipled'); gl.inputs['Base Color'].default_value = (*tint, 1)
    gl.inputs['Metallic'].default_value = 0.0; gl.inputs['Roughness'].default_value = 0.05
    gl.inputs['Specular IOR Level'].default_value = 0.8
    fr = N.new('ShaderNodeFresnel'); fr.inputs['IOR'].default_value = 1.5
    fac = mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', fr.outputs[0], fres), frac, clamp=True)
    if wear and os.path.exists(wear):
        ti = N.new('ShaderNodeTexImage'); ti.image = bpy.data.images.load(wear, check_existing=True); ti.image.colorspace_settings.name = 'Non-Color'
        ti.image.alpha_mode = 'CHANNEL_PACKED'; se = N.new('ShaderNodeSeparateColor'); L.new(ti.outputs['Color'], se.inputs[0])
        fac = mathn(nt, 'ADD', fac, mathn(nt, 'ADD', mathn(nt, 'MULTIPLY', se.outputs['Red'], 0.30), mathn(nt, 'MULTIPLY', se.outputs['Green'], 0.05)), clamp=True)
    L.new(fac, mix.inputs[0]); L.new(tr.outputs[0], mix.inputs[1]); L.new(gl.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs['Surface'])
    m.diffuse_color = (*tint, 0.3)
    for at, val in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
        try: setattr(m, at, val); break
        except Exception: pass
    m.use_backface_culling = False
    return m


def make_materials():
    M = {}
    M['leather'] = mat_worn('Leather', (0.072, 0.019, 0.0085), (0.19, 0.062, 0.028), (0.016, 0.006, 0.003), 0.0, (0.6, 0.45, 0.78),
                            mscale=9, stretch=(1, 1, 2.6), wear_ramp=(0.52, 0.92), ao=0.02, grime_k=1.1, bump=0.22, bscale=110,
                            grain=0.45, gscale=750, spec=0.35,
                            tex='Leather033A', tscale=4.5, tint=(1.25, 0.80, 0.62), tbump=0.9, twear=0.2)
    M['pad'] = mat_worn('Leather_Pad', (0.10, 0.03, 0.013), (0.25, 0.085, 0.037), (0.02, 0.007, 0.004), 0.0, (0.56, 0.42, 0.78),
                        mscale=16, wear_ramp=(0.5, 0.9), ao=0.012, grime_k=1.3, bump=0.2, bscale=140, grain=0.45, gscale=750, spec=0.35,
                        tex='Leather037', tscale=5.0, tint=(0.62, 0.50, 0.42), tbump=0.8, twear=0.2)
    M['dark'] = mat_worn('Leather_Dark', (0.038, 0.02, 0.013), (0.085, 0.048, 0.03), (0.01, 0.006, 0.004), 0.0, (0.62, 0.5, 0.8),
                         mscale=22, ao=0.012, bump=0.18, bscale=150, grain=0.4, gscale=750, spec=0.35,
                         tex='Leather030', tscale=6.0, tint=(0.50, 0.42, 0.38), tbump=0.8, twear=0.15)
    M['quilt'] = mat_quilt('Leather_Quilted')
    M['brass'] = mat_worn('Brass', (0.34, 0.215, 0.07), (0.64, 0.45, 0.17), (0.035, 0.022, 0.009), 1.0, (0.42, 0.24, 0.74),
                          mscale=32, wear_ramp=(0.6, 0.9), ao=0.010, grime_k=1.7, bump=0.07, bscale=420,
                          rust=(0.06, 0.045, 0.024), rust_ramp=(0.5, 0.66), rust_scale=13, rust_metal=0.3,
                          tex='Metal048C', tscale=6.0, tint=(0.60, 0.48, 0.32), tbump=0.4, twear=0.3)
    M['steel'] = mat_worn('Steel_Worn', (0.105, 0.096, 0.086), (0.23, 0.215, 0.195), (0.028, 0.022, 0.018), 0.9, (0.48, 0.34, 0.78),
                          mscale=24, wear_ramp=(0.62, 0.92), ao=0.01, grime_k=1.2, bump=0.08, bscale=320,
                          rust=(0.13, 0.055, 0.022), rust_ramp=(0.54, 0.68), rust_scale=8,
                          tex='Metal021', tscale=5.0, tint=(0.66, 0.62, 0.58), tbump=0.4, twear=0.25)
    M['copper'] = mat_worn('Copper', (0.46, 0.17, 0.08), (0.70, 0.31, 0.16), (0.05, 0.025, 0.012), 1.0, (0.36, 0.24, 0.66),
                           mscale=40, wear_ramp=(0.6, 0.9), ao=0.008, rust=(0.09, 0.16, 0.12), rust_ramp=(0.66, 0.74), rust_scale=11,
                           tex='Metal047B', tscale=8.0, tint=(1.0, 0.92, 0.88), tbump=0.3, twear=0.2)
    M['iron'] = mat_worn('Iron_Dark', (0.05, 0.045, 0.04), (0.11, 0.095, 0.08), (0.01, 0.008, 0.006), 0.8, (0.45, 0.4, 0.7), mscale=60,
                         tex='Metal038', tscale=7.0, tint=(0.8, 0.8, 0.8), tbump=0.3, twear=0.15)
    M['rubber'] = mat_worn('Hose', (0.032, 0.03, 0.027), (0.075, 0.068, 0.058), (0.008, 0.007, 0.006), 0.5, (0.42, 0.34, 0.6),
                           mscale=50, ao=0.006)
    M['black'] = mat_pbr('Black', (0.008, 0.007, 0.006), None, 0.0, 0.6)
    M['glow'] = mat_pbr('Glow_Amber', (1.0, 0.5, 0.1), None, 0.0, 0.3, emis=(1.0, 0.42, 0.05), estr=9.0)
    M['face'] = mat_worn('Gauge_Face', (0.74, 0.68, 0.52), (0.55, 0.46, 0.30), (0.2, 0.15, 0.09), 0.0, (0.4, 0.45, 0.6),
                         mscale=140, wear_ramp=(0.6, 0.95), ao=0.004)
    M['red'] = mat_pbr('Needle_Red', (0.70, 0.015, 0.008), None, 0.0, 0.3)
    M['thread'] = mat_pbr('Thread', (0.30, 0.22, 0.13), None, 0.0, 0.7)
    M['mesh'] = mat_mesh('Mesh_Grille')
    M['glass'] = mat_glass('Glass', wear=os.path.join(common.PROYECTOS, 'pilot_helmet_textures', 'Visor_Wear.png'))
    M['glass_gauge'] = mat_glass('Glass_Gauge', tint=(0.92, 0.92, 0.9), frac=0.0, fres=0.22)
    return M


# ----------------------------------------------------------------------------------------------- piezas
def build_shell(M, root):
    NP, NT = 160, 64
    verts = [dome_pt(0, 0)[0]]
    for j in range(1, NT + 1):
        for i in range(NP):
            phi = -180 + 360 * i / NP
            verts.append(dome_pt(rad(phi), rad(th_max(phi) * j / NT))[0])
    idx = lambda i, j: 0 if j == 0 else 1 + (j - 1) * NP + (i % NP)
    def uv(i, j):
        phi = -180 + 360 * i / NP; th = th_max(phi) * j / NT
        return (rad(phi) * 0.14, -rad(th) * 0.15)
    faces, luv = [], []
    for i in range(NP):
        faces.append((0, idx(i + 1, 1), idx(i, 1)))
        luv += [((rad(-180 + 360 * (i + 0.5) / NP)) * 0.14, 0.0), uv(i + 1, 1), uv(i, 1)]
        for j in range(1, NT):
            faces.append((idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)))
            luv += [uv(i, j), uv(i + 1, j), uv(i + 1, j + 1), uv(i, j + 1)]
    ob = mesh_obj('Shell', verts, faces, [M['leather'], M['quilt'], M['dark']], root, True, luv, outward=C)
    s = ob.modifiers.new('Subdivision', 'SUBSURF'); s.levels = 1; s.render_levels = 2
    so = ob.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.007; so.offset = -1.0
    so.material_offset = 1; so.material_offset_rim = 2; so.use_even_offset = True
    return ob

def band_edges():
    """Banda de acero sobre la frente: bordes en función de psi (grados)."""
    def gf(psi):
        a = abs(psi)
        return 21.5 if a <= 14 else (lerp(21.5, 9.0, (a - 14) / 30) if a <= 44 else 9.0)
    def gb(psi):
        a = abs(psi)
        return 40.0 - 6.0 * max(0.0, 1 - a / 22) + 12.0 * sstep(40, 74, a)
    return gf, gb


def build_band(M, root):
    gf, gb = band_edges()
    psis = [lerp(-74, 74, k / 96) for k in range(97)]; NV = 10
    verts = []
    for v in range(NV + 1):
        for ps in psis:
            verts.append(G(lerp(gf(ps), gb(ps), v / NV), ps, 0.0006)[0])
    nu = len(psis)
    faces = [(j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i) for j in range(NV) for i in range(nu - 1)]
    band = mesh_obj('Band_Steel', verts, faces, [M['steel']], root, True, outward=C)
    so = band.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.0042; so.offset = 1.0
    bv = band.modifiers.new('Bevel', 'BEVEL'); bv.width = 0.0008; bv.segments = 2
    # ribetes de latón en los dos bordes, con remaches
    tr = Parts()
    for edge, sgn in ((gf, -1), (gb, 1)):
        pts, ups = [], []
        for ps in [lerp(-75, 75, k / 150) for k in range(151)]:
            p, n = G(edge(ps) + sgn * 0.6, ps, 0.0035); pts.append(p); ups.append(n)
        tr.add(*sweep_geom(pts, ups, prof_halfround(0.0065, 0.0032)))
        for (j, t, p) in along(pts, 0.0165, 0.008, 0.008):
            tr.rivet(p + ups[j] * 0.0022, ups[j], 0.0019)
    tr.obj('Band_Trim', M['brass'], root, smooth=True)
    return band

def build_shell_trims(M, root):
    P = Parts()
    # ribete de cuero en el borde de la abertura de la cara y bajo las orejeras
    pts, ups = [], []
    for k in range(241):
        phi = lerp(-104, 104, k / 240); p, n = dome_pt(rad(phi), rad(th_max(phi) - 0.5), -0.0035); pts.append(p); ups.append(n)
    roll = Parts(); roll.add(*sweep_geom(pts, ups, prof_circle(0.0062, 12)))
    # rodete de la nuca
    pts, ups = [], []
    for k in range(121):
        phi = lerp(94, 266, k / 120); p, n = dome_pt(rad(phi), rad(th_max(phi) + 1.0), -0.009); pts.append(p + V((0, 0, -0.004))); ups.append(n)
    sc = [0.55 + 0.45 * sstep(0, 0.18, k / 120) * sstep(0, 0.18, 1 - k / 120) for k in range(121)]
    roll.add(*sweep_geom(pts, ups, prof_circle(0.0165, 14), scales=sc))
    roll.obj('Edge_Rolls', M['dark'], root, smooth=True)
    # banda de latón de la nuca
    pts, ups = [], []
    for k in range(161):
        phi = lerp(98, 262, k / 160); p, n = dome_pt(rad(phi), rad(th_max(phi) - 4.8), 0.0004); pts.append(p); ups.append(n)
    P.add(*sweep_geom(pts, ups, prof_rect(0.019, -0.0005, 0.0034, 0.001)))
    for (j, t, p) in along(pts, 0.019, 0.012, 0.012): P.rivet(p + ups[j] * 0.0034, ups[j], 0.0021)
    # barra de latón de la frente (encima de la abertura) con el cierre de la visera
    pts, ups = [], []
    for k in range(81):
        phi = lerp(-49, 49, k / 80); p, n = dome_pt(rad(phi), rad(73.4), 0.0004); pts.append(p); ups.append(n)
    P.add(*sweep_geom(pts, ups, prof_rect(0.012, -0.0005, 0.0035, 0.001)))
    for (j, t, p) in along(pts, 0.022, 0.01, 0.01): P.rivet(p + ups[j] * 0.0035, ups[j], 0.0018)
    p, n = dome_pt(0, rad(74.5), 0.004)
    P.box(basis(p, n, V((1, 0, 0))), 0.026, 0.016, 0.006)
    P.obj('Shell_Brass', M['brass'], root, smooth=True)

def build_spine(M, root):
    """Espina central: tira de latón delante, varilla con muelle y púas detrás, aleta de cuero festoneada, acolchados."""
    RIBS = [40, 58, 76, 94, 112, 130, 148, 166, 184, 202]
    SPIKES = [94, 112, 130, 148, 166, 184, 202]
    LEN = [0.022, 0.031, 0.037, 0.039, 0.037, 0.032, 0.025]
    G0, G1 = 40, 211
    br = Parts()
    def spine_pts(a, b, off, step=0.5):
        out = []
        g = a
        while g <= b + 1e-6:
            p, n = G(g, 0, off); out.append((g, p, n)); g += step
        return out
    # tira plana delante (bajo la visera abierta) y varilla detrás
    s = spine_pts(G0 - 2, 90, 0.0004)
    br.add(*sweep_geom([q[1] for q in s], [q[2] for q in s], prof_rect(0.009, -0.0004, 0.0032, 0.001)))
    s = spine_pts(86, G1 + 1, 0.0048)
    rod = [q[1] for q in s]; rn = [q[2] for q in s]
    br.add(*sweep_geom(rod, rn, prof_circle(0.0036, 10)))
    # muelle alrededor de la varilla
    F = frames(rod, rn); coil = []
    dist = 0.0
    for i in range(len(rod)):
        if i: dist += (rod[i] - rod[i - 1]).length
    tot = dist; turns = tot / 0.0032; nsamp = int(turns * 12)
    seg = [0.0]
    for i in range(1, len(rod)): seg.append(seg[-1] + (rod[i] - rod[i - 1]).length)
    j = 0
    for k in range(nsamp + 1):
        sd = tot * k / nsamp
        while j < len(seg) - 2 and seg[j + 1] < sd: j += 1
        t = (sd - seg[j]) / max(1e-9, seg[j + 1] - seg[j])
        p = rod[j].lerp(rod[j + 1], t); _, u, b = F[j]
        a = 2 * pi * turns * k / nsamp
        coil.append(p + (u * cos(a) + b * sin(a)) * 0.0058)
    br.add(*sweep_geom(coil, transport_ups(coil, F[0][1]), prof_circle(0.0014, 6), caps=False))
    # travesaños (costillas) y largueros laterales de la escalera de acolchados
    for g in RIBS:
        for sg in (1, -1):
            pts, ups = [], []
            for k in range(13):
                ps = sg * lerp(0.0, 20.4, k / 12); p, n = G(g, ps, 0.0004); pts.append(p); ups.append(n)
            br.add(*sweep_geom(pts, ups, prof_rect(0.0062, -0.0004, 0.0038, 0.0012)))
            br.rivet(pts[-1] + ups[-1] * 0.0038, ups[-1], 0.0026)
            br.rivet(pts[6] + ups[6] * 0.0038, ups[6], 0.0018)
    for sg in (1, -1):
        pts, ups = [], []
        g = G0
        while g <= G1:
            p, n = G(g, sg * 20.4, 0.0004); pts.append(p); ups.append(n); g += 1.0
        br.add(*sweep_geom(pts, ups, prof_rect(0.004, -0.0004, 0.0028, 0.0008)))
    # puntas de lanza (rombos) y púas curvas
    spikes = Parts(); fin_tips = []
    for g, Lk in zip(SPIKES, LEN):
        p, n = G(g, 0, 0.0048); p2, _ = G(g + 0.5, 0, 0.0048); t = (p2 - p).normalized(); b = t.cross(n)
        vs = [p - t * 0.026, p + t * 0.026, p + b * 0.0115, p - b * 0.0115, p + n * 0.0135, p - n * 0.002]
        fs = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
        spikes.add(vs, fs)
        lean = rad(28); d = (n * cos(lean) + t * sin(lean)).normalized()
        hp, hu = [], []
        for k in range(15):
            s_ = k / 14; hp.append(p + n * 0.004 + d * (Lk * s_) + t * (0.25 * Lk * s_ * s_)); hu.append(b)
        sc = [max(0.02, (1 - k / 14) ** 0.85) for k in range(15)]
        spikes.add(*sweep_geom(hp, hu, prof_circle(0.0052, 8), scales=sc))
        fin_tips.append((g, Lk, d))
    spikes.obj('Spine_Spikes', M['brass'], root, smooth=False)
    br.obj('Spine_Brass', M['brass'], root, smooth=True)
    # aleta de cuero festoneada entre púas (plano medio)
    tipg = [f[0] for f in fin_tips]; tiph = [f[1] * 0.84 for f in fin_tips]
    def fin_h(g):
        if g <= tipg[0]: return tiph[0] * sstep(88, tipg[0], g)
        if g >= tipg[-1]: return tiph[-1] * (1 - sstep(tipg[-1], G1, g))
        for k in range(len(tipg) - 1):
            if tipg[k] <= g <= tipg[k + 1]:
                u = (g - tipg[k]) / (tipg[k + 1] - tipg[k])
                return lerp(tiph[k], tiph[k + 1], u) * (1 - 0.62 * sin(pi * u) ** 0.8)
        return 0
    gs = [lerp(88, G1, k / 240) for k in range(241)]; NV = 6
    verts = []
    for v in range(NV + 1):
        for g in gs:
            p, n = G(g, 0, 0.006); p2, _ = G(g + 0.5, 0, 0.006); t = (p2 - p).normalized()
            d = (n * cos(rad(28)) + t * sin(rad(28))).normalized()
            verts.append(p + d * fin_h(g) * (v / NV))
    nu = len(gs)
    faces = [(j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i) for j in range(NV) for i in range(nu - 1)]
    fin = mesh_obj('Spine_Fin', verts, faces, [M['leather']], root, True)
    so = fin.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.0026; so.offset = 0.0
    # acolchados entre costillas (dos columnas)
    pads = Parts()
    rows = RIBS + [G1]
    for k in range(len(rows) - 1):
        ga, gb_ = rows[k] + 1.1, rows[k + 1] - 1.1
        for sg in (1, -1):
            NU, NVp = 9, 9; vs = []
            for v in range(NVp + 1):
                for u in range(NU + 1):
                    uu, vv = u / NU, v / NVp
                    ps = sg * lerp(2.6, 19.0, uu); g = lerp(ga, gb_, vv)
                    puff = 0.0062 * (sin(pi * uu) ** 0.6) * (sin(pi * vv) ** 0.6)
                    vs.append(G(g, ps, 0.0002 + puff)[0])
            fs = [(j * (NU + 1) + i, j * (NU + 1) + i + 1, (j + 1) * (NU + 1) + i + 1, (j + 1) * (NU + 1) + i) for j in range(NVp) for i in range(NU)]
            if sg < 0: fs = [f[::-1] for f in fs]
            pads.add(vs, fs)
    po = pads.obj('Spine_Pads', M['pad'], root, smooth=True, recalc=False)
    finish_mesh(po.data, outward=C)
    s = po.modifiers.new('Subdivision', 'SUBSURF'); s.levels = 1; s.render_levels = 2
    so = po.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.003; so.offset = -1.0

def build_vents(M, root):
    """Cajas de ventilación arriba a los lados, rejillas diagonales y tornillos de la nuca."""
    st, br, dk, bl = Parts(), Parts(), Parts(), Parts()
    for sgn in (1, -1):
        p, n = toward((sgn * 0.086, 0.094, 0.060))
        L = V((0, 1, -0.15)); L = (L - n * L.dot(n)).normalized()
        Mb = basis(p + n * 0.005, n, L)
        st.box(Mb @ Matrix.Translation((0, 0, 0.0015)), 0.088, 0.054, 0.023)
        for (x, y, sx, sy) in ((0, 0.0255, 0.094, 0.0065), (0, -0.0255, 0.094, 0.0065), (0.0445, 0, 0.0065, 0.058), (-0.0445, 0, 0.0065, 0.058)):
            br.box(Mb @ Matrix.Translation((x, y, 0.0125)), sx, sy, 0.0045)
        for x in (-0.027, -0.009, 0.009, 0.027):
            bl.box(Mb @ Matrix.Translation((x, 0, 0.0128)), 0.0085, 0.034, 0.0026)
        for x in (-0.0445, 0.0445):
            for y in (-0.0255, 0.0255): br.rivet((Mb @ V((x, y, 0.0148))), n, 0.0018)
        # soporte de latón que abraza la caja
        br.box(Mb @ Matrix.Translation((0.0, -0.033, -0.004)), 0.07, 0.012, 0.012)
        # rejilla diagonal
        p, n = toward((sgn * 0.092, 0.100, -0.050))
        L = V((0, 1, 0)); L = (L - n * L.dot(n)).normalized(); W = n.cross(L)
        ang = rad(-38 * sgn); X = (L * cos(ang) + W * sin(ang)).normalized()
        Mg = basis(p, n, X)
        dk.box(Mg @ Matrix.Translation((0, 0, 0.0005)), 0.066, 0.038, 0.006)
        bl.box(Mg @ Matrix.Translation((0, 0, 0.0028)), 0.058, 0.030, 0.0012)
        for k in range(7):
            y = lerp(-0.0125, 0.0125, k / 6)
            dk.box(Mg @ Matrix.Translation((0, y, 0.0045)), 0.056, 0.0026, 0.0034)
        # tornillo ranurado
        p, n = toward((sgn * 0.062, 0.15, 0.022))
        Ms = basis(p, n, V((1, 0.4 * sgn, 0)))
        br.sphere(Ms @ Matrix.Diagonal((1, 1, 0.45, 1)), 0.0068, 14, 7)
        bl.box(Ms @ Matrix.Translation((0, 0, 0.0028)), 0.011, 0.0016, 0.0016)
    st.obj('Vents_Steel', M['steel'], root, bevel=0.0015)
    br.obj('Vents_Brass', M['brass'], root, smooth=True)
    dk.obj('Vents_Grille', M['iron'], root, bevel=0.0006)
    bl.obj('Vents_Slots', M['black'], root)

def build_earcups(M, root):
    br, dk, gl, cp = Parts(), Parts(), Parts(), Parts()
    for sgn in (1, -1):
        E = V((sgn * 0.1335, 0.038, -0.088))
        br.box(Matrix.Translation(E), 0.044, 0.052, 0.066)
        for dz in (0.031, -0.031):
            br.box(Matrix.Translation(E + V((sgn * 0.002, 0, dz))), 0.044, 0.056, 0.008)
        br.box(Matrix.Translation(V((sgn * 0.112, 0.038, -0.088))), 0.012, 0.03, 0.04)         # soporte a la calota
        # cara exterior: placa oscura y dos ranuras ámbar
        dk.box(Matrix.Translation(E + V((sgn * 0.0215, 0, 0))), 0.004, 0.036, 0.048)
        for dy in (-0.0085, 0.0085):
            gl.box(Matrix.Translation(E + V((sgn * 0.0238, dy, 0))), 0.003, 0.0062, 0.032)
        # cara delantera: una ranura
        dk.box(Matrix.Translation(E + V((0, -0.0255, 0))), 0.024, 0.004, 0.044)
        gl.box(Matrix.Translation(E + V((0, -0.0278, 0))), 0.0062, 0.003, 0.03)
        for dy in (-0.019, 0.019):
            for dz in (-0.024, 0.024): br.rivet(E + V((sgn * 0.022, dy, dz)), V((sgn, 0, 0)), 0.0018)
    br.obj('EarCups', M['brass'], root, bevel=0.009, bevel_seg=4)
    dk.obj('EarCups_Panel', M['iron'], root, bevel=0.0008)
    gl.obj('EarCups_Glow', M['glow'], root, bevel=0.0012, bevel_seg=3)

def build_pipes(M, root):
    cp, br = Parts(), Parts()
    for sgn in (1, -1):
        vent_p, vent_n = toward((sgn * 0.086, 0.094, 0.060))
        ctrl = [vent_p + vent_n * 0.004 + V((0, 0.03, -0.03)),
                toward((sgn * 0.12, 0.085, 0.02), 0.012)[0],
                toward((sgn * 0.12, 0.052, 0.0), 0.016)[0],
                V((sgn * 0.133, 0.042, -0.025)),
                V((sgn * 0.133, 0.040, -0.052))]
        pts = catmull(ctrl, 14)
        cp.add(*sweep_geom(pts, transport_ups(pts, V((sgn, 0, 0))), prof_circle(0.0052, 12)))
        for q in (pts[0], pts[len(pts) // 2 + 6], pts[-1]):
            k = pts.index(q); t = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
            br.cyl(basis(q, t), 0.0072, 0.0072, 0.010, 14)
        # bajo la orejera, hacia la manguera
        # (en codo, hacia delante: si bajara recto, se clavaría en el cuello de borrego del abrigo)
        pts = catmull([V((sgn * 0.131, 0.034, -0.116)), V((sgn * 0.131, 0.0335, -0.1245)), V((sgn * 0.1316, 0.0265, -0.1328)),
                       V((sgn * 0.133, 0.015, -0.1355)), V((sgn * 0.1335, 0.008, -0.1355))], 8)
        cp.add(*sweep_geom(pts, transport_ups(pts, V((sgn, 0, 0))), prof_circle(0.0052, 12)))
        br.cyl(basis(V((sgn * 0.1335, 0.010, -0.1355)), V((0, 1, 0))), 0.0085, 0.0085, 0.012, 14)
    cp.obj('Pipes_Copper', M['copper'], root, smooth=True)
    br.obj('Pipes_Couplings', M['brass'], root, smooth=True)

# recorrido de las mangueras, de la orejera a la boquilla: por encima del cuello del abrigo en todas las posturas del piloto
HOSE = ((0.1335, 0.010, -0.1355), (0.139, -0.018, -0.137), (0.132, -0.056, -0.147), (0.106, -0.098, -0.168), (0.064, -0.134, -0.194), (0.024, -0.138, -0.204))
def hose_points(sgn, per=32): return catmull([V((sgn * x, y, z)) for x, y, z in HOSE], per)

def build_hoses(M, root):
    hp = Parts()
    for sgn in (1, -1):
        pts = hose_points(sgn)
        d = [0.0]
        for i in range(1, len(pts)): d.append(d[-1] + (pts[i] - pts[i - 1]).length)
        sc = [1.0 + 0.16 * (0.5 + 0.5 * cos(2 * pi * s / 0.0055)) for s in d]
        hp.add(*sweep_geom(pts, transport_ups(pts, V((0, 0, 1))), prof_circle(0.0078, 12), scales=sc))
    hp.obj('Hoses', M['rubber'], root, smooth=True)

JAW_T = (0.121, -0.028, -0.056)       # protección de la mejilla: extremo de arriba (bajo el engranaje)
JAW_B = (0.048, -0.098, -0.200)       # extremo de abajo (barbilla)

def jaw_guard(sgn):
    """Marco local de la protección de la mejilla (x a lo largo, z hacia fuera, -y hacia la visera en el lado +X),
    su contorno, el inserto de acero y el borde delantero en coordenadas del mundo."""
    Pt, Pb = V((sgn * JAW_T[0], JAW_T[1], JAW_T[2])), V((sgn * JAW_B[0], JAW_B[1], JAW_B[2]))
    a = (Pb - Pt); Lg = a.length; a.normalize()
    n0 = V((sgn * 0.68, -0.70, 0.05)).normalized()
    Mc = basis(Pt, n0, a)
    outline = [(-0.012, -0.008), (0.012, -0.012), (Lg * 0.55, -0.020), (Lg - 0.012, -0.034), (Lg + 0.012, -0.041),
               (Lg + 0.030, -0.032), (Lg + 0.036, -0.010), (Lg + 0.022, 0.016), (Lg * 0.62, 0.025), (0.030, 0.025),
               (-0.006, 0.014)]
    ins = [(0.022, -0.015), (Lg * 0.55, -0.017), (Lg - 0.006, -0.022), (Lg + 0.012, -0.010), (Lg - 0.004, 0.010),
           (Lg * 0.62, 0.015), (0.034, 0.015), (0.014, 0.0)]
    front = [Mc @ V((x, y * sgn, 0.0)) for x, y in outline[:5]]
    if sgn < 0:
        outline = [(x, -y) for x, y in outline][::-1]; ins = [(x, -y) for x, y in ins][::-1]
    return Mc, Lg, n0, outline, ins, front

def build_jaw(M, root):
    """Protecciones de las mejillas (con el gancho de la barbilla), mentonera, boca fija bajo la visera y forro interior."""
    br, st, dk, bl = Parts(), Parts(), Parts(), Parts()
    for sgn in (1, -1):
        Mc, Lg, n0, outline, ins, _ = jaw_guard(sgn)
        br.prism(Mc, outline, -0.007, 0.0)
        st.prism(Mc, ins, -0.002, 0.0028)
        dk.cyl(Mc @ Matrix.Translation((0.010, 0.0, 0.0018)), 0.0058, 0.0058, 0.0044, 16)
        bl.cyl(Mc @ Matrix.Translation((0.010, 0.0, 0.0021)), 0.0032, 0.0032, 0.0044, 12)
        hb = Mc @ Matrix.Translation((Lg + 0.012, sgn * -0.018, 0.0024))
        br.cyl(hb, 0.0068, 0.0068, 0.0052, 6); dk.cyl(hb @ Matrix.Translation((0, 0, 0.0026)), 0.0036, 0.0036, 0.0012, 12)
        for x in (Lg * 0.30, Lg * 0.52, Lg * 0.74):
            for y in (-0.021, 0.020): br.rivet(Mc @ V((x, y * (1 if sgn > 0 else -1), 0.0)), n0, 0.0018)
        # ranura oscura del gancho
        bl.prism(Mc, [(Lg - 0.010, -0.026 * sgn), (Lg + 0.006, -0.030 * sgn), (Lg + 0.004, -0.022 * sgn), (Lg - 0.010, -0.019 * sgn)], 0.0, 0.0006)
        # placa en V que une el gancho con la mentonera
        p0, p1 = V((sgn * 0.046, -0.128, -0.196)), V((sgn * 0.020, -0.156, -0.206))
        t = (p1 - p0); Lc = t.length; t.normalize(); n = V((sgn * 0.45, -0.89, 0.05)); n = (n - t * n.dot(t)).normalized()
        Mp = basis((p0 + p1) / 2, n, t)
        br.prism(Mp, [(-Lc / 2 - 0.004, -0.017), (Lc / 2 + 0.004, -0.020), (Lc / 2 + 0.004, 0.016), (-Lc / 2 - 0.004, 0.018)], -0.012, 0.0)
        br.rivet(Mp @ V((-Lc / 2 + 0.004, 0.0, 0.0)), n, 0.0021)
    # mentonera: bloque de latón, placa de acero y labio inferior
    br.box(Matrix.Translation(V((0, -0.152, -0.212))), 0.050, 0.036, 0.050)
    br.box(Matrix.Translation(V((0, -0.160, -0.240))), 0.044, 0.032, 0.014)
    st.box(Matrix.Translation(V((0, -0.1705, -0.208))), 0.030, 0.004, 0.032)
    for x in (-0.016, 0.016):
        br.cyl(basis(V((x, -0.1725, -0.222)), V((0, -1, 0))), 0.0036, 0.0036, 0.004, 6)
    # boca fija: cuero oscuro desde el borde inferior de la visera hasta la mentonera y las mejillas, con ranuras
    up = [vp('RB', 1), vp('BC1', 1), vp('BCc', 1), vp('BCc', -1), vp('BC1', -1), vp('RB', -1)]
    up = [p - (p - VC).normalized() * 0.015 + V((0, 0, -0.006)) for p in up]
    up = catmull(up, 8)
    NVm = 5; vs = []
    for j in range(NVm + 1):
        f = j / NVm
        for p in up:
            q = V((p.x * (1 - 0.22 * f), p.y + 0.014 * f, p.z - 0.046 * f))
            vs.append(q)
    nu = len(up)
    fs = [(j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i) for j in range(NVm) for i in range(nu - 1)]
    mo = mesh_obj('Jaw_Mouth', vs, fs, [M['dark']], root, True, outward=V((0, -0.05, -0.12)))
    so = mo.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.004; so.offset = -1.0
    # ranuras inclinadas a los dos lados del cierre y receptor del cierre
    k0 = nu // 2
    for sgn in (1, -1):
        for k in range(3):
            i = k0 + sgn * (3 + 2 * k)
            if not (0 <= i < nu - 1): continue
            pa, pb_ = vs[1 * nu + i], vs[3 * nu + i + sgn]
            t = (pb_ - pa); Ls = t.length; t.normalize()
            nn = (pa - V((0, -0.05, -0.12))); nn = (nn - t * nn.dot(t)).normalized()
            bl.box(basis((pa + pb_) / 2 + nn * 0.0006, nn, t), Ls, 0.0032, 0.002)
    pc = vs[2 * nu + k0]; pc = V((0, pc.y, pc.z)); nn = (pc - V((0, -0.05, -0.12))).normalized(); CLASP.update(at=pc, n=nn)
    br.box(basis(pc + nn * 0.002, nn, V((1, 0, 0))), 0.030, 0.014, 0.004)
    br.obj('Jaw_Brass', M['brass'], root, bevel=0.0018, bevel_seg=2)
    st.obj('Jaw_Steel', M['steel'], root, bevel=0.001)
    dk.obj('Jaw_Dark', M['iron'], root, smooth=True)
    bl.obj('Jaw_Slots', M['black'], root)
    # copa interior de la barbilla
    cup = Parts(); vs = []
    path = catmull([V((-0.080, -0.090, 0)), V((-0.048, -0.128, 0)), V((0, -0.142, 0)), V((0.048, -0.128, 0)), V((0.080, -0.090, 0))], 6)
    for z in (-0.212, -0.192, -0.168):
        for p in path: vs.append(V((p.x, p.y + 0.012 + (0.006 if z > -0.18 else 0.0), z)))
    nu = len(path)
    cup.add(vs, [(j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i) for j in range(2) for i in range(nu - 1)])
    co = cup.obj('Jaw_Liner', M['dark'], root, smooth=True, recalc=False)
    finish_mesh(co.data, outward=V((0, 0.05, -0.19)))
    so = co.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.006

def build_gears(M, root, pivot):
    """Engranaje de cada lado: carcasa fija, rueda principal y palanca (giran con la visera) y piñón (driver)."""
    hs, mg, pn = Parts(), Parts(), []
    TM, TP = 14, 8
    r_main_p, r_pin_p = 0.0215, 0.0105
    ad = math.atan2(-0.89, 0.45)                    # dirección del piñón: atrás y abajo
    for sgn in (1, -1):
        X = sgn
        hs.cyl(basis(V((sgn * 0.1195, 0, 0)), V((sgn, 0, 0))), 0.031, 0.031, 0.009, 32)
        for k in range(8):
            a = 2 * pi * k / 8 + 0.2
            hs.rivet(V((sgn * 0.1243, 0.0265 * cos(a), 0.0265 * sin(a))), V((sgn, 0, 0)), 0.0017)
        vs, fs = gear_geom(0.0192, 0.0240, TM, 0.005, ad + pi / TM)
        mg.add([V((sgn * 0.1268, v.y, v.z)) for v in vs], fs)
        mg.cyl(basis(V((sgn * 0.1315, 0, 0)), V((sgn, 0, 0))), 0.0085, 0.0085, 0.014, 20)
        mg.cyl(basis(V((sgn * 0.1395, 0, 0)), V((sgn, 0, 0))), 0.0068, 0.0068, 0.004, 6)
        # piñón
        cy, cz = (r_main_p + r_pin_p) * cos(ad), (r_main_p + r_pin_p) * sin(ad)
        pp = Parts()
        vs, fs = gear_geom(0.0082, 0.0122, TP, 0.005, ad + pi)
        pp.add(vs, fs)
        pp.cyl(basis(V((0.0035 * 1, 0, 0)), V((1, 0, 0))), 0.0042, 0.0042, 0.008, 12)
        po = pp.obj('Gear_Pinion_' + ('L' if sgn > 0 else 'R'), M['brass'], root)
        po.location = V((sgn * 0.1268, cy, cz))
        if sgn < 0: po.scale = (-1, 1, 1)
        pn.append(po)
    hs.obj('Gear_Housing', M['brass'], root, smooth=True)
    g = mg.obj('Gear_Main', M['brass'], pivot)
    return pn

# Visera (cerrada, lado +X; el lado -X es su espejo). Forma de la lámina helmet_visor2 (16-dic-2026): un cristal central de ocho
# lados, sin ninguna barra por delante de los ojos, rodeado de paños. El contorno es el de siempre, así que todo lo que lo rodea encaja igual.
# Contorno: TR arriba en el centro, J1 esquina superior lateral, RT-RB borde trasero (paralelo a la mejilla; en RT engancha la
# palanca del engranaje), BC1 y BCc abajo. Cristal central: O1 arriba, O2 y O3 al lado, O4 abajo.
VIS = {'TR': (0.046, -0.142, 0.058), 'J1': (0.104, -0.096, 0.014), 'RT': (0.128, -0.056, 0.010), 'RB': (0.088, -0.096, -0.118),
       'BC1': (0.065, -0.122, -0.138), 'BCc': (0.028, -0.148, -0.150),
       'O1': (0.032, -0.176, 0.012), 'O2': (0.058, -0.161, -0.029), 'O3': (0.057, -0.161, -0.067), 'O4': (0.030, -0.177, -0.097)}
def vp(name, sgn=1): x, y, z = VIS[name]; return V((sgn * x, y, z))
SIDE_PANES = {'upper': ('TR', 'J1', 'O2', 'O1'), 'side': ('J1', 'RT', 'RB', 'O3', 'O2'), 'lower': ('O3', 'RB', 'BC1', 'BCc', 'O4')}
RIM = [('TR', 'J1'), ('J1', 'RT'), ('RT', 'RB'), ('RB', 'BC1'), ('BC1', 'BCc')]           # contorno
BARS = [('TR', 'O1'), ('O1', 'O2'), ('J1', 'O2'), ('O2', 'O3'), ('O3', 'RB'), ('O3', 'O4'), ('O4', 'BCc')]   # barras interiores
RIM_W, BAR_W = 0.0092, 0.0033                         # anchos: las interiores, finas, porque son las que se ven desde dentro (6,6 mm hasta la tarde del 16-dic)
RIM_D, BAR_D = (-0.0050, 0.0030), (-0.0025, 0.0015)   # fondo de las barras, de dentro a fuera; de lado también tapa, así que las interiores llevan la mitad
GLASS_OFF, GLASS_T, GLASS_BEVEL = -0.0005, 0.0012, 0.0017   # cristal: plano medio, grueso y bisel junto al marco
WEAR_TILE = 0.12                                      # m que cubre la textura de rayaduras y manchas (visor_wear.py)
BULGE = {'centre': 0.011, 'top': 0.0015, 'bottom': 0.0015, 'upper': 0.0020, 'side': 0.0035, 'lower': 0.0020}   # abombado de cada cristal

VC = V((0.0, -0.060, -0.040))                         # centro aproximado de la visera (para orientar sus caras)

def newell(q):
    """Normal media de un polígono (aunque no sea plano), hacia fuera de la visera."""
    n = V()
    for a, b in zip(q, q[1:] + q[:1]): n += V(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
    n.normalize(); return n if n.dot(sum(q, V()) / len(q) - VC) > 0 else -n

def visor_panes():
    """Paños de la visera: (nombre, vértices [(nombre, lado)])."""
    P = [('top', [('TR', -1), ('TR', 1), ('O1', 1), ('O1', -1)]),
         ('centre', [('O1', -1), ('O1', 1), ('O2', 1), ('O3', 1), ('O4', 1), ('O4', -1), ('O3', -1), ('O2', -1)]),
         ('bottom', [('O4', -1), ('O4', 1), ('BCc', 1), ('BCc', -1)])]
    for sgn in (1, -1):
        for nm, ks in SIDE_PANES.items(): P.append((nm, [(k, sgn) for k in (ks if sgn > 0 else ks[::-1])]))
    return P

def inset_poly(q, ds):
    """Mete cada lado i (de q[i] a q[i+1]) su distancia ds[i] hacia dentro, sin salir del plano de cada esquina."""
    out = []; n = len(q)
    for i in range(n):
        u, w = (q[(i + 1) % n] - q[i]).normalized(), (q[i - 1] - q[i]).normalized(); s = u.cross(w).length
        out.append(q[i] + (u * ds[i - 1] + w * ds[i]) / max(0.25, s))
    return out

def pane_mesh(q, inner, n, bulge, step=0.0045, rings=9, rim_drop=0.0007):
    """Cristal de un paño: superficie lisa (membrana) apoyada en su contorno q, abombada hacia fuera, con un bisel junto al marco
    (de q a «inner»). Devuelve vértices, caras y las aristas del bisel."""
    k = len(q); M = []
    for a, b in zip(q, q[1:] + q[:1]): M.append(max(2, int(math.ceil((b - a).length / step))))
    def ring(r): return [a.lerp(b, t / m) for a, b, m in zip(r, r[1:] + r[:1], M) for t in range(m)]
    R0, R1 = ring(q), ring(inner); nb = len(R0)
    ex = (R0[0] - sum(R0, V()) / nb); ex = (ex - n * ex.dot(n)).normalized(); ey = n.cross(ex); o = sum(R1, V()) / nb
    loc = lambda p: ((p - o).dot(ex), (p - o).dot(ey), (p - o).dot(n))
    P = [loc(p) for p in R0] + [loc(p) for p in R1]
    for j in range(1, rings):
        f = 1 - j / rings
        P += [(x * f, y * f, 0.0) for x, y, _ in P[nb:2 * nb]]
    P.append((0.0, 0.0, 0.0)); c = len(P) - 1; faces = []
    for j in range(rings):
        for i in range(nb):
            a, b = j * nb + i, j * nb + (i + 1) % nb; faces.append((a, b, b + nb, a + nb))
    faces += [(rings * nb + i, rings * nb + (i + 1) % nb, c) for i in range(nb)]
    # alturas: la ecuación de una membrana (Laplaciano con pesos cotangentes) con el borde fijo, más una presión constante
    P = np.array(P); N = len(P); K = np.zeros((N, N)); A = np.zeros(N)
    tri = [t for f in faces for t in ([(f[0], f[1], f[2]), (f[0], f[2], f[3])] if len(f) == 4 else [f])]
    for t in tri:
        p = P[list(t), :2]; ar = abs(np.cross(np.append(p[1] - p[0], 0), np.append(p[2] - p[0], 0))[2]) / 2
        if ar < 1e-14: continue
        for i in range(3):
            a, b, cc = t[i], t[(i + 1) % 3], t[(i + 2) % 3]; u, v = P[a, :2] - P[cc, :2], P[b, :2] - P[cc, :2]
            w = u.dot(v) / (4 * ar); K[a, a] += w; K[b, b] += w; K[a, b] -= w; K[b, a] -= w; A[t[i]] += ar / 3
    fr, fx = np.arange(nb, N), np.arange(nb); Kff = K[np.ix_(fr, fr)]
    h = np.linalg.solve(Kff, -K[np.ix_(fr, fx)] @ P[:nb, 2]); phi = np.linalg.solve(Kff, A[fr])
    P[nb:, 2] = h + bulge * phi / phi.max() + rim_drop
    vs = [o + ex * x + ey * y + n * z for x, y, z in P]
    return vs, faces, [(nb + i, nb + (i + 1) % nb) for i in range(nb)]

CLASP = {}                                            # receptor del cierre (lo pone build_jaw)
def build_visor(M, pivot):
    fr, br = Parts(), Parts()                                                  # contorno (con su hebilla y sus palancas) y barras interiores
    panes = visor_panes(); pos = lambda v: vp(*v); rim = {frozenset(e) for e in RIM} | {frozenset(('TR',)), frozenset(('BCc',))}
    width = lambda a, b: RIM_W if frozenset((a[0], b[0])) in rim else BAR_W
    nrm = [newell([pos(v) for v in q]) for _, q in panes]; edges = {}
    for (nm, q), n in zip(panes, nrm):
        for a, b in zip(q, q[1:] + q[:1]): edges.setdefault(frozenset((a, b)), [a, b, []])[2].append(n)
    ends = {}
    for a, b, ns in edges.values():
        p0, p1, w = pos(a), pos(b), width(a, b); t = (p1 - p0); Lb = t.length; t.normalize(); border = len(ns) == 1
        n = ((p0 + p1) / 2 - VC) if border else ns[0] + ns[1]                   # el contorno, orientado como siempre (encaja con su asiento)
        n = (n - t * n.dot(t)).normalized(); ch = w * 0.17; inner_bar = w == BAR_W; D0, D1 = BAR_D if inner_bar else RIM_D; h0, h1 = (0.0011, 0.0006) if inner_bar else (0.0022, 0.0011)
        prof = [(-w * 0.40, D0), (w * 0.40, D0), (w / 2, D0 + h0), (w / 2, D1 - h1), (w / 2 - ch, D1), (-w / 2 + ch, D1), (-w / 2, D1 - h1), (-w / 2, D0 + h0)]
        (br if inner_bar else fr).add(*sweep_geom([p0, p1], [n, n], prof))
        if border:
            for s in ([0.5] if Lb < 0.05 else [0.3, 0.7]): fr.rivet(p0.lerp(p1, s) + n * D1, n, 0.0017)
        for v in (a, b): ends.setdefault(v, []).append((n, w))
    for v, l in ends.items():                                                  # nudos: un disco que remata las barras y un remache
        p = pos(v); n = sum((x for x, _ in l), V()).normalized(); r = max(w for _, w in l) / 2 * 1.10
        inner_bar = r < RIM_W / 2; D0, D1 = BAR_D if inner_bar else RIM_D; o = br if inner_bar else fr
        dp = 0.0005 if inner_bar else 0.0003 if v[0] in ('RT', 'RB', 'BC1') else 0.0010   # por dentro asoma un poco y tapa los extremos de las barras
        o.cyl(basis(p + n * ((D0 + D1 + 0.0002 - dp) / 2), n), r * 0.93, r, D1 - D0 + 0.0002 + dp, 20)
        o.rivet(p + n * (D1 + 0.0001), n, 0.0011 if inner_bar else 0.0024)
    # cristales: cada uno metido bajo su marco, con una junta de goma alrededor
    # UV: la primera reparte las rayaduras y manchas (WEAR_TILE m por vuelta; el cristal central, entero y centrado en una); la segunda dice en x lo
    # lejos que está el marco (0 pegado a él, 1 a 2 cm o más): ahí se junta la suciedad. En y, bake_helmet.py marca la cara de dentro
    verts, faces, sharp, uv, wear = [], [], [], [], []; gk = Parts()
    for (nm, q), n in zip(panes, nrm):
        p = [pos(v) for v in q]; hw = [width(a, b) / 2 for a, b in zip(q, q[1:] + q[:1])]
        off = n * GLASS_OFF; outer = [x + off for x in inset_poly(p, [w - 0.0008 for w in hw])]; inner = [x + off for x in inset_poly(p, [w + GLASS_BEVEL for w in hw])]
        vs, fs, cr = pane_mesh(outer, inner, n, BULGE[nm]); b0 = len(verts); clear = [x + off for x in inset_poly(p, hw)]; c = sum(p, V()) / len(p)
        ey = V((0, 0, 1)); ey = (ey - n * ey.dot(n)).normalized(); ex = ey.cross(n); u0, v0 = {'centre': (0.5, 0.5)}.get(nm, (0.5 + 0.37 * len(uv) % 1, 0.5 + 0.61 * len(uv) % 1))
        def edge(x): return min(((x - a) - (b - a) * max(0.0, min(1.0, (x - a).dot(b - a) / (b - a).length_squared))).length for a, b in zip(clear, clear[1:] + clear[:1]))
        uv += [((x - c).dot(ex) / WEAR_TILE + u0, (x - c).dot(ey) / WEAR_TILE + v0) for x in vs]; wear += [(min(1.0, edge(x) / 0.02), 0.0) for x in vs]
        verts += vs; faces += [tuple(b0 + i for i in f) for f in fs]; sharp += [(b0 + a, b0 + b) for a, b in cr]
        ring = [x + n * (GLASS_OFF - 0.0004) for x in inset_poly(p, [w - 0.0004 for w in hw])]; dense = []
        for a, b in zip(ring, ring[1:] + ring[:1]): dense += [a.lerp(b, t / 8) for t in range(8)]
        dense.append(dense[0]); gk.add(*sweep_geom(dense, [n] * len(dense), prof_rect(0.0010, -0.0008, 0.0008), caps=False))
    gk.obj('Visor_Gaskets', M['rubber'], pivot, smooth=False)
    glass = mesh_obj('Visor_Glass', verts, faces, [M['glass']], pivot, True, outward=VC); li = [l.vertex_index for l in glass.data.loops]
    for nm, co in (('UVMap', uv), ('Wear', wear)): glass.data.uv_layers.new(name=nm).data.foreach_set('uv', [c for i in li for c in co[i]])
    glass.data.uv_layers.active_index = 0
    keys = {tuple(sorted(e)) for e in sharp}
    at = glass.data.attributes.new('sharp_edge', 'BOOLEAN', 'EDGE')
    at.data.foreach_set('value', [tuple(sorted(e.vertices)) in keys for e in glass.data.edges])
    so = glass.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = GLASS_T; so.offset = 0.0; so.use_rim = False      # sin cantos: van bajo las barras y, con ellas semitransparentes, se veían como rayas negras
    # hebilla del cierre: bisagra en la barra de abajo y lengüeta que baja hasta el receptor de la boca fija
    p = vp('BCc', -1).lerp(vp('BCc', 1), 0.5); q, nn = CLASP['at'], CLASP['n']; q = q + nn * 0.0066
    d = q - p; Ld = d.length; n = V((1, 0, 0)).cross(d).normalized(); n = n if n.dot(p - VC) > 0 else -n
    fr.box(basis(p + d * 0.60 + n * 0.0010, n, V((1, 0, 0))), 0.0215, Ld * 0.95, 0.0042)
    fr.box(basis(p + d * 0.66 + n * 0.0034, n, V((1, 0, 0))), 0.0130, Ld * 0.52, 0.0018)
    fr.cyl(basis(p + d * 0.16 + n * 0.0022, V((1, 0, 0))), 0.0032, 0.0032, 0.0270, 14)
    for x in (-0.0082, 0.0082): fr.rivet(p + d * 0.92 + n * 0.0031 + V((x, 0, 0)), n, 0.0013)
    # palancas: del cubo del engranaje a la esquina trasera RT de la visera
    for sgn in (1, -1):
        Lp = vp('RT', sgn)
        hub = V((sgn * 0.1335, 0, 0)); end = V((sgn * 0.1335, Lp.y, Lp.z))
        d = (end - hub); Ll = d.length; d.normalize()
        fr.box(basis((hub + end) / 2, V((sgn, 0, 0)), d), Ll, 0.0145, 0.0045)
        fr.cyl(basis(hub, V((sgn, 0, 0))), 0.0095, 0.0095, 0.0045, 20)
        fr.cyl(basis(end, V((sgn, 0, 0))), 0.0075, 0.0075, 0.0045, 16)
        fr.box(Matrix.Translation(V(((Lp.x + end.x) / 2, Lp.y, Lp.z))), abs(end.x - Lp.x) + 0.008, 0.012, 0.012)
        fr.rivet(end + V((sgn * 0.0023, 0, 0)), V((sgn, 0, 0)), 0.0028)
    br.obj('Visor_Bars', M['brass'], pivot, bevel=0.0004, bevel_seg=2)
    fo = fr.obj('Visor_Frame', M['brass'], pivot, bevel=0.0009, bevel_seg=2)
    return fo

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

SEAT = {}
def side_curves(sgn):
    """Bordes de la rejilla lateral. A: 9 mm por dentro del borde trasero de la visera (RT→RB→BC1), donde va el marco
    de latón que recibe la visera al cerrarse. B: la carcasa del engranaje y el borde delantero de la mejilla (4 mm por
    debajo de la placa)."""
    RT, RB, BC1, J1, O3 = (vp(k, sgn) for k in ('RT', 'RB', 'BC1', 'J1', 'O3'))
    yz = lambda q: V((q.y, q.z))
    def perp_away(a, b, inside):
        e = yz(b) - yz(a); n = V((e.y, -e.x)).normalized()
        return -n if n.dot(yz(inside) - yz(a)) > 0 else n
    m = 0.009
    n1, n2 = perp_away(RT, RB, J1), perp_away(RB, BC1, O3)
    s0 = RT.lerp(RB, 0.10)
    a0 = yz(s0) + n1 * m
    am = yz(RB) + (n1 + n2) * (1.5 * m / (1 + n1.dot(n2)))
    a2 = yz(BC1) + n2 * m
    xs = sgn * 0.0028
    A = [V((s0.x - xs, a0.x, a0.y)), V((RB.x - xs, am.x, am.y)), V((BC1.x - xs, a2.x, a2.y))]
    # asiento de la visera: de 2 mm por delante del borde (a 10 mm de fondo) a 3,5 mm por detrás (a 7,5), bajo la barra,
    # para que no se vea el interior por la rendija entre la barra y el marco
    nS, nL = (newell([vp(k, sgn) for k in SIDE_PANES[p]]) for p in ('side', 'lower'))
    SEAT[sgn] = []
    for m2, dd in ((-0.0020, 0.0100), (0.0035, 0.0075)):
        l0 = yz(s0) + n1 * m2; lm = yz(RB) + (n1 + n2) * (1.5 * m2 / (1 + n1.dot(n2))); l2 = yz(BC1) + n2 * max(m2, 0.0030)
        SEAT[sgn].append([V((s0.x, l0.x, l0.y)) - nS * dd, V((RB.x, lm.x, lm.y)) - (nS + nL).normalized() * dd, V((BC1.x, l2.x, l2.y)) - nL * dd])
    Mc, Lg, n0, outline, ins, front = jaw_guard(sgn)
    raw = [(-0.012, -0.008), (0.012, -0.012), (Lg * 0.55, -0.020), (Lg - 0.012, -0.034), (Lg + 0.012, -0.041)]
    gp = [Mc @ V((x, (y + 0.004) * sgn, -0.0015)) for x, y in raw]
    ang = lambda q: math.degrees(math.atan2(q.z, -q.y))
    aA, aG = ang(A[0]), ang(gp[0])
    arc = [V((sgn * 0.1238, -0.0305 * cos(rad(a)), 0.0305 * sin(rad(a)))) for a in [lerp(aA, aG, k / 14) for k in range(15)]]
    return A, arc + gp

def build_side_walls(M, root):
    """Rejilla fija a cada lado de la cara: llena el hueco entre el borde trasero de la visera, el engranaje y la mejilla,
    con un marco de latón que sigue la visera (encaja con ella al cerrarse y queda fuera de su giro)."""
    for sgn in (1, -1):
        A, B = side_curves(sgn)
        N, R = 72, 10
        Ar, Br = resample(A, N), resample(B, N)
        verts = [Ar[i].lerp(Br[i], j / R) for i in range(N) for j in range(R + 1)]
        faces = [(i * (R + 1) + j, i * (R + 1) + j + 1, (i + 1) * (R + 1) + j + 1, (i + 1) * (R + 1) + j) for i in range(N - 1) for j in range(R)]
        luv = [(verts[k].y, verts[k].z) for f in faces for k in f]
        nm = 'L' if sgn > 0 else 'R'
        ob = mesh_obj('Side_Grille_' + nm, verts, faces, [M['mesh']], root, True, luv, outward=V((0, -0.03, -0.03)))
        so = ob.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.0016; so.offset = -1.0
        # marco de latón a lo largo del borde de la visera, con remaches, y pletina sobre la mejilla
        fr = Parts()
        pts = resample(A, 60); ups = transport_ups(pts, V((sgn, 0, 0)))
        fr.add(*sweep_geom(pts, ups, prof_rect(0.0050, -0.0010, 0.0024, 0.0008)))
        F = frames(pts, ups)
        for (j, t_, p) in along(pts, 0.021, 0.008, 0.006): fr.rivet(p + F[j][1] * 0.0024, F[j][1], 0.0015)
        fr.obj('Side_Grille_Frame_' + nm, M['brass'], root, smooth=True)
        # asiento de latón bajo la barra trasera de la visera (cierra la rendija)
        tramos = lambda q: [q[0].lerp(q[1], i / 30) for i in range(30)] + [q[1].lerp(q[2], i / 29) for i in range(30)]   # la esquina, en el mismo sitio en las tres líneas
        L0, Lr, La = (tramos(q) for q in SEAT[sgn] + [A]); ua = transport_ups(La, V((sgn, 0, 0)))
        sv = [q for i in range(60) for q in [L0[i]] + [Lr[i].lerp(La[i] - ua[i] * 0.0006, j / 3) for j in range(4)]]
        sf = [(i * 5 + j, i * 5 + j + 1, (i + 1) * 5 + j + 1, (i + 1) * 5 + j) for i in range(59) for j in range(4)]
        so_ = mesh_obj('Side_Grille_Seat_' + nm, sv, sf, [M['brass']], root, True, outward=V((sgn, 0, 0)))
        so = so_.modifiers.new('Solidify', 'SOLIDIFY'); so.thickness = 0.0012; so.offset = -1.0

T_IN = 0.0075                                   # grosor de la calota (cuero + forro) en la cara interior

def _orient(vs, faces, inside_dir, probe=0):
    """Gira las caras si la primera no mira hacia inside_dir."""
    f = faces[probe]; a, b, c = vs[f[0]], vs[f[1]], vs[f[2]]
    return faces if (b - a).cross(c - a).dot(inside_dir) > 0 else [t[::-1] for t in faces]

def build_liner(M, root):
    """Forro interior: cubreorejas acolchados (ribete, pespunte y rejilla de latón para oír) y almohadillas de las mejillas."""
    pads, pipe, br, bl, th = Parts(), Parts(), Parts(), Parts(), Parts()
    def stitch(p, t, n, lng=0.0024):
        th.box(basis(p + n * 0.0003, n, t), lng, 0.0007, 0.0007)
    for sgn in (1, -1):
        o, n = toward((sgn * 0.125, 0.022, -0.072))
        ce = o - n * T_IN; inw = -n
        Mb = basis(ce, inw, V((0, 0, 1)))
        R, H, NR, NA = 0.033, 0.014, 12, 40
        def cpt(r, a, lift=0.0):
            q = Mb @ V((r * cos(a), r * sin(a), 0.0))
            s, sn = ray_dome(C, q - C, -T_IN)
            h = H * max(0.0, 1 - (r / R) ** 2.5) ** 0.7
            return s - sn * (h + lift - 0.001), -sn
        vs = [cpt(0, 0)[0]]
        for i in range(1, NR + 1):
            for k in range(NA): vs.append(cpt(R * i / NR, 2 * pi * k / NA)[0])
        fs = [(0, 1 + (k + 1) % NA, 1 + k) for k in range(NA)]
        for i in range(NR - 1):
            for k in range(NA):
                a0 = 1 + i * NA + k; a1 = 1 + i * NA + (k + 1) % NA
                fs.append((a0, a1, a1 + NA, a0 + NA))
        pads.add(vs, _orient(vs, fs, inw))
        ring = [cpt(R * 0.985, 2 * pi * k / 64, 0.0012)[0] for k in range(65)]
        pipe.add(*sweep_geom(ring, transport_ups(ring, inw), prof_circle(0.0024, 8), caps=False))
        for k in range(48):
            a = 2 * pi * (k + 0.5) / 48; p, nn = cpt(R * 0.84, a)
            t = (cpt(R * 0.84, a + 0.02)[0] - p).normalized(); stitch(p, t, nn)
        top, nn = cpt(0, 0)
        br.cyl(basis(top - nn * 0.0004, nn), 0.0095, 0.0095, 0.0024, 24)
        bl.cyl(basis(top + nn * 0.0006, nn), 0.0068, 0.0068, 0.0014, 24)
        for k in range(7):                                   # rejilla para oír: siete agujeros
            a = 2 * pi * k / 6
            q = top + (Mb.col[0].xyz * cos(a) + Mb.col[1].xyz * sin(a)) * (0.0036 if k < 6 else 0.0)
            br.cyl(basis(q + nn * 0.0012, nn), 0.0011, 0.0011, 0.0006, 8)
        # almohadilla de la mejilla, delante del cubreorejas
        NU, NV = 10, 12
        ph0, ph1, t0, t1 = 64.0, 80.0, 98.0, 134.0
        def pp(u, v, lift=0.0):
            s, sn = dome_pt(rad(sgn * lerp(ph0, ph1, u)), rad(lerp(t0, t1, v)), -T_IN)
            puff = 0.010 * (sin(pi * u) ** 0.5) * (sin(pi * v) ** 0.5)
            return s - sn * (puff + lift - 0.001), -sn
        vs = [pp(u / NU, v / NV)[0] for v in range(NV + 1) for u in range(NU + 1)]
        fs = [(j * (NU + 1) + i, j * (NU + 1) + i + 1, (j + 1) * (NU + 1) + i + 1, (j + 1) * (NU + 1) + i) for j in range(NV) for i in range(NU)]
        pads.add(vs, _orient(vs, fs, pp(0.5, 0.5)[1], NU // 2 + (NV // 2) * NU))
        e = 0.12; loop = []
        for s in range(41): loop.append((lerp(e, 1 - e, s / 40), e))
        for s in range(1, 41): loop.append((1 - e, lerp(e, 1 - e, s / 40)))
        for s in range(1, 41): loop.append((lerp(1 - e, e, s / 40), 1 - e))
        for s in range(1, 40): loop.append((e, lerp(1 - e, e, s / 40)))
        lp = [pp(*q) for q in loop]; pts = [q[0] for q in lp]
        for (j, t_, p) in along(pts, 0.0042, 0.002, 0.002):
            t = (pts[min(j + 1, len(pts) - 1)] - pts[j]).normalized(); stitch(p, t, lp[j][1])
    po = pads.obj('Liner_EarPads', M['pad'], root, smooth=True, recalc=False)
    s = po.modifiers.new('Subdivision', 'SUBSURF'); s.levels = 1; s.render_levels = 2
    pipe.obj('Liner_Piping', M['dark'], root, smooth=True)
    br.obj('Liner_Brass', M['brass'], root, smooth=True)
    bl.obj('Liner_Holes', M['black'], root)
    th.obj('Liner_Stitches', M['thread'], root)

def check_interior():
    """Avisa de las piezas que atraviesan la calota y asoman por dentro (más hondas que su grosor)."""
    dg = bpy.context.evaluated_depsgraph_get()
    skip = ('Shell', 'Liner', 'Jaw_Liner', 'Edge_Rolls', 'Pilot_Helmet', 'Visor_Pivot')
    found = False
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.name.startswith(skip): continue
        oe = ob.evaluated_get(dg); me = oe.to_mesh(); bad = []
        for v in me.vertices:
            p = oe.matrix_world @ v.co; q = p - C
            a, b, c = _radii(q); dd = V((q.x / a, q.y / b, q.z / c))
            if dd.length < 1e-9: continue
            dn = dd.normalized()
            th_ = math.degrees(math.acos(max(-1.0, min(1.0, dn.z)))); ph_ = math.degrees(math.atan2(dn.x, -dn.y))
            if th_ > th_max(ph_) - 1.0: continue
            depth = q.length * (1.0 / dd.length - 1.0)
            if depth > 0.0066: bad.append(p)          # la calota mide 7 mm
        oe.to_mesh_clear()
        if bad:
            found = True
            lo = V([min(p[i] for p in bad) for i in range(3)]); hi = V([max(p[i] for p in bad) for i in range(3)])
            common.aviso('asoma por dentro: %s (%d vért.) x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f' % (ob.name, len(bad), lo.x, hi.x, lo.y, hi.y, lo.z, hi.z))
    if not found: common.ok('interior: nada atraviesa la calota')

def build_gauge(M, root):
    """Manómetro (lado +X): caja de latón, esfera envejecida con escala de 270°, zona roja, aguja roja, cristal y racor."""
    p, _ = toward((0.113, 0.004, 0.064))
    n = V((0.92, -0.10, 0.38)).normalized()
    Mg = basis(p + n * 0.008, n, V((0, 0, 1)))            # x local ≈ arriba de la esfera
    up, side = Mg.col[0].xyz, Mg.col[1].xyz
    def dial(theta, r, z):                                 # theta: grados en sentido horario desde las 12
        a = rad(theta); return Mg @ V((r * cos(a), -r * sin(a), z))
    def dial_M(theta, r, z):
        a = rad(theta); return Mg @ Matrix.Translation((r * cos(a), -r * sin(a), z)) @ Matrix.Rotation(-a, 4, 'Z')
    br, fc, bl, rd = Parts(), Parts(), Parts(), Parts()
    br.cyl(Mg @ Matrix.Translation((0, 0, -0.001)), 0.0172, 0.0168, 0.011, 40)
    prof = [(0.0137, 0.0060), (0.0150, 0.0080), (0.0170, 0.0082), (0.0188, 0.0062), (0.0190, 0.0040), (0.0176, 0.0036)]
    vs, fs = [], []; seg = 40
    for k in range(seg):
        a = 2 * pi * k / seg
        for (r, z) in prof: vs.append(Mg @ V((r * cos(a), r * sin(a), z)))
    m = len(prof)
    for k in range(seg):
        for j in range(m - 1):
            a0, a1 = k * m + j, ((k + 1) % seg) * m + j
            fs.append((a0, a1, a1 + 1, a0 + 1))
    br.add(vs, fs)
    for k in range(6):
        a = 2 * pi * k / 6 + 0.3; br.rivet(Mg @ V((0.0180 * cos(a), 0.0180 * sin(a), 0.0083)), n, 0.0011)
    fc.cyl(Mg @ Matrix.Translation((0, 0, 0.0050)), 0.0140, 0.0140, 0.0012, 40)
    for k in range(28):                                     # escala de -135° a +135°, marcas cada 10° (gruesas cada 45°)
        th = -135 + 10 * k
        if th > 135: break
        big = (th + 135) % 45 == 0
        bl.box(dial_M(th, 0.0112 if big else 0.0118, 0.0059), 0.0034 if big else 0.0019, 0.0007 if big else 0.0005, 0.0004)
    for th in range(-135, 136, 45):                         # «números»: puntos negros
        bl.cyl(Mg @ Matrix.Translation((0.0080 * cos(rad(th)), -0.0080 * sin(rad(th)), 0.0059)), 0.00085, 0.00085, 0.0004, 8)
    for th in range(84, 136, 2):                            # zona roja
        rd.box(dial_M(th, 0.0121, 0.0058), 0.0026, 0.0020, 0.0003)
    bl.box(Mg @ Matrix.Translation((-0.0058, 0.0, 0.0059)), 0.0016, 0.0058, 0.0003)   # placa del rótulo
    th = 52.0                                               # aguja roja, afilada, con contrapeso
    a = rad(th); ax, ay = cos(a), -sin(a); px_, py_ = -ay, ax
    pts2 = [(ax * 0.0118, ay * 0.0118), (px_ * 0.0011, py_ * 0.0011), (-ax * 0.0038 + px_ * 0.0016, -ay * 0.0038 + py_ * 0.0016),
            (-ax * 0.0038 - px_ * 0.0016, -ay * 0.0038 - py_ * 0.0016), (-px_ * 0.0011, -py_ * 0.0011)]
    rd.prism(Mg, pts2, 0.0061, 0.0066)
    br.cyl(Mg @ Matrix.Translation((0, 0, 0.0067)), 0.0016, 0.0013, 0.0012, 12)
    # racor por debajo y tubito de cobre que entra en la calota
    br.cyl(basis(dial(180, 0.0185, 0.0), up), 0.0034, 0.0034, 0.006, 6)
    st = dial(180, 0.021, -0.001)
    end, en = toward((0.112, 0.040, 0.018), 0.0)
    pts = catmull([st, st - up * 0.008 + n * 0.002, end + en * 0.006 + V((0, -0.006, 0.004)), end], 10)
    cp = Parts(); cp.add(*sweep_geom(pts, transport_ups(pts, side), prof_circle(0.0022, 10))); cp.obj('Gauge_Pipe', M['copper'], root, smooth=True)
    br.cyl(basis(end + en * 0.002, en), 0.0036, 0.0036, 0.004, 12)
    br.obj('Gauge_Brass', M['brass'], root, smooth=True)
    fc.obj('Gauge_Face', M['face'], root, smooth=True)
    bl.obj('Gauge_Marks', M['black'], root)
    rd.obj('Gauge_Needle', M['red'], root)
    gg = Parts(); gg.cyl(Mg @ Matrix.Translation((0, 0, 0.0074)), 0.0139, 0.0139, 0.0008, 40)
    gg.obj('Gauge_Glass', M['glass_gauge'], root, smooth=True)

def build_seams(M, root):
    """Costuras: una a cada lado de la escalera de acolchados (surco + puntadas) y pespunte alrededor de cada acolchado."""
    gr, th = Parts(), Parts()
    def stitch(p, t, n, lng=0.0028):
        th.box(basis(p + n * 0.0002, n, t), lng, 0.00075, 0.0007)
    for sgn in (1, -1):
        pts, ups = [], []
        g = 44.0
        while g <= 206.0:
            p, nn = G(g, sgn * 28.0, -0.0004); pts.append(p); ups.append(nn); g += 0.8
        gr.add(*sweep_geom(pts, ups, prof_circle(0.0012, 6)))
        F = frames(pts, ups)
        for (j, t_, p) in along(pts, 0.0048, 0.003, 0.003):
            t, u, b = F[j]
            for o in (-0.0026, 0.0026): stitch(p + b * o + u * 0.0004, t, u)
    RIBS = [40, 58, 76, 94, 112, 130, 148, 166, 184, 202]; rows = RIBS + [211]
    for k in range(len(rows) - 1):
        ga, gb_ = rows[k] + 1.1, rows[k + 1] - 1.1
        for sgn in (1, -1):
            def pad_pt(uu, vv):
                ps = sgn * lerp(2.6, 19.0, uu); gg = lerp(ga, gb_, vv)
                puff = 0.0062 * (sin(pi * uu) ** 0.6) * (sin(pi * vv) ** 0.6)
                return G(gg, ps, 0.0002 + puff + 0.0004)
            loop = []
            e = 0.12
            for s in range(41): loop.append((lerp(e, 1 - e, s / 40), e))
            for s in range(1, 41): loop.append((1 - e, lerp(e, 1 - e, s / 40)))
            for s in range(1, 41): loop.append((lerp(1 - e, e, s / 40), 1 - e))
            for s in range(1, 40): loop.append((e, lerp(1 - e, e, s / 40)))
            pp = [pad_pt(*q) for q in loop]; pts = [q[0] for q in pp]
            for (j, t_, p) in along(pts, 0.0042, 0.002, 0.002):
                t = (pts[min(j + 1, len(pts) - 1)] - pts[j]).normalized(); stitch(p, t, pp[j][1], 0.0024)
    gr.obj('Seams', M['dark'], root, smooth=True)
    th.obj('Stitches', M['thread'], root)


# ----------------------------------------------------------------------------------------------- escena y control
def add_driver(ob, path, index, root, expr):
    fc = ob.driver_add(path, index); dr = fc.driver; dr.type = 'SCRIPTED'
    v = dr.variables.new(); v.name = 'v'; v.type = 'SINGLE_PROP'
    v.targets[0].id_type = 'OBJECT'; v.targets[0].id = root; v.targets[0].data_path = '["visor_open"]'
    dr.expression = expr

def build_all():
    global COL
    common.vacia()
    sc = bpy.context.scene; sc.name = 'Pilot_Helmet'
    sc.unit_settings.length_unit = 'CENTIMETERS'
    COL = bpy.data.collections.new('Pilot_Helmet'); sc.collection.children.link(COL)
    M = make_materials()
    root = link(bpy.data.objects.new('Pilot_Helmet', None)); root.empty_display_type = 'PLAIN_AXES'; root.empty_display_size = 0.05
    root['visor_open'] = 0.0
    ui = root.id_properties_ui('visor_open'); ui.update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0, step=1, precision=2,
                                                       description='Visera: 0 = cerrada, 1 = abierta')
    pivot = link(bpy.data.objects.new('Visor_Pivot', None), root); pivot.empty_display_type = 'CIRCLE'; pivot.empty_display_size = 0.035
    pivot.rotation_mode = 'XYZ'; pivot.rotation_euler = (0, rad(90), 0)       # el círculo del empty, en el plano del engranaje
    pivot.rotation_euler = (0, 0, 0)
    build_shell(M, root); build_band(M, root); build_shell_trims(M, root); build_spine(M, root)
    build_vents(M, root); build_earcups(M, root); build_pipes(M, root); build_hoses(M, root)
    build_jaw(M, root); build_gauge(M, root); build_side_walls(M, root); build_seams(M, root); build_liner(M, root)
    pins = build_gears(M, root, pivot)
    build_visor(M, pivot)
    open_rad = rad(OPEN_DEG)
    add_driver(pivot, 'rotation_euler', 0, root, '-v*%.5f' % open_rad)
    for po in pins:
        add_driver(po, 'rotation_euler', 0, root, 'v*%.5f' % (open_rad * 14 / 8))
    return root, pivot

def set_open(root, v):
    root['visor_open'] = float(v); bpy.context.view_layer.update()
    for ob in bpy.data.objects:
        if ob.animation_data and ob.animation_data.drivers: ob.animation_data.drivers.update() if hasattr(ob.animation_data.drivers, 'update') else None
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)

def visor_objects():
    return [o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.name == 'Visor_Pivot' and o.name != 'Gear_Main']

def check_clearance():
    """Comprueba que la visera, al girar, no atraviesa nada fijo (BVH de mallas evaluadas)."""
    dg = bpy.context.evaluated_depsgraph_get()
    def tris(ob):
        oe = ob.evaluated_get(dg); me = oe.to_mesh(); me.calc_loop_triangles()
        vs = [oe.matrix_world @ v.co for v in me.vertices]; ts = [tuple(t.vertices) for t in me.loop_triangles]
        oe.to_mesh_clear(); return vs, ts
    skip = {'Gear_Housing', 'Gear_Pinion_L', 'Gear_Pinion_R', 'Gear_Main'}
    fixed = [(o.name, BVHTree.FromPolygons(*tris(o))) for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.name == 'Pilot_Helmet' and o.name not in skip]
    vis = [(o.name, *tris(o)) for o in visor_objects()]
    res = {}
    for a in range(0, int(OPEN_DEG) + 1, 4):
        R = Matrix.Rotation(rad(-a), 4, 'X')
        for vn, vs, ts in vis:
            bv = BVHTree.FromPolygons([R @ v for v in vs], ts)
            for fn, fb in fixed:
                ov = bv.overlap(fb); k = len(ov)
                if k: res.setdefault((vn, fn), []).append((a, k))
                if k and arg('--where'):
                    cs = [sum((R @ vs[i] for i in ts[t0]), V()) / 3 for t0, _ in ov]
                    lo = V([min(c[i] for c in cs) for i in range(3)]); hi = V([max(c[i] for c in cs) for i in range(3)])
                    common.info('  %s / %s a %d°: x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f' % (vn, fn, a, lo.x, hi.x, lo.y, hi.y, lo.z, hi.z))
    if not res: common.ok('visera: ningún choque entre 0 y %d grados' % OPEN_DEG)
    for (vn, fn), l in sorted(res.items()):
        common.aviso('choque %s / %s: %s' % (vn, fn, ', '.join('%d°(%d)' % x for x in l)))

# ----------------------------------------------------------------------------------------------- renders de revisión
VIEWS = {   # dirección hacia la cámara, «arriba» de la imagen, centro y escala ortográfica (encuadre igual que las láminas)
    'front': ((0, -1, 0), (0, 0, 1), (0, 0, -0.043), 0.438),
    'side': ((1, 0, 0), (0, 0, 1), (0, -0.0208, -0.051), 0.463),
    'back': ((0, 1, 0), (0, 0, 1), (0, 0, -0.038), 0.438),
    'top': ((0, 0, 1), (0, 1, 0), (0, -0.021, 0), 0.425),
    'persp': ((0.9, -1.25, 0.55), (0, 0, 1), (0, -0.02, -0.04), 0.0),
    'hero': ((0.75, -1.25, 0.30), (0, 0, 1), (0, -0.02, -0.055), -1.15, 85),
    'persp_back': ((-0.8, 1.1, 0.6), (0, 0, 1), (0, 0.0, -0.04), 0.0),
    'gauge': ((0.92, -0.10, 0.38), (0, 0, 1), (0.118, 0.002, 0.066), -0.32),
    'inside': ((0, -0.30, -1.0), (0, 1, 0), (0, 0.0, -0.02), -0.26, 18),
    'bottom': ((0, 0, -1), (0, 1, 0), (0, -0.02, -0.05), 0.44),
    'cheek_l': ((1.0, -0.55, 0.10), (0, 0, 1), (0.095, -0.085, -0.095), -0.42),
    'cheek_r': ((-1.0, -0.55, 0.10), (0, 0, 1), (-0.095, -0.085, -0.095), -0.42),
    'ck_l': ((0.16, -0.115, 0.105), (0, 0, 1), (0.10, -0.085, -0.085), -0.22, 50),
    'ck_r': ((-0.16, -0.115, 0.105), (0, 0, 1), (-0.10, -0.085, -0.085), -0.22, 50),
    'ck_l2': ((0.125, -0.205, 0.0), (0, 0, 1), (0.095, -0.095, -0.10), -0.24, 50),
    'ck_r2': ((-0.125, -0.205, 0.0), (0, 0, 1), (-0.095, -0.095, -0.10), -0.24, 50),
    'q_left': ((1.0, -0.62, 0.12), (0, 0, 1), (0, -0.02, -0.05), 0.0),
    'q_right': ((-1.0, -0.62, 0.12), (0, 0, 1), (0, -0.02, -0.05), 0.0),
}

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

def render_view(view, path, res=500):
    sc = bpy.context.scene; dvec, up, ce, osc = VIEWS[view][:4]; lens = VIEWS[view][4] if len(VIEWS[view]) > 4 else 85
    cam = common.camara('cam_check'); cd = cam.data
    dvec, up, ce = V(dvec).normalized(), V(up), V(ce)
    if osc > 0:
        cd.type = 'ORTHO'; cd.ortho_scale = osc; dist = 2.0
    else:
        cd.type = 'PERSP'; cd.lens = lens; dist = -osc if osc < 0 else 1.6
    cam.location = ce + dvec * dist
    z = dvec; y = (up - z * up.dot(z)).normalized(); x = y.cross(z)
    cam.rotation_euler = Matrix((x, y, z)).transposed().to_euler()
    cd.clip_start, cd.clip_end = 0.002, 10
    sc.render.resolution_x = sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'; sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path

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

def do_renders(root, which, samples):
    setup_render(samples)
    sc = bpy.context.scene
    for state in which:
        set_open(root, 1.0 if state == 'open' else 0.0)
        names = ['front', 'side', 'back', 'top'] if state == 'closed' else ['front', 'side']
        pairs = []
        for v in names:
            r = render_view(v, os.path.join(OUT, 'r_%s_%s.png' % (state, v)))
            pairs += [os.path.join(REF, 'ref_%s_%s.png' % ('visor2' if state == 'closed' else state, v)), r]
        sheet(pairs, os.path.join(OUT, 'cmp_%s.png' % state), 400, 4)
        common.ok('comparación ' + state + ' -> ' + os.path.join(OUT, 'cmp_%s.png' % state))
    set_open(root, 0.0)
    p1 = render_view('persp', os.path.join(OUT, 'r_persp_closed.png'), 700)
    set_open(root, 1.0)
    p2 = render_view('persp', os.path.join(OUT, 'r_persp_open.png'), 700)
    set_open(root, 0.0)
    p3 = render_view('persp_back', os.path.join(OUT, 'r_persp_back.png'), 700)
    sheet([p1, p2, p3], os.path.join(OUT, 'persp.png'), 700, 3)
    q1 = render_view('q_left', os.path.join(OUT, 'r_q_left.png'), 700)
    q2 = render_view('q_right', os.path.join(OUT, 'r_q_right.png'), 700)
    sheet([q1, q2], os.path.join(OUT, 'quarter.png'), 700, 2)
    render_view('gauge', os.path.join(OUT, 'r_gauge.png'), 500)
    ds = [render_view(v, os.path.join(OUT, 'r_%s.png' % v), 600) for v in ('cheek_l', 'cheek_r', 'inside', 'bottom')]
    sheet(ds, os.path.join(OUT, 'details.png'), 600, 4)

# ----------------------------------------------------------------------------------------------- guardar
def add_references():
    col = bpy.data.collections.new('References'); bpy.context.scene.collection.children.link(col)
    specs = {  # vista: (posición del centro, filas de la matriz: eje X de la imagen, eje Y de la imagen, normal), ancho en metros
        'front': ((0, 0.35, -0.043), ((1, 0, 0), (0, 0, 1), (0, -1, 0)), 0.438),
        'side': ((-0.35, -0.0208, -0.051), ((0, 1, 0), (0, 0, 1), (1, 0, 0)), 0.463),
        'back': ((0, -0.35, -0.038), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)), 0.438),
        'top': ((0, -0.021, -0.35), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), 0.425),
    }
    for state in ('visor2', 'open'):                  # la lámina de la visera nueva (16-dic) y la del casco abierto
        for v, (loc, axes, w) in specs.items():
            f = os.path.join(REF, 'ref_%s_%s.png' % (state, v))
            if not os.path.exists(f): continue
            im = bpy.data.images.load(f); im.pack()
            e = bpy.data.objects.new('Ref_%s_%s' % (state, v), None); col.objects.link(e)
            e.empty_display_type = 'IMAGE'; e.data = im; e.empty_display_size = w
            e.matrix_world = Matrix((V(axes[0]), V(axes[1]), V(axes[2]))).transposed().to_4x4() @ Matrix()
            e.location = loc
            e.show_empty_image_only_axis_aligned = True; e.empty_image_depth = 'BACK'
            e.use_empty_image_alpha = True; e.color = (1, 1, 1, 0.5)
            e.hide_viewport = state == 'open'; e.hide_render = True
    return col

def save_blend(root):
    set_open(root, 0.0)
    add_references()
    sc = bpy.context.scene
    for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
        try: sc.render.engine = eng; break
        except Exception: pass
    try: sc.eevee.use_raytracing = True
    except Exception: pass
    cam = common.camara('Camera'); cam.data.lens = 85
    dvec = V(VIEWS['persp'][0]).normalized(); ce = V(VIEWS['persp'][2])
    cam.location = ce + dvec * 1.6; cam.rotation_euler = (ce - cam.location).to_track_quat('-Z', 'Y').to_euler()
    for o in list(bpy.data.objects):
        if o.name == 'cam_check': bpy.data.objects.remove(o)
    # cámara en los ojos del piloto, como la de 1.ª persona de Unity (para verla: seleccionarla y Ctrl + 0 del teclado numérico)
    fp = bpy.data.objects.new('Camera_First_Person', bpy.data.cameras.new('Camera_First_Person')); sc.collection.objects.link(fp)
    fp.location = EYES; fp.rotation_euler = (rad(90), 0, rad(180)); fp.data.sensor_fit = 'VERTICAL'; fp.data.angle = rad(EYES_FOV)
    fp.data.clip_start = 0.01; fp.data.display_size = 0.03; sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type != 'VIEW_3D': continue
            for sp in area.spaces:
                if sp.type != 'VIEW_3D': continue
                sp.shading.type = 'MATERIAL'; sp.clip_start = 0.001; sp.clip_end = 100
                r3 = sp.region_3d
                if r3: r3.view_location = (0, -0.01, -0.04); r3.view_distance = 0.85
    bpy.context.view_layer.objects.active = root
    root.select_set(True)
    os.makedirs(os.path.dirname(BLEND), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    common.ok('guardado ' + BLEND)

# -----------------------------------------------------------------------------------------------
root, pivot = build_all()
common.info('triángulos (sin modificadores): %d' % common.triangulos(bpy.data.objects))
if arg('--check'): check_clearance(); check_interior()
r = arg('--render')
if r:
    which = ['closed', 'open'] if r is True else r.split(',')
    do_renders(root, which, int(arg('--samples', 32)))
vw = arg('--views')                       # solo unas vistas, con la visera cerrada: --views ck_l,ck_r
if vw and vw is not True:
    setup_render(int(arg('--samples', 32))); set_open(root, 0.0)
    ds = [render_view(v, os.path.join(OUT, 'r_%s.png' % v), 700) for v in vw.split(',')]
    sheet(ds, os.path.join(OUT, 'views.png'), 700, min(4, len(ds)))
if not arg('--nosave'): save_blend(root)
