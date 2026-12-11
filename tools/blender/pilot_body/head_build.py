"""Cabeza y cuello del piloto: malla de juego, UV, texturas pintadas por código (piel, cejas, pelo rapado, barba, ojos) y mapas PBR.

Uso:  node tools/blender/run.mjs tools/blender/pilot_body/head_build.py [-- --res 2048] [--shots]
Guarda:  <BLENDER_PROYECTOS>/pilot_head.blend (objetos Head y Eyes) y pilot_body_textures/Head_*.png y Eyes_*.png
La cabeza sale del mismo cuerpo base CC0 que el traje (head_geo.py), así que cae en su sitio sin ajustes. rig_run.py la añade al piloto.
Head_* mide el doble de ancho que de alto: media cabeza en cada cuadrado.
"""
import bpy, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import common, head_geo as G
B = {'BAKE_NO_MAIN': True, '__file__': os.path.join(HERE, 'bake_body.py'), '__name__': 'bake_body'}; exec(compile(open(B['__file__'], encoding='utf-8').read(), B['__file__'], 'exec'), B)
H = int(B['arg']('--res', 2048)); W = 2 * H; TEX, FS = B['TEXDIR'], G.FS; rng = np.random.default_rng(7)

def sm(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, k): return a + (np.asarray(b) - a) * np.asarray(k)[..., None]
_R = rng.random((64, 64, 64)).astype(np.float32)
def noise(P, f):
    """Ruido de valor en 3D, de -1 a 1."""
    q = P * f + 1000.0; i = np.floor(q).astype(np.int64); t = (q - i).astype(np.float32); t = t * t * (3 - 2 * t); r = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (t[:, 0] if a else 1 - t[:, 0]) * (t[:, 1] if b else 1 - t[:, 1]) * (t[:, 2] if c else 1 - t[:, 2]); r = r + w * _R[(i[:, 0] + a) & 63, (i[:, 1] + b) & 63, (i[:, 2] + c) & 63]
    return r * 2 - 1
def fbm(P, f, n=3): return sum(noise(P + k * 0.37, f * 2 ** k) * 0.5 ** k for k in range(n)) / 1.6

# ----------------------------------------------------------------------------------------------- UV y horneado
def pack_uv(me):
    """Cada mitad viene en su propia ficha (v 0-1 y 2-3): se ponen una al lado de la otra; el interior de la boca, en un hueco."""
    uv = np.empty(len(me.loops) * 2); L = me.uv_layers[0].data; L.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    st = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get('loop_start', st); lt = np.empty(len(st), np.int64); me.polygons.foreach_get('loop_total', lt); pid = np.repeat(np.arange(len(st)), lt)
    mean = np.stack([np.bincount(pid, uv[:, k]) / lt for k in (0, 1)], 1)[pid]; side = (mean[:, 1] > 1.5).astype(float); u, v = uv[:, 0].copy(), uv[:, 1] - 2 * side; inner = mean[:, 0] > 1.0
    u[inner] = 0.86 + (u[inner] - 1.083) * 0.4; v[inner] = 0.37 + (v[inner] - 0.223) * 0.4; uv = np.stack([(u + side) / 2, v], 1)
    assert uv.min() > 0 and uv.max() < 1, (uv.min(0), uv.max(0)); L.foreach_set('uv', uv.ravel())

def target(ob, mat, name):
    im = bpy.data.images.new(name, W, H, alpha=True, float_buffer=True); im.colorspace_settings.name = 'Non-Color'; im.generated_color = (0, 0, 0, 0)
    n = mat.node_tree.nodes.get('T') or mat.node_tree.nodes.new('ShaderNodeTexImage'); n.name = 'T'; n.image = im; mat.node_tree.nodes.active = n; n.select = True; return im
