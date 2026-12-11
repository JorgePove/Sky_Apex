"""Geometría de la cabeza del piloto: la del mismo cuerpo base CC0 del que sale el traje (encaja sin ajustes), con sus ojos."""
import bpy, os
import numpy as np
from mathutils import Matrix
import common
SRC = os.path.join(common.RAIZ, 'source_assets', 'models', 'human_base_meshes', 'human-base-meshes-bundle-v1.4.1', 'human_base_meshes_bundle.blend')
HEIGHT, SOLE = 1.80, 0.03                                                                   # los de build_body.py
FS = {'eye_l': 2, 'eye_r': 3, 'ear_l': 4, 'ear_r': 5, 'mouth_u': 7, 'mouth_d': 8, 'skull': 17, 'jaw': 22}

def load():
    """Cuerpo base con todos sus niveles de detalle, y la transformación que lo lleva al sitio del piloto."""
    N = 'GEO-body_male_realistic'
    with bpy.data.libraries.load(SRC, link=False) as (a, b): b.objects = [N, N + '.eye.L', N + '.eye.R']
    ob, el, er = b.objects; col = bpy.context.scene.collection
    for o in (ob, el, er): col.objects.link(o)
    bpy.context.view_layer.update(); W = ob.matrix_world.inverted(); rel = [W @ e.matrix_world for e in (el, er)]
    t = ob.copy(); t.data = ob.data.copy(); col.objects.link(t); bpy.context.view_layer.objects.active = t; bpy.ops.object.select_all(action='DESELECT'); t.select_set(True)
    for m in list(t.modifiers):
        if m.type == 'MULTIRES': bpy.ops.object.multires_base_apply(modifier=m.name)
    z = np.empty(len(t.data.vertices) * 3); t.data.vertices.foreach_get('co', z); z = z.reshape(-1, 3)[:, 2]; s = HEIGHT / (z.max() - z.min())
    T = Matrix.Translation((0, 0, SOLE - z.min() * s)) @ Matrix.Scale(s, 4); bpy.data.objects.remove(t)
    eyes = []
    for e, r, n in zip((el, er), rel, ('Eye_L', 'Eye_R')):
        e.parent = None; e.matrix_world = Matrix.Identity(4); e.data = e.data.copy(); e.data.transform(T @ r); e.name = e.data.name = n; eyes.append(e)
    return ob, T, eyes

def level(ob, T, lv, name):
    """Solo la cabeza y el cuello, con `lv` niveles de subdivisión; cada cara recuerda su grupo (face set)."""
    md = next(m for m in ob.modifiers if m.type == 'MULTIRES'); md.levels = md.render_levels = lv; bpy.context.view_layer.update()
    base = np.empty(len(ob.data.polygons), np.int32); ob.data.attributes['.sculpt_face_set'].data.foreach_get('value', base)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); n = len(me.polygons)
    tot = np.array([p.loop_total for p in ob.data.polygons]); k = 4 ** (lv - 1) if lv else 1; fs = np.repeat(base, tot * k) if lv else base
    assert len(fs) == n, (len(fs), n)
    keep = np.isin(fs, list(FS.values())); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    uv = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2); lp = np.empty(len(me.loops), np.int64); me.loops.foreach_get('vertex_index', lp)
    st = np.empty(n, np.int64); me.polygons.foreach_get('loop_start', st); lt = np.empty(n, np.int64); me.polygons.foreach_get('loop_total', lt)
    idx = np.where(keep)[0]; used = np.zeros(len(co), bool); L = [np.arange(st[i], st[i] + lt[i]) for i in idx]; al = np.concatenate(L); used[lp[al]] = True
    new = -np.ones(len(co), np.int64); new[used] = np.arange(used.sum()); m = bpy.data.meshes.new(name)
    M = np.array(T); q = co[used] @ M[:3, :3].T + M[:3, 3]; m.from_pydata(q.tolist(), [], [new[lp[l]].tolist() for l in L]); u = m.uv_layers.new(name='UVMap'); u.data.foreach_set('uv', uv[al].ravel())
    a = m.attributes.new('part', 'INT', 'FACE'); a.data.foreach_set('value', fs[idx].astype(np.int32)); m.polygons.foreach_set('use_smooth', np.ones(len(idx), bool)); m.update(); bpy.data.meshes.remove(me)
    o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); return o
