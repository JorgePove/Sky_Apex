"""Piloto montado en la silla v1, para Unity (18-dic-2026): la postura de carreras aprobada (race_pose.py), con las manos en los puños y los pies en
los estribos de la v1, quieta (Jorge: «quieto del todo»).
  node tools/blender/run.mjs tools/blender/saddle/export_rider.py
Lee pilot_body_rigged.blend (no lo cambia) y deja en <BLENDER_PROYECTOS>:
  pilot_ride_race.fbx   el esqueleto del piloto (los mismos nodos y opciones que pilot_body_clips.fbx de rig_run.py) con un clip, «ride_race»: la postura
                        en dos fotogramas iguales. En Unity se lee como Generic y se copia a los huesos (sin Animator: la postura es exacta y no cuesta nada).
  pilot_ride_race.json  en el marco de la silla (el de export_saddle.py: spine_02 en reposo en el origen, morro en -Y, Z arriba, +X a la izquierda del
                        dragón, metros): dónde va el origen del rig, los ojos y, para comprobar en Unity que la postura llega bien, las cabezas de algunos
                        huesos (manos, pies, cabeza) y el centro de los puños."""
import bpy, os, sys, json
from mathutils import Vector as V
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import race_pose as RP, fit_test as F
from race_pose import C

FBX = os.path.join(C.PROYECTOS, 'pilot_ride_race.fbx'); JSON = os.path.join(C.PROYECTOS, 'pilot_ride_race.json')
CHECK = ('Hips', 'Head', 'LeftHand', 'RightHand', 'LeftFoot', 'RightFoot', 'LeftLowerArm', 'RightLowerArm', 'LeftLowerLeg', 'RightLowerLeg')
r3 = lambda v: [round(v.x, 5), round(v.y, 5), round(v.z, 5)]


def main():
    rig, seat, _ = F.load(F.NEW_BAR)                                                          # el piloto riggeado, con el casco de la visera nueva
    for x in list(bpy.data.collections['Saddle_Proxy'].objects): bpy.data.objects.remove(x, do_unlink=True)
    o = dict(RP.RACE, bar=F.NEW_BAR); seat.location = (0, F.SEAT_Y, F.SEAT_Z)
    pose, origin, rep = RP.race_pose(o); rig.location = origin; pose.apply(rig); bpy.context.view_layer.update()
    M = rig.matrix_world.copy(); eye = seat.matrix_world @ rep['eyes']
    rot = M.to_quaternion()
    if rot.angle > 1e-4: raise SystemExit('El rig del piloto está girado (%.3f°): el JSON da solo su posición' % rot.to_euler().x)
    bones = {b: r3(M @ rig.pose.bones[b].head) for b in CHECK}
    bar = V((0, -F.NEW_BAR[0], F.NEW_BAR[1]))
    grips = {L: r3(seat.matrix_world @ (V((g.x * s, g.y, g.z)) + bar)) for s, L in ((1, 'Left'), (-1, 'Right')) for g in [RP.GRIP_IN.lerp(RP.GRIP_OUT, 0.47)]}
    info = dict(clip='ride_race', rig_origin=r3(M.translation), eyes=r3(eye), bones=bones, grips=grips,
                torso_deg=round(rep['torso'], 2), gaze_deg=round(rep['gaze'], 2), hands_down_deg=round(rep['hands_down'], 2),
                arm_reach={L: round(rep[L + 'arm'], 3) for L in ('Left', 'Right')}, leg_reach={L: round(rep[L + 'leg'], 3) for L in ('Left', 'Right')})
    C.info('ojos %s, torso %.0f°, mirada %.0f°, manos %.0f° bajo el horizonte; brazos al %.0f %%' % (info['eyes'], rep['torso'], rep['gaze'], rep['hands_down'], rep['Leftarm'] * 100))

    # el clip: la postura quieta en los fotogramas 0 y 1, con el rig en el origen (dónde va, en el JSON)
    rig.parent = None; rig.location = (0, 0, 0); rig.rotation_euler = (0, 0, 0)
    if rig.animation_data: rig.animation_data_clear()
    ad = rig.animation_data_create(); act = bpy.data.actions.new('ride_race'); ad.action = act
    for f in (0, 1): pose.apply(rig, at=f)
    act.use_frame_range = True; act.frame_start, act.frame_end = 0, 1
    ad.action = None; tr = ad.nla_tracks.new(); tr.name = 'ride_race'; tr.strips.new('ride_race', 0, act).extrapolation = 'NOTHING'
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, 1

    empties = [bpy.data.objects.new(n, None) for n in ('Pilot_Body', 'Pilot_Head')]          # los mismos nodos que el modelo (Unity casa las rutas)
    for e in empties: bpy.context.scene.collection.objects.link(e)
    bpy.ops.object.select_all(action='DESELECT')
    for x in [rig] + empties: x.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={'ARMATURE', 'MESH', 'EMPTY'}, apply_scale_options='FBX_SCALE_ALL', axis_forward='-Z', axis_up='Y',
        add_leaf_bones=False, use_armature_deform_only=True, mesh_smooth_type='OFF', use_tspace=False, path_mode='STRIP', bake_anim=True, bake_anim_use_nla_strips=True,
        bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0)
    C.ok('FBX: %s (%.1f MB)' % (FBX, os.path.getsize(FBX) / 1e6))
    with open(JSON, 'w', encoding='utf-8') as f: json.dump(info, f, ensure_ascii=False, indent=1)
    C.ok('JSON: ' + JSON)


if __name__ == '__main__':
    main()