def grab(im): a = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(H, W, 4)
def select(*obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[-1]

def bakes(lo, hi):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; bk = sc.render.bake; bk.margin = 0; bk.use_clear = True; sc.cycles.use_denoising = False
    m = bpy.data.materials.new('tmp'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); out = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission'); nt.links.new(em.outputs[0], out.inputs[0])
    geo = nt.nodes.new('ShaderNodeNewGeometry'); add = nt.nodes.new('ShaderNodeVectorMath'); add.inputs[1].default_value = (1, 1, 0); nt.links.new(geo.outputs['Position'], add.inputs[0])
    at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'part'; lo.data.materials.clear(); lo.data.materials.append(m); sc.cycles.samples = 1; hi.hide_render = True; select(lo)            # las dos mallas coinciden: la de detalle haría sombra sobre la otra
    nt.links.new(add.outputs[0], em.inputs[0]); im = target(lo, m, 'pos'); bpy.ops.object.bake(type='EMIT'); pos = grab(im); mask = pos[..., 2] > 0.5; P = pos[..., :3] - (1, 1, 0)
    nt.links.new(at.outputs['Color'], em.inputs[0]); im = target(lo, m, 'part'); bpy.ops.object.bake(type='EMIT'); part = np.round(grab(im)[..., 0]).astype(np.int32)
    sc.cycles.samples = 48; im = target(lo, m, 'ao'); sc.world = sc.world or bpy.data.worlds.new('w'); sc.world.light_settings.distance = 0.03; bpy.ops.object.bake(type='AO'); ao = grab(im)[..., 0]
    sc.cycles.samples = 4; hi.hide_render = False; bk.use_selected_to_active = True; bk.cage_extrusion = 0.0015; bk.max_ray_distance = 0.004; bk.normal_space = 'TANGENT'; select(hi, lo); im = target(lo, m, 'nor'); bpy.ops.object.bake(type='NORMAL'); nor = grab(im)[..., :3]
    bk.use_selected_to_active = False; common.info('cabeza: islas en el %.0f %% de la textura' % (100 * mask.mean())); return P, part, ao, nor, mask

# ----------------------------------------------------------------------------------------------- dónde va cada cosa (metros)
HAIR = np.array(((-0.20, 1.789), (-0.118, 1.789), (-0.106, 1.782), (-0.095, 1.762), (-0.0865, 1.735), (-0.083, 1.712), (-0.079, 1.694), (-0.060, 1.690), (-0.030, 1.700), (-0.0200, 1.664), (-0.004, 1.640), (0.030, 1.628), (0.10, 1.624)))
def hair_mask(P, n):
    """Pelo rapado: por encima de la línea del pelo (entradas, patilla, contorno de la oreja y nuca)."""
    ax = np.abs(P[:, 0]); h = np.interp(P[:, 1], HAIR[:, 0], HAIR[:, 1]) + np.where(P[:, 1] < -0.10, 0.007 * sm(0.012, 0.045, ax), 0); e = np.hypot((P[:, 1] + 0.040) / 0.026, (P[:, 2] - 1.690) / 0.037)      # la oreja
    return sm(-0.004, 0.009, P[:, 2] - h + 0.004 * n) * sm(0.93, 1.12, e)
BROW = np.array(((0.0095, 1.7285, 0.0040), (0.018, 1.7320, 0.0046), (0.032, 1.7368, 0.0040), (0.044, 1.7376, 0.0031), (0.053, 1.7345, 0.0021), (0.0600, 1.7290, 0.0010)))
def brow_mask(P):
    ax = np.abs(P[:, 0]); c, w = np.interp(ax, BROW[:, 0], BROW[:, 1]), np.interp(ax, BROW[:, 0], BROW[:, 2]); return np.exp(-((P[:, 2] - c) / w) ** 2 * 1.1) * sm(0.0075, 0.014, ax) * (1 - sm(0.056, 0.062, ax)) * (P[:, 1] < -0.09)
def lip_mask(P):
    ax = np.abs(P[:, 0]); r = np.clip(1 - (ax / 0.0325) ** 2, 0, 1); up = 1.6345 + 0.0112 * r ** 0.85 - 0.0020 * np.exp(-(ax / 0.0034) ** 2); dn = 1.6345 - 0.0112 * r ** 0.65
    return sm(-0.0012, 0.0008, up - P[:, 2]) * sm(-0.0012, 0.0010, P[:, 2] - dn) * (ax < 0.033) * (P[:, 1] < -0.125)
def beard_mask(P, n):
    ax = np.abs(P[:, 0]); y, z = P[:, 1], P[:, 2]; top = np.interp(y, (-0.170, -0.150, -0.128, -0.105, -0.085, -0.070), (1.664, 1.661, 1.640, 1.650, 1.678, 1.698))
    return sm(-0.004, 0.008, top - z + 0.004 * n) * sm(-0.052, -0.066, y) * sm(1.548, 1.575, z) * (1 - 0.75 * np.exp(-((ax - 0.030) / 0.010) ** 2 - ((z - 1.615) / 0.012) ** 2))
def blob(P, c, s): q = P.copy(); q[:, 0] = np.abs(q[:, 0]); return np.exp(-((q - np.array(c)) ** 2).sum(1) / (2 * s * s))

def strands(shape, roots, step, n, w0):
    """Pelos sueltos: líneas cortas que se van afinando, sumadas sobre la textura."""
    acc = np.zeros(shape, np.float32).ravel(); h, w = shape; t = np.arange(n)
    for k in t:
        q = roots + step * (k / max(n - 1, 1)); a = w0 * (1 - 0.65 * k / max(n, 1)); i = np.floor(q).astype(np.int64); f = q - i
        for dx in (0, 1):
            for dy in (0, 1):
                x, y = i[:, 0] + dx, i[:, 1] + dy; ok = (x >= 0) & (x < w) & (y >= 0) & (y < h); g = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * a
                acc += np.bincount((y * w + x)[ok], g[ok], acc.size).astype(np.float32)
    return acc.reshape(shape)

def paint(P0, part, ao, nor, mask):
    ch = np.concatenate([P0, ao[..., None], nor], 2).astype(np.float32); ch, _ = B['dilate'](ch, mask.astype(np.float32), 4); P0, ao, nor = ch[..., :3], ch[..., 3], ch[..., 4:]
    gu, gv = np.gradient(P0, axis=1), np.gradient(P0, axis=0); iy, ix = np.where(mask); P = P0[iy, ix].astype(np.float64); pt = part[iy, ix]; a = ao[iy, ix]; Pu, Pv = gu[iy, ix], gv[iy, ix]
    n1, n2, n3 = fbm(P, 55), fbm(P, 260), fbm(P, 1500, 2); ax, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]; skull = pt == FS['skull']; ear = (pt == FS['ear_l']) | (pt == FS['ear_r']); lid = (pt == FS['eye_l']) | (pt == FS['eye_r']); mouth = (pt == FS['mouth_u']) | (pt == FS['mouth_d'])
    hair = hair_mask(P, n1) * skull; brow = brow_mask(P) * skull; lip = lip_mask(P) * ~mouth; beard = beard_mask(P, n1) * ~(lid | ear | mouth) * (1 - lip)
    # --- piel
    c = np.tile(np.array((0.775, 0.585, 0.490)), (len(P), 1)); c *= (1 + 0.045 * n1 + 0.030 * n2 + 0.030 * n3)[:, None]
    c = mix(c, (0.80, 0.625, 0.50), 0.45 * sm(1.745, 1.775, z)); red = 0.50 * blob(P, (0.047, -0.115, 1.672), 0.017) + 0.55 * blob(P, (0, -0.170, 1.676), 0.011) + 0.35 * blob(P, (0, -0.150, 1.600), 0.012) + 0.50 * ear + 0.35 * lid + 0.18 * (z < 1.58)
    c = mix(c, (0.745, 0.455, 0.385), np.clip(red * (1 + 0.5 * n1), 0, 1) * 0.60); c = mix(c, (0.62, 0.43, 0.385), 0.42 * blob(P, (0.034, -0.133, 1.6985), 0.0075))                # ojeras
    c = mix(c, (0.50, 0.40, 0.365), 0.36 * beard * (1 + 0.5 * n2)); c = mix(c, (0.625, 0.395, 0.345), 0.62 * lip); c = mix(c, (0.30, 0.10, 0.09), 0.9 * mouth)
    cr = np.exp(-np.abs(z - 1.6342 + 0.0010 * (ax / 0.03) ** 2) / 0.0010) * (ax < 0.0325) * (y < -0.12); c = mix(c, (0.28, 0.13, 0.12), 0.75 * cr)                                          # la raya de la boca
    c = mix(c, (0.335, 0.270, 0.235), 0.62 * hair); c = mix(c, (0.40, 0.29, 0.23), 0.45 * brow)
    E = np.stack([np.sign(P[:, 0]) * 0.0350, np.full(len(P), -0.1300), np.full(len(P), 1.7111)], 1); d = np.linalg.norm(P - E, axis=1); rim = sm(0.0150, 0.0136, d)
    c = mix(c, (0.60, 0.36, 0.33), 0.55 * rim); c = mix(c, (0.13, 0.085, 0.07), rim * np.where(z > 1.7105, 0.80, 0.30) * (y < -0.1335))                                                # borde del párpado y pestañas
    # --- pelos
    h = np.zeros(mask.shape, np.float32); tone = np.zeros(mask.shape, np.float32); px = np.linalg.norm(Pu, axis=1).mean()                                                              # metros por téxel
    def grow(dens, per_cm2, length, dirf, w0, wh, jit):
        area = np.linalg.norm(np.cross(Pu, Pv), axis=1) * 1e4; p = dens * per_cm2 * area; s = np.where(rng.random(len(p)) < p)[0]; D = dirf(P[s]); D = D + rng.normal(0, jit, D.shape); D /= np.linalg.norm(D, axis=1)[:, None]; U, Vv = Pu[s], Pv[s]
        uu, uv, vv = (U * U).sum(1), (U * Vv).sum(1), (Vv * Vv).sum(1); bu, bv = (U * D).sum(1), (Vv * D).sum(1); det = uu * vv - uv * uv + 1e-18; l = length * (0.7 + 0.6 * rng.random(len(s))); st = np.stack([(bu * vv - bv * uv), (bv * uu - bu * uv)], 1) / det[:, None] * l[:, None]
        m = np.linalg.norm(st, axis=1); st *= np.minimum(1, 4 * length / px / np.maximum(m, 1e-6))[:, None]; r = strands(mask.shape, np.stack([ix[s], iy[s]], 1) + rng.random((len(s), 2)), st, max(2, int(length / px * 1.3)), w0 * (0.6 + 0.8 * rng.random(len(s)))); np.add(tone, r, tone); np.add(h, r * wh, h); return len(s)
    crown = np.array((0, 0.012, 1.835)); k = (grow(hair, 260, 0.0042, lambda q: (q - crown) * (1, 1, 1.0) + (0, 0, -0.02), 0.50, 1.0, 0.012),
        grow(np.clip(brow * 1.15, 0, 1), 300, 0.0070, lambda q: np.stack([np.sign(q[:, 0]) * np.interp(np.abs(q[:, 0]), (0.01, 0.02, 0.06), (0.45, 1, 1)), 0 * q[:, 0], np.interp(np.abs(q[:, 0]), (0.01, 0.022, 0.045, 0.06), (1, 0.45, 0.0, -0.55))], 1), 0.62, 1.0, 0.16),
        grow(beard, 120, 0.0009, lambda q: np.tile(np.array((0.0, -0.2, -1.0)), (len(q), 1)), 0.42, 0.5, 0.3))
    t = 1 - np.exp(-1.25 * tone[iy, ix]); c = mix(c, np.array((0.150, 0.105, 0.080)) * (1 + 0.25 * n2[:, None]), 0.86 * t)
    c = mix(c, (0.245, 0.180, 0.145), 0.75 * hair * (1 - sm(0.0006, 0.0022, ax))); common.info('pelos: cabeza %d, cejas %d, barba %d' % k)
    c *= np.clip(a, 0.12, 1)[:, None] ** np.array((0.55, 0.80, 0.90)); c = np.clip(c, 0.01, 1)
    rough = 0.50 + 0.05 * n2 + 0.05 * n3 - 0.07 * np.clip(blob(P, (0, -0.165, 1.685), 0.018) + sm(1.74, 1.77, z) * (1 - hair), 0, 1) - 0.12 * lip - 0.06 * lid + 0.16 * hair + 0.18 * brow + 0.08 * beard * t; rough = np.clip(rough, 0.28, 0.85)
    # --- relieve fino: poros, arruguillas de los labios y pelos, sumados al normal map horneado
    hh = h * 0.00016; f = np.zeros(mask.shape, np.float32); f[iy, ix] = (0.000022 * n3 + 0.000025 * noise(P, 3200)) * (1 - 0.6 * hair) * ~lid + lip * 0.00004 * noise(P * (1, 0.25, 0.18), 1500); f = f + hh
    f, _ = B['dilate'](f[..., None], mask.astype(np.float32), 2); f = f[..., 0]; dx = np.gradient(f, axis=1)[iy, ix] / np.maximum(np.linalg.norm(Pu, axis=1), 1e-6); dy = np.gradient(f, axis=0)[iy, ix] / np.maximum(np.linalg.norm(Pv, axis=1), 1e-6)
    N = nor[iy, ix] * 2 - 1; bad = N[:, 2] < 0.2; N[bad] = (0, 0, 1); lim = lambda q: np.clip(q, -0.8, 0.8); N[:, 0] -= lim(dx); N[:, 1] -= lim(dy); N /= np.linalg.norm(N, axis=1)[:, None]
    out = {'BaseColor': np.zeros((H, W, 4), np.float32), 'Normal': np.zeros((H, W, 4), np.float32), 'Roughness': np.zeros((H, W, 4), np.float32)}
    out['BaseColor'][iy, ix, :3] = c; out['Normal'][iy, ix, :3] = N * 0.5 + 0.5; out['Roughness'][iy, ix, :3] = rough[:, None]; return out

