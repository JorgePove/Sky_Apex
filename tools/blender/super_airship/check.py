"""Revisión de la geometría del superdirigible: piezas sueltas, caras vistas del revés, superficies que se pisan y triángulos nulos.
Se lanza con build_ship.py --check (todo en unidades de trazado: 1 = 0,52 m)."""
import bpy, time
import numpy as np
from collections import Counter, defaultdict
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from kit import S, A0, H0

OPEN = ('Sail_', 'Flame', 'Engine_Flames', 'Cannon_Flames')                       # membranas y llamas: se ven por las dos caras a propósito


def soup():
    """Todos los triángulos ya con modificadores, en unidades de trazado, con el objeto de cada uno."""
    dg = bpy.context.evaluated_depsgraph_get(); T, O, names = [], [], []
    for ob in bpy.data.objects:
        if ob.type != 'MESH': continue
        ev = ob.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles(); n = len(me.loop_triangles)
        if n:
            co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); ix = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('vertices', ix)
            M = np.array(ob.matrix_world); co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; T.append(co[ix].reshape(-1, 3, 3) / S); O.append(np.full(n, len(names), np.int32)); names.append(ob.name)
        ev.to_mesh_clear()
    return np.concatenate(T), np.concatenate(O), names


def loose(T, O, names, cell=1.6):
    """Grupos de celdas ocupadas que no tocan al resto del barco."""
    ed = np.linalg.norm(T - np.roll(T, 1, 1), axis=2).max(1); n = np.maximum(1, np.ceil(ed / cell * 1.3)).astype(int); P, W = [], []
    for k in np.unique(n):
        I = np.nonzero(n == k)[0]; ij = np.array([(i, j) for i in range(k + 1) for j in range(k + 1 - i)], float) / k; b = np.column_stack([1 - ij.sum(1), ij]); C = max(1, 4000000 // len(b))
        for s in range(0, len(I), C):
            J = I[s:s + C]; q = np.floor(np.einsum('bk,nkd->nbd', b, T[J]).reshape(-1, 3) / cell).astype(np.int64) + 2048; key = (q[:, 0] << 26) | (q[:, 1] << 13) | q[:, 2]; key, f = np.unique(key, return_index=True); P.append(key); W.append(O[J][f // len(b)])
    key = np.concatenate(P); own = np.concatenate(W); key, f = np.unique(key, return_index=True); own = own[f]; lab = np.zeros(len(key), np.int32); off = np.array([(x << 26) + (y << 13) + z for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z], np.int64); cur = 0
    while True:
        rest = np.nonzero(lab == 0)[0]
        if not len(rest): break
        cur += 1; fr = rest[:1]; lab[fr] = cur
        while len(fr):
            nb = np.unique((key[fr][:, None] + off[None]).ravel()); i = np.searchsorted(key, nb); i[i == len(key)] = 0; ok = i[key[i] == nb]; fr = ok[lab[ok] == 0]; lab[fr] = cur
    cnt = np.bincount(lab); main = cnt.argmax(); out = []
    for c in range(1, cur + 1):
        if c == main: continue
        I = lab == c; k = key[I]; q = np.stack([k >> 26, (k >> 13) & 8191, k & 8191], 1) - 2048; lo, hi = q.min(0) * cell, (q.max(0) + 1) * cell; out.append((int(I.sum()), Counter(names[o] for o in own[I]).most_common(1)[0][0], lo, hi))
    print('sueltos: %d grupos (de %d celdas)' % (len(out), len(key))); seen = Counter()
    for n_, nm, lo, hi in sorted(out, key=lambda r: -r[0]):
        seen[nm] += 1
        if seen[nm] <= 4: print('   %-26s %5d celdas  s %.0f..%.0f  a %.0f..%.0f  h %.0f..%.0f' % (nm, n_, lo[0], hi[0], lo[1] + A0, hi[1] + A0, lo[2] + H0, hi[2] + H0))


def rays(T, O, names, step=3.2):
    """Rayos paralelos desde 18 direcciones: primera cara vista del revés y pares de caras que se pisan."""
    nv = np.arange(len(T) * 3).reshape(-1, 3); bvh = BVHTree.FromPolygons(T.reshape(-1, 3).tolist(), nv.tolist(), all_triangles=True); nor = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
    lo, hi = T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0); c = V((lo + hi) / 2); R = np.linalg.norm(hi - lo) / 2; back, zf, tot, where = Counter(), Counter(), Counter(), defaultdict(list); op = {i for i, n in enumerate(names) if n.startswith(OPEN)}; rng = np.random.default_rng(1)
    dirs = [V(d).normalized() for d in ((1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1), (1, 1, .5), (1, -1, .5), (1, 1, -.5), (1, -1, -.5), (1, .3, .8), (1, -.3, -.8), (.3, 1, .4), (.3, -1, .4), (.5, .5, 1), (.5, -.5, 1))]
    for d in dirs:
        u = d.orthogonal().normalized(); v = d.cross(u); st = step * 2.4
        for i in np.arange(-R, R, st):
            for j in np.arange(-R, R, st):
                o = c + u * (i + rng.random() * st) + v * (j + rng.random() * st) + d * (R + 10); p, n, f, dist = bvh.ray_cast(o, -d); g = 0
                while f is not None and O[f] in op and g < 8: p, n, f, dist = bvh.ray_cast(p - d * .02, -d); g += 1
                if f is None: continue
                k = names[O[f]]; tot[k] += 1; nd = float(nor[f] @ np.array(d))
                if nd < -.02:
                    back[k] += 1
                    if len(where[k]) < 400: where[k].append((*(round(x) for x in (p.y + A0, p.x, p.z + H0)), '%+d%+d%+d' % tuple(round(x) for x in d / max(abs(x) for x in d)), 'n %.1f %.1f %.1f' % (nor[f][1], nor[f][0], nor[f][2])))
                if abs(nd) > .15:
                    p2, n2, f2, d2 = bvh.ray_cast(p - d * 1e-3, -d)
                    if f2 is not None and d2 < .045 and abs(float(nor[f] @ nor[f2])) > .995 and O[f2] not in op: zf[tuple(sorted((k, names[O[f2]])))] += 1; where[tuple(sorted((k, names[O[f2]])))].append(tuple(round(x) for x in (p.y + A0, p.x, p.z + H0)))
    print('rayos con impacto: %d' % sum(tot.values())); print('caras del revés:')
    for k, n in back.most_common(28):
        if n > 2: print('   %-26s %5d de %5d (%.0f %%)  (a, s, h) desde, normal: %s' % (k, n, tot[k], 100 * n / tot[k], ' · '.join('%d,%d,%d %s %s' % w for w in where[k][::max(1, len(where[k]) // 4)][:4])))
    print('superficies que se pisan:')
    for k, n in zf.most_common(24):
        if n > 2: print('   %-26s / %-26s %4d  %s' % (*k, n, where[k][:3]))


# ------------------------------------------------------------------------------------------------ cañones
def gun_proxy(ball):
    """Envolvente del cañón (unos 200 triángulos) para probar el giro: tubo, cuerpo, agarres y tapones."""
    from kit import Geo, revolve, cbox, Matrix
    from turrets import TIP, BALL_OUT
    g = Geo(); r = lambda q: g.join(revolve([(b, a) for a, b in q], 16, (0, 0, 0), (0, 1, 0), (0, 0, 1)))
    if ball: r([(d + BALL_OUT, b) for d, b in ((TIP + 1, .1), (61, 8.4), (61, 11.5), (17, 11.5), (17, 13.5), (15, 13.5), (15, .1))]); return g
    r([(TIP + 1, .1), (61, 8.4), (61, 11.5), (20, 11.5), (20, 13.5), (14.8, 13.5), (14.8, 12.4), (-17, 12.9), (-26, 10.8), (-30.2, 7.9), (-30.8, .1)])
    for c, d in (((0, 11, 18.8), (6.8, 14, 14.6)), ((0, -8.2, 19.5), (6.8, 14, 14.6)), ((0, -13.2, 12), (24.4, 5.6, 6.6))): g.join(cbox(Matrix.Translation(c), *d))
    return g


def turrets(T, O, names, dy=10, dp=5):
    """Cada cañón se gira por todo su recorrido y se cruza con el barco: qué elevaciones quedan libres en cada giro, y con qué choca."""
    from turrets import RIG
    from kit import Matrix, rad, A0, H0, S
    own = lambda n: n.endswith(('_Yaw', '_Pitch')) and n.startswith('Turret_'); mov = {i for i, n in enumerate(names) if own(n)}; keep = ~np.isin(O, list(mov)); cen = T.mean(1)
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes['Turret_Fork']; fv = np.array([v.co[:] for v in me.vertices]) / S; me.calc_loop_triangles(); ft = [tuple(t.vertices) for t in me.loop_triangles]
    for name, (R, zp, yaw, pitch) in RIG.items():
        if name.endswith('_Port'): continue
        c = R.translation; near = keep & (np.abs(cen - np.array(c)).max(1) < 125); ball = zp == 0
        if ball: near &= O != names.index(name)                                                 # el aro de la esfera la ciñe a propósito
        t = T[near]; own_ = O[near]; st = BVHTree.FromPolygons(t.reshape(-1, 3).tolist(), np.arange(len(t) * 3).reshape(-1, 3).tolist(), all_triangles=True); g = gun_proxy(ball); hits = Counter(); rows = {}; f = [tuple(q) for q in g.f]
        ys = range(-180, 180, dy) if yaw is None else range(-120, 121, dy)
        for y in ys:
            Y = R @ Matrix.Rotation(rad(y), 4, 'Z')
            if not ball:
                b = BVHTree.FromPolygons((fv @ np.array(Y.to_3x3()).T + np.array(Y.translation)).tolist(), ft, all_triangles=True); k = [q for p_, q in b.overlap(st) if names[own_[q]] != name]
                if k: hits['plataforma con ' + names[own_[k[0]]]] += 1
            free = []
            for p in range(-30, 91, dp):
                M = Y @ Matrix.Translation((0, 0, zp)) @ Matrix.Rotation(rad(p), 4, 'X'); b = BVHTree.FromPolygons([M @ v for v in g.v], f); k = b.overlap(st)
                if not k: free.append(p)
                elif (yaw is None or yaw[0] <= y <= yaw[1]) and pitch[0] <= p <= pitch[1]: hits[names[own_[k[0][1]]]] += 1
            rows.setdefault(tuple(free), []).append(y)
        def span(v): 
            if not v: return 'nada'
            o = []; a = b = v[0]
            for x in list(v[1:]) + [None]:
                if x is not None and x - b == dp: b = x; continue
                o.append('%d..%d' % (a, b)); a = b = x
            return ' y '.join(o)
        print('%-28s giro %s, elevación %s' % (name, yaw or 'libre', pitch)); print('     choques dentro de sus topes: %s' % (dict(hits.most_common(6)) or 'ninguno'))
        for v, y in sorted(rows.items(), key=lambda r: r[1][0]): print('     giro %s: libre %s' % (','.join(map(str, y)), span(v)))


def run(only='all'):
    t = time.time(); T, O, names = soup(); a = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2; bad = Counter(names[o] for o in O[a < 1e-7]); print('triángulos: %d · nulos: %d %s' % (len(T), int((a < 1e-7).sum()), bad.most_common(8))); print('malla %.1f s' % (time.time() - t), flush=True)
    if only in ('all', 'loose'): loose(T, O, names); print('sueltos %.1f s' % (time.time() - t), flush=True)
    if only in ('all', 'rays'): rays(T, O, names); print('rayos %.1f s' % (time.time() - t), flush=True)
    if only in ('all', 'turrets'): turrets(T, O, names); print('cañones %.1f s' % (time.time() - t), flush=True)
