"""Retarget Universal Animation Library (Quaternius, CC0) clips onto Wolx's Tripo rig.

Blender headless (Blender 4.x, run from the repo root; not executed yet):

  blender -b --factory-startup -P tools/retarget_ual_wolx.py -- --out .tmp/ual-retarget/wolx_ual.glb

Options after `--`:
  --out PATH         output GLB (required). Refuses assets/Models/wolx.glb unless --overwrite-wolx.
  --wolx PATH        target rig (default assets/Models/wolx.glb; only read).
  --ual PATH         UAL GLB, repeatable (default UAL1_Standard.glb + UAL2_Standard.glb, no _RM).
  --clip OUT=SRC     clip to bake, repeatable; SRC may chain clips with '+'. Default: DEFAULT_CLIPS.
  --drop NAME        remove an existing Wolx clip from the export, repeatable (default: keep all).
  --no-fingers       leave Wolx fingers in local rest pose, with the hands still retargeted.
  --list             print the clips of every input and exit (still needs no --out).

Method: for every mapped bone the source's world-space rotation delta from its rest pose is
applied on top of the Wolx rest pose pre-rotated (swing) so its bone direction matches the UAL
T-pose; this corrects Wolx's A-pose. Unmapped bones (twist, share, facial, Pelvis, BoneRoot)
stay in rest and follow their parents. Only vertical hip motion is kept, scaled by hip height,
so baked clips carry no horizontal root motion.
"""
import argparse
import os
import sys

import bpy
from mathutils import Quaternion, Vector

UAL_DIR = 'assets/animation-packs'
DEFAULT_UAL = [
    f'{UAL_DIR}/Universal Animation Library[Standard]/Unreal-Godot/UAL1_Standard.glb',
    f'{UAL_DIR}/Universal Animation Library 2[Standard]/Unreal-Godot/UAL2_Standard.glb',
]
DEFAULT_WOLX = 'assets/Models/wolx.glb'

# Output clip name -> UAL clip(s). Matches the proposal in .tmp/ual-retarget/inventory.md.
DEFAULT_CLIPS = {
    'ual_idle': 'Idle_Loop',
    'ual_walk': 'Walk_Loop',
    'ual_run': 'Sprint_Loop',
    'ual_box1': 'Punch_Jab',
    'ual_box2': 'Punch_Cross',
    'ual_box3': 'Melee_Hook+Melee_Hook_Rec',
    'ual_hit_body': 'Hit_Chest',
    'ual_hit_head': 'Hit_Head',
    'ual_leap': 'NinjaJump_Start+NinjaJump_Land',
}

# Wolx bone -> UAL bone.
BONE_MAP = {
    'Hip': 'pelvis', 'Waist': 'spine_01', 'Spine01': 'spine_02', 'Spine02': 'spine_03',
    'NeckTwist01': 'neck_01', 'Head': 'Head',
}
FINGER_MAP = {}
# Wolx bone -> Wolx bone whose head gives its aim for the rest-pose swing (UAL side via the map).
AIM = {'Waist': 'Spine01', 'Spine01': 'Spine02', 'Spine02': 'NeckTwist01', 'NeckTwist01': 'Head'}
for S, s in (('L', 'l'), ('R', 'r')):
    BONE_MAP.update({
        f'{S}_Clavicle': f'clavicle_{s}', f'{S}_Upperarm': f'upperarm_{s}',
        f'{S}_Forearm': f'lowerarm_{s}', f'{S}_Hand': f'hand_{s}',
        f'{S}_Thigh': f'thigh_{s}', f'{S}_Calf': f'calf_{s}',
        f'{S}_Foot': f'foot_{s}', f'{S}_ToeBase': f'ball_{s}',
    })
    AIM.update({
        f'{S}_Clavicle': f'{S}_Upperarm', f'{S}_Upperarm': f'{S}_Forearm', f'{S}_Forearm': f'{S}_Hand',
        f'{S}_Hand': f'{S}_Mid1', f'{S}_Thigh': f'{S}_Calf', f'{S}_Calf': f'{S}_Foot', f'{S}_Foot': f'{S}_ToeBase',
    })
    for w, u in (('Thumb', 'thumb'), ('Index', 'index'), ('Mid', 'middle'), ('Ring', 'ring'), ('Pinky', 'pinky')):
        for i in (1, 2, 3):
            FINGER_MAP[f'{S}_{w}{i}'] = f'{u}_0{i}_{s}'
        AIM[f'{S}_{w}1'] = f'{S}_{w}2'
        AIM[f'{S}_{w}2'] = f'{S}_{w}3'
