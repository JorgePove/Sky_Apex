"""Renders de entrega del superdirigible, a partir del .blend guardado (con su luz y su resplandor).

  node tools/blender/run.mjs tools/blender/super_airship/shots.py -- <carpeta de salida> [vista ...]
    side, top, front, persp       lámina y modelo juntos (compare_*.png)
    bow, castle, stern, belly...  planos libres (render_*.png); la lista está en LOOKS
Sin vistas, las hace todas."""
import bpy, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import review

# objetivo (a, s, h) · dirección hacia la cámara (s, a, h) · distancia · lente
LOOKS = {'hero': ((1010, 0, 40), (1, 1.05, 0.42), 2750, 50), 'bow': ((1740, 0, -40), (0.85, 1, 0.28), 700, 45), 'castle': ((590, 0, 120), (0.85, 1, 0.42), 860, 45),
         'stern': ((640, 0, 90), (0.62, -1, 0.16), 2050, 45), 'belly': ((980, 0, -90), (0.9, 0.55, -0.5), 1900, 50), 'tower': ((965, 250, -30), (1, 0.42, 0.22), 640, 45),
         'cannons': ((1480, 40, -20), (1, 0.42, 0.38), 560, 45), 'deck': ((960, 0, 0), (0.75, 1, 0.95), 1150, 45)}


def main():
    a = sys.argv[sys.argv.index('--') + 1:]; out = os.path.abspath(a[0]); names = a[1:] or [*review.VIEWS, *LOOKS]; os.makedirs(out, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(os.environ['BLENDER_PROYECTOS'], 'super_airship.blend'), load_ui=False)
    for n in names:
        t = time.time()
        if n in review.VIEWS: f = os.path.join(out, 'compare_%s.png' % n); review.compare(n, f, mode='stack' if n in ('side', 'top') else 'side')
        else: tg, d, dist, lens = LOOKS[n]; review.look(tg, d, dist, lens); f = os.path.join(out, 'render_%s.png' % n); review.render(f, 1920, 1080)
        print('render', f, '%.1f s' % (time.time() - t), flush=True)


main()
