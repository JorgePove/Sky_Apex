"""Materiales del primer pase del superdirigible: colores de las láminas, desgaste sencillo por ruido y oclusión, tablas de madera y las
velas de energía (textura hecha aquí, para que también viaje en un GLB). Todos con su color de vista sólida."""
import bpy, os
import numpy as np
from math import sqrt
import kit
from kit import S


def srgb(r, g, b):
    f = lambda c: (c / 255 / 12.92) if c <= 10.3 else ((c / 255 + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b))


def sock(coll, ident):
    for s in coll:
        if s.identifier == ident: return s
    return coll[ident]


class Net:
    """Atajos para montar nodos."""
    def __init__(self, name):
        self.m = bpy.data.materials.new(name); self.m.use_nodes = True; self.nt = self.m.node_tree
        self.N, self.L = self.nt.nodes, self.nt.links; self.P = self.N.get('Principled BSDF')
    def n(self, kind, **kw):
        x = self.N.new(kind)
        for k, v in kw.items(): setattr(x, k, v)
        return x
    def link(self, a, b): self.L.new(a, b)
    def math(self, op, a, b=None, c=None, clamp=False):
        x = self.n('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float)): x.inputs[i].default_value = v
            else: self.link(v, x.inputs[i])
        return x.outputs[0]
    def mix(self, fac, a, b, blend='MIX'):
        x = self.n('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_factor=True)
        for ident, v in (('Factor_Float', fac), ('A_Color', a), ('B_Color', b)):
            s = sock(x.inputs, ident)
            if isinstance(v, (int, float)): s.default_value = v
            elif isinstance(v, tuple): s.default_value = (*v[:3], 1)
            else: self.link(v, s)
        return sock(x.outputs, 'Result_Color')
    def remap(self, src, a, b, c=0.0, d=1.0):
        r = self.n('ShaderNodeMapRange', clamp=True); self.link(src, r.inputs['Value'])
        for k, v in (('From Min', a), ('From Max', b), ('To Min', c), ('To Max', d)): r.inputs[k].default_value = v
        return r.outputs['Result']
    def noise(self, vec, scale, detail=5.0, rough=0.6):
        x = self.n('ShaderNodeTexNoise'); x.inputs['Scale'].default_value = scale; x.inputs['Detail'].default_value = detail; x.inputs['Roughness'].default_value = rough
        self.link(vec, x.inputs['Vector']); return x.outputs[0]


def surface(name, base, alt=None, metal=0.0, rough=0.55, rough2=None, scale=0.05, ramp=(0.42, 0.68), grime=(0.02, 0.015, 0.02), ao=4.0, grime_k=0.75,
            planks=None, stretch=(1, 1, 1), bump=0.0, emis=None, estr=0.0, spec=0.4):
    """Material general. planks: (eje del largo 'x|y|z', eje del ancho, ancho m, largo m, oscurecido de las juntas)."""
    k = Net(name); P = k.P; m = k.m
    m.diffuse_color = (*base, 1); m.metallic = metal; m.roughness = rough
    P.inputs['Metallic'].default_value = metal; P.inputs['Specular IOR Level'].default_value = spec
    tc = k.n('ShaderNodeTexCoord'); mp = k.n('ShaderNodeMapping'); mp.inputs['Scale'].default_value = stretch; k.link(tc.outputs['Object'], mp.inputs['Vector'])
    nz = k.noise(mp.outputs['Vector'], scale, 8.0, 0.62); w = k.remap(nz, *ramp); col = base; height = None
    if alt is not None: col = k.mix(w, base, alt)
    if planks:
        la, wa, wid, lon, dark = planks; sep = k.n('ShaderNodeSeparateXYZ'); k.link(tc.outputs['Object'], sep.inputs[0]); cmb = k.n('ShaderNodeCombineXYZ')
        k.link(sep.outputs['XYZ'.index(la.upper())], cmb.inputs[0]); k.link(sep.outputs['XYZ'.index(wa.upper())], cmb.inputs[1])
        br = k.n('ShaderNodeTexBrick'); br.offset = 0.37; br.offset_frequency = 3; br.squash = 1.0
        br.inputs['Scale'].default_value = 1.0; br.inputs['Brick Width'].default_value = lon; br.inputs['Row Height'].default_value = wid
        br.inputs['Mortar Size'].default_value = wid * 0.045; br.inputs['Mortar Smooth'].default_value = 0.2; br.inputs['Bias'].default_value = 0.0
        br.inputs['Color1'].default_value = (1.12, 1.08, 1.04, 1); br.inputs['Color2'].default_value = (0.84, 0.84, 0.86, 1); br.inputs['Mortar'].default_value = (dark, dark, dark, 1)
        k.link(cmb.outputs[0], br.inputs['Vector']); col = k.mix(1.0, col, br.outputs['Color'], 'MULTIPLY'); height = k.math('SUBTRACT', 1.0, br.outputs['Fac'])
    if ao:
        an = k.n('ShaderNodeAmbientOcclusion', samples=8); an.inputs['Distance'].default_value = ao; g = k.remap(an.outputs['AO'], 0.85, 0.15, 0.0, grime_k); col = k.mix(g, col, grime)
    if isinstance(col, tuple): P.inputs['Base Color'].default_value = (*col, 1)
    else: k.link(col, P.inputs['Base Color'])
    if rough2 is not None: k.link(k.remap(nz, 0.35, 0.7, rough, rough2), P.inputs['Roughness'])
    else: P.inputs['Roughness'].default_value = rough
    if bump > 0 or height is not None:
        h = height
        if bump > 0:
            b2 = k.math('MULTIPLY', k.noise(mp.outputs['Vector'], scale * 9, 5.0), 0.35); h = b2 if h is None else k.math('ADD', h, b2)
        bp = k.n('ShaderNodeBump'); bp.inputs['Strength'].default_value = max(bump, 0.5); bp.inputs['Distance'].default_value = 0.25; k.link(h, bp.inputs['Height']); k.link(bp.outputs['Normal'], P.inputs['Normal'])
    if emis is not None: P.inputs['Emission Color'].default_value = (*emis, 1); P.inputs['Emission Strength'].default_value = estr
    kit.MATS[name] = m; return m


def glow(name, core, edge, strength, scale=0.08, facing=0.0, view=None, swirl=0.0, contrast=(0.34, 0.66), cells=0.0, hot=None, facets=0.0):
    """Material luminoso con manchas entre dos colores; facing > 0: el borde (ángulo rasante) tira al color «edge»; facets > 0: cada cara del cristal, de un tono."""
    k = Net(name); P = k.P; k.m.diffuse_color = (*(view or core), 1)
    tc = k.n('ShaderNodeTexCoord'); nz = k.noise(tc.outputs['Object'], scale, 3.0, 0.5); nz.node.inputs['Distortion'].default_value = swirl; w = k.remap(nz, *contrast)
    if facing > 0:
        lw = k.n('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = facing; w = k.math('ADD', k.math('MULTIPLY', w, 0.55), lw.outputs['Facing'], clamp=True)
    if facets:                                                              # el tono sale de la normal: igual en toda la cara, distinto en la de al lado
        d = k.n('ShaderNodeVectorMath', operation='DOT_PRODUCT'); k.link(tc.outputs['Normal'], d.inputs[0]); d.inputs[1].default_value = (5.3, 2.9, 4.1); f = k.math('MULTIPLY_ADD', k.math('SINE', d.outputs['Value']), .5, .5)
        w = k.math('ADD', k.math('MULTIPLY', w, 1 - facets), k.math('MULTIPLY', f, facets), clamp=True)
    col = k.mix(w, core, edge)
    if facets and hot: col = k.mix(k.remap(w, .30, .0), col, hot)
    if cells:                                                               # celdas irregulares con los bordes más claros
        vm = k.n('ShaderNodeVectorMath', operation='ADD'); k.link(tc.outputs['Object'], vm.inputs[0]); wob = k.n('ShaderNodeTexNoise'); wob.inputs['Scale'].default_value = cells * 1.6; k.link(tc.outputs['Object'], wob.inputs['Vector']); sc_ = k.n('ShaderNodeVectorMath', operation='SCALE'); k.link(wob.outputs[1], sc_.inputs[0]); sc_.inputs['Scale'].default_value = .55 / cells; k.link(sc_.outputs[0], vm.inputs[1])
        vo = k.n('ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE'); vo.inputs['Scale'].default_value = cells; k.link(vm.outputs[0], vo.inputs['Vector']); col = k.mix(k.remap(vo.outputs[0], .0, .16, 1.0, 0.0), col, hot or core)
    k.link(col, P.inputs['Emission Color']); P.inputs['Emission Strength'].default_value = strength
    P.inputs['Base Color'].default_value = (*edge, 1); P.inputs['Roughness'].default_value = 0.35; kit.MATS[name] = k.m; return k.m


# ------------------------------------------------------------------------------------------------ velas de energía
SAIL_TILE = 512.0                                        # px de lámina que cubre la textura (se repite)

def _noise(n, beta, seed, kmin=2):
    """Ruido periódico (se repite sin junta): espectro 1/f^beta."""
    rng = np.random.default_rng(seed); f = np.fft.fftfreq(n) * n; k = np.sqrt(f[:, None] ** 2 + f[None, :] ** 2); k[0, 0] = 1
    a = np.where((k >= kmin), k ** (-beta), 0) * np.exp(2j * np.pi * rng.random((n, n))); r = np.fft.ifft2(a).real; return (r - r.mean()) / r.std()


def sail_image(path, n=2048):
    """Textura RGBA de las velas: panal claro, venas rosas de energía y fondo gris verdoso translúcido."""
    y, x = np.mgrid[0:n, 0:n] / n; cols, rows = 62, 36
    px, py = x * cols, y * rows * sqrt(3.0)
    def tile(ox, oy): return np.mod(px - ox, 1.0) - 0.5, np.mod(py - oy, sqrt(3.0)) - sqrt(3.0) / 2
    ax, ay = tile(0, 0); bx, by = tile(0.5, sqrt(3.0) / 2); c = ax * ax + ay * ay < bx * bx + by * by
    gx, gy = np.abs(np.where(c, ax, bx)), np.abs(np.where(c, ay, by)); edge = 0.5 - np.maximum(gx, gx * 0.5 + gy * sqrt(3.0) / 2)
    hexa = np.exp(-(edge / 0.042) ** 2)
    w1, w2, w3, w4 = (_noise(n, 2.2, s) for s in (3, 4, 5, 6)); f1, f2, f3 = _noise(n, 2.0, 7, 3), _noise(n, 1.8, 11, 6), _noise(n, 1.7, 13, 13)
    def warp(f, k, a, b): return f[np.mod((y * n + a * k), n).astype(int), np.mod((x * n + b * k), n).astype(int)]
    v1, v2, v3 = warp(f1, 60, w1, w2), warp(f2, 44, w3, w4), warp(f3, 30, w2, w3); g = lambda v, s: np.exp(-(v / s) ** 2)
    cloud = np.clip(0.62 + 0.46 * _noise(n, 2.6, 31, 1), 0.08, 1.15); milk = np.clip(0.5 + 0.42 * _noise(n, 2.8, 41, 1), 0, 1)      # zonas con más energía y zonas más lechosas
    halo = 0.62 * g(v1, 0.75) + 0.32 * g(v2, 0.6); wisp = 0.55 * g(v1, 0.17) + (0.52 * g(v2, 0.13) + 0.34 * g(v3, 0.13)) * (0.25 + 0.75 * g(v1, 0.9))
    en = np.clip(cloud * (0.86 * halo + 0.70 * wisp), 0, 1.25); hot = np.clip((en - 0.78) / 0.42, 0, 1) ** 1.5; en = np.clip(en, 0, 1)
    bg = np.array([0.36, 0.46, 0.485]) * (1 - milk[..., None]) + np.array([0.56, 0.59, 0.605]) * milk[..., None]; pink = np.array([0.97, 0.36, 0.40]); pale = np.array([1.0, 0.86, 0.84])
    rgb = bg * (1 - en[..., None]) + pink * en[..., None]; rgb = rgb * (1 - 0.7 * hot[..., None]) + np.array([1.0, 0.74, 0.62]) * 0.7 * hot[..., None]
    mask = np.clip(0.16 + 0.30 * np.clip(_noise(n, 2.4, 21, 2), -0.4, 2), 0.05, 0.66); hx = (hexa * mask)[..., None]; rgb = rgb * (1 - hx) + pale * hx
    alpha = np.clip(0.56 + 0.16 * milk + 0.24 * en + 0.22 * hx[..., 0], 0, 0.95)
    out = np.dstack([np.clip(rgb, 0, 1), alpha]).astype(np.float32)[::-1]
    im = bpy.data.images.new('sail_energy', n, n, alpha=True); im.pixels.foreach_set(out.ravel()); im.filepath_raw = path; im.file_format = 'PNG'; im.save(); return im


def sail(name, im, estr=0.55):
    k = Net(name); P = k.P; k.m.diffuse_color = (*srgb(255, 205, 210), 0.42)
    t = k.n('ShaderNodeTexImage', image=im); uv = k.n('ShaderNodeUVMap', uv_map='UVMap'); k.link(uv.outputs[0], t.inputs['Vector'])
    k.link(t.outputs['Color'], P.inputs['Base Color']); k.link(t.outputs['Color'], P.inputs['Emission Color']); P.inputs['Emission Strength'].default_value = estr
    k.link(t.outputs['Alpha'], P.inputs['Alpha']); P.inputs['Roughness'].default_value = 0.4; P.inputs['Specular IOR Level'].default_value = 0.25
    try: k.m.surface_render_method = 'BLENDED'
    except Exception: pass
    k.m.use_backface_culling = False; kit.MATS[name] = k.m; return k.m


# energía de los cañones: cristal (medio, oscuro, claro) y luces (claro, medio)
ENERGY = {'orange': ((255, 136, 56), (214, 48, 26), (255, 214, 142), (255, 190, 112), (255, 116, 50)), 'blue': ((40, 160, 255), (12, 62, 200), (176, 238, 255), (120, 224, 255), (28, 136, 255))}

def gun_energy(energy):
    e = [srgb(*q) for q in ENERGY[energy]]; return glow('gun_crystal', *e[:2], 1.3, 0.16, facing=0.12, hot=e[2], facets=0.72), glow('gun_glow', *e[3:], 1.6, 0.3)

def build(tex_dir, energy='orange'):
    c = srgb
    surface('white', c(194, 187, 180), c(164, 155, 151), rough=0.55, rough2=0.72, scale=0.035, stretch=(1, .35, 1), grime=c(64, 48, 50), ao=5.0, grime_k=0.9, bump=0.15)
    surface('white_planks', c(192, 184, 177), c(161, 151, 148), rough=0.58, rough2=0.72, scale=0.04, stretch=(1, .3, 1), grime=c(66, 48, 48), ao=5.0, grime_k=0.9, planks=('y', 'z', 6.2, 34.0, 0.5))
    surface('white_vplanks', c(192, 184, 177), c(161, 151, 148), rough=0.58, rough2=0.72, scale=0.04, stretch=(1, 1, .3), grime=c(66, 48, 48), ao=5.0, grime_k=0.9)
    surface('red', c(126, 32, 27), c(86, 20, 19), rough=0.5, rough2=0.66, scale=0.05, stretch=(1, .2, 1), grime=c(24, 5, 8), bump=0.2)
    surface('brick', c(142, 54, 41), c(112, 39, 32), rough=0.55, rough2=0.7, scale=0.05, grime=c(48, 14, 14), bump=0.15)
    surface('gold', c(166, 111, 48), c(120, 76, 32), metal=0.7, rough=0.42, rough2=0.6, scale=0.09, grime=c(44, 23, 10), ao=3.0, grime_k=0.9, spec=0.45)
    surface('bronze', c(114, 79, 39), c(80, 53, 26), metal=0.5, rough=0.52, rough2=0.68, scale=0.1, grime=c(34, 19, 10), ao=3.0, grime_k=0.9, spec=0.4)
    surface('gold_hot', c(158, 94, 44), c(120, 64, 30), metal=0.6, rough=0.42, rough2=0.6, scale=0.09, grime=c(70, 22, 10), ao=3.0, grime_k=0.7, spec=0.45, emis=c(255, 88, 30), estr=0.10)     # oro que recibe la luz del rombo
    surface('dark', c(56, 56, 72), c(38, 38, 50), metal=0.55, rough=0.42, rough2=0.6, scale=0.09, grime=c(10, 9, 14), spec=0.5)
    surface('slate', c(74, 77, 96), c(54, 56, 72), metal=0.25, rough=0.5, rough2=0.65, scale=0.07, grime=c(16, 15, 22))
    surface('deck', c(100, 65, 44), c(76, 48, 33), rough=0.6, rough2=0.75, scale=0.06, stretch=(1, .16, 1), grime=c(40, 18, 14), planks=('y', 'x', 2.7, 21.0, 0.42))
    surface('terracotta', c(158, 78, 56), c(128, 58, 44), rough=0.6, rough2=0.75, scale=0.06, stretch=(1, .16, 1), grime=c(52, 18, 14), planks=('y', 'x', 2.7, 21.0, 0.5))
    surface('ledge', c(118, 70, 62), c(92, 50, 46), rough=0.55, rough2=0.7, scale=0.06, stretch=(1, .16, 1), grime=c(34, 14, 14))
    surface('interior', c(62, 42, 52), c(44, 28, 38), rough=0.7, scale=0.06, grime=c(12, 7, 11))
    surface('steel', c(184, 188, 206), c(150, 154, 174), metal=0.75, rough=0.3, rough2=0.45, scale=0.08, grime=c(44, 44, 58), spec=0.5)
    surface('canvas', c(138, 132, 130), c(114, 109, 111), rough=0.75, rough2=0.85, scale=0.05, grime=c(86, 78, 78), bump=0.25)
    surface('cloth', c(98, 86, 196), c(74, 62, 160), rough=0.8, scale=0.12, grime=c(26, 20, 70))
    surface('teal', c(104, 142, 142), c(82, 116, 120), rough=0.5, scale=0.09, grime=c(24, 34, 38))
    surface('navy', c(58, 66, 94), c(44, 50, 74), rough=0.5, scale=0.09, grime=c(14, 16, 26))
    surface('glass', c(30, 34, 50), c(20, 22, 34), rough=0.12, scale=0.1, ao=0, spec=0.8)
    glow('lamp', c(255, 176, 106), c(255, 124, 58), 1.35, 0.2)
    glow('window', c(255, 168, 66), c(206, 86, 30), 1.1, 0.12)
    glow('ember', c(255, 100, 52), c(232, 46, 34), 1.5, 0.16)
    glow('bellows', c(244, 112, 48), c(188, 58, 27), 0.8, 0.12)
    glow('dome', c(250, 132, 60), c(206, 58, 34), 1.0, 0.03, facing=0.16, swirl=2.0, contrast=(0.38, 0.62), cells=0.085, hot=c(255, 206, 128))
    glow('crystal', c(255, 158, 92), c(236, 74, 44), 1.1, 0.05, facing=0.22, cells=0.07, hot=c(255, 208, 150))
    glow('energy', c(255, 176, 172), c(255, 92, 100), 1.35, 0.09)
    gun_energy(energy)
    k = Net('flame'); k.m.diffuse_color = (*c(255, 120, 100), 0.45); k.N.remove(k.P); tr = k.n('ShaderNodeBsdfTransparent'); em = k.n('ShaderNodeEmission'); mx = k.n('ShaderNodeMixShader')
    uv = k.n('ShaderNodeUVMap', uv_map='UVMap'); sp = k.n('ShaderNodeSeparateXYZ'); k.link(uv.outputs[0], sp.inputs[0]); fade = k.math('POWER', k.math('SUBTRACT', 1.0, sp.outputs[0], clamp=True), 1.6)
    lw = k.n('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.4; soft = k.math('SUBTRACT', 1.0, lw.outputs['Facing'], clamp=True)
    k.link(k.mix(k.math('POWER', fade, 1.4), c(255, 70, 60), c(255, 200, 180)), em.inputs['Color']); em.inputs['Strength'].default_value = 1.8
    k.link(k.math('MULTIPLY', k.math('MULTIPLY', fade, soft), 0.85, clamp=True), mx.inputs[0]); k.link(tr.outputs[0], mx.inputs[1]); k.link(em.outputs[0], mx.inputs[2]); k.link(mx.outputs[0], k.N['Material Output'].inputs['Surface'])
    try: k.m.surface_render_method = 'BLENDED'
    except Exception: pass
    kit.MATS['flame'] = k.m
    os.makedirs(tex_dir, exist_ok=True); f = os.path.join(tex_dir, 'sail_energy.png')
    im = bpy.data.images.load(f) if os.path.exists(f) else sail_image(f)
    sail('sail', im)