# ----------------------------------------------------------------------------------------------- ojos
EYE_K, GAMMA = 1024, 0.6
def eye_uv(ob):
    """Proyección alrededor de la pupila (mira a -Y), con más resolución en el iris."""
    me = ob.data; co = np.array([v.co for v in me.vertices]); c = (co.max(0) + co.min(0)) / 2; d = co - c; d /= np.linalg.norm(d, axis=1)[:, None]; th = np.arccos(np.clip(-d[:, 1], -1, 1)); r = 0.49 * (th / np.pi) ** GAMMA; ph = np.arctan2(d[:, 2], d[:, 0])
    uv = np.stack([0.5 + r * np.cos(ph), 0.5 + r * np.sin(ph)], 1); L = me.uv_layers[0] if me.uv_layers else me.uv_layers.new(name='UVMap'); L.name = 'UVMap'; lp = np.empty(len(me.loops), np.int64); me.loops.foreach_get('vertex_index', lp); L.data.foreach_set('uv', uv[lp].ravel())
def eye_tex():
    n = EYE_K; v, u = np.mgrid[0:n, 0:n]; u, v = (u + 0.5) / n - 0.5, (v + 0.5) / n - 0.5; r = np.hypot(u, v); th = np.degrees(np.pi * (np.clip(r, 0, 0.5) / 0.49) ** (1 / GAMMA)); ph = np.arctan2(v, u); q = np.stack([np.cos(ph) * 3, np.sin(ph) * 3, th * 0.02], -1).reshape(-1, 3)
    fib = (noise(q, 9) * 0.6 + noise(q, 22) * 0.5).reshape(n, n); vein = fbm(np.stack([u * 6, v * 6, 0 * u], -1).reshape(-1, 3), 5).reshape(n, n); col = np.tile(np.array((0.80, 0.765, 0.735)), (n, n, 1)); col = mix(col, (0.72, 0.50, 0.46), 0.55 * sm(38, 80, th) + 0.10 * np.clip(vein, 0, 1))
    I, Pp = 27.0, 9.0; t = np.clip((th - Pp) / (I - Pp), 0, 1); iris = mix(np.tile(np.array((0.40, 0.265, 0.135)), (n, n, 1)), (0.27, 0.30, 0.215), sm(0.25, 0.75, t)); iris *= (1 + 0.38 * fib)[..., None]; iris = mix(iris, (0.07, 0.065, 0.055), 0.85 * sm(0.74, 1.0, t)); iris = mix(iris, (0.012, 0.010, 0.010), 1 - sm(Pp - 0.8, Pp + 0.8, th))
    col = mix(iris, col, sm(I - 1.2, I + 1.6, th)); col *= (1 - 0.42 * sm(0.02, 0.17, v) * (r < 0.5))[..., None]; a = np.ones((n, n, 4), np.float32); a[..., :3] = np.clip(col, 0, 1); return a                                                                  # sombra del párpado de arriba

