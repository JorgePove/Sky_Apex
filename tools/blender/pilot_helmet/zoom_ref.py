"""Amplía un trozo de una referencia (para leerla de cerca) y le pinta una rejilla cada 50 px con etiquetas.
Uso: node tools/blender/run.mjs tools/blender/pilot_helmet/zoom_ref.py -- ref_closed_side x0 y0 x1 y1 escala salida.png
(x, y en píxeles de la imagen recortada, con y desde arriba)"""
import bpy, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import common

a = sys.argv[sys.argv.index('--') + 1:]
nombre, x0, y0, x1, y1, k, salida = a[0], int(a[1]), int(a[2]), int(a[3]), int(a[4]), int(a[5]), os.path.abspath(a[6])
REF = os.path.join(common.RAIZ, 'source_assets', 'references', 'pilot_helmet')
im = bpy.data.images.load(os.path.join(REF, nombre + '.png'))
w, h = im.size
px = np.empty(w * h * 4, dtype=np.float32); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)[::-1]   # fila 0 = arriba
t = px[y0:y1, x0:x1]
t = np.repeat(np.repeat(t, k, axis=0), k, axis=1).copy()
H, W = t.shape[:2]
for gx in range((x0 // 50 + 1) * 50, x1, 50):
    X = (gx - x0) * k; t[:, X, :3] = t[:, X, :3] * 0.5 + np.array([1, 0, 0]) * 0.5
    common._texto(t[::-1], X + 2, H - 20, str(gx), (1, 0, 0, 1), 2) if False else None
for gy in range((y0 // 50 + 1) * 50, y1, 50):
    Y = (gy - y0) * k; t[Y, :, :3] = t[Y, :, :3] * 0.5 + np.array([0, 0, 1]) * 0.5
out = t[::-1].copy()                                                     # de vuelta a fila 0 = abajo
for gx in range((x0 // 50 + 1) * 50, x1, 50):
    common._texto(out, (gx - x0) * k + 3, H - 18, str(gx), (1, 0, 0, 1), 3)
for gy in range((y0 // 50 + 1) * 50, y1, 50):
    common._texto(out, 3, H - (gy - y0) * k - 18, str(gy), (0, 0, 1, 1), 3)
res = bpy.data.images.new('z', W, H, alpha=False); res.pixels.foreach_set(out.ravel())
res.filepath_raw = salida; res.file_format = 'PNG'; res.save()
print('ok', salida, W, H)
