"""Superdirigible: construye el modelo entero por código a partir de las láminas de source_assets/references/super_airship/.

  node tools/blender/run.mjs tools/blender/super_airship/build_ship.py -- [opciones]
    --only Hull,Decks       solo esas colecciones (para probar rápido)
    --parts hull,towers     solo esos módulos
    --shots side,top,front,persp    comparaciones con las láminas (referencia arriba, modelo abajo)
    --crop x0,y0,x1,y1      recorte de la lámina para --shots; --scale 2 lo amplía; --mode stack|side|blend
    --look a,s,h,dx,dy,dz,dist[,lente]   primer plano libre (se puede repetir)
    --engine wb|eevee|cycles   motor de los renders (wb = Workbench, rápido)
    --save                  guarda Proyectos\\super_airship.blend
    --stats                 triángulos por colección y por objeto
    --hide Pieza1,Pieza2    quita esas piezas (para ver qué hay detrás)
    --energy orange|blue    color de la energía de los cañones
    --aim a,s,h             los cañones apuntan a ese punto (prueba de los ejes de giro)
    --check [loose|rays|turrets]    piezas sueltas, caras del revés y superficies que se pisan, hueco de los cañones al girar
Los renders salen en tools/blender/output/super_airship/."""
import bpy, os, sys, time, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import kit, materials, review
from kit import S

PARTS = ['hull', 'decks', 'towers', 'castle', 'stern', 'sails', 'fins', 'weapons', 'bow', 'ornaments', 'turrets']
OUT = os.path.join(os.environ.get('SKY_SALIDA', os.path.join(HERE, '..', 'output')), 'super_airship')
PROJ = os.environ.get('BLENDER_PROYECTOS', OUT)

def args():
    v = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; o = {'look': []}; i = 0
    while i < len(v):
        k = v[i].lstrip('-'); flag = i + 1 >= len(v) or v[i + 1].startswith('--')
        if flag: o[k] = True; i += 1
        else:
            if k == 'look': o['look'].append(v[i + 1])
            else: o[k] = v[i + 1]
            i += 2
    return o

def construct(o):
    """Construye el barco en una escena vacía (también lo usa export_unity.py)."""
    t0 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.unit_settings.system = 'METRIC'
    root = bpy.data.collections.new('Super_Airship'); sc.collection.children.link(root); kit.COLL['Super_Airship'] = root
    materials.build(os.path.join(PROJ, 'super_airship_textures'), o.get('energy', 'orange'))
    if 'only' in o: kit.ONLY = set(o['only'].split(','))
    for p in (o['parts'].split(',') if 'parts' in o else PARTS):
        if not os.path.exists(os.path.join(HERE, p + '.py')): continue
        t = time.time(); importlib.import_module(p).build(); print('  %-10s %.1f s' % (p, time.time() - t), flush=True)
    print('construido en %.1f s, %d objetos' % (time.time() - t0, len(bpy.data.objects)), flush=True)
    for ob in list(bpy.data.objects):                                        # --hide Nombre1,Nombre2: quita piezas para ver lo de detrás
        if 'hide' in o and ob.name in o['hide'].split(','): bpy.data.objects.remove(ob)

def main():
    o = args(); os.makedirs(OUT, exist_ok=True); construct(o)
    if 'aim' in o:
        t = bpy.data.objects['Turrets_Target']; t.location = kit.TO_WORLD @ kit.P(*(float(x) for x in o['aim'].split(','))); t['aim'] = 1.0; t.update_tag()
    if 'stats' in o:
        n = kit.tri_count(); by = {}
        for ob in bpy.data.objects:
            if ob.type == 'MESH' and ob.users_collection: by.setdefault(ob.users_collection[0].name, []).append((n.get(ob.name, 0), ob.name))
        for c, l in sorted(by.items(), key=lambda x: -sum(q[0] for q in x[1])):
            print('%-12s %8d tri  %s' % (c, sum(q[0] for q in l), ', '.join('%s %d' % (b, a) for a, b in sorted(l, reverse=True)[:6])))
        print('TOTAL %d triángulos' % sum(n.values()))
    if 'check' in o:
        import check; check.run(o['check'] if isinstance(o['check'], str) else 'all')
    if 'save' in o:
        import finish; finish.prepare(); f = os.path.join(PROJ, 'super_airship.blend'); bpy.ops.wm.save_as_mainfile(filepath=f, compress=True); print('guardado', f, flush=True)
    kind = o.get('engine', 'wb'); smp = int(o.get('samples', 32 if kind != 'cycles' else 64)); scale = float(o.get('scale', 1)); crop = tuple(int(float(x)) for x in o['crop'].split(',')) if 'crop' in o else None
    if 'shots' in o or o['look']: review.engine(kind, smp)
    for v in (o['shots'].split(',') if 'shots' in o else []):
        t = time.time(); f = os.path.join(OUT, '%s%s.png' % (o.get('tag', ''), v)); review.compare(v, f, crop, scale, o.get('mode', 'stack')); print('render', f, '%.1f s' % (time.time() - t), flush=True)
    for i, l in enumerate(o['look']):
        q = [float(x) for x in l.split(',')]; review.look(q[0:3], q[3:6], q[6], q[7] if len(q) > 7 else 50); f = os.path.join(OUT, '%slook%d.png' % (o.get('tag', ''), i)); w, h = (int(x) for x in o.get('res', '1400,900').split(','))
        t = time.time(); review.render(f, w, h); print('render', f, '%.1f s' % (time.time() - t), flush=True)

if __name__ == '__main__': main()