def save(a, name, cs='Non-Color', alpha=False):
    h, w = a.shape[:2]; im = bpy.data.images.new(name, w, h, alpha=alpha); im.colorspace_settings.name = cs; im.pixels.foreach_set(a.astype(np.float32).ravel()); B['save_img'](im, os.path.join(TEX, name + '.png')); bpy.data.images.remove(im)
def fill(a, mask):
    a, m = B['dilate'](a, mask.astype(np.float32), max(4, H // 256)); a = np.concatenate([B['push_pull'](a[:, i * H:(i + 1) * H], m[:, i * H:(i + 1) * H]) for i in (0, 1)], 1); a[..., 3] = 1; return a
def smooth_map(rough, metal=0.0): a = np.zeros((*rough.shape, 4), np.float32); a[..., :3] = metal; a[..., 3] = 1 - rough; return a

def main():
    t0 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True); ob, T, eyes = G.load(); lo = G.level(ob, T, 1, 'Head'); hi = G.level(ob, T, 3, 'Head_High'); ob.hide_render = True; pack_uv(lo.data); P, part, ao, nor, mask = bakes(lo, hi); common.info('mapas base (%.0f s)' % (time.time() - t0))
    out = paint(P, part, ao, nor, mask); out = {k: fill(v, mask) for k, v in out.items()}
    for k, v in out.items(): save(v, 'Head_' + k, 'sRGB' if k == 'BaseColor' else 'Non-Color')
    save(smooth_map(out['Roughness'][..., 0]), 'Head_MetallicSmoothness', alpha=True); e = eye_tex(); save(e, 'Eyes_BaseColor', 'sRGB'); er = np.full((64, 64), 0.08, np.float32); save(np.repeat(er[..., None], 4, 2), 'Eyes_Roughness'); save(smooth_map(er), 'Eyes_MetallicSmoothness', alpha=True)
    # el pelo tiene algo de cuerpo: la malla sube 1,5 mm
    me = lo.data; n = len(me.vertices); co = np.empty(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); no = np.empty(n * 3); me.vertex_normals.foreach_get('vector', no); no = no.reshape(-1, 3); ap = np.empty(len(me.polygons), np.int32); me.attributes['part'].data.foreach_get('value', ap)
    sk = np.zeros(n, bool); sk[[v for p in me.polygons if ap[p.index] == FS['skull'] for v in p.vertices]] = True; co += no * (0.0015 * hair_mask(co, np.zeros(n)) * sk)[:, None]; me.vertices.foreach_set('co', co.ravel()); me.update()
    for x in eyes: eye_uv(x)
    select(*eyes[::-1]); bpy.ops.object.join(); ey = bpy.context.view_layer.objects.active; ey.name = ey.data.name = 'Eyes'; ey.data.polygons.foreach_set('use_smooth', np.ones(len(ey.data.polygons), bool))
    for o, m in ((lo, 'Head'), (ey, 'Eyes')): o.data.materials.clear(); o.data.materials.append(B['baked_material'](m))
    for o in (ob, hi): bpy.data.objects.remove(o)
    bpy.data.orphans_purge(do_recursive=True); f = os.path.join(common.PROYECTOS, 'pilot_head.blend'); bpy.ops.wm.save_as_mainfile(filepath=f, relative_remap=True); common.ok('cabeza: %d triángulos, %s (%.0f s)' % (common.triangulos([lo, ey]), f, time.time() - t0))
if __name__ == '__main__': main()
