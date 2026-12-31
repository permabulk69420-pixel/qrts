## The RPG hand rig. Follow either a Touch grip plus analog finger inputs or
## a real wrist and individually tracked phalanges in the XR origin's space.
extends Node3D

const MODELS := [preload("hands/LeftHand.glb"), preload("hands/RightHand.glb")]
const SKIN := preload("hand.gdshader")
const XR_BASES := [
    XRHandTracker.HAND_JOINT_THUMB_METACARPAL,
    XRHandTracker.HAND_JOINT_INDEX_FINGER_PHALANX_PROXIMAL,
    XRHandTracker.HAND_JOINT_MIDDLE_FINGER_PHALANX_PROXIMAL,
    XRHandTracker.HAND_JOINT_RING_FINGER_PHALANX_PROXIMAL,
    XRHandTracker.HAND_JOINT_PINKY_FINGER_PHALANX_PROXIMAL
]
const DIGITS := ["thumb", "index", "middle", "ring", "pinky"]
const WRIST := XRHandTracker.HAND_JOINT_WRIST

class Joint:
    var bone: int
    var xr_id: int
    var digit: int
    var direction: Vector3
    var opened: Quaternion
    var curled: Quaternion
    var closed: Quaternion

var model: Node3D
var skeleton: Skeleton3D
var joints: Array[Joint] = []
var socket: Transform3D
var inverse_palm: Basis
var grip_to_aim := Basis.IDENTITY
var optical := false
var curl := Vector3.ZERO
var tip: int

func setup(side: int) -> void:
    name = "LeftHand" if side == 0 else "RightHand"
    hide()
    model = MODELS[side].instantiate()
    add_child(model)
    skeleton = model.find_child("Skeleton3D", true, false)
    var mesh: MeshInstance3D = skeleton.find_children("*", "MeshInstance3D", false)[0]
    var paint := ShaderMaterial.new()
    paint.shader = SKIN
    var path := "res://player/hands/skin/" + ("left" if side == 0 else "right")
    for map in ["albedo", "normal", "roughness"]:
        paint.set_shader_parameter(map, load("%s_%s.png" % [path, map]))
    mesh.material_override = paint
    mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    mesh.extra_cull_margin = .22
    var player: AnimationPlayer = model.find_child("AnimationPlayer", true, false)
    var prefix := "b_l_" if side == 0 else "b_r_"
    # Include the wrist and pinky metacarpal in the base pose.
    player.play("Open")
    player.advance(player.get_animation("Open").length)
    for digit in DIGITS.size():
        for n in 3:
            var j := Joint.new()
            j.bone = skeleton.find_bone(prefix + DIGITS[digit] + str(n + 1))
            j.xr_id = XR_BASES[digit] + n
            j.digit = digit
            j.opened = skeleton.get_bone_pose_rotation(j.bone)
            j.curled = _key(player.get_animation("Grip"), j.bone, j.opened)
            j.closed = _key(player.get_animation("Fist"), j.bone, j.curled)
            var next := skeleton.get_bone_children(j.bone)[0]
            j.direction = j.opened * skeleton.get_bone_pose_position(next).normalized()
            joints.append(j)
    player.free()
    tip = skeleton.find_bone(prefix + "index_ignore")
    var index := skeleton.get_bone_global_pose(joints[3].bone).origin
    var pinky := skeleton.get_bone_global_pose(joints[12].bone).origin
    inverse_palm = _frame(index, pinky).inverse()
    var grip := skeleton.get_bone_global_rest(skeleton.find_bone(prefix + "grip")).origin
    var basis_fix := Basis(Vector3.BACK, PI * (.5 if side == 0 else -.5))
    socket = Transform3D(basis_fix, -(basis_fix * grip))

func _key(clip: Animation, bone: int, fallback: Quaternion) -> Quaternion:
    for t in clip.get_track_count():
        if clip.track_get_type(t) == Animation.TYPE_ROTATION_3D:
            if clip.track_get_path(t).get_concatenated_subnames() == skeleton.get_bone_name(bone):
                return clip.rotation_track_interpolate(t, clip.length).normalized()
    return fallback

func index_tip() -> Vector3:
    return skeleton.to_global(skeleton.get_bone_global_pose(tip).origin)

func follow_controller(grip: XRController3D, delta: float) -> void:
    if not grip.get_has_tracking_data():
        hide()
        return
    var tracker := XRServer.get_tracker(grip.tracker) as XRPositionalTracker
    var aim: XRPose = tracker.get_pose(&"aim") if tracker else null
    if aim and aim.has_tracking_data:
        grip_to_aim = grip.basis.inverse() * aim.get_adjusted_transform().basis
    var ray := grip.basis * grip_to_aim
    var axis := grip.basis.z.cross(ray.z)
    if axis.length() > .05:
        var tilt := clampf(deg_to_rad(84.) - grip.basis.z.angle_to(ray.z), 0., .8)
        ray = Basis(axis.normalized(), tilt) * ray
    transform = Transform3D(ray, grip.position)
    model.transform = socket
    var squeeze := clampf(grip.get_float(&"grip"), 0., 1.)
    var flex := clampf(grip.get_float(&"trigger"), 0., 1.)
    var target := Vector3(maxf(.12 + .48 * flex, squeeze), .08 + .92 * flex, .14 + .86 * squeeze)
    curl = curl.lerp(target, 1. - exp(-delta * 32.)) if visible and not optical else target
    for j in joints:
        var bend := curl[mini(j.digit, 2)]
        var q := j.opened.slerp(j.curled, minf(1., bend / .65))
        if bend > .65:
            q = j.curled.slerp(j.closed, (bend - .65) / .35)
        skeleton.set_bone_pose_rotation(j.bone, q)
    optical = false
    show()

func _frame(index: Vector3, pinky: Vector3) -> Basis:
    var z := -(index + pinky).normalized()
    var y := z.cross(index - pinky).normalized()
    return Basis(y.cross(z), y, z)

func _valid(hand: XRHandTracker, joint: int) -> bool:
    return (hand.get_hand_joint_flags(joint) & XRHandTracker.HAND_JOINT_FLAG_POSITION_VALID) != 0

func follow_joints(hand: XRHandTracker) -> bool:
    if not (hand and hand.has_tracking_data and _valid(hand, WRIST)
            and _valid(hand, XR_BASES[1]) and _valid(hand, XR_BASES[4])):
        return false
    var wrist := hand.get_hand_joint_transform(WRIST).origin
    var index := hand.get_hand_joint_transform(XR_BASES[1]).origin - wrist
    var pinky := hand.get_hand_joint_transform(XR_BASES[4]).origin - wrist
    if index.cross(pinky).length_squared() < 1e-8:
        return false
    var palm := _frame(index, pinky) * inverse_palm
    transform = XRServer.get_reference_frame() * Transform3D(palm, wrist)
    model.transform = Transform3D.IDENTITY
    # Rotate each segment in parent space. Keep the artist's bone lengths and
    # bind roll so neither the skin nor a missing fingertip can stretch.
    for j in joints:
        var q := j.opened
        if _valid(hand, j.xr_id) and _valid(hand, j.xr_id + 1):
            var v := hand.get_hand_joint_transform(j.xr_id + 1).origin - hand.get_hand_joint_transform(j.xr_id).origin
            if v.length_squared() > .000001:
                var parent := skeleton.get_bone_global_pose(skeleton.get_bone_parent(j.bone))
                var local := (palm * parent.basis).inverse() * v
                q = Quaternion(j.direction, local.normalized()) * j.opened
        skeleton.set_bone_pose_rotation(j.bone, q)
    optical = true
    show()
    return true
