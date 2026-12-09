"""Recorta las dos láminas de referencia del casco (2x2 vistas) en ocho PNG: frente, perfil, detrás y arriba, abierto y cerrado.
Uso: node tools/blender/run.mjs tools/blender/pilot_helmet/crop_refs.py"""
import bpy, os
import numpy as np

RAIZ = os.environ.get('SKY_PROYECTO', os.getcwd())
REF = os.path.join(RAIZ, 'source_assets', 'references', 'pilot_helmet')
VISTAS = [('front', 0, 0), ('side', 1, 0), ('back', 0, 1), ('top', 1, 1)]   # (nombre, columna, fila) desde arriba a la izquierda

for estado in ('open', 'closed'):
    im = bpy.data.images.load(os.path.join(REF, 'helmet_%s.jpg' % estado))
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    hw, hh = w // 2, h // 2
    for nombre, c, f in VISTAS:
        y0 = h - (f + 1) * hh                                   # filas de Blender: de abajo arriba
        trozo = px[y0:y0 + hh, c * hw:(c + 1) * hw].copy()
        out = bpy.data.images.new('%s_%s' % (estado, nombre), hw, hh, alpha=False)
        out.pixels.foreach_set(trozo.ravel())
        out.filepath_raw = os.path.join(REF, 'ref_%s_%s.png' % (estado, nombre)); out.file_format = 'PNG'; out.save()
        print('ok', out.filepath_raw)