HIP = 'Hip'


def parse_args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    p = argparse.ArgumentParser(prog='retarget_ual_wolx.py')
    p.add_argument('--out')
    p.add_argument('--wolx', default=DEFAULT_WOLX)
    p.add_argument('--ual', action='append')
    p.add_argument('--clip', action='append')
    p.add_argument('--drop', action='append', default=[])
    p.add_argument('--no-fingers', action='store_true')
    p.add_argument('--overwrite-wolx', action='store_true')
    p.add_argument('--list', action='store_true')
    a = p.parse_args(argv)
    a.ual = a.ual or DEFAULT_UAL
    a.clips = dict(c.split('=', 1) for c in a.clip) if a.clip else DEFAULT_CLIPS
    if not a.list:
        if not a.out:
            p.error('--out is required')
        if os.path.realpath(a.out) == os.path.realpath(DEFAULT_WOLX) and not a.overwrite_wolx:
            p.error(f'refusing to overwrite {DEFAULT_WOLX}; pass --overwrite-wolx to allow it')
    return a


def import_glb(path):
    """Import a GLB and return (armature, objects, actions) it created."""
    objs0, acts0 = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(path))
    objs = [o for o in bpy.data.objects if o not in objs0]
    acts = [a for a in bpy.data.actions if a not in acts0]
    arm = next(o for o in objs if o.type == 'ARMATURE')
    return arm, objs, acts


def assign(obj, act):
    ad = obj.animation_data or obj.animation_data_create()
    ad.action = act
    # Blender 4.4+ slotted actions: bind a slot if the assignment did not.
    if act is not None and hasattr(ad, 'action_slot') and ad.action_slot is None and len(getattr(act, 'slots', [])):
        ad.action_slot = act.slots[0]
    return ad


def rot(m):
    return m.to_3x3().normalized().to_quaternion()


def world_head(arm, name):
    return arm.matrix_world @ arm.data.bones[name].head_local


def rest_refs(src, tgt, bone_map):
    """Per mapped bone: inverse source rest world rotation and the swung Wolx rest world rotation."""
    refs = {}
    for t, s in bone_map.items():
        src_rest = rot(src.matrix_world @ src.data.bones[s].matrix_local)
        tgt_rest = rot(tgt.matrix_world @ tgt.data.bones[t].matrix_local)
        swing = Quaternion()
        aim = AIM.get(t)
        # The middle finger defines the hand's rest direction even when it is not animated.
        source_aim = bone_map.get(aim) or FINGER_MAP.get(aim)
        if source_aim and aim in tgt.data.bones and source_aim in src.data.bones:
            dt = world_head(tgt, aim) - world_head(tgt, t)
            ds = world_head(src, source_aim) - world_head(src, s)
            if dt.length > 1e-6 and ds.length > 1e-6:
                swing = dt.normalized().rotation_difference(ds.normalized())
        refs[t] = (src_rest.inverted(), swing @ tgt_rest)
    return refs


def bone_order(arm):
    out = []

    def walk(b):
        out.append(b)
        for c in b.children:
            walk(c)
    for b in arm.data.bones:
        if b.parent is None:
            walk(b)
    return out


def solve_frame(src, tgt, order, bone_map, refs, hip_ratio, hip_rest_z):
    """Return {wolx bone: (basis quaternion, basis location)} for the current scene frame."""
    tgt_inv = rot(tgt.matrix_world).inverted()
    desired = {}
    for t, s in bone_map.items():
        src_rest_inv, tgt_ref = refs[t]
        delta = rot(src.matrix_world @ src.pose.bones[s].matrix) @ src_rest_inv
        desired[t] = tgt_inv @ delta @ tgt_ref
    # vertical-only hip offset (Blender Z up), world space -> armature space
    pelvis = (src.matrix_world @ src.pose.bones[bone_map[HIP]].matrix).translation
    offset = tgt.matrix_world.inverted().to_3x3() @ Vector((0, 0, (pelvis.z - hip_rest_z) * hip_ratio))

    pose_rot, out = {}, {}
    for b in order:
        rest_rel = rot(b.parent.matrix_local.inverted() @ b.matrix_local) if b.parent else rot(b.matrix_local)
        base = pose_rot[b.parent.name] @ rest_rel if b.parent else rest_rel
        if b.name in desired:
            basis = base.inverted() @ desired[b.name]
            pose_rot[b.name] = desired[b.name]
        else:
            basis = Quaternion()
            pose_rot[b.name] = base
        loc = base.inverted() @ offset if b.name == HIP else Vector()
        out[b.name] = (basis, loc)
    return out


