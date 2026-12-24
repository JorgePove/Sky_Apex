"""Recorta el fondo crema del emblema del Escuadrón Paladin (conserva las alas y la cinta) y lo deja en PNG con transparencia.
   node tools/blender/run.mjs tools/blender/intro/emblem.py -- original.jpg salida.png [lado]"""
import bpy, sys, numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
side = int(a[2]) if len(a) > 2 else 1000
im = bpy.data.images.load(a[0]); w, h = im.size
px = np.array(im.pixels[:], np.float32).reshape(h, w, 4)[..., :3]
bg = np.median(np.concatenate([px[:40].reshape(-1, 3), px[-40:].reshape(-1, 3)]), axis=0)
# el papel crema: claro y poco saturado; el aro dorado de fuera tiene mucho menos azul
like = (px[..., 2] > 0.60) & (px.min(-1) > 0.55)
fill = np.zeros((h, w), bool); fill[0] = fill[-1] = True; fill[:, 0] = fill[:, -1] = True; fill &= like
def grow(m):
    o = m.copy(); o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]; return o
n = 0
while True:
    m = grow(fill) & like; n += 1
    if m.sum() == fill.sum(): break
    fill = m
# manchas del papel sueltas (motas): todo lo que no toque el emblema es fondo
solid = np.zeros_like(fill); solid[h // 2 - 20:h // 2 + 20, w // 2 - 20:w // 2 + 20] = True; solid &= ~fill
while True:
    m = grow(solid) & ~fill
    if m.sum() == solid.sum(): break
    solid = m
inner = solid
for _ in range(2): inner = ~grow(~inner)          # 2 px hacia dentro: fuera el borde mezclado con el papel
rgb = px * inner[..., None]; known = inner.copy()   # y el color del borde, el de dentro
for _ in range(8):
    acc = np.zeros_like(rgb); cnt = np.zeros((h, w), np.float32)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        k = np.roll(known, (dy, dx), (0, 1)); acc += np.roll(rgb, (dy, dx), (0, 1)) * k[..., None]; cnt += k
    new = (cnt > 0) & ~known; rgb[new] = acc[new] / cnt[new][:, None]; known |= new
al = inner.astype(np.float32)
f = w // side; H, W = h // f * f, w // f * f
def down(x): return x[:H, :W].reshape(H // f, f, W // f, f, -1).mean((1, 3))
al2 = down(al[..., None]); col = down(rgb * known[..., None]) / np.maximum(down(known[..., None].astype(np.float32)), 1e-4)
out = np.concatenate([col, al2], -1).astype(np.float32)
o = bpy.data.images.new('emblem', W // f, H // f, alpha=True); o.alpha_mode = 'STRAIGHT'; o.pixels = out.ravel(); o.filepath_raw = a[1]; o.file_format = 'PNG'; o.save()
print('EMBLEM', n, W // f, H // f, 'opaco', float(al.mean()), 'bg', bg)
