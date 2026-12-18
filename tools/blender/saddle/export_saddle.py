"""Silla de montar: la v1 (saddle.blend) para Unity, bloque 1 (18-dic-2026): verla en el juego tal cual, con colores planos, antes de hornear.
  node tools/blender/run.mjs tools/blender/saddle/export_saddle.py
Lee <BLENDER_PROYECTOS>/saddle.blend (no lo cambia) y deja allí:
  saddle_v1.fbx   una sola malla («TyrantSaddle») con todas las piezas, un material por cada uno de la v1, normales y tres UV:
                  la 0, la de la pieza (o ceros); la 1, «Attach»: u = número de pieza, v = cómo va sujeta (ver MODES); y la 2, «Follow»:
                  u = cuánto sigue a la piel del dragón (solo «tether»).
  saddle_v1.json  las piezas (nombre, modo), los colores planos de cada material y medidas del Tyrant en reposo para comprobar en Unity
                  que los dos marcos casan (caja y altura del lomo en unos puntos).
Los pesos no se calculan aquí: los pone el constructor de Unity (TyrantSaddleBuilder) con la piel del Tyrant de Unity.
Ejes, los de blockout.py: spine_02 (en reposo) en el origen, morro en -Y, Z arriba, +X a la izquierda del dragón, metros, a la escala del juego."""
import bpy, os, sys, json
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import common as C

BLEND = os.path.join(C.PROYECTOS, 'saddle.blend'); FBX = os.path.join(C.PROYECTOS, 'saddle_v1.fbx'); JSON = os.path.join(C.PROYECTOS, 'saddle_v1.json')

# cómo va sujeta cada pieza (v de la UV «Attach»); lo que no esté aquí, rígido
MODES = ('rigid', 'pad', 'shell', 'strap', 'tether')
#  rigid: pesos fijos para toda la pieza (los de la espalda bajo su centro): no se deforma, va «por tramos» como una armadura
#  pad:   la base de cuero y lo que va cosido a ella: los pesos de la piel justo debajo de cada vértice (sigue a la piel)
#  shell: piezas largas apoyadas en la base (casco, faldones, molduras, remaches): pesos de la espalda bajo cada vértice, suavizados
#  strap: las cinchas, que bajan por los costados: los pesos de la piel más cercana en 3D
#  tether: las correas de delante, ancladas al chasis (18-dic): arriba van con la silla y, hacia abajo, cada vez más con la piel (atributo «Follow»)
PREFIX = (('Pad_', 'pad'), ('Strap_Front', 'tether'), ('Strap', 'strap'), ('Saddle_Hull', 'shell'), ('Hull_Skirt', 'shell'), ('Hull_Trim', 'shell'), ('Hull_Rivets', 'shell'),
          ('Deck_Trim', 'shell'), ('Cowl_Rivets', 'shell'))

# colores planos de los materiales de la v1 (build_saddle.materials: mezcla del color base y el gastado; color lineal; rugosidad media)
FLAT = {
    'Lacquer_Black':    dict(color=(0.040, 0.036, 0.030), metal=0.35, rough=0.38),
    'Gunmetal_Plates':  dict(color=(0.13, 0.127, 0.123), metal=0.9, rough=0.32),
    'Brass_Gold':       dict(color=(0.53, 0.36, 0.13), metal=1.0, rough=0.30),
    'Copper':           dict(color=(0.53, 0.21, 0.10), metal=1.0, rough=0.32),
    'Steel_Worn':       dict(color=(0.14, 0.13, 0.12), metal=0.9, rough=0.45),
    'Iron_Dark':        dict(color=(0.07, 0.06, 0.052), metal=0.8, rough=0.5),
    'Hose_Rubber':      dict(color=(0.030, 0.025, 0.020), metal=0.0, rough=0.6),
    'Leather_Base':     dict(color=(0.13, 0.042, 0.022), metal=0.0, rough=0.6),
    'Leather_Strap':    dict(color=(0.087, 0.041, 0.022), metal=0.0, rough=0.6),
    'Leather_Oxblood':  dict(color=(0.20, 0.047, 0.035), metal=0.0, rough=0.5),
    'Leather_Quilted':  dict(color=(0.20, 0.040, 0.030), metal=0.0, rough=0.5),
    'Fur_Sheepskin':    dict(color=(0.59, 0.54, 0.46), metal=0.0, rough=0.95),
    'Black':            dict(color=(0.008, 0.007, 0.006), metal=0.0, rough=0.6),
    'Lamp_Amber':       dict(color=(1.0, 0.55, 0.15), metal=0.0, rough=0.15, emission=(1.0, 0.46, 0.08), emission_strength=4.0),
    'Furnace_Ember':    dict(color=(1.0, 0.30, 0.05), metal=0.0, rough=0.4, emission=(1.0, 0.26, 0.03), emission_strength=3.0),
    'Gauge_Bowl':       dict(color=(0.012, 0.011, 0.010), metal=0.2, rough=0.28),
    'Glass_Gauge':      dict(color=(0.0015, 0.0015, 0.0015), metal=0.0, rough=0.05, alpha=0.10),      # (claro, al sol parecía una esfera blanca: oscuro se lee vacío)
}