def bake(scene, src, tgt, src_acts, name, chain, bone_map, refs, hip_ratio, hip_rest_z):
    order = bone_order(tgt)
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    assign(tgt, act)
    for pb in tgt.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    prev = {}
    frame_out = 0
    for i, clip in enumerate(chain.split('+')):
        sact = src_acts[clip]
        assign(src, sact)
        start, end = (int(round(f)) for f in sact.frame_range)
        for f in range(start + (1 if i else 0), end + 1):  # chained clips share the joint frame
            scene.frame_set(f)
            for bname, (q, loc) in solve_frame(src, tgt, order, bone_map, refs, hip_ratio, hip_rest_z).items():
                if bname in prev and prev[bname].dot(q) < 0:
                    q = -q  # keep quaternion interpolation continuous
                prev[bname] = q
                pb = tgt.pose.bones[bname]
                pb.rotation_quaternion = q
                pb.location = loc
                pb.keyframe_insert('rotation_quaternion', frame=frame_out, group=bname)
                pb.keyframe_insert('location', frame=frame_out, group=bname)
            frame_out += 1
    track = tgt.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, 0, act)
    track.mute = True
    print(f'baked {name} <- {chain}: {frame_out} frames ({frame_out / scene.render.fps:.2f}s)')
    return act


def drop_action(tgt, name):
    ad = tgt.animation_data
    if ad:
        for tr in list(ad.nla_tracks):
            if any(st.action and st.action.name == name for st in tr.strips):
                ad.nla_tracks.remove(tr)
        if ad.action and ad.action.name == name:
            ad.action = None
    act = bpy.data.actions.get(name)
    if act:
        bpy.data.actions.remove(act)
        print(f'dropped {name}')


def export(objs, out):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    kw = dict(filepath=os.path.abspath(out), export_format='GLB', use_selection=True, export_animations=True)
    try:
        bpy.ops.export_scene.gltf(**kw, export_animation_mode='ACTIONS')
    except TypeError:  # older exporter without animation modes
        bpy.ops.export_scene.gltf(**kw)
    print(f'exported {out}')


def main():
    a = parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = 24, 1  # wolx.glb clips are authored at 24 fps

    tgt, tgt_objs, tgt_acts = import_glb(a.wolx)
    src, src_objs, src_acts_list = None, [], []
    for path in a.ual:
        arm, objs, acts = import_glb(path)
        src = src or arm  # all UAL packs share one skeleton: evaluate every clip on the first
        src_objs += objs
        src_acts_list += acts
    src_acts = {}
    for act in src_acts_list:  # importer may suffix the object name: "Idle_Loop_Armature"
        src_acts.setdefault(act.name, act)
        src_acts.setdefault(act.name.split('_Armature')[0], act)

    if a.list:
        print('WOLX:', sorted(x.name for x in tgt_acts))
        print('UAL:', sorted(src_acts))
        return

    missing = [c for chain in a.clips.values() for c in chain.split('+') if c not in src_acts]
    if missing:
        raise SystemExit(f'UAL clips not found: {missing}')

    sad = src.animation_data or src.animation_data_create()
    for tr in list(sad.nla_tracks):  # only the assigned action may drive the source
        sad.nla_tracks.remove(tr)
    tad = tgt.animation_data or tgt.animation_data_create()
    tad.action = None

    bone_map = dict(BONE_MAP)
    if not a.no_fingers:
        bone_map.update(FINGER_MAP)
    bone_map = {t: s for t, s in bone_map.items() if t in tgt.data.bones and s in src.data.bones}
    refs = rest_refs(src, tgt, bone_map)
    hip_rest_z = world_head(src, bone_map[HIP]).z
    hip_ratio = world_head(tgt, HIP).z / hip_rest_z

    for name, chain in a.clips.items():
        drop_action(tgt, name)
        bake(scene, src, tgt, src_acts, name, chain, bone_map, refs, hip_ratio, hip_rest_z)
    for name in a.drop:
        drop_action(tgt, name)
    tad.action = None

    for o in src_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    for act in src_acts_list:
        bpy.data.actions.remove(act)
    export(tgt_objs, a.out)


if __name__ == '__main__':
    main()
