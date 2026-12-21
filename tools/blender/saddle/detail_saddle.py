"""Silla de montar definitiva (18-dic-2026, petición de Jorge: «refina todo lo posible detalles para que no haya errores ni cosas raras y que tenga gran
calidad de detalle», sin cambiar la estructura ni las posiciones). Parte de las cotas de build_saddle.py (la v1, aprobada) y rehace cada pieza dos veces:
en alta, para hornear, y en ligera, la del juego (ver hd_kit.py).
  node tools/blender/run.mjs tools/blender/saddle/detail_saddle.py
Guarda <BLENDER_PROYECTOS>/saddle_hd.blend: colecciones «Saddle_Hi» y «Saddle_Lo», y en la escena «gauges» (JSON: sitio y medida de los dos medidores, para
el fluido de Vida y Energía en Unity). Después, bake_saddle.py.
Ejes, los de siempre: spine_02 en el origen, morro en -Y, Z arriba, +X a la izquierda del dragón, metros."""
import bpy, bmesh, os, sys, json, time
import numpy as np
from math import pi, sin, cos, radians as rad
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import build_saddle as BS
from build_saddle import C, K, BO, at, sstep, mirror, smooth_poly, T, SHIFT, CEND
from hd_kit import Kit, sst, gs, gs_loop, arr, cum, resamp, unit, noise, fbm, poly_dist, round_rect, fillet, np_mesh

BLEND = os.path.join(C.PROYECTOS, 'saddle_hd.blend')
HR = lambda w, h: (lambda m: K.prof_halfround(w, h, max(4, m - 2)))                          # perfil de media caña (m lados)


# ------------------------------------------------------------------------------- materiales: los de la v1, con cantos gastados y los que faltaban
def edge_wear(m, color, rough=0.25, dist=0.0035, amount=0.9, scale=38.0):
    """Cantos gastados: donde la pieza se acaba cerca (oclusión hacia dentro), asoma el metal o el cuero claro, roto por un ruido."""
    nt = m.node_tree; N, L = nt.nodes, nt.links; P = next(n for n in N if n.type == 'BSDF_PRINCIPLED'); mt = K.mathn
    ao = N.new('ShaderNodeAmbientOcclusion'); ao.inside = True; ao.samples = 12; ao.inputs['Distance'].default_value = dist
    tc = N.new('ShaderNodeTexCoord'); nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = 7; L.new(tc.outputs['Object'], nz.inputs['Vector'])
    e = mt(nt, 'SUBTRACT', 1.0, ao.outputs['AO']); r = N.new('ShaderNodeMapRange'); r.clamp = True; r.inputs['From Min'].default_value = 0.30; r.inputs['From Max'].default_value = 0.62
    L.new(mt(nt, 'ADD', e, mt(nt, 'MULTIPLY', mt(nt, 'SUBTRACT', nz.outputs['Fac'], 0.5), 0.9)), r.inputs['Value']); f = mt(nt, 'MULTIPLY', r.outputs['Result'], amount)
    for name, val, kind in (('Base Color', (*color, 1), 'RGBA'), ('Roughness', rough, 'FLOAT')):
        i = P.inputs[name]; x = N.new('ShaderNodeMix'); x.data_type = kind; suf = 'Color' if kind == 'RGBA' else 'Float'; L.new(f, K.sock(x.inputs, 'Factor_Float'))
        if i.links: L.new(i.links[0].from_socket, K.sock(x.inputs, 'A_' + suf))
        else: K.sock(x.inputs, 'A_' + suf).default_value = i.default_value
        K.sock(x.inputs, 'B_' + suf).default_value = val; L.new(K.sock(x.outputs, 'Result_' + suf), i)
    return m


