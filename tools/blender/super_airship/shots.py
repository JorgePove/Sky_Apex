"""Renders de entrega del superdirigible, a partir del .blend guardado (con su luz y su resplandor).

  node tools/blender/run.mjs tools/blender/super_airship/shots.py -- <carpeta de salida> [vista ...]
    side, top, front, persp       lámina y modelo juntos (compare_*.png)
    bow, castle, stern, belly...  planos libres (render_*.png); la lista está en LOOKS
    turret                        el cañón solo, junto a su referencia (compare_turret.png)
    aim                           todos los cañones apuntan a un punto (render_aim.png)
    colors                        la energía de los cañones en naranja y en azul (compare_colors.png)
Sin vistas, las hace todas."""
import bpy, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import numpy as np
from mathutils import Vector as V
import kit, materials, review
from kit import P, S, TO_WORLD

# objetivo (a, s, h) · dirección hacia la cámara (s, a, h) · distancia · lente
LOOKS = {'hero': ((1010, 0, 40), (1, 1.05, 0.42), 2750, 50), 'bow': ((1740, 0, -40), (0.85, 1, 0.28), 700, 45), 'castle': ((590, 0, 120), (0.85, 1, 0.42), 860, 45),
         'stern': ((640, 0, 90), (0.62, -1, 0.16), 2050, 45), 'belly': ((980, 0, -90), (0.9, 0.55, -0.5), 1900, 50), 'tower': ((965, 250, -30), (1, 0.42, 0.22), 640, 45),
         'cannons': ((1480, 40, -20), (1, 0.42, 0.38), 560, 45), 'deck': ((960, 0, 0), (0.75, 1, 0.95), 1150, 45),
         'turrets_deck': ((985, 40, 20), (0.75, 1, 0.62), 560, 45), 'turrets_keel': ((1560, 0, -205), (0.6, 0.75, -0.62), 640, 45), 'turrets_side': ((1370, 90, -120), (1, 0.75, 0.22), 860, 45),
         'turret_balcony': ((1352, 110, -128), (0.9, 1, 0.42), 250, 50), 'turret_sphere': ((1168, 0, -222), (0.85, 0.85, -0.3), 260, 50)}
EXTRA = ('turret', 'aim', 'colors')


def recolor(energy):
    """Cambia la energía de los cañones (solo en memoria)."""
    old = {n: bpy.data.materials[n] for n in ('gun_crystal', 'gun_glow')}
    for n, m in old.items(): m.name = n + '_old'
    materials.gun_energy(energy)
    for me in bpy.data.meshes:
        for i, m in enumerate(me.materials):
            for n, q in old.items():
                if m == q: me.materials[i] = kit.MATS[n]

def beside(a, b, out, gap=8):
    """Une dos imágenes, una al lado de la otra y a la misma altura."""
    a, b = review._load(a), review._load(b); h = max(a.shape[0], b.shape[0]); a, b = (review._fit(q, round(q.shape[1] * h / q.shape[0]), h) for q in (a, b)); review._save(np.concatenate([a, np.ones((h, gap, 4), np.float32), b], axis=1), out)


def turret(out):
    """El cañón solo, en los dos ángulos de la referencia, en naranja y en azul."""
    keep = 'Turret_Deck_Center'; hid = [o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith(keep) and not o.hide_render]
    for o in hid: o.hide_render = True
    review.engine('eevee', 64, bg=(.035, .045, .055)); c, rows = (1044, 0, 30), []
    for e in ('orange', 'blue'):
        recolor(e); col = []
        for d in ((-1, .72, .34), (1, -.95, .42)): f = os.path.join(out, 'tmp.png'); review.look(c, d, 158, 50); review.render(f, 1000, 620); col.append(review._load(f))
        rows.append(np.concatenate(col, axis=0))
    m = np.concatenate(rows, axis=1); ref = review._load(os.path.join(review.REFS, 'turrets', 'ref_turret.webp')); h = m.shape[0]; ref = review._fit(ref, round(ref.shape[1] * h / ref.shape[0]), h); os.remove(f)
    review._save(np.concatenate([ref, np.ones((h, 8, 4), np.float32), m], axis=1), os.path.join(out, 'compare_turret.png')); recolor('orange'); review.engine('eevee', 64)
    for o in hid: o.hide_render = False

def aim(out):
    """Con «aim» a 1, los cañones siguen al objetivo hasta donde les dejan sus topes; un trazo une los que lo tienen a tiro."""
    t = bpy.data.objects['Turrets_Target']; old = t.location.copy(); t.location = TO_WORLD @ P(1290, 400, 75); t['aim'] = 1.0; t.update_tag(); bpy.context.view_layer.update(); g = kit.Geo(); on = 0; inv = TO_WORLD.inverted(); tp = inv @ t.location
    for m in [o for o in bpy.data.objects if o.name.startswith('Turret_') and o.name.endswith('_Muzzle')]:
        p = m.matrix_world.translation; ang = (m.matrix_world.to_3x3() @ V((0, 1, 0))).angle(t.location - p)
        if ang < .02: on += 1; g.join(kit.tube([inv @ p, tp], .55, 6))
        print('   %-34s %5.1f° del objetivo' % (m.name[:-7], ang * 57.3))
    g.join(kit.revolve([(.01, -5), (3.5, -3.5), (5, 0), (3.5, 3.5), (.01, 5)], 12, tp)); kit.MATS['gun_glow'] = bpy.data.materials['gun_glow']; o = kit.emit('Aim_Lines', g, 'gun_glow', 'Aim'); print('   a tiro: %d' % on)
    review.look((1300, 110, -25), (.8, .78, .4), 1130, 45); review.render(os.path.join(out, 'render_aim.png'), 1920, 1080); bpy.data.objects.remove(o); t['aim'] = 0.0; t.location = old; t.update_tag(); bpy.context.view_layer.update()

def colors(out):
    f = [os.path.join(out, 'tmp_%s.png' % e) for e in ('orange', 'blue')]
    for e, q in zip(('orange', 'blue'), f): recolor(e); review.look((1372, 90, -110), (1, .72, .2), 560, 45); review.render(q, 1280, 960)
    beside(*f, os.path.join(out, 'compare_colors.png')); recolor('orange'); [os.remove(q) for q in f]


def main():
    a = sys.argv[sys.argv.index('--') + 1:]; out = os.path.abspath(a[0]); names = a[1:] or [*review.VIEWS, *LOOKS, *EXTRA]; os.makedirs(out, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(os.environ['BLENDER_PROYECTOS'], 'super_airship.blend'), load_ui=False)
    for n in names:
        t = time.time()
        if n in EXTRA: globals()[n](out)
        elif n in review.VIEWS: review.compare(n, os.path.join(out, 'compare_%s.png' % n), mode='stack' if n in ('side', 'top') else 'side')
        else: tg, d, dist, lens = LOOKS[n]; review.look(tg, d, dist, lens); review.render(os.path.join(out, 'render_%s.png' % n), 1920, 1080)
        print('render', n, '%.1f s' % (time.time() - t), flush=True)


main()