def mode_of(name):
    return next((m for p, m in PREFIX if name.startswith(p)), 'rigid')


def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND); dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene
    src = [o for o in bpy.data.collections['Saddle'].all_objects if o.type == 'MESH']
    pieces, copies = [], []
    for i, o in enumerate(src):
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); me.transform(o.matrix_world)
        mode = mode_of(o.name); n = max(1, len(me.vertices)); c = sum((v.co for v in me.vertices), V()) / n
        pieces.append(dict(name=o.name, mode=mode, centre=[round(c.x, 4), round(c.y, 4), round(c.z, 4)]))   # (en Unity, para saber cómo llegan los ejes)
        while len(me.uv_layers) > 1: me.uv_layers.remove(me.uv_layers[-1])
        if not me.uv_layers: me.uv_layers.new(name='UVMap')
        me.uv_layers[0].name = 'UVMap'; at = me.uv_layers.new(name='Attach'); data = [i, MODES.index(mode)] * len(me.loops); at.data.foreach_set('uv', data)
        fa = me.attributes.get('Follow'); f = [a.value for a in fa.data] if fa else None
        if mode == 'tether' and f is None: raise SystemExit('%s: sin «Follow»' % o.name)
        fo = me.uv_layers.new(name='Follow'); fo.data.foreach_set('uv', [c for l in me.loops for c in (f[l.vertex_index] if f else 0.0, 0.0)])
        ob = bpy.data.objects.new('P_%03d' % i, me); sc.collection.objects.link(ob); copies.append(ob)
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in copies: o.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]; bpy.ops.object.join(); saddle = bpy.context.view_layer.objects.active; saddle.name = saddle.data.name = 'TyrantSaddle'
    mats = [s.material.name for s in saddle.material_slots]; missing = [m for m in mats if m not in FLAT]
    if missing: C.aviso('materiales sin color plano: %s' % missing)
    n = sum(len(p.vertices) - 2 for p in saddle.data.polygons); C.ok('silla: %d piezas, %d triángulos, %d vértices, %d materiales' % (len(pieces), n, len(saddle.data.vertices), len(mats)))
    for o in bpy.context.view_layer.objects: o.select_set(o == saddle)
    bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={'MESH'}, apply_scale_options='FBX_SCALE_ALL', axis_forward='-Z', axis_up='Y',
                             mesh_smooth_type='OFF', use_tspace=False, path_mode='STRIP', bake_anim=False)
    C.ok('FBX: %s (%.1f MB)' % (FBX, os.path.getsize(FBX) / 1e6))

    # el Tyrant en reposo de saddle.blend (el de build_reference.py), para comprobar en Unity que los marcos casan
    ref = bpy.data.objects['Tyrant_Neutral']; me = ref.data; me.calc_loop_triangles(); M = ref.matrix_world
    vs = [M @ v.co for v in me.vertices]; bv = BVHTree.FromPolygons([tuple(v) for v in vs], [tuple(t.vertices) for t in me.loop_triangles])
    lo = [min(v[k] for v in vs) for k in range(3)]; hi = [max(v[k] for v in vs) for k in range(3)]
    probes = []
    for x, y in ((0, -1.6), (0, -1.0), (0, -0.5), (0, 0.0), (0, 0.5), (0.3, -0.8), (-0.3, -0.8), (0.4, 0.2), (-0.4, 0.2)):
        h = bv.ray_cast(V((x, y, 6)), V((0, 0, -1)))[0]; probes.append(dict(x=x, y=y, z=round(h.z, 4) if h else None))
    sv = [v.co for v in saddle.data.vertices]; slo = [min(v[k] for v in sv) for k in range(3)]; shi = [max(v[k] for v in sv) for k in range(3)]
    flat = []
    for m in mats:
        f = dict(color=(1, 0, 1), metal=0.0, rough=0.5, emission=(0, 0, 0), emission_strength=0.0, alpha=1.0); f.update(FLAT.get(m, {})); f['name'] = m; flat.append(f)
    # (listas y no diccionarios: lo lee JsonUtility)
    info = dict(fbx=os.path.basename(FBX), axes='blender: morro -Y, Z arriba, +X izquierda del dragón; origen spine_02 en reposo', modes=list(MODES),
                pieces=pieces, materials=flat, saddle_min=[round(x, 4) for x in slo], saddle_max=[round(x, 4) for x in shi],
                tyrant=dict(vertices=len(me.vertices), bbox_min=[round(x, 4) for x in lo], bbox_max=[round(x, 4) for x in hi], dorsal=probes))
    with open(JSON, 'w', encoding='utf-8') as f: json.dump(info, f, ensure_ascii=False, indent=1)
    C.ok('JSON: %s' % JSON); C.info('Tyrant en reposo: caja %s - %s; lomo %s' % (info['tyrant']['bbox_min'], info['tyrant']['bbox_max'], [(p['y'], p['z']) for p in probes[:5]]))


main()