def glow(name, hot, cool, strength):
    """Brillo con el centro más claro que los bordes (atributo «Heat» de la malla)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; P = N.get('Principled BSDF'); P.inputs['Base Color'].default_value = (*(c * 0.5 for c in cool), 1); P.inputs['Roughness'].default_value = 0.35
    vc = N.new('ShaderNodeAttribute'); vc.attribute_name = 'Heat'; x = N.new('ShaderNodeMix'); x.data_type = 'RGBA'; L.new(vc.outputs['Fac'], K.sock(x.inputs, 'Factor_Float'))
    K.sock(x.inputs, 'A_Color').default_value = (*cool, 1); K.sock(x.inputs, 'B_Color').default_value = (*hot, 1); L.new(K.sock(x.outputs, 'Result_Color'), P.inputs['Emission Color']); P.inputs['Emission Strength'].default_value = strength; m.diffuse_color = (*hot, 1); return m


def materials():
    M = BS.materials(); W = K.mat_worn
    for k, c, r, d, a in (('lacquer', (0.23, 0.20, 0.16), 0.30, 0.0035, 0.75), ('gunmetal', (0.42, 0.40, 0.37), 0.24, 0.0035, 0.9), ('gold', (0.90, 0.70, 0.34), 0.18, 0.0028, 0.85), ('copper', (0.82, 0.42, 0.24), 0.20, 0.003, 0.8),
                          ('steel', (0.40, 0.38, 0.35), 0.28, 0.003, 0.85), ('iron', (0.22, 0.20, 0.18), 0.35, 0.003, 0.8), ('strap', (0.20, 0.10, 0.055), 0.55, 0.003, 0.7), ('seat', (0.36, 0.11, 0.075), 0.5, 0.004, 0.5)): edge_wear(M[k], c, r, d, a)
    # el cuero de la base: menos grieta naranja que en la v1 y más grano
    bpy.data.materials.remove(M['leather']); M['leather'] = W('Leather_Base', (0.085, 0.024, 0.014), (0.16, 0.052, 0.027), (0.018, 0.007, 0.004), 0.0, (0.60, 0.46, 0.82), mscale=5, wear_ramp=(0.52, 0.95), ao=0.02, grime_k=1.2, bump=0.12, bscale=90, spec=0.35,
                                                      tex='Leather037', tscale=3.2, tint=(0.52, 0.175, 0.125), tbump=0.9, twear=0.25)
    M['thread'] = W('Thread_Waxed', (0.42, 0.30, 0.17), (0.52, 0.40, 0.25), (0.10, 0.06, 0.03), 0.0, (0.62, 0.55, 0.85), mscale=90, ao=0.002, bump=0.2, bscale=900)
    M['bullion'] = W('Thread_Gold', (0.62, 0.42, 0.14), (0.78, 0.58, 0.25), (0.12, 0.07, 0.02), 0.65, (0.42, 0.34, 0.75), mscale=120, ao=0.0025, bump=0.3, bscale=1200)
    M['quilt2'] = W('Leather_Quilt', (0.185, 0.034, 0.026), (0.32, 0.09, 0.065), (0.030, 0.007, 0.005), 0.0, (0.46, 0.34, 0.72), mscale=9, wear_ramp=(0.5, 0.95), ao=0.014, grime_k=1.5, bump=0.1, bscale=110, spec=0.42, tex='Leather037', tscale=4.5, tint=(1.15, 0.44, 0.36), tbump=0.75, twear=0.25)
    for k, nm, h, c in (('lamp', 'Lamp_Amber', (1.0, 0.80, 0.42), (1.0, 0.30, 0.03)), ('ember', 'Furnace_Ember', (1.0, 0.47, 0.08), (0.62, 0.05, 0.004))): bpy.data.materials.remove(M[k]); M[k] = glow(nm, h, c, 1.0)
    return M


def heat(o, values):
    a = o.data.attributes.new('Heat', 'FLOAT', 'POINT'); a.data.foreach_set('value', np.asarray(values, np.float32))


# ------------------------------------------------------------------------------- el casco
class Hull:
    """La piel del casco de la v1, ya en su sitio, suavizada y leída por sitio: (y, z) en los costados, (x, y) en la cubierta. a: metros de piel desde la cresta."""
    def __init__(self, B, N=420, m=81):
        ys = np.linspace(-1.661, 0.33, N); P = np.zeros((N, m, 3))
        for i, y in enumerate(ys): P[i] = [tuple(B.place(V((x, y, z)))) for x, z in B.half(y, m)]
        P = gs(gs(P, 4.2, 0), 1.6, 1); P[:, 0, 0] = P[:, -1, 0] = 0.0
        for k in range(14):                                                                  # la popa, redondeada
            i = N - 14 + k; c = P[i].mean(0) * (0, 1, 1); t = (k + 1) / 14; P[i] = c + (P[i] - c) * (1 - 0.42 * (1 - np.sqrt(1 - (t * 0.97) ** 2))); P[i, :, 1] = P[i, :, 1].mean()
        self.P, self.N, self.m = P, N, m; self.y = P[:, :, 1].mean(1); self.a = np.concatenate([np.zeros((N, 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)], 1)
        n = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))); c = P.mean(1, keepdims=True) * (0, 1, 1); n *= np.sign(np.sum(n * (P - c), 2).mean()); n[:, 0, 0] = 0; self.n = unit(n)

    def take(self, A, fi, fj):
        fi, fj = np.clip(fi, 0, self.N - 1.0001), np.clip(fj, 0, self.m - 1.0001); i, j = np.floor(fi).astype(int), np.floor(fj).astype(int); u, v = (fi - i), (fj - j)
        if A.ndim == 3: u, v = u[..., None], v[..., None]
        return (A[i, j] * (1 - v) + A[i, j + 1] * v) * (1 - u) + (A[i + 1, j] * (1 - v) + A[i + 1, j + 1] * v) * u

    def at(self, fi, fj, s=1, out=0.0):
        fi, fj = np.asarray(fi, float), np.asarray(fj, float); n = unit(self.take(self.n, fi, fj)) * (s, 1, 1); return self.take(self.P, fi, fj) * (s, 1, 1) + n * np.asarray(out)[..., None], n

    def row(self, y): fi = float(np.interp(y, self.y, np.arange(self.N))); i = min(int(fi), self.N - 2); return fi, self.P[i] * (1 - fi + i) + self.P[i + 1] * (fi - i)

    def fz(self, y, z):
        """Columna de la cara del costado a la altura z."""
        fi, R = self.row(y); best = None
        for j in range(self.m - 1):
            a, b = R[j, 2], R[j + 1, 2]
            if a != b and min(a, b) <= z <= max(a, b):
                t = (z - a) / (b - a); x = R[j, 0] * (1 - t) + R[j + 1, 0] * t
                if best is None or x > best[0]: best = (x, j + t)
        return fi, best[1] if best else float(np.argmax(R[:, 0]))

    def fx(self, y, x): fi, R = self.row(y); k = int(np.argmax(R[:, 0])); return fi, float(np.interp(abs(x), R[:k + 1, 0], np.arange(k + 1)))

    def side(self, y, z, s=1, out=0.0): p, n = self.at(*self.fz(y, z), s, out); return V(p), V(n)
    def deck(self, x, y, out=0.0): p, n = self.at(*self.fx(y, x), 1 if x >= 0 else -1, out); return V(p), V(n)

    def curve(self, yz, s=1, out=0.0, n=120, per=14, smooth=3.0):
        """Curva suave pegada al costado por esos (y, z), con sus normales."""
        c = resamp(arr(K.catmull([V((0, y, z)) for y, z in yz], per)), n); q = [self.side(p[1], p[2], s, 0.0) for p in c]; P, N_ = gs(arr([a for a, _ in q]), smooth), unit(gs(arr([b for _, b in q]), smooth)); return P + N_ * out, N_

    def chart(self, yz):
        """La misma curva en el mapa (y, metros desde la cresta), para grabarla en el relieve."""
        out = []
        for y, z in yz: fi, fj = self.fz(y, z); out.append((y, float(self.take(self.a, np.array(fi), np.array(fj)))))
        return np.array(out)


class Saddle:
    def __init__(self):
        C.vacia(); self.back = BS.Back(); self.M = materials(); self.B = B = BS.Builder(self.M, self.back); B.outline(); self.smooth_back(); self.kit = Kit(self.M); self.H = Hull(B); self.info = []
        self.rails()

    def smooth_back(self):
        """La base se calca a la piel sin copiar cada bulto: 2,5 cm de suavizado (mide 3,5 de grueso: los bultos no asoman)."""
        b = self.back; b.G = gs(gs(b.G, 2.5, 0), 2.5, 1)

    # ------------------------------------------------------------------ líneas que usan varias piezas
    def rails(self):
        B = self.B; t = []
        for y in np.linspace(-1.655, -1.39, 60): h = B.half(y, 61)[:17]; t.append([tuple(B.place(V((x * 1.02 + 0.002, y, z + 0.006)))) for x, z in h])
        self.beakP = gs(gs(np.array(t), 5, 0), 1.2, 1); self.beakP[:, 0, 0] = 0
        # surcos entre las chapas del costado, en (y, z)
        self.grooves = [((-1.292, 1.085), (-1.290, 1.00), (-1.286, 0.90), (-1.275, 0.815)), ((-0.600, 1.005), (-0.596, 0.92), (-0.598, 0.83), (-0.606, 0.74)),
                        ((-0.278, 0.895), (-0.272, 0.82), (-0.268, 0.74), (-0.262, 0.655)), ((-1.012, 1.088), (-0.90, 1.062), (-0.78, 1.015), (-0.66, 0.978), (-0.50, 0.945), (-0.36, 0.905), (-0.278, 0.872))]
        self.front_trim = ((-1.034, 1.100), (-1.030, 1.060), (-1.030, 0.98), (-1.042, 0.905), (-1.085, 0.850), (-1.165, 0.823), (-1.260, 0.818), (-1.340, 0.822))

    # ------------------------------------------------------------------ casco
    def slots(self):
        """Las seis ranuras de cada lado del morro: (y0, y1, z), siguiendo el filo del pico."""
        e = self.beakP[:, -1]; out = []
        for z in np.linspace(0.880, 1.012, 6): y0 = float(np.interp(z, e[:, 2], e[:, 1])) + 0.026; out.append((y0, min(y0 + 0.100, -1.312), z))
        return out

    def hull(self):
        H, k = self.H, self.kit; jb = int(H.m * 0.80)
        fi = np.interp(np.linspace(H.y[0], H.y[-1], 96), H.y, np.arange(H.N)); half = H.at(*np.meshgrid(fi, np.linspace(0, H.m - 1, 17), indexing='ij'))[0]; full = np.concatenate([half, (half * (-1, 1, 1))[:, -2:0:-1]], 1)
        k.grid('lo', 'hull', 'Saddle_Hull', full, 'lacquer', closed=True, caps=(True, True), cut_v=(4, 12, 20, 28), scale_v=(1.25, 1.0, 0.4, 1.0, 1.25), maxlen=0.7)
        # alta: rejilla de 2,2 mm con el relieve (surcos, ranuras, chapa de la cubierta, abolladuras)
        ny, na = 900, 430; fi = np.interp(np.linspace(H.y[0], H.y[-1], ny), H.y, np.arange(H.N)); FI, FJ = np.meshgrid(fi, np.linspace(0, jb, na), indexing='ij'); P, N_ = H.at(FI, FJ); Y, A, X = P[..., 1], H.take(H.a, FI, FJ), P[..., 0]
        h = 0.00035 * fbm(Y, A, 22, 3, 5) + 0.00012 * fbm(Y, A, 90, 2, 9); black = np.zeros(h.shape, bool)
        for g in self.grooves:
            c = H.chart([(p.y, p.z) for p in K.catmull([V((0, y, z)) for y, z in g], 10)]); d = poly_dist(Y, A, c); h -= 0.0034 * (1 - sst(0.0012, 0.0036, d)); h += 0.0009 * np.exp(-((d - 0.0065) / 0.0022) ** 2)
        rim, cut = np.zeros(h.shape), np.zeros(h.shape)
        for y0, y1, z in self.slots():
            c = H.chart([(y, z) for y in np.linspace(y0, y1, 8)]); d = poly_dist(Y, A, c); rim = np.maximum(rim, 1 - sst(0.0078, 0.0098, d)); cut = np.maximum(cut, 1 - sst(0.0040, 0.0060, d))
        h += 0.0014 * rim - 0.0085 * cut; black |= cut > 0.75
        # la cubierta: chapa central en relieve, con dos grupos de lamas y los bordes hundidos (tono sobre tono)
        S = A; top = N_[..., 2] > 0.3; d = round_rect(Y, S, -0.655, 0.0, 0.262, 0.052, 0.022); h += 0.0024 * (1 - sst(-0.0014, 0.0014, d)) * top; h -= 0.0011 * np.exp(-((d + 0.0065) / 0.0013) ** 2) * top
        for y in np.concatenate([np.linspace(-0.485, -0.425, 4), np.linspace(-0.665, -0.585, 5)]):
            d = round_rect(Y, S, y, 0.0, 0.0048, 0.034, 0.0045); h -= 0.0042 * (1 - sst(-0.0012, 0.0010, d)) * top; h += 0.0022 * np.exp(-((Y - y - 0.0085) / 0.0026) ** 2) * (S < 0.034) * top; black |= (d < -0.0016) & top
        ry = np.hypot(Y + 0.800, S); t = np.arctan2(S, Y + 0.800); gear = 0.034 + 0.0035 * np.clip(3 * np.cos(14 * t), -1, 1)          # una rueda dentada grabada
        spoke = 0.0035 - np.min([np.abs(np.sin(t - q)) * ry for q in (0, pi / 3, 2 * pi / 3)], 0); solid = np.maximum(np.minimum(gear - ry, ry - 0.0215), np.maximum(0.0100 - ry, np.minimum(spoke, 0.0230 - ry))); solid = np.minimum(solid, ry - 0.0040)
        h += 0.0018 * sst(-0.0007, 0.0007, solid) * top
        P = P + N_ * h[..., None]; mi = (black[:-1, :-1] & black[1:, 1:]).astype(int); out = lambda c: c * (1, 0, 1) - np.array([0, 0, 0.75])
        for s in (1, -1): k.grid('hi', 'hull', 'Saddle_Hull_HD', P * (s, 1, 1), ('lacquer', 'black'), out=out, midx=mi)
        Q = H.at(*np.meshgrid(fi[::6], np.linspace(jb, H.m - 1, 40), indexing='ij'))[0]
        for s in (1, -1): k.grid('hi', 'hull', 'Saddle_Hull_HD', Q * (s, 1, 1), 'lacquer', out=(0.05 * s, 0, -1))
        R = np.concatenate([H.P[-1], (H.P[-1] * (-1, 1, 1))[-2:0:-1]]); k.grid('hi', 'hull', 'Saddle_Hull_HD', np.stack([R, R + (0, 1e-4, 0)]), 'lacquer', closed=True, caps=(False, True))
        # remaches y tornillos junto a los surcos, salvo donde hay otra pieza encima
        busy = ((-0.717, 0.935, 0.092), (-0.888, 0.954, 0.060), (-1.24, 1.035, 0.055), (-1.21, 0.892, 0.056))
        for s in (1, -1):
            pn = []
            for g, off, step in ((self.grooves[0], 0.016, 0.040), (self.grooves[1], -0.016, 0.040), (self.grooves[2], 0.016, 0.040)):
                c, n = H.curve(g, s); t = unit(np.gradient(c, axis=0)); b = np.cross(n, t) * (1 if s > 0 else -1); L = cum(c)[-1]
                for d in np.arange(0.018, L - 0.01, step): i = int(np.interp(d, cum(c), np.arange(len(c)))); q = c[i] + b[i] * off; pn.append(H.side(q[1], q[2], s, 0.0002))
            c, n = H.curve(self.grooves[3], s)
            for d in np.arange(0.03, cum(c)[-1] - 0.02, 0.055): i = int(np.interp(d, cum(c), np.arange(len(c)))); pn.append(H.side(c[i][1], c[i][2] - 0.016, s, 0.0002))
            pn = [(p, m) for p, m in pn if not any(abs(p.y - y) < r and abs(p.z - z) < r for y, z, r in busy) and not (-0.535 < p.y < -0.31 and 0.71 < p.z < 0.91)]; k.rivets('hull', 'Hull_Rivets', pn, 0.0042, 'steel')
            pn = [H.deck(x * s, y, 0.0026) for x, y in ((0.041, -0.895), (0.041, -0.415), (0.041, -0.72), (0.041, -0.54))] + [H.deck(0.108 * s, y, 0.0002) for y in (-0.80, -0.66, -0.44)]; k.rivets('hull', 'Deck_Screws', pn, 0.0040, 'steel', 'screw', spin=1.1)
        C.info('casco')

    def trims(self):
        """Filos de latón: uno de una pieza alrededor de la base del casco (por la punta), el de la chapa de los faros y el del salpicadero."""
        H, k, B = self.H, self.kit, self.B; pts, ups = [], []
        for y in np.linspace(-1.556, 0.062, 170):
            fi, R = H.row(y); w = R[:, 0].max(); z = B.floor(0.9 * w, y) + 0.012; p, n = H.side(y, max(z, R[-1, 2] + 0.006), 1, 0.0008); pts.append(p); ups.append(n)
        P, U = gs(arr(pts), 4), unit(gs(arr(ups), 4)); P[0] = (0.012, P[0][1] - 0.004, P[0][2])
        P, U = np.concatenate([P[::-1], P * (-1, 1, 1)]), np.concatenate([U[::-1], U * (-1, 1, 1)]); P = gs(P, 1.5)
        k.tube('trims', 'Hull_Skirt', P, HR(0.018, 0.0065), 'gold', (170, 7), (900, 16), ups=U, ends=0.011, maxlen=0.8); self.skirt = P
        for s in (1, -1):
            j = self.skirt[self.skirt[:, 0] > 0.02]; z = lambda y: float(np.interp(y, *(lambda o: (j[o, 1], j[o, 2]))(np.argsort(j[:, 1])))); c, n = H.curve(self.front_trim[:-2] + ((-1.235, z(-1.235) + 0.013), (-1.300, z(-1.300) + 0.003), (-1.350, z(-1.350) + 0.001)), s, 0.0006, 160, smooth=4); g = 'trim_%+d' % s
            k.tube(g, 'Hull_Trim', c, HR(0.0115, 0.0055), 'gold', (44, 6), (320, 16), ups=n, ends=0.008)
            t = unit(np.gradient(c, axis=0)); b = np.cross(n, t) * s; pn = []
            for d in np.arange(0.03, cum(c)[-1] - 0.02, 0.038): i = int(np.interp(d, cum(c), np.arange(len(c)))); q = c[i] - b[i] * 0.0155; pn.append(H.side(q[1], q[2], s, 0.0002))
            k.rivets('hull', 'Hull_Rivets', [(p, m) for p, m in pn if not (-1.23 < p.y < -1.02 and 0.84 < p.z < 0.945)], 0.0038, 'gold')
        x0, y0, y1, r = 0.121, -0.972, -0.328, 0.030; loop = []                              # salpicadero: rectángulo de esquinas redondas
        for cx, cy, a0 in ((x0 - r, y1 - r, 0), (-x0 + r, y1 - r, 90), (-x0 + r, y0 + r, 180), (x0 - r, y0 + r, 270)): loop += [(cx + r * cos(rad(a0 + a)), cy + r * sin(rad(a0 + a))) for a in np.linspace(0, 90, 10)]
        loop = resamp(np.array([(x, y, 0) for x, y in loop + loop[:1]]), 361)[:-1]; q = [H.deck(p[0], p[1], 0.0006) for p in loop]; P, U = gs_loop(arr([a for a, _ in q]), 2.0), unit(gs_loop(arr([b for _, b in q]), 2.0))
        k.tube('deck', 'Deck_Trim', P, HR(0.0095, 0.0048), 'gold', (110, 6), (700, 14), ups=U, loop=True, boost=1.3)

    def cowl(self):
        """Las cuatro placas solapadas del capó: borde de atrás levantado y en punta en la cresta, filo dorado, remaches y alguna abolladura."""
        B, k = self.B, self.kit; ends = (-1.424, -1.18, -1.07, -0.942, -0.826); inv = lambda e: float(np.interp(e, (-1.424, -0.826), (-1.424, CEND))); soft = lambda t, y: float(np.mean([at(t, y + d) for d in np.linspace(-0.03, 0.03, 9)]))
        k_ = lambda e: float(np.mean([np.interp(e + d, (-1.424, -1.38, -1.28, -1.15, -0.826), (0.10, 0.40, 0.78, 0.96, 1)) for d in np.linspace(-0.02, 0.02, 7)])); nt, nx = 61, 61
        for i in range(4):
            a, b = inv(ends[i]), inv(ends[i + 1]) + (0.012 if i < 3 else 0); A = np.zeros((nt, nx, 3))
            for r, t in enumerate(np.linspace(0, 1, nt)):
                y = a + (b - a) * t; e = BO.warp(y, SHIFT); kk = k_(e) * (1 + 0.07 * t); zr, ze = soft(BO.CREST, e) + 0.022 * t - 0.004, soft(BO.EDGE, e) - 0.006
                o = smooth_poly(((0, zr), (0.07 * kk, zr - 0.07 * (zr - ze)), (0.137 * kk, zr - 0.40 * (zr - ze)), (0.185 * kk, zr - 0.76 * (zr - ze)), (0.208 * kk, ze)), nx); sp = (0.036 - 0.004 * i) * t ** 1.4
                for j, (x, z) in enumerate(o): q = max(0.0, 1 - x / (0.075 * kk + 0.02)) ** 1.6; w = B.place(V((x, y, z + sp * q - (0.030 * max(0.0, 1 - t / 0.34) ** 2 if i == 0 else 0)))); A[r, j] = (w.x, w.y + 0.03 * t ** 2 * q, w.z)
            A = gs(gs(A, 2.2, 0), 1.5, 1); A[:, 0, 0] = 0; n = unit(np.cross(np.gradient(A, axis=0), np.gradient(A, axis=1))); n *= np.sign(n[..., 2].mean()); n[:, 0, 0] = 0; n = unit(n); g = 'cowl%d' % (i + 1)
            full = lambda Q: np.concatenate([(Q * (-1, 1, 1))[:, :0:-1], Q], 1); O, NN = full(A), unit(full(n)); W = O.shape[1]; th = 0.0062
            r, c = np.linspace(0, nt - 1, 8).round().astype(int), np.linspace(0, W - 1, 25).round().astype(int); r2 = np.linspace(nt - 1, nt * 0.45, 4).astype(int); lo = np.concatenate([O[np.ix_(r, c)], (O - NN * th)[np.ix_(r2, c)]])
            k.grid('lo', g, 'Cowl_Plate_%d' % (i + 1), lo, 'gunmetal', out=lambda c: np.concatenate([np.full((7, *c.shape[1:]), (0, 0, 1.0)), np.zeros((len(c) - 7, *c.shape[1:]))]), cut_u=(7, 8), boost=1.35)
            fu, fv = np.linspace(0, nt - 1, 150), np.linspace(0, W - 1, 620); iu, iv = np.floor(fu).astype(int).clip(0, nt - 2), np.floor(fv).astype(int).clip(0, W - 2); a1, b1 = (fu - iu)[:, None, None], (fv - iv)[None, :, None]
            bl = lambda Q: (Q[np.ix_(iu, iv)] * (1 - b1) + Q[np.ix_(iu, iv + 1)] * b1) * (1 - a1) + (Q[np.ix_(iu + 1, iv)] * (1 - b1) + Q[np.ix_(iu + 1, iv + 1)] * b1) * a1; hiP, hiN = bl(O), unit(bl(NN))
            arcv, arcu = cum(hiP[75]), cum(hiP[:, 310]); U_, V_ = np.meshgrid(arcu, arcv, indexing='ij')
            edge = np.minimum(np.minimum(V_, arcv[-1] - V_), arcu[-1] - U_); hh = 0.0011 * fbm(U_ + i, V_, 16, 3, 20 + i) + 0.0003 * fbm(U_, V_, 60, 2, 31 + i); hh -= 0.0013 * np.exp(-((edge - 0.0165) / 0.0016) ** 2); hh += 0.0010 * (1 - sst(0.008, 0.015, edge)); hh += 0.0016 * np.exp(-((V_ - arcv[-1] / 2) / 0.004) ** 2)
            hiO = hiP + hiN * hh[..., None]; inn = hiP - hiN * th; nm = 'Cowl_%s_%d_HD'; k.grid('hi', g, nm % ('Plate', i + 1), hiO, 'gunmetal', out=(0, 0, 1)); k.grid('hi', g, nm % ('Inner', i + 1), inn[60:], 'gunmetal', out=(0, 0, -1)); k.grid('hi', g, nm % ('Rim', i + 1), np.stack([hiO[-1], inn[-1]]), 'gunmetal', out=(0, 1, 0.2))
            rim, ru = resamp(O[-1] + NN[-1] * 0.0005 + (0, 0.0015, 0), 301, NN[-1]); k.tube(g, 'Cowl_Trim_%d' % (i + 1), rim, 0.0068, 'gold', (45, 7), (300, 18), ups=unit(ru), ends=0.007, boost=1.2)
            pn = []; L = arcv[-1]; col = lambda v: int(np.interp(v, arcv, np.arange(620)))
            for q in np.linspace(0.07, 0.93, 18): v, u = col(q * L), int(np.interp(arcu[-1] - 0.0245, arcu, np.arange(150))); pn.append((V(hiO[u, v]), V(hiN[u, v])))
            for u in (20, 70, 120):
                for v in (col(0.0085), col(L - 0.0085)): pn.append((V(hiO[u, v]), V(hiN[u, v])))
            k.rivets(g, 'Cowl_Rivets', pn, 0.0046, 'gold')
        C.info('capó')

    def beak(self):
        """El pico: placa de pavón, quilla y filos dorados que se juntan en la punta."""
        k = self.kit; A = self.beakP; O = np.concatenate([(A * (-1, 1, 1))[:, :0:-1], A], 1); n = unit(np.cross(np.gradient(O, axis=0), np.gradient(O, axis=1))); n *= np.sign(n[..., 2].mean()); nt, W = O.shape[:2]; m = W // 2
        wall = lambda Q, N_: np.concatenate([(Q[:, :1] - N_[:, :1] * 0.011), Q, (Q[:, -1:] - N_[:, -1:] * 0.011)], 1)
        r, c = np.linspace(0, nt - 1, 12).round().astype(int), np.linspace(0, W - 1, 13).round().astype(int); k.grid('lo', 'beak', 'Beak_Plate', wall(O[np.ix_(r, c)], n[np.ix_(r, c)]), 'gunmetal', out=(0, -0.3, 1))
        fu, fv = np.linspace(0, nt - 1, 260), np.linspace(0, W - 1, 300)
        def bl(Q): q = np.stack([np.stack([np.interp(fu, np.arange(nt), Q[:, j, d]) for j in range(W)], 1) for d in range(3)], -1); return np.stack([np.stack([np.interp(fv, np.arange(W), row) for row in q[..., d]]) for d in range(3)], -1)
        P, N_ = bl(O), unit(bl(n)); h = 0.0007 * fbm(P[..., 1], P[..., 0], 25, 4, 3) + 0.0002 * fbm(P[..., 1], P[..., 0], 90, 2, 4); P = P + N_ * h[..., None]; k.grid('hi', 'beak', 'Beak_Plate_HD', wall(P, N_), 'gunmetal', out=(0, -0.3, 1))
        k.tube('beak', 'Beak_Keel', O[:, m] + n[:, m] * 0.0005, HR(0.016, 0.0085), 'gold', (16, 7), (160, 18), ups=n[:, m], scale=lambda t: min(1, 0.55 + 4 * t))
        for j in (W - 1, 0): k.tube('beak', 'Beak_Trim', O[:, j] + n[:, j] * 0.001, 0.0062, 'gold', (18, 7), (160, 16), ups=n[:, j], scale=lambda t: min(1, 0.6 + 3 * t))
        for j in (W - 1, 0): k.turn('beak', 'Beak_Stud', Kit.frame(V(O[-1, j] + n[-1, j] * 0.001), V(O[-1, j] - O[-6, j])), [(0, -0.009), (0.0062, -0.0068), (0.0088, -0.002), (0.0088, 0.002), (0.0062, 0.0068), (0, 0.009)], 'gold', (12, 48), 0.0015)
        tip = V(O[0, m]) + V((0, -0.004, -0.004)); d = V(O[0, m] - O[12, m]).normalized(); k.turn('beak', 'Beak_Tip', Kit.frame(tip - d * 0.012, d), [(0, 0), (0.0125, 0), (0.0130, 0.007), (0.0100, 0.014), (0.0052, 0.020), (0, 0.023)], 'gold', (12, 40))
        pn = [(V(O[i, j] + n[i, j] * 0.0004), V(n[i, j])) for i in (12, 24, 36, 48) for j in (int(m + m * (0.30 + 0.28 * i / 60)), int(m - m * (0.30 + 0.28 * i / 60)))]; k.rivets('beak', 'Beak_Rivets', pn, 0.0040, 'gold')

    def lamps(self):
        """Los cuatro faros: carcasa de bala recta (en la v1 se doblaban), collarín, aro con tornillos, visera y lente con anillos."""
        H, k = self.H, self.kit
        for nm, y0, z, x, r, L in (('A', -1.240, 1.033, 0.230, 0.046, 0.150), ('B', -1.205, 0.893, 0.2515, 0.049, 0.178)):
            for s in (1, -1):
                g = 'lamp%s%+d' % (nm, s); ax = V((0.07 * s, -1, 0.015)).normalized(); c = V((x * s, y0, z)); sd = ax.cross(V((0, 0, 1))).normalized(); up = sd.cross(ax).normalized(); Mx = Kit.frame(c, ax, sd)
                body = [(0, -L), (0.30 * r, -L), (0.36 * r, -L + 0.004)] + [(r * (1 - 0.60 * u ** 1.75), -L * (0.10 + 0.86 * u)) for u in np.linspace(0.94, 0, 8)] + [(r, -0.004), (0.9 * r, 0.0)]; k.turn(g, 'Lamp_Housing', Mx, body, 'lacquer', (20, 80), 0.002)
                u0 = 0.42; rr = r * (1 - 0.60 * u0 ** 1.75); zc = -L * (0.10 + 0.86 * u0); k.turn(g, 'Lamp_Collar', Mx, [(rr * 0.96, zc - 0.009), (rr * 1.03, zc - 0.008), (rr * 1.10, zc - 0.004), (rr * 1.12, zc + 0.004), (rr * 1.06, zc + 0.008)], 'gold', (20, 72))
                k.turn(g, 'Lamp_Bezel', Mx, [(0.99 * r, -0.016), (1.07 * r, -0.014), (1.10 * r, -0.009), (1.10 * r, 0.001), (1.05 * r, 0.007), (0.93 * r, 0.0075), (0.87 * r, 0.004), (0.86 * r, -0.004)], 'gold', (22, 96))
                k.rivets(g, 'Lamp_Screws', [(c + (sd * cos(a) + up * sin(a)) * 0.985 * r + ax * 0.0072, ax) for a in np.arange(6) * pi / 3 + 0.26], 0.0028, 'steel', 'screw', spin=0.9)
                f = lambda q: 0.004 + 0.015 * np.sqrt(max(0.0, 1 - (q / 0.9) ** 2)); lo = [(q * r, f(q)) for q in (0.875, 0.70, 0.45, 0.22, 0)]; hi = [(q * r, f(q) + 0.0009 * cos(q * 46)) for q in np.linspace(0.875, 0, 46)]
                k.lathe('lo', g, 'Lamp_Lens', Mx, lo, 20, 'lamp'); o = k.lathe('hi', g, 'Lamp_Lens_HD', Mx, hi, 72, 'lamp'); q = arr([v.co for v in o.data.vertices]) - np.array(c); ra = np.linalg.norm(q - np.outer(q @ np.array(ax), np.array(ax)), axis=1) / r; heat(o, np.clip(1.15 - 1.15 * ra ** 1.3 + 0.10 * np.cos(ra * 46), 0, 1))
                def hood(nu, nv):
                    P = []
                    for a in np.linspace(rad(12), rad(168), nu):
                        fr = 0.030 * (0.45 + 0.55 * sin(a) ** 2); row = []
                        for rr, zs in ((1.17 * r, np.linspace(-0.052, fr, nv)), (1.17 * r - 0.0032, np.linspace(fr, -0.052, nv))): row += [tuple(c + (sd * cos(a) + up * sin(a)) * rr + ax * z) for z in zs]
                        P.append(row)
                    return np.array(P)
                k.grid('lo', g, 'Lamp_Hood', hood(11, 3), 'gunmetal', closed=True, caps=(True, True), cut_v=(3,)); k.grid('hi', g, 'Lamp_Hood_HD', hood(90, 30), 'gunmetal', closed=True, caps=(True, True))
                q = [c + (sd * cos(a) + up * sin(a)) * 1.155 * r + ax * (0.030 * (0.45 + 0.55 * sin(a) ** 2)) for a in np.linspace(rad(12), rad(168), 60)]; k.tube(g, 'Lamp_Hood_Lip', q, 0.0026, 'gold', (14, 5), (120, 12), up0=ax)
                e = c - ax * L; p1, n1 = H.side(e.y + (0.058 if nm == 'B' else 0.040), e.z - (0.016 if nm == 'B' else 0.004), s)                                            # tubo de cobre de la cola al casco, con su brida
                k.tube(g, 'Lamp_Pipe', K.catmull([e + ax * 0.01, e - ax * 0.014, p1 + n1 * 0.022 + V((0, -0.010, 0)), p1 + n1 * 0.004, p1 - n1 * 0.01], 10), 0.0115, 'copper', (12, 9), (90, 28), up0=up); self.flange(g, 'Pipe_Flange', p1, n1, 0.0205, 0.0115, 4, 0.0020)
        C.info('faros')

    def flange(self, g, name, p, n, r, pipe, bolts, br, seg=(14, 60), phase=0.5):
        """Brida torneada donde un tubo entra en el casco, con sus tornillos."""
        k = self.kit; m = (r + pipe + 0.0035) / 2; k.turn(g, name, Kit.frame(p, n), [(r, -0.004), (r, 0.003), (r - 0.0025, 0.0045), (pipe + 0.0035, 0.0045), (pipe + 0.0033, 0.010), (pipe, 0.0105)], 'gold', seg)
        k.rivets(g, name + '_Bolts', [(p + Kit.frame(V(), n) @ V((m * cos(a), m * sin(a), 0.0040)), n) for a in np.arange(bolts) * 2 * pi / bolts + phase], br, 'steel')

    def pipes(self):
        """Los dos tubos de cobre de cada costado, con codo y brida en los dos extremos (en la v1 acababan cortados), y las mangueras corrugadas."""
        H, k = self.H, self.kit
        for s in (1, -1):
            for i, (ya, yb, za, zb) in enumerate(((-0.985, -0.800, 0.868, 0.858), (-1.005, -0.700, 0.812, 0.790))):
                g = 'pipe%d%+d' % (i, s); (a, na), (b, nb) = H.side(ya, za, s), H.side(yb, zb, s); o = 0.026; mid, nm = H.side((ya + yb) / 2, (za + zb) / 2, s); dy = V((0, 0.022, 0))
                k.tube(g, 'Copper_Pipe', resamp(arr(K.catmull([a - na * 0.006, a + na * 0.012, a + na * o + dy, mid + nm * o, b + nb * o - dy, b + nb * 0.012, b - nb * 0.006], 14)), 140), 0.0120, 'copper', (30, 9), (220, 28), up0=(0, 0, 1))
                for p, n in ((a, na), (b, nb)): self.flange(g, 'Pipe_Flange', p, n, 0.0215, 0.0120, 4, 0.0020)
                q = mid + nm * o; d = (b - a).normalized(); k.turn(g, 'Pipe_Clamp', Kit.frame(q - d * 0.006, d), [(0.0122, -0.001), (0.0150, 0), (0.0150, 0.012), (0.0122, 0.013)], 'iron', (12, 48)); k.box(g, 'Pipe_Clamp_Foot', Kit.frame(mid + nm * 0.008, nm, d), (0.012, 0.018, 0.018), 'iron')
            for i, (y0, z0, y1, z1, x1, ym, zm) in enumerate(((-0.628, 0.858, -0.318, 0.671, 0.2385, -0.485, 0.752), (-0.668, 0.812, -0.318, 0.636, 0.2385, -0.500, 0.690))):
                g = 'hose%d%+d' % (i, s); p, n = H.side(y0, z0, s); mid, nm = H.side(ym, zm, s, 0.030); end = V((x1 * s, y1, z1)); fl = (mid - p - n * 0.030).normalized(); fl = (fl + n * 0.10).normalized(); E = p + n * 0.027 + fl * 0.024; k.tube(g, 'Hose_Elbow', K.catmull([p - n * 0.004, p + n * 0.010, p + n * 0.023 + fl * 0.007, E + fl * 0.002], 10), 0.0180, 'gold', (7, 12), (70, 40), up0=fl); pts = resamp(arr(K.catmull([E, E + fl * 0.032, mid, end + V((0.002 * s, -0.045, 0.014)), end + V((0, 0.012, -0.002))], 16)), 200); nr = int(cum(pts)[-1] / 0.0085)
                k.tube(g, 'Hose', pts, 0.0190, 'rubber', (34, 10), (nr * 12, 32), mod=lambda t, a: 1 + 0.075 * np.sign(np.cos(2 * pi * nr * t)) * np.abs(np.cos(2 * pi * nr * t)) ** 0.45 + 0 * a, up0=(0, 0, 1), caps=(False, False))
                for q, d in ((V(pts[0]), V(pts[6] - pts[0]).normalized()), (V(pts[-1]), V(pts[-7] - pts[-1]).normalized())):
                    k.turn(g, 'Hose_Nut', Kit.frame(q + d * 0.004, d), [(0.0215, 0), (0.0268, 0.001), (0.0268, 0.014), (0.0215, 0.0155)], 'gold', (6, 6), 0.0016); k.turn(g, 'Hose_Ferrule', Kit.frame(q + d * 0.0185, d), [(0.0195, 0), (0.0232, 0.001), (0.0232, 0.006), (0.0222, 0.008), (0.0232, 0.010), (0.0232, 0.017), (0.0200, 0.019)], 'gold', (14, 64), 0.001)
                k.turn(g, 'Hose_Flange', Kit.frame(p, n), [(0.031, -0.005), (0.031, 0.0035), (0.0285, 0.005), (0.018, 0.005)], 'gold', (18, 72)); k.rivets(g, 'Hose_Flange_Bolts', [(p + Kit.frame(V(), n) @ V((0.0272 * cos(a), 0.0272 * sin(a), 0.0046)), n) for a in np.arange(6) * pi / 3], 0.0024, 'steel', 'bolt')
        C.info('tubos y mangueras')

    def tanks(self):
        """El cilindro de cobre y el pequeño de latón de cada lado: fondos abombados, abrazaderas con su tornillo, válvula y tubo de salida."""
        H, k = self.H, self.kit
        for s in (1, -1):
            g = 'tank%+d' % s; a, b = V((0.2385 * s, -0.309, 0.6560)), V((0.2385 * s, -0.016, 0.6215)); d = (b - a).normalized(); L = (b - a).length; Mx = Kit.frame(a, d, V((0, 0, 1))); R = 0.050
            k.turn(g, 'Tank_Copper', Mx, [(0, 0), (0.55 * R, 0.001), (0.80 * R, 0.006), (0.95 * R, 0.015), (R, 0.027), (R, L - 0.027), (0.95 * R, L - 0.015), (0.80 * R, L - 0.006), (0.55 * R, L - 0.001), (0, L)], 'copper', (24, 96), 0.004)
            for u in (0.030, 0.095, L - 0.095, L - 0.030):
                wide = u in (0.095, L - 0.095); w = 0.0085 if wide else 0.005; k.turn(g, 'Tank_Band', Mx, [(R * 0.98, u - w - 0.0005), (R + 0.0034, u - w), (R + 0.0034, u + w), (R * 0.98, u + w + 0.0005)], 'gold', (24, 96))
                if wide:
                    o = V((0.72 * s, 0, 0.69)).normalized(); o = (o - d * o.dot(d)).normalized(); q = a + d * u + o * (R + 0.008); side = d.cross(o).normalized()
                    for e in (1, -1): k.box(g, 'Tank_Lug', Kit.frame(q + side * 0.007 * e, o, d), (0.015, 0.0045, 0.014), 'gold', bev=0.001)
                    k.turn(g, 'Tank_Bolt', Kit.frame(q - side * 0.016 + o * 0.001, side), [(0, 0), (0.0052, 0), (0.0052, 0.005), (0.0028, 0.005), (0.0028, 0.027), (0.0052, 0.027), (0.0052, 0.032), (0, 0.032)], 'steel', (6, 6), 0.0006)
            k.turn(g, 'Tank_Valve', Kit.frame(b - d * 0.002, d), [(0.020, 0), (0.020, 0.005), (0.013, 0.007), (0.0115, 0.016), (0.0150, 0.017), (0.0150, 0.024), (0.0085, 0.026), (0, 0.026)], 'gold', (14, 60))
            p1, n1 = H.side(0.052, 0.612, s); k.tube(g, 'Tank_Outlet', resamp(arr(K.catmull([b + d * 0.018, b + d * 0.040, p1 + n1 * 0.032 + V((0, -0.004, 0)), p1 + n1 * 0.010, p1 - n1 * 0.008], 12)), 90), 0.0078, 'copper', (12, 8), (90, 24), up0=(0, 0, 1)); self.flange(g, 'Tank_Outlet_Flange', p1, n1, 0.0165, 0.0078, 4, 0.0016, (12, 48))
            for u in (0.10, 0.20): q = a + d * u; h = H.side(q.y, q.z - 0.004, s)[0]; k.box(g, 'Tank_Bracket', Kit.frame((q + h) / 2, (h - q).normalized(), d), (0.014, 0.026, max(0.02, (h - q).length - 0.01)), 'iron')
            g = 'tanklet%+d' % s; a, _ = H.side(-0.248, 0.740, s, 0.010); b, _ = H.side(-0.094, 0.732, s, 0.010); d = (b - a).normalized(); L = (b - a).length; Mx = Kit.frame(a, d, V((0, 0, 1))); R = 0.0255
            k.turn(g, 'Tank_Small', Mx, [(0, 0), (0.6 * R, 0.0015), (0.9 * R, 0.008), (R, 0.018), (R, L - 0.018), (0.9 * R, L - 0.008), (0.6 * R, L - 0.0015), (0, L)], 'gold', (18, 80), 0.003)
            for u in (0.036, L - 0.036): k.turn(g, 'Tank_Small_Band', Mx, [(R * 0.98, u - 0.006), (R + 0.0026, u - 0.0055), (R + 0.0026, u + 0.0055), (R * 0.98, u + 0.006)], 'iron', (18, 72))
            for q, e in ((a, -d), (b, d)): k.turn(g, 'Tank_Nipple', Kit.frame(q - e * 0.001, e), [(0.0095, 0), (0.0095, 0.006), (0.0058, 0.007), (0.0058, 0.014), (0, 0.014)], 'steel', (6, 6), 0.0008)
        C.info('cilindros')

    def hub(self):
        """La rueda dentada del costado, con su buje, y la biela que sube hasta el puño, con una rótula en cada extremo."""
        H, k = self.H, self.kit
        for s in (1, -1):
            g = 'hub%+d' % s; p, n = H.side(-0.717, 0.935, s); M_ = Kit.frame(p, n, V((0, 0, 1)))
            k.turn(g, 'Hub_Disc', M_, [(0.079, -0.012), (0.079, 0.006), (0.071, 0.012), (0.058, 0.0125), (0.055, 0.009), (0.046, 0.009), (0.043, 0.014), (0.027, 0.015), (0, 0.015)], 'lacquer', (32, 128), 0.0015)
            pts = []
            for i in range(30):
                for f, r in ((-0.5, 0.0765), (-0.24, 0.0765), (-0.14, 0.0845), (0.14, 0.0845), (0.24, 0.0765)): a = 2 * pi * (i + f) / 30; pts.append((r * cos(a), r * sin(a)))
            k.prism(g, 'Hub_Gear', M_, pts, -0.004, 0.0065, 'steel', bev=0.0008, lo_bev=False)
            for r, w, h in ((0.0765, 0.0085, 0.0118), (0.0485, 0.0070, 0.0135), (0.0265, 0.0065, 0.0185)): k.turn(g, 'Hub_Ring', M_, [(r + w / 2, h - 0.006), (r + w / 2, h - 0.001), (r + w / 4, h + 0.0022), (r - w / 4, h + 0.0022), (r - w / 2, h - 0.001), (r - w / 2, h - 0.006)], 'gold', (32, 128), 0.001)
            k.rivets(g, 'Hub_Bolts', [(M_ @ V((0.0635 * cos(a), 0.0635 * sin(a), 0.0122)), n) for a in np.arange(8) * pi / 4 + pi / 8], 0.0036, 'gold', 'bolt'); k.rivets(g, 'Hub_Rivets', [(M_ @ V((0.0375 * cos(a), 0.0375 * sin(a), 0.0146)), n) for a in np.arange(12) * pi / 6], 0.0020, 'gold')
            k.turn(g, 'Hub_Boss', M_, [(0.021, 0.010), (0.021, 0.019), (0.0175, 0.024), (0.0165, 0.036), (0.0130, 0.039), (0.0095, 0.039), (0.0090, 0.044), (0, 0.0445)], 'gold', (18, 72), 0.0015)
            g = 'rod%+d' % s; c0 = M_ @ V((0, 0, 0.030)); top, nt = H.deck(0.163 * s, -0.905); e = top + nt * 0.017; pts = resamp(arr(K.catmull([c0, c0 + V((0.012 * s, -0.016, 0.050)), V((0.232 * s, -0.765, 1.048)), V((0.196 * s, -0.850, 1.112)), e], 14)), 140)
            k.tube(g, 'Hub_Rod', pts, 0.0105, 'gold', (24, 10), (200, 32), up0=(s, 0, 0), scale=lambda t: 1.25 - 0.25 * min(1, 10 * min(t, 1 - t)), boost=1.2)
            for q, r in ((c0, 0.0195), (e, 0.0165)): k.turn(g, 'Rod_Knuckle', Kit.frame(q, n if r > 0.019 else nt), [(0, -0.9 * r), (0.45 * r, -0.86 * r), (0.8 * r, -0.6 * r), (r, -0.2 * r), (r, 0.2 * r), (0.8 * r, 0.6 * r), (0.45 * r, 0.86 * r), (0, 0.9 * r)], 'gold', (14, 56), 0.002)
            for t in (0.16, 0.84): i = int(t * 139); d = V(pts[i + 2] - pts[i]).normalized(); k.turn(g, 'Rod_Collar', Kit.frame(V(pts[i]) - d * 0.006, d), [(0.0108, 0), (0.0142, 0.001), (0.0142, 0.011), (0.0108, 0.012)], 'steel', (12, 56))
            k.turn(g, 'Rod_Socket', Kit.frame(top, nt), [(0.026, -0.006), (0.026, 0.003), (0.0225, 0.005), (0.0165, 0.005), (0.0150, 0.012)], 'iron', (16, 64)); k.rivets(g, 'Rod_Socket_Bolts', [(top + Kit.frame(V(), nt) @ V((0.0218 * cos(a), 0.0218 * sin(a), 0.0046)), nt) for a in np.arange(5) * 2 * pi / 5], 0.0020, 'gold')
        C.info('ruedas y bielas')

    def furnace(self):
        """La ventana del horno de cada lado: marco de latón de esquinas redondas, caja negra y cinco resistencias al rojo tras dos barras de hierro."""
        H, k = self.H, self.kit; cy, cz, hy, hz, r = -0.4225, 0.8115, 0.094, 0.079, 0.020; fr = [(-0.0085, -0.004), (0.0085, -0.004), (0.0085, 0.009), (0.0055, 0.0135), (-0.0035, 0.0135), (-0.0085, 0.0095)]; coils = 17
        for s in (1, -1):
            g = 'furnace%+d' % s; loop = []
            for a, b, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)): loop += [(cy + a * (hy - r) + r * cos(rad(a0 + t)), cz + b * (hz - r) + r * sin(rad(a0 + t))) for t in np.linspace(0, 90, 10)]
            loop = resamp(np.array([(0, *q) for q in loop + loop[:1]]), 241)[:-1]; q = [H.side(p[1], p[2], s, 0.0) for p in loop]; P, U = gs_loop(arr([a for a, _ in q]), 2), unit(gs_loop(arr([b for _, b in q]), 2))
            k.tube(g, 'Furnace_Frame', P, lambda m: fr if m <= 8 else fillet(fr, 0.0018, 4), 'gold', (56, 6), (500, 20), ups=U, loop=True)
            F = lambda nu, nv: arr([H.side(y, z, s, 0.0012)[0] for y in np.linspace(cy - hy + 0.006, cy + hy - 0.006, nu) for z in np.linspace(cz - hz + 0.006, cz + hz - 0.006, nv)]).reshape(nu, nv, 3); k.surface(g, 'Furnace_Back', F, 'black', (5, 4), (40, 34), out=(s, 0, 0))
            for y in np.linspace(cy - hy + 0.032, cy + hy - 0.032, 5):
                pts = arr([H.side(y, z, s, 0.0085)[0] for z in np.linspace(cz - hz + 0.016, cz + hz - 0.016, 14)]); o = k.tube(g, 'Furnace_Bar', pts, 0.0088, 'ember', (5, 8), (coils * 14, 24), mod=lambda t, a: 1 + 0.10 * np.cos(2 * pi * (coils * t - a)), up0=(s, 0, 0))
                v = arr([x.co for x in o.data.vertices]); t = (v[:, 2] - v[:, 2].min()) / np.ptp(v[:, 2]); core = np.linalg.norm(v - np.stack([np.interp(v[:, 2], pts[:, 2], pts[:, d]) for d in range(3)], 1), axis=1); core = np.clip((core - 0.0079) / 0.0018, 0, 1)
                heat(o, np.clip((0.35 + 0.65 * np.sin(pi * np.clip(t, 0, 1)) ** 0.7) * (0.45 + 0.55 * core), 0, 1))
                for e, f in ((0, 1), (-1, -2)): k.turn(g, 'Furnace_Socket', Kit.frame(pts[e], V(pts[f] - pts[e])), [(0, -0.008), (0.0118, -0.008), (0.0118, 0.006), (0.0090, 0.007)], 'iron', (10, 40))
            for z in (cz - 0.027, cz + 0.027): k.tube(g, 'Furnace_Guard', [H.side(y, z, s, 0.0215)[0] for y in np.linspace(cy - hy + 0.004, cy + hy - 0.004, 12)], 0.0030, 'iron', (5, 6), (60, 18))
            k.rivets(g, 'Furnace_Bolts', [(V(P[i] + U[i] * 0.0135), V(U[i])) for i in range(6, 240, 24)], 0.0026, 'steel')
        C.info('horno')

    def medallion(self):
        H, k = self.H, self.kit
        for s in (1, -1):
            g = 'medal%+d' % s; p, n = H.side(0.066, 0.700, s); M_ = Kit.frame(p, n, V((0, 0, 1))); k.turn(g, 'Seat_Medallion', M_, [(0.0345, -0.008), (0.0345, 0.004), (0.0310, 0.008), (0.0215, 0.0085), (0.0190, 0.0065), (0.0150, 0.0065), (0.0135, 0.012), (0.0095, 0.0155), (0, 0.0165)], 'gold', (24, 96), 0.0012)
            k.rivets(g, 'Seat_Medallion_Rivets', [(M_ @ V((0.0262 * cos(a), 0.0262 * sin(a), 0.0082)), n) for a in np.arange(8) * pi / 4], 0.0024, 'steel', 'screw', spin=0.7)

    # ------------------------------------------------------------------ puesto de mando
    def cockpit(self):
        """Los dos medidores (aro moleteado, tornillos y peana; el cuenco y el fluido los pone Unity), los volantes, los pistones y sus tubos."""
        H, k = self.H, self.kit; eye = V((0, -0.475, 1.568)); gauge_at = {}
        for i in (2, 3, 6, 7):
            px, py, r = BO.GAUGES[i]; y0, x = BO.ty(px), BO.tx(py); y = float(np.interp(y0, (-0.826, -0.50, -0.312), (-0.826 - SHIFT, -0.50 - SHIFT, -0.312))); x = (abs(BO.tx(BO.GAUGES[2][1])) + abs(BO.tx(BO.GAUGES[3][1]))) / 2 * np.sign(x); s = 1 if x > 0 else -1; b, bn = H.deck(x, y); c = V(b)
            if i in (2, 3):
                g = 'gauge%+d' % s; n = (V((x * 0.3, 0, 0)) + (eye - c).normalized() * 0.6 + V((0, 0, 0.4))).normalized(); c = c + n * (0.022 + r * 0.55); Mx = Kit.frame(c, n, V((1, 0, 0))); ri, deep = r * 0.88, r * 0.80
                k.turn(g, 'Gauge_Case', Mx, [(0, -deep - 0.018), (0.50 * r, -deep - 0.017), (0.62 * r, -deep - 0.010), (0.80 * r, -deep - 0.005), (0.96 * r, -deep + 0.004), (1.0 * r, -0.014), (1.09 * r, -0.012), (1.11 * r, -0.008), (1.11 * r, 0.0005), (1.06 * r, 0.0050), (0.97 * r, 0.0062), (0.91 * r, 0.0040), (ri, -0.001), (ri, -0.012)], 'gold', (36, 144), 0.0010, boost=2.0)
                bowl = deep - 0.014; q = lambda m: [(ri * 1.004 * sin(a), -0.010 - bowl * cos(a)) for a in np.linspace(pi / 2, 0, m)]; k.lathe('lo', g, 'Gauge_Bowl', Mx, q(7), 24, 'lacquer', boost=1.4); k.lathe('hi', g, 'Gauge_Bowl_HD', Mx, q(40), 120, 'lacquer')
                k.inst(g, 'Gauge_Knurl', 'stitch', [Kit.frame(Mx @ V((1.108 * r * cos(a), 1.108 * r * sin(a), -0.0038)), Mx.to_3x3() @ V((cos(a), sin(a), 0)), n, (0.0040, 0.0011, 0.0013)) for a in np.arange(72) * 2 * pi / 72], 'gold')
                k.rivets(g, 'Gauge_Screws', [(Mx @ V((1.005 * r * cos(a), 1.005 * r * sin(a), 0.0056)), n) for a in np.arange(8) * pi / 4 + pi / 8], 0.0020, 'steel', 'screw', spin=1.3)
                k.turn(g, 'Gauge_Base', Kit.frame(b, bn), [(0.98 * r, -0.006), (0.98 * r, 0.0035), (0.92 * r, 0.0055), (0.79 * r, 0.0055), (0.76 * r, 0.0085), (0.68 * r, 0.010), (0, 0.010)], 'gold', (28, 110), boost=1.6); k.rivets(g, 'Gauge_Base_Bolts', [(Kit.frame(b, bn) @ V((0.86 * r * cos(q), 0.86 * r * sin(q), 0.0052)), bn) for q in np.arange(8) * pi / 4], 0.0023, 'steel', 'bolt')
                up = V((0, -1, 0)); up = (up - n * up.dot(n)).normalized(); self.info.append(dict(name='life' if s > 0 else 'energy', side=s, centre=list(c), normal=list(n), up=list(up), radius=ri, glass=-0.0015, rim=-0.010, depth=bowl)); gauge_at[s] = (y, r)
            else:
                g = 'valve%+d' % s; n = V((0, 0.25, 1)).normalized(); c = c + V((0, 0, 0.035)); r *= 0.95; Mx = Kit.frame(c, n, V((1, 0, 0))); a = np.linspace(0, 2 * pi, 97)[:-1]
                k.tube(g, 'Valve_Wheel', [Mx @ V((r * cos(q), r * sin(q), 0)) for q in a], 0.0052, 'gold', (28, 7), (200, 24), ups=[n] * len(a), loop=True, mod=lambda t, q: 1 + 0.06 * np.cos(2 * pi * 30 * t) * (1 + 0 * q), boost=1.5)
                for j in range(5): q = 2 * pi * j / 5 + 0.3; u = Mx.to_3x3() @ V((cos(q), sin(q), 0)); k.tube(g, 'Valve_Spoke', [c - n * 0.003 + u * 0.006, c + n * 0.002 + u * r * 0.5, c + u * (r - 0.002)], 0.0034, 'gold', (3, 6), (30, 20), ups=[n] * 3, scale=lambda t: 1.25 - 0.45 * sin(pi * t), boost=1.3)
                k.turn(g, 'Valve_Hub', Mx, [(0.0105, -0.010), (0.0110, 0.004), (0.0080, 0.008), (0.0045, 0.0085), (0.0045, 0.012), (0, 0.0125)], 'gold', (12, 48), boost=1.4)
                k.tube(g, 'Valve_Stem', [b - bn * 0.004, b + bn * 0.012, c - n * 0.004], 0.0062, 'steel', (4, 8), (40, 28)); k.turn(g, 'Valve_Base', Kit.frame(b, bn), [(0.0225, -0.005), (0.0225, 0.003), (0.0190, 0.005), (0.0125, 0.0055), (0.0110, 0.016), (0.0085, 0.018)], 'gold', (18, 72), boost=1.4); k.rivets(g, 'Valve_Base_Bolts', [(Kit.frame(b, bn) @ V((0.0185 * cos(q), 0.0185 * sin(q), 0.0046)), bn) for q in np.arange(6) * pi / 3], 0.0019, 'steel', 'bolt')
                gy, gr = gauge_at[s]; q = [H.deck(x, t, 0.0062)[0] for t in np.linspace(y - 0.020, gy + gr * 0.90, 16)]; k.tube(g, 'Feed_Pipe', gs(arr(q), 1.5), 0.0052, 'copper', (8, 7), (80, 22), boost=1.5)                     # del volante al medidor
        for s in (1, -1):
            for j, yy in enumerate((-0.47 - SHIFT * 0.3, -0.36)):
                g = 'piston%d%+d' % (j, s); (a, na), (b, nb) = H.deck(0.102 * s, yy - 0.072), H.deck(0.102 * s, yy + 0.055); a, b = a + na * 0.0175, b + nb * 0.0175; d = (b - a).normalized(); L = (b - a).length; Mx = Kit.frame(a, d, V((0, 0, 1)))
                k.turn(g, 'Deck_Piston', Mx, [(0, 0), (0.0068, 0), (0.0068, 0.016), (0.0064, 0.030), (0.0130, 0.031), (0.0150, 0.034), (0.0150, 0.042), (0.0138, 0.044), (0.0138, L - 0.014), (0.0150, L - 0.012), (0.0150, L - 0.003), (0.0130, L), (0, L)], 'gold', (14, 64), 0.0010, boost=1.3)
                for u in (0.008, 0.050, L - 0.018): q = a + d * u; f, fn = H.deck(0.102 * s, q.y); k.box(g, 'Piston_Foot', Kit.frame((q + f) / 2 - fn * 0.001, fn, d), (0.009, 0.014 if u < 0.02 else 0.020, max(0.008, (q - f).length * 0.9)), 'iron', bev=0.0012)
        C.info('puesto de mando')

    def handles(self):
        """Un puño por mano, en el mismo sitio y con el mismo grosor (las manos del piloto van encima): columna con brida, abrazadera partida con tornillos,
        puño de cuero trenzado, contrapeso torneado y maneta con su soporte."""
        H, k = self.H, self.kit
        for s in (1, -1):
            g = 'grip%+d' % s; gi, go = mirror(BO.GRIP_IN, s), mirror(BO.GRIP_OUT, s); d = (go - gi).normalized(); b, bn = H.deck(0.150 * s, -0.935); cl = gi - d * 0.022
            q = resamp(arr(K.catmull([b - bn * 0.008, b + bn * 0.022, cl + V((0.002 * s, -0.004, -0.034)), cl - V((0, 0, 0.004))], 12)), 80); k.tube(g, 'Grip_Riser', q, 0.0155, 'gold', (9, 12), (110, 44), up0=(1, 0, 0), scale=lambda t: 1.45 - 0.45 * sst(0, 0.35, t) + 0.10 * sst(0.75, 1, t), boost=1.6)
            k.turn(g, 'Riser_Flange', Kit.frame(b, bn), [(0.033, -0.006), (0.033, 0.004), (0.0295, 0.0065), (0.0215, 0.0070), (0.0205, 0.013)], 'gold', (20, 84), boost=1.5); k.rivets(g, 'Riser_Flange_Bolts', [(Kit.frame(b, bn) @ V((0.0272 * cos(a), 0.0272 * sin(a), 0.0062)), bn) for a in np.arange(6) * pi / 3 + 0.4], 0.0027, 'steel', 'bolt')
            Mc = Kit.frame(cl, d, V((0, 0, 1))); up = Mc.to_3x3() @ V((1, 0, 0)); fw = Mc.to_3x3() @ V((0, 1, 0)); fw = fw if fw.y < 0 else -fw
            k.turn(g, 'Grip_Clamp', Mc, [(0, -0.020), (0.0150, -0.020), (0.0225, -0.016), (0.0240, -0.010), (0.0240, -0.0015), (0.0222, 0.0), (0.0240, 0.0015), (0.0240, 0.010), (0.0215, 0.014), (0.0178, 0.0145)], 'gold', (18, 84), 0.0012, boost=1.7)
            k.box(g, 'Clamp_Block', Kit.frame(cl + fw * 0.021, fw, d), (0.026, 0.030, 0.016), 'gold', bev=0.0022, boost=1.6); k.rivets(g, 'Clamp_Bolts', [(cl + fw * 0.0290 + up * e, fw) for e in (0.0090, -0.0090)], 0.0034, 'steel', 'bolt')
            R = 0.0175; turns = 15; k.tube(g, 'Grip_Leather', [gi - d * 0.004, gi + d * 0.11, go], R, 'strap', (6, 14), (660, 60), mod=lambda t, a: 0.975 + 0.070 * ((turns * t - a) % 1) ** 0.6 * (1 - sst(0.90, 1.0, (turns * t - a) % 1)), up0=up, sett='soft', boost=1.8)
            k.turn(g, 'Grip_Collar', Kit.frame(gi - d * 0.007, d), [(0.0178, 0), (0.0208, 0.001), (0.0208, 0.006), (0.0178, 0.007)], 'steel', (14, 64), boost=1.4)
            k.turn(g, 'Grip_Cap', Kit.frame(go - d * 0.002, d), [(0.0178, 0), (0.0212, 0.001), (0.0212, 0.007), (0.0175, 0.009), (0.0168, 0.012), (0.0205, 0.014), (0.0215, 0.019), (0.0195, 0.025), (0.0120, 0.0285), (0, 0.029)], 'gold', (16, 72), boost=1.6)
            f = V((0, -1, -0.25)).normalized(); f = (f - d * f.dot(d)).normalized(); piv = cl + d * 0.013 + f * 0.030; lev = resamp(arr(K.catmull([piv - d * 0.004, piv + f * 0.024 + d * 0.022, piv + f * 0.038 + d * 0.085, piv + f * 0.036 + d * 0.150, piv + f * 0.030 + d * 0.176], 10)), 90)
            k.tube(g, 'Grip_Lever', lev, lambda m: [(0.0068 * cos(2 * pi * j / m), 0.0034 * sin(2 * pi * j / m)) for j in range(m)], 'gold', (16, 7), (160, 28), up0=f, scale=lambda t: 1.25 - 0.45 * sst(0, 0.5, t) + 0.15 * sst(0.8, 1, t), boost=1.5)
            k.turn(g, 'Lever_Ball', Kit.frame(lev[-1], d), [(0, -0.0078), (0.0042, -0.0066), (0.0072, -0.0030), (0.0078, 0.0), (0.0072, 0.0030), (0.0042, 0.0066), (0, 0.0078)], 'gold', (10, 48), 0.001, boost=1.4)
            ax = f.cross(d).normalized(); ax = ax if ax.z > 0 else -ax; k.turn(g, 'Lever_Pivot', Kit.frame(piv - ax * 0.011, ax), [(0, 0), (0.0085, 0), (0.0090, 0.002), (0.0090, 0.020), (0.0070, 0.022), (0.0042, 0.022), (0.0042, 0.0255), (0, 0.026)], 'steel', (12, 56), boost=1.4)
            for e in (1, -1): k.box(g, 'Lever_Fork', Kit.frame(cl + d * 0.011 + f * 0.024 + ax * 0.0072 * e, ax, f), (0.022, 0.015, 0.0034), 'gold', bev=0.001, boost=1.3)
        C.info('puños')

    # ------------------------------------------------------------------ asiento, muelles y estribos
    def seat(self):
        """El asiento: almohadillado en rombos cosidos, vivo de una pieza alrededor, costado de cuero con frunces, bandeja de hierro y filo dorado."""
        k = self.kit; ys = np.linspace(BO.SEAT_T[0, 0], BO.SEAT_T[-1, 0], 401); f = lambda t: np.array([at(t, y) for y in ys]); zt, zb = gs(f(BO.SEAT_T), 8), gs(f(BO.SEAT_B), 12); w = gs(f(BO.SEAT_W) - 0.028 * np.maximum(0, 1 - np.abs(ys + 0.02) / 0.24), 10)
        zt = np.maximum(zt, zb + 0.030); e = np.minimum(ys - ys[0], ys[-1] - ys); rnd = np.sqrt(np.clip(1 - (1 - np.clip(e / 0.034, 0, 1)) ** 2, 0.0025, 1)); zm, h = (zt + zb) / 2, (zt - zb) / 2 * (0.25 + 0.75 * rnd); w = np.maximum(w, 0.088) * (0.50 + 0.50 * rnd); ex = 0.55
        ztop = zm + h; Ya = np.concatenate([[0], np.cumsum(np.hypot(np.diff(ys), np.diff(ztop)))]); I = lambda A, y: np.interp(y, ys, A); cell = 0.068
        def S(y, a, scale=1.0): c, s_ = np.cos(a), np.sin(a); return np.stack(np.broadcast_arrays(I(w, y) * np.sign(c) * np.abs(c) ** ex * scale, y, I(zm, y) + I(h, y) * np.sign(s_) * np.abs(s_) ** ex * scale), -1)
        def shape(nu, nv): t = np.linspace(0, 1, nu); y = ys[0] + (ys[-1] - ys[0]) * (t - 0.10 * np.sin(2 * pi * t) / (2 * pi)); return S(y[:, None], (2 * pi * np.arange(nv) / nv - pi / 2)[None])
        def relief(P):
            y = P[..., 1]; hh, zz = I(h, y), I(zm, y); up = (P[..., 2] - zz) / np.maximum(hh, 1e-4); m = sst(0.60, 0.80, up); X, Y = P[..., 0], I(Ya, y); a, b = np.abs(np.sin((X + 0.72 * Y) * pi / cell)), np.abs(np.sin((X - 0.72 * Y) * pi / cell))
            seam = np.abs(y - 0.225); m = m * sst(0.004, 0.016, seam); pill = (np.minimum(a, b) + 1e-4) ** 0.5 * (0.55 + 0.45 * (a * b) ** 0.3); H_ = 0.0085 * (pill - 0.55) * m - 0.004 * (1 - sst(0.0, 0.010, seam)) * sst(0.1, 0.5, up)
            side = sst(-0.40, -0.25, up) * (1 - sst(0.45, 0.58, up)); H_ = H_ + side * (0.0011 * fbm(Y, P[..., 2], 26, 3, 41) + 0.0009 * np.cos(2 * pi * Y / 0.0136) * sst(0.15, 0.55, up)); n = unit(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))); c = P.mean(1, keepdims=True); n *= np.sign(np.sum(n * (P - c), 2).mean())
            pan = up < -0.47; H_ = np.where(pan, -0.0022, H_); return P + n * H_[..., None], np.where(pan, 2, (up > 0.63).astype(int))[:-1]
        # la columna 0 es el centro de la panza y se sube por el costado derecho: 32 columnas
        k.grid('lo', 'seat', 'Seat', shape(56, 32), 'seat', closed=True, caps=(True, True), sett='soft', cut_v=(5, 10, 22, 27), scale_v=(0.6, 1, 1.15, 1, 0.6)); P2, mi = relief(shape(1000, 640))
        k.grid('hi', 'seat', 'Seat_HD', P2, ('seat', 'quilt2', 'iron'), closed=True, caps=(True, True), midx=mi, sett='soft')
        def ring(v, n=260):                                                                  # lazo cerrado a esa altura (v = altura relativa)
            a = np.arcsin(np.sign(v) * np.abs(v) ** (1 / ex)); y = ys[0] + (ys[-1] - ys[0]) * (0.5 - 0.5 * np.cos(np.linspace(0, pi, n))); R = S(y, a); L = R * (-1, 1, 1); return resamp(np.concatenate([R, L[::-1], R[:1]]), 2 * n + 1)[:-1]
        outward = lambda g: unit(g - np.stack([0 * g[:, 0], g[:, 1].clip(ys[0] + 0.1, ys[-1] - 0.1), I(zm, g[:, 1])], 1)); shut = lambda A: np.concatenate([A, A[:1]])
        g1 = gs_loop(ring(0.62), 2.0); out = outward(g1); k.tube('seat', 'Seat_Piping', g1, 0.0066, 'seat', (120, 6), (900, 18), ups=out, loop=True, sett='soft'); k.stitches('seat', 'Piping_Stitches', shut(g1) + (0, 0, -0.0095) + shut(out) * 0.0015, shut(out))
        g2 = gs_loop(ring(-0.46), 2.0); out = outward(g2); k.tube('seat_trim', 'Seat_Pan_Trim', g2 + out * 0.001, 0.0056, 'gold', (120, 6), (900, 16), ups=out, loop=True)
        k.rivets('seat', 'Seat_Tacks', [(V(p + o_ * 0.0008 + np.array((0, 0, 0.0125))), V(o_)) for p, o_ in zip(resamp(shut(g2), 92), resamp(shut(out), 92)) if 2 * I(h, p[1]) > 0.062 and abs(o_[0]) > 0.5], 0.0036, 'gold', sett='soft')
        R = S(np.full(121, 0.225), np.linspace(-0.22, pi + 0.22, 121), 1.004); c = np.array((0, 0.225, float(I(zm, 0.225)))); k.tube('seat', 'Seat_Seam', R, 0.0062, 'seat', (34, 6), (260, 18), ups=unit(R - c), sett='soft')
        for q in (1, -1):                                                                    # puntadas en cada costura del acolchado
            for j in range(-14, 24):
                u = np.linspace(-0.16, 0.16, 400); Y = (j * cell - u * q) / 0.72; y = np.interp(Y, Ya, ys); ok = (Y > Ya[0] + 0.012) & (Y < Ya[-1] - 0.012) & (np.abs(y - 0.225) > 0.012); rel = np.clip(1 - np.clip(np.abs(u) / I(w, y), 0, 1) ** (2 / ex), 0, 1) ** (ex / 2); ok &= rel > 0.80; idx = np.where(ok)[0]
                if len(idx) < 12: continue
                for run in np.split(idx, np.where(np.diff(idx) > 1)[0] + 1):
                    if len(run) > 12: P = np.stack([u[run], y[run], (I(zm, y) + I(h, y) * rel)[run] - 0.0034], 1); k.stitches('seat', 'Quilt_Stitches', P, np.tile((0, 0, 1.0), (len(P), 1)), step=0.0082, length=0.0058, r=0.0009)
        self.seat_low = lambda y: float(I(zm - h, y)); C.info('asiento')

    def springs(self):
        """Los dos muelles de atrás, con un amortiguador por dentro, plato de latón atornillado abajo y copa de hierro arriba."""
        k = self.kit
        for s in (1, -1):
            g = 'spring%+d' % s; x, y = 0.093 * s, 0.43; zb, zt = self.back(x, y) + T, self.seat_low(y) + 0.004; z0, z1 = zb + 0.018, zt - 0.014; turns = 10.5; t = np.linspace(0, 1, 420); z = z0 + (z1 - z0) * (t - 0.045 * np.sin(2 * pi * t)); ra = np.stack([np.cos(2 * pi * turns * t), np.sin(2 * pi * turns * t), 0 * t], 1)
            k.tube(g, 'Seat_Spring', ra * 0.034 + np.stack([0 * z + x, 0 * z + y, z], 1), 0.0062, 'steel', (126, 6), (900, 18), ups=ra, boost=0.75)
            B = Matrix.Translation((x, y, zb)); k.turn(g, 'Spring_Plate', B, [(0.050, -0.004), (0.050, 0.006), (0.046, 0.010), (0.041, 0.010), (0.040, 0.016), (0.024, 0.018), (0.022, 0.026), (0, 0.026)], 'gold', (26, 104), boost=0.8); k.rivets(g, 'Spring_Bolts', [(B @ V((0.0455 * cos(a), 0.0455 * sin(a), 0.0096)), V((0, 0, 1))) for a in np.arange(6) * pi / 3], 0.0026, 'steel', 'bolt')
            k.turn(g, 'Spring_Cup', Matrix.Translation((x, y, zt - 0.014)), [(0, -0.010), (0.022, -0.010), (0.024, -0.002), (0.040, 0.0), (0.0445, 0.003), (0.0445, 0.018), (0.030, 0.030)], 'iron', (24, 96), boost=0.7)
            L = z1 - z0; D = Matrix.Translation((x, y, zb + 0.02)); k.turn(g, 'Damper', D, [(0.0185, 0), (0.0185, 0.50 * L), (0.0170, 0.52 * L), (0.0125, 0.52 * L), (0.0118, 0.545 * L), (0.0082, 0.55 * L), (0.0082, L + 0.004)], 'lacquer', (14, 64), boost=0.7); k.turn(g, 'Damper_Ring', D, [(0.0186, 0.40 * L), (0.0212, 0.41 * L), (0.0212, 0.45 * L), (0.0186, 0.46 * L)], 'gold', (14, 64), boost=0.7)

    def pegs(self):
        """Los estribos, en el mismo sitio: brida en el casco, brazo forjado con articulación, pisa estriada con marco y talonera curva."""
        H, k = self.H, self.kit; X, Z = V((1, 0, 0)), V((0, 0, 1))
        for s in (1, -1):
            g = 'peg%+d' % s; p = mirror(BO.PEG, s); e0, n0 = H.side(0.128, 0.662, s); e1 = V((s * 0.245, 0.240, 0.580)); Mf = Kit.frame(e0, n0, Z)
            k.turn(g, 'Peg_Flange', Mf, [(0.033, -0.008), (0.033, 0.004), (0.029, 0.007), (0.020, 0.0075), (0.0185, 0.016), (0.0145, 0.020)], 'gold', (20, 84), boost=0.9); k.rivets(g, 'Peg_Flange_Bolts', [(Mf @ V((0.0262 * cos(a), 0.0262 * sin(a), 0.0066)), n0) for a in np.arange(5) * 2 * pi / 5], 0.0030, 'steel', 'bolt')
            k.tube(g, 'Peg_Arm', K.catmull([e0 + n0 * 0.004, e0 + n0 * 0.030, e1 - V((0.010 * s, 0.012, -0.010)), e1], 8), 0.0115, 'gold', (10, 10), (120, 36), scale=lambda t: 1.15 - 0.15 * sst(0, 0.4, t), boost=0.9); foot = p + V((-0.052 * s, 0.034, -0.012)); k.tube(g, 'Peg_Link', K.catmull([e1, e1 + V((0.004 * s, 0.004, -0.030)), foot + V((-0.004 * s, 0.006, 0.030)), foot], 8), 0.0105, 'gold', (9, 10), (100, 36), boost=0.9)
            k.turn(g, 'Peg_Joint', Kit.frame(e1 - X * 0.016 * s, X * s), [(0, 0), (0.0155, 0), (0.0185, 0.003), (0.0185, 0.013), (0.0172, 0.0145), (0.0172, 0.0175), (0.0185, 0.019), (0.0185, 0.029), (0.0155, 0.032), (0.0075, 0.032), (0.0070, 0.036), (0, 0.036)], 'gold', (18, 80), 0.0012, boost=0.9)
            k.box(g, 'Peg_Base', Kit.frame(p + V((0, 0, -0.012)), Z, X), (0.125, 0.074, 0.007), 'steel', bev=0.0025)
            for i in range(6): k.box(g, 'Peg_Bar', Kit.frame(p + V((0, -0.030 + 0.012 * i, -0.0035)), Z, X), (0.112, 0.0064, 0.0120), 'steel', bev=0.0012)
            for e in (1, -1): k.box(g, 'Peg_End', Kit.frame(p + V((0.0605 * e, 0, -0.0055)), Z, X), (0.007, 0.076, 0.016), 'gold', bev=0.0018)
            def heel(nu, nv):
                P = []
                for u in np.linspace(-1, 1, nu):
                    hgt = 0.046 * (1 - 0.35 * abs(u) ** 3); row = []
                    for th, zs in ((0.0, np.linspace(0, 1, nv)), (0.0042, np.linspace(1, 0, nv))): row += [(p.x + 0.0375 * u, p.y + 0.0435 + 0.007 * (1 - u * u) + 0.010 * z + th, p.z - 0.006 + hgt * z) for z in zs]
                    P.append(row)
                return np.array(P)
            k.grid('lo', g, 'Peg_Heel', heel(9, 4), 'gold', closed=True, caps=(True, True), cut_v=(4,)); k.grid('hi', g, 'Peg_Heel_HD', heel(80, 40), 'gold', closed=True, caps=(True, True)); k.rivets(g, 'Peg_Heel_Rivets', [(V((p.x + 0.0375 * u, p.y + 0.0488, p.z + 0.004)), V((0, -1, 0.2))) for u in (-0.75, 0.75)], 0.0030, 'steel')
        C.info('muelles y estribos')

    # ------------------------------------------------------------------ base de cuero y borrego
    def top_z(self, x, y): w = self.B.padw(y); e = sstep(0.75, 1.0, min(1.0, abs(x) / max(w, 1e-3))); return self.back(x, y) + T * (1 - 0.45 * e)

    def pad(self):
        B, k = self.B, self.kit; yy = np.linspace(-1.639, 0.699, 600); ww = np.array([B.padw(y) for y in yy]); o = np.concatenate([np.stack([ww, yy], 1), np.stack([-ww, yy], 1)[::-1]]); self.loop = resamp(np.column_stack([np.concatenate([o, o[:1]]), np.zeros(len(o) + 1)]), 1201)[:-1, :2]
        cell = 0.01; gx, gy = np.arange(-0.60, 0.601, cell), np.arange(-1.70, 0.761, cell); GX, GY = np.meshgrid(gx, gy, indexing='ij'); D = poly_dist(GX, GY, np.concatenate([self.loop[::3], self.loop[:1]])); D[np.abs(GX) > np.interp(GY, yy, ww)] *= -1
        def look(G, x, y): fx, fy = (np.asarray(x) + 0.60) / cell, (np.asarray(y) + 1.70) / cell; i, j = np.clip(np.floor(fx).astype(int), 0, len(gx) - 2), np.clip(np.floor(fy).astype(int), 0, len(gy) - 2); u, v = fx - i, fy - j; return (G[i, j] * (1 - u) + G[i + 1, j] * u) * (1 - v) + (G[i, j + 1] * (1 - u) + G[i + 1, j + 1] * u) * v
        Zg = np.array([[self.top_z(x, y) for y in gy] for x in gx]); self.edge = lambda x, y: look(D, x, y); self.ztop = lambda x, y: look(Zg, x, y)
        def hem(P): a, b = P[:, :1].copy(), P[:, -1:].copy(); low = lambda Q: np.array([[self.back(q[0], q[1]) + 0.003] for q in Q[:, 0]]); a[..., 2], b[..., 2] = low(a), low(b); return np.concatenate([a, P, b], 1)       # el canto
        def surf(nu, nv, skirt=True):
            t = np.linspace(0, 1, nu); y = -1.637 + 2.334 * (t - 0.08 * np.sin(2 * pi * t) / (2 * pi)); u = np.linspace(-1, 1, nv); X = np.interp(y, yy, ww)[:, None] * u[None]; Y = np.broadcast_to(y[:, None], X.shape); P = np.stack([X, Y, self.ztop(X, Y)], -1)
            return hem(P) if skirt else P
        k.grid('lo', 'pad', 'Pad_Leather', surf(64, 23), 'leather', out=(0, 0, 1), sett='soft', cut_u=(22,), maxlen=1.6); P = surf(1150, 560, False); X, Y = P[..., 0], P[..., 1]; d = self.edge(X, Y); self.relief = lambda x, y: 0.0016 * fbm(np.asarray(x, float), np.asarray(y, float), 9, 4, 50)
        P[..., 2] += self.relief(X, Y) + 0.0006 * np.abs(fbm(X + 3, Y * 0.6, 40, 3, 55)) - 0.0014 * np.exp(-((d - 0.034) / 0.0030) ** 2) + 0.0020 * sst(0.0, 0.02, d) * (1 - sst(0.026, 0.034, d)); k.grid('hi', 'pad', 'Pad_Leather_HD', hem(P), 'leather', out=(0, 0, 1), sett='soft'); C.info('base')

        def contour(inset):                                                                  # el contorno, metido hacia dentro, sin las colas de las puntas
            t = gs_loop(np.roll(self.loop, -2, 0) - np.roll(self.loop, 2, 0), 3); n = unit(np.stack([-t[:, 1], t[:, 0]], 1)); c = self.loop + n * inset; c = c if np.mean(self.edge(c[:, 0], c[:, 1])) > 0 else self.loop - n * inset; c = c[self.edge(c[:, 0], c[:, 1]) > inset * 0.93]; return gs_loop(resamp(np.column_stack([np.concatenate([c, c[:1]]), np.zeros(len(c) + 1)]), 1001)[:-1, :2], 4)
        lift = lambda c, z: np.column_stack([c, self.ztop(c[:, 0], c[:, 1]) + self.relief(c[:, 0], c[:, 1]) + z]); up = lambda c: np.array([tuple(self.back.normal(x, y)) for x, y in c])
        c = contour(0.034); L3 = lift(c, 0.0004); k.stitches('pad', 'Pad_Stitches', np.concatenate([L3, L3[:1]]), up(np.concatenate([c, c[:1]])), step=0.0095, length=0.0070, r=0.0013)
        for inset, w, h_ in ((0.056, 0.0095, 0.0042), (0.074, 0.0052, 0.0028)): c = contour(inset); k.tube('pad', 'Pad_Piping', lift(c, 0.0002), HR(w, h_), 'gold', (10, 5), (2600, 14), ups=up(c), loop=True, only='hi', sett='soft')
        self.scrolls(contour(0.112), lift, up); self.fleece()

    def scrolls(self, c, lift, up):
        """Bordado de hilo de oro por dentro de los vivos: una rama ondulada con una voluta en cada curva, como en el concept."""
        k = self.kit
        for s in (1, -1):
            q = c[(c[:, 0] * s > 0.16) & (c[:, 1] > -0.63) & (c[:, 1] < 0.50)]; q = q[np.argsort(q[:, 1])]; q = resamp(np.column_stack([gs(q, 4), np.zeros(len(q))]), 700)[:, :2]; d = cum(q); t = unit(np.gradient(q, axis=0)); n = np.stack([t[:, 1], -t[:, 0]], 1) * s; lam = d[-1] / 7.0; ph = 2 * pi * d / lam; env = sst(0, 0.05, d) * sst(0, 0.05, d[-1] - d)
            vine = q + n * (0.0125 * np.sin(ph) * env)[:, None]; w = lambda P, r, name, taper=None: k.tube('pad', name, lift(P, 0.0006), HR(2 * r, r * 1.1), 'bullion', (4, 4), (max(40, int(cum(P)[-1] / 0.0016)), 9), ups=up(P), only='hi', sett='soft', scale=taper); w(vine, 0.0021, 'Scroll_Vine', lambda t: min(1, 0.3 + 12 * min(t, 1 - t)))
            for j in range(14):
                i = int(np.interp((j + 0.5) * lam / 2, d, np.arange(len(d)))); side = -1 if j % 2 == 0 else 1; i0 = max(0, i - int(0.20 * lam / d[-1] * 700)); T_, N_ = t[i], n[i] * side; ctr = q[i] + N_ * 0.0115; a = np.linspace(0, 2.15 * 2 * pi, 130); r = 0.0185 * (1 - a / a[-1]) ** 0.85 + 0.0012; sp = ctr + (T_[None] * -np.cos(a)[:, None] - N_[None] * np.sin(a)[:, None]) * r[:, None]
                st = vine[i0]; lead = np.array([st * (1 - u) ** 2 + 2 * u * (1 - u) * (st + t[i0] * 0.018) + u * u * sp[0] for u in np.linspace(0, 1, 20)])[:-1]; w(gs(np.concatenate([lead, sp]), 2), 0.0019, 'Scroll_Curl', lambda t: 0.75 + 0.45 * min(1, 4 * t) - 0.35 * t); k.inst('pad', 'Scroll_Seed', 'rivet', [Kit.frame(lift(ctr[None], 0.0006)[0], (0, 0, 1), None, 0.0030)], 'bullion', 'soft')
                for b, ln in ((0.9, 0.024), (-0.6, 0.020)): st = vine[min(699, i + int(b * 14))]; lf = np.array([st + (T_ * np.sign(b) * 0.55 - N_ * 0.75) * ln * u + T_ * np.sign(b) * ln * 0.35 * u * u for u in np.linspace(0, 1, 30)]); w(lf, 0.0027, 'Scroll_Leaf', lambda t: max(0.12, np.sin(pi * (0.12 + 0.86 * t)) ** 0.8))          # hojas
        C.info('bordado')

    def fleece(self):
        """El borrego del borde: rollo de mechones rizados (en la ligera, un rollo con bultos que los lleva en la textura)."""
        k = self.kit; loop = self.loop; P = np.column_stack([loop, [self.back(x, y) + 0.016 for x, y in loop]]); P[:, 2] = gs_loop(P[:, 2], 4); P[:, :2] = gs_loop(P[:, :2], 3); base = resamp(np.concatenate([P, P[:1]]), 2401)[:-1]; R0 = 0.0165
        lump = lambda t, a, amp: 1 + amp * noise(np.cos(2 * pi * t) * 8 + 20, np.sin(2 * pi * t) * 8 + 20 + a * 3, 3.0, 77)
        for kind, (n, m), r in (('lo', (300, 9), 0.0218), ('hi', (2400, 24), R0)):
            q = resamp(np.concatenate([base, base[:1]]), n + 1)[:-1]; t = np.arange(n) / n; a = np.arange(m) / m; pr = np.array([(cos(2 * pi * x), sin(2 * pi * x)) for x in a])[None] * (r * lump(t[:, None], np.where(a > 0.5, 1 - a, a)[None] * 2, 0.13))[..., None]
            k.grid(kind, 'fleece', 'Pad_Fleece' + ('_HD' if kind == 'hi' else ''), Kit.rings(q, np.tile((0, 0, 1.0), (n, 1)), pr, np.ones(n), True), 'fur', closed=True, loop=True, sett='soft', maxlen=0.7, boost=0.8)
        # mechones: tubitos que se afinan y se enroscan, sobre todo el rollo menos lo que toca la piel
        rng = np.random.default_rng(7); n = 15500; i = rng.integers(0, len(base), n); ang = rng.uniform(-0.85, pi + 0.85, n); t = unit(np.roll(base, -1, 0) - np.roll(base, 1, 0)); b = unit(np.cross(t, np.tile((0, 0, 1.0), (len(t), 1)))); u = np.cross(b, t); N_ = b[i] * np.cos(ang)[:, None] + u[i] * np.sin(ang)[:, None]; p = base[i] + N_ * R0 * 0.92
        g = rng.uniform(0, 2 * pi, n); c2 = np.cross(N_, t[i]); flow = t[i] * np.cos(g)[:, None] + c2 * np.sin(g)[:, None]; curl = np.cross(N_, flow) * rng.choice([-1, 1], n)[:, None]; L = rng.uniform(0.0085, 0.0135, n)[:, None]; r0 = rng.uniform(0.0030, 0.0046, n); K_, S_ = 9, 7; s = np.linspace(0, 1, K_)
        th = s * 3.6; ctr = p[:, None] + N_[:, None] * (L * (0.62 * np.sin(np.minimum(s * 1.9, pi / 2)) - 0.18 * s ** 2)[None])[..., None] + flow[:, None] * (L * (0.46 * np.sin(th * 0.8))[None])[..., None] + curl[:, None] * (L * (0.40 * (1 - np.cos(th * 0.8)))[None])[..., None]
        tg = unit(np.gradient(ctr, axis=1)); x = unit(np.cross(tg, N_[:, None] + 0.31 * flow[:, None])); y = np.cross(tg, x); rr = r0[:, None] * (1 - 0.62 * s ** 1.7)[None]; aa = 2 * pi * np.arange(S_) / S_; V_ = ctr[:, :, None] + (x[:, :, None] * np.cos(aa)[None, None, :, None] + y[:, :, None] * np.sin(aa)[None, None, :, None]) * rr[:, :, None, None]; tip = ctr[:, -1] + tg[:, -1] * rr[:, -1:] * 0.6
        nv = K_ * S_ + 1; verts = np.concatenate([V_.reshape(n, -1, 3), tip[:, None]], 1).reshape(-1, 3); f = np.array([(a * S_ + j, a * S_ + (j + 1) % S_, (a + 1) * S_ + (j + 1) % S_, (a + 1) * S_ + j) for a in range(K_ - 1) for j in range(S_)]); ft = np.array([((K_ - 1) * S_ + j, (K_ - 1) * S_ + (j + 1) % S_, nv - 1) for j in range(S_)]); off = (np.arange(n) * nv)[:, None]
        me = np_mesh('Fleece_Locks', verts, np.concatenate([f.ravel()[None] + off, ft.ravel()[None] + off], 1).ravel(), np.tile(np.concatenate([np.full(len(f), 4), np.full(len(ft), 3)]), n)); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); k.put(me, 'hi', 'fleece', 'soft', 'fur'); C.info('borrego')

    # ------------------------------------------------------------------ correas
    def leather_strap(self, g, name, pts, ups, lo, hi, follow=None, w=0.050, th=0.0062):
        pr = lambda m: [(-w / 2, 0), (w / 2, 0), (w / 2, th * 0.55), (w / 2 - 0.004, th), (-w / 2 + 0.004, th), (-w / 2, th * 0.55)] if m <= 8 else [(-w / 2 + 0.0012, 0), (w / 2 - 0.0012, 0), (w / 2, 0.0012), (w / 2, th * 0.55), (w / 2 - 0.0012, th * 0.86), (w / 2 - 0.0035, th)] + [(x, th + 0.0007 * np.cos(x / w * pi)) for x in np.linspace(w / 2 - 0.008, -w / 2 + 0.008, 12)] + [(-w / 2 + 0.0035, th), (-w / 2 + 0.0012, th * 0.86), (-w / 2, th * 0.55), (-w / 2, 0.0012)]
        self.kit.tube(g, name, pts, pr, 'strap', (lo, 6), (hi, 24), ups=ups, sett='soft', cut_v=(1,), scale_v=(0.45, 1.0), follow=follow, maxlen=0.8, boost=0.85)
        P, U = resamp(pts, 800, ups); t = unit(np.gradient(P, axis=0)); U = unit(U - t * np.sum(U * t, 1, keepdims=True)); b = np.cross(t, U)
        for e in (1, -1): self.kit.stitches(g, name + '_Stitches', P + b * (w / 2 - 0.0062) * e + U * (th + 0.0001), U, step=0.0085, length=0.0062, r=0.00115)
        return P, U, b

    def buckle(self, g, name, p, u, d, follow=None, w=0.050):
        """Hebilla de latón: marco redondeado, barra, clavo y trabilla de cuero; agujeros en la correa."""
        k = self.kit; M_ = Kit.frame(p + u * 0.0065, u, d); hx, hy, r = 0.0265, w / 2 + 0.0085, 0.008; loop = []; before = len(k.cols['Saddle_Lo'].objects)
        for a, b, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)): loop += [M_ @ V((a * (hx - r) + r * cos(rad(a0 + t)), b * (hy - r) + r * sin(rad(a0 + t)), 0.0026)) for t in np.linspace(0, 90, 6)]
        k.tube(g, name, loop, 0.0043, 'gold', (24, 6), (200, 22), ups=[u] * len(loop), loop=True, boost=1.2); k.tube(g, name, [M_ @ V((-0.002, y, 0.0015)) for y in (-hy + 0.002, 0, hy - 0.002)], 0.0034, 'gold', (3, 6), (40, 20), ups=[u] * 3)
        k.tube(g, name, [M_ @ V((x, 0, z)) for x, z in ((-0.002, 0.0055), (0.012, 0.0070), (0.026, 0.0078), (0.0315, 0.0066))], 0.0030, 'gold', (5, 6), (50, 20), ups=[u] * 4)
        pr = [(-w / 2 - 0.0035, -0.004), (w / 2 + 0.0035, -0.004), (w / 2 + 0.0035, 0.0030), (w / 2 + 0.0015, 0.0045), (-w / 2 - 0.0015, 0.0045), (-w / 2 - 0.0035, 0.0030)]; k.tube(g, name + '_Keeper', [M_ @ V((x, 0, 0)) for x in (0.046, 0.053, 0.060)], lambda m: pr if m <= 8 else fillet(pr + pr[:1], 0.0012, 4)[:-1], 'strap', (2, 6), (20, 30), ups=[u] * 3, sett='soft')
        k.inst(g, name + '_Holes', 'disc', [Kit.frame(p + d * x + u * 0.0068, u, d, 0.0027) for x in (0.078, 0.100, 0.122)], 'black', 'soft')
        if follow is not None:
            for o in list(k.cols['Saddle_Lo'].objects)[before:]: a = o.data.attributes.new('Follow', 'FLOAT', 'POINT'); a.data.foreach_set('value', np.full(len(o.data.vertices), follow, np.float32))

    def straps(self):
        """Las cuatro correas. Las de delante, ancladas al chasis (Jorge, 18-dic): placa, bisagra y lazo; las de atrás, cosidas a la base."""
        H, k, B = self.H, self.kit, self.B; rr = lambda hx, hy, r, m=6: [(a * (hx - r) + r * cos(rad(a0 + t)), b * (hy - r) + r * sin(rad(a0 + t))) for a, b, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for t in np.linspace(0, 90, m)]
        def ease(U, P, times):
            tg = unit(np.gradient(P, axis=0))
            for _ in range(times): U[1:-1] = (U[:-2] + 2 * U[1:-1] + U[2:]) / 4; U = unit(U - tg * np.sum(U * tg, 1, keepdims=True))
            return U
        for s in (1, -1):
            g = 'anchor%+d' % s; p, n = H.side(-0.888, 0.954, s, 0.0010); M_ = Kit.frame(p, n, V((0, s, 0))); hx, hy, r = 0.050, 0.044, 0.010
            k.prism(g, 'Anchor_Plate', M_, rr(hx, hy, r, 4), -0.012, 0.0042, 'gunmetal', bev=0.0012, lo_bev=False); lp = [M_ @ V((x, y, 0.0038)) for x, y in rr(hx - 0.0015, hy - 0.0015, r)]; k.tube(g, 'Anchor_Frame', lp, 0.0046, 'gold', (32, 6), (260, 18), ups=[n] * len(lp), loop=True)
            k.rivets(g, 'Anchor_Bolts', [(M_ @ V((0.0375 * a, 0.0315 * b, 0.0042)), n) for a, b in ((1, 1), (1, -1), (-1, 1), (-1, -1))], 0.0044, 'gold', 'bolt')
            pin = p + n * 0.026; air = V((0.30 * s, -0.27, -0.19)); run = (air - n * air.dot(n)).normalized(); ax = n.cross(run).normalized()
            for e in (1, -1): k.prism(g, 'Anchor_Ear', Kit.frame(p + ax * (0.0345 * e - 0.003), ax, run), self.ear(ax, run, n), 0.0, 0.006, 'gold', bev=0.0010); k.turn(g, 'Anchor_Nut', Kit.frame(pin + ax * 0.0385 * e, ax * e), [(0, -0.001), (0.0085, -0.001), (0.0085, 0.0045), (0.0060, 0.0065), (0, 0.007)], 'steel', (6, 6), 0.0008)
            k.turn(g, 'Anchor_Pin', Kit.frame(pin - ax * 0.037, ax), [(0.0055, 0), (0.0055, 0.074)], 'steel', (10, 40)); k.turn(g, 'Anchor_Loop', Kit.frame(pin - ax * 0.0255, ax), [(0.0055, 0), (0.0108, 0.0), (0.0118, 0.0015), (0.0118, 0.0495), (0.0108, 0.051), (0.0055, 0.051)], 'strap', (14, 60), sett='soft')
            path = [pin + n * 0.0065, V((0.40 * s, -1.04, 0.85)), V((0.54 * s, -1.18, 0.78)), V((0.64 * s, -1.42, 0.72)), V((0.72 * s, -1.66, 0.60))]
            for z in (0.45, 0.30, 0.12, -0.08, -0.28, -0.46): h = self.back.bv.ray_cast(V((0.75 * s, -3.2, z)), V((0, 1, 0))); path.append(h[0] + h[1] * 0.006)
            path.append(path[-1] + V((0, 0.05, -0.10))); pts = K.resample(B.taut(K.resample(K.catmull(path, 10), 110)), 110); P = gs(arr(pts), 1.5); near = [self.back.bv.find_nearest(V(q)) for q in P]; touch = next(i for i in range(10, len(P)) if near[i][3] < 0.025)
            ups = ease(arr([(n * (1 - sstep(0, touch, i)) + nr[1] * sstep(0, touch, i)).normalized() for i, nr in enumerate(near)]), P, 60)
            d = cum(P); g = 'strapF%+d' % s; Q, U, b_ = self.leather_strap(g, 'Strap_Front', P, ups, 96, 1400, follow=np.minimum(1.0, d / d[touch])); dq = cum(Q); i = int(np.searchsorted(dq, 0.30 * d[touch])); self.buckle(g, 'Strap_Front_Buckle', V(Q[i]), V(U[i]), V(Q[i + 2] - Q[i - 2]).normalized(), follow=float(min(1, dq[i] / d[touch])))
            k.rivets(g, 'Strap_Rivets', [(V(Q[j] + b_[j] * 0.013 * e + U[j] * 0.0064), V(U[j])) for j in (14, 24) for e in (1, -1)], 0.0042, 'gold', sett='soft'); C.info('correa delantera %+d: toca al dragón a %.2f m del chasis; largo %.2f m' % (s, d[touch], d[-1]))
            # las de atrás: lengüeta remachada a la base, hebilla y final metido bajo la piel
            c = K.resample(K.catmull([V((s * x, y, 0)) for x, y in ((0.27, 0.35), (0.50, 0.56), (0.80, 0.62), (0.86, 0.625))], 10), 80); P, U = [], []
            for q in c: on = abs(q.x) < B.padw(q.y) - 0.01; z = self.top_z(q.x, q.y) + 0.0035 if on else self.back.wide(q.x, q.y) + 0.008; P.append((q.x, q.y, z)); U.append(tuple(self.back.normal(q.x, q.y) if on else self.back.bv.find_nearest(V((q.x, q.y, z)))[1]))
            P, U = np.array(P), np.array(U); e = np.abs(P[:, 0]) - np.array([B.padw(y) for y in P[:, 1]]); P[:, 2] += 0.022 * np.exp(-(e / 0.030) ** 2)                # pasa por encima del borrego
            for i in range(1, len(P) - 1): P[i, 2] = max(P[i, 2], (P[i - 1, 2] + P[i + 1, 2]) / 2 - 0.004)
            P = gs(P, 2.0); P[-8:, 2] -= np.linspace(0, 0.05, 8); U = ease(U, P, 40)
            g = 'strapR%+d' % s; Q, U2, b_ = self.leather_strap(g, 'Strap_Rear', P, U, 70, 900); i = int(0.60 * 800); self.buckle(g, 'Strap_Rear_Buckle', V(Q[i]), V(U2[i]), V(Q[i + 2] - Q[i - 2]).normalized())
            t0 = V(Q[4] - Q[0]).normalized(); M_ = Kit.frame(V(Q[0]) + t0 * 0.018 + V(U2[0]) * 0.0060, V(U2[0]), t0); k.prism(g, 'Strap_Rear_Plate', M_, rr(0.030, 0.0295, 0.012, 4), -0.0075, 0.0032, 'gold', bev=0.0012, lo_bev=False); k.rivets(g, 'Strap_Rear_Rivets', [(M_ @ V((0.018 * a, 0.0175 * b, 0.0030)), U2[0]) for a, b in ((1, 1), (1, -1), (-1, 1), (-1, -1))], 0.0046, 'steel')
        C.info('correas')

    @staticmethod
    def ear(ax, run, n):
        """Oreja de la bisagra en el plano (run, n): base ancha y cabeza redonda a 26 mm. En el marco (X = run, Y = ax x run)."""
        sg = 1 if ax.cross(run).dot(n) > 0 else -1; pts = [(-0.017, -0.002), (0.017, -0.002), (0.0125, 0.014)] + [(0.0105 * cos(a), 0.026 + 0.0105 * sin(a)) for a in np.linspace(-0.35, pi + 0.35, 8)] + [(-0.0125, 0.014)]; pts = [(x, y * sg) for x, y in pts]; return pts if sg > 0 else pts[::-1]

    def build(self):
        t = time.time()
        for f in (self.hull, self.trims, self.cowl, self.beak, self.lamps, self.pipes, self.tanks, self.hub, self.furnace, self.medallion, self.cockpit, self.handles, self.seat, self.springs, self.pegs, self.pad, self.straps): f()
        for n in ('Saddle_Lo', 'Saddle_Hi'): o = list(self.kit.cols[n].objects); C.ok('%s: %d piezas, %d triángulos' % (n, len(o), C.triangulos(o)))
        bpy.context.scene['gauges'] = json.dumps(self.info); C.info('%.0f s' % (time.time() - t))


if __name__ == '__main__':
    S = Saddle(); S.build(); bpy.data.collections.remove(S.B.col); bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True); C.ok('guardado ' + BLEND)
