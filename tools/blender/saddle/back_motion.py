"""Silla de montar: cuánto se mueve la espalda del Tyrant por debajo de una silla rígida, en todas las animaciones del juego (17-dic-2026).
  node tools/blender/run.mjs tools/blender/saddle/back_motion.py
Para cada forma de sujetarla (a un hueso o a una mezcla), mide en cada fotograma el hueco entre la silla y el lomo, respecto al que hay en reposo.
Positivo = el lomo sube hacia la silla; negativo = se separa. Ejes y escala, como en blockout.py."""
import bpy, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import common as C

K = 0.007238; YS = (-1.60, -1.40, -1.20, -1.00, -0.80, -0.60, -0.40, -0.20, 0.00, 0.20, 0.40, 0.60); BONES = ('spine_01', 'spine_02', 'spine_03', 'spine_04')
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; bpy.ops.import_scene.gltf(filepath=os.path.join(C.RAIZ, 'assets', 'models', 'dragon_tyrant.glb'))
arm = next(o for o in sc.objects if o.type == 'ARMATURE'); ob = bpy.data.objects['SKM_TyrantDragon']


def mesh():
    e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; p = np.empty(len(e.vertices) * 3, np.float32); e.vertices.foreach_get('co', p); M = np.array(ob.matrix_world); return (p.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]) * K


def bones():
    out = {}
    for n in BONES: M = np.array(arm.matrix_world @ arm.pose.bones[n].matrix); U, _, Vt = np.linalg.svd(M[:3, :3]); out[n] = (U @ Vt, M[:3, 3] * K)
    return out


def rigid(a, b):
    """Giro y traslación que mejor llevan los puntos a a los b."""
    ca, cb = a.mean(0), b.mean(0); U, _, Vt = np.linalg.svd((a - ca).T @ (b - cb)); d = np.sign(np.linalg.det(Vt.T @ U.T)); R = Vt.T @ np.diag((1, 1, d)) @ U.T; return R, cb - R @ ca


for b in arm.pose.bones: b.matrix_basis.identity()
arm.animation_data_clear(); bpy.context.view_layer.update(); B0 = bones(); P0 = mesh(); O = B0['spine_02'][1].copy(); P = P0 - O
C.info('envergadura %.1f m, largo %.1f m' % (np.ptp(P[:, 0]), np.ptp(P[:, 1])))
# puntos del lomo: los más altos de cada zona, en el eje y a 18 cm
pts = []
for y in YS:
    for x in (-0.18, 0, 0.18):
        c = np.where((abs(P[:, 0] - x) < 0.11) & (abs(P[:, 1] - y) < 0.12))[0]
        if len(c): pts.append((y, x, c[np.argmax(P[c, 2])]))
ids = np.array([p[2] for p in pts]); yy = np.array([p[0] for p in pts]); con = np.where((P[:, 2] > 0.2) & (abs(P[:, 0]) < 0.35) & (P[:, 1] > -0.95) & (P[:, 1] < 0.55))[0]; C.info('puntos de apoyo: %d' % len(con))
MIX = {'spine_02': (0, 1, 0, 0), 'spine_03': (0, 0, 1, 0), 'mitad 02+03': (0, .5, .5, 0), '01+02+03': (.25, .45, .3, 0), 'apoyo': None}; probe = np.array(((0, -1, .7), (0, .5, .5), (.4, 0, .6), (-.4, 0, .6))) + O
tot = {k: [] for k in MIX}
for a in sorted(bpy.data.actions, key=lambda a: a.name):
    arm.animation_data_create(); arm.animation_data.action = a; arm.animation_data.action_slot = a.slots[0]; f0, f1 = map(int, a.frame_range); rows = {k: [] for k in MIX}
    for f in np.linspace(f0, f1, 25).astype(int):
        sc.frame_set(int(f)); Q = mesh(); B = bones()
        for k, w in MIX.items():
            if w is None: R, t = rigid(P0[con], Q[con])
            else:                                                                             # como la piel: media de a dónde lleva cada hueso cuatro puntos de la silla
                g = sum(wi * ((probe - B0[n][1]) @ B0[n][0] @ B[n][0].T + B[n][1]) for wi, n in zip(w, BONES)); R, t = rigid(probe, g)
            rows[k].append(((Q[ids] - t) @ R)[:, 2] - P0[ids, 2])
    for k in MIX: r = np.array(rows[k]) * 100; tot[k].append((a.name, r))
for k in MIX:
    C.info('=== sujeta a ' + k)
    for n, r in tot[k]: print('     %-12s' % n + ' '.join('%+4.0f/%+3.0f' % (r[:, yy == y].min(), r[:, yy == y].max()) for y in YS))
print('     %-12s' % 'y' + ' '.join('%8.2f' % y for y in YS))
