## Optional tracked input. Uses the runtime's palm joints or controller grip poses.
extends XROrigin3D

const Hand = preload("res://player/hand.gd")
const TURN_RATE := deg_to_rad(100.0)
const DEADZONE := .18
const SIDES := ["left", "right"]
const PALM := XRHandTracker.HAND_JOINT_PALM
const CONTACT_RADIUS := 0.09
const PLANE_Z := -0.07
var head := XRCamera3D.new()
var grips: Array[XRController3D] = []
var hands: Array[Hand] = []
var curtain := MeshInstance3D.new()
var screen := StandardMaterial3D.new()
var title := Label3D.new()
var latched := false
var aligned := false
var pinch_origin := Vector3.INF
var pinch_ready := false

func _ready() -> void:
    add_child(head)
    head.near = 0.035
    head.far = 80
    head.current = true
    for side in SIDES:
        var grip := XRController3D.new()
        grip.tracker = StringName(side+"_hand")
        grip.pose = &"grip"
        add_child(grip)
        grips.append(grip)
        var hand := Hand.new()
        add_child(hand)
        hand.setup(hands.size())
        hands.append(hand)
    # CanvasLayer isn't stereo. Put the transition in the headset's view.
    curtain.mesh = QuadMesh.new()
    curtain.position.z = -0.13
    screen.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
    screen.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
    screen.no_depth_test = true
    screen.render_priority = 120
    curtain.material_override = screen
    head.add_child(curtain)
    curtain.hide()
    title.position.z = -0.45
    title.pixel_size = 0.00034
    title.no_depth_test = true
    title.render_priority = 121
    head.add_child(title)
    title.hide()

func fade(amount: float, text: String) -> void:
    curtain.visible = amount > 0.0
    screen.albedo_color = Color(0.014, 0.014, 0.013, amount)
    title.visible = amount > 0.96
    title.text = text
    if amount > 0.:
        pinch_origin = Vector3.INF
        pinch_ready = false

func sample_hand(index: int) -> Vector3:
    var hand := XRServer.get_tracker("/user/hand_tracker/" + SIDES[index]) as XRHandTracker
    if hand and hand.has_tracking_data:
        var flags := hand.get_hand_joint_flags(PALM)
        if flags & XRHandTracker.HAND_JOINT_FLAG_POSITION_TRACKED:
            return to_global(XRServer.get_reference_frame() * hand.get_hand_joint_transform(PALM).origin)
    if grips[index].get_has_tracking_data():
        return grips[index].global_position
    return Vector3.INF

func _process(delta: float) -> void:
    for i in 2:
        var tracker := XRServer.get_tracker("/user/hand_tracker/" + SIDES[i]) as XRHandTracker
        if not hands[i].follow_joints(tracker):
            hands[i].follow_controller(grips[i], delta)

func touched() -> bool:
    var contact := false
    var released := true
    for i in 2:
        var palm := sample_hand(i)
        if not palm.is_finite():
            continue
        for point in 2:
            if point == 1 and not hands[i].visible:
                continue
            var pos := palm if point == 0 else hands[i].index_tip()
            if pos.x < 1.07 or pos.x > 3.61 or pos.y < .1 or pos.y > 2.23:
                continue
            var plane := PLANE_Z + (.024 if pos.x < 2.34 else -.024)
            var distance := absf(pos.z - plane)
            released = released and distance > .18
            contact = contact or distance <= (CONTACT_RADIUS if point == 0 else .025)
    if released:
        latched = false
    if contact and not latched:
        latched = true
        return true
    return false

func turn_angle(axis: float, delta: float) -> float:
    var amount := clampf((absf(axis) - DEADZONE) / (1. - DEADZONE), 0., 1.)
    return -signf(axis) * TURN_RATE * amount * delta

func reset_tracking_offset() -> void:
    position = -Vector3(head.position.x, 0, head.position.z)

# A deliberate left pinch sets a floating thumbstick centre. Measure from
# the head to ignore walking around the play space while the fingers touch.
func pinch_stick(hand: XRHandTracker) -> Vector2:
    var thumb := XRHandTracker.HAND_JOINT_THUMB_TIP
    var index := XRHandTracker.HAND_JOINT_INDEX_FINGER_TIP
    if (not hand or not hand.has_tracking_data
        or hand.hand_tracking_source == XRHandTracker.HAND_TRACKING_SOURCE_CONTROLLER
        or not (hand.get_hand_joint_flags(thumb) & XRHandTracker.HAND_JOINT_FLAG_POSITION_TRACKED)
        or not (hand.get_hand_joint_flags(index) & XRHandTracker.HAND_JOINT_FLAG_POSITION_TRACKED)):
        pinch_origin = Vector3.INF
        pinch_ready = false
        return Vector2.ZERO
    var a := hand.get_hand_joint_transform(thumb).origin
    var b := hand.get_hand_joint_transform(index).origin
    var gap := a.distance_to(b)
    if gap > .036:
        pinch_ready = true
        pinch_origin = Vector3.INF
        return Vector2.ZERO
    var point := XRServer.get_reference_frame() * ((a + b) * .5) - head.position
    if not pinch_origin.is_finite():
        if gap < .021 and pinch_ready:
            pinch_origin = point
            pinch_ready = false
        return Vector2.ZERO
    var movement := point - pinch_origin
    var forward := -head.basis.z
    forward.y = 0.
    forward = forward.normalized()
    var stick := Vector2(movement.dot(forward.cross(Vector3.UP)), movement.dot(forward))
    return stick.limit_length(.17) / .17

func move_walker(body: CharacterBody3D, speed: float, delta: float) -> void:
    var tracker := XRServer.get_tracker(&"head") as XRPositionalTracker
    if tracker and (not tracker.has_pose(&"default") or not tracker.get_pose(&"default").has_tracking_data):
        pinch_origin = Vector3.INF
        pinch_ready = false
        aligned = false
        return
    if not aligned:
        # A room-scale origin may be metres from the headset at spawn.
        reset_tracking_offset()
        aligned = true
    # Move the capsule with real head translation, then re-centre the origin
    # locally so the physical displacement is applied just once.
    var displacement := Vector3(head.position.x,0,head.position.z) + position
    reset_tracking_offset()
    var turn := grips[1].get_vector2(&"primary").x
    body.rotate_y(turn_angle(turn, delta))
    var stick := grips[0].get_vector2(&"primary")
    var left := XRServer.get_tracker("/user/hand_tracker/left") as XRHandTracker
    var optical := left and left.has_tracking_data and left.hand_tracking_source == XRHandTracker.HAND_TRACKING_SOURCE_UNOBSTRUCTED
    if grips[0].get_has_tracking_data() and not optical:
        pinch_origin = Vector3.INF
        pinch_ready = false
    else:
        stick = pinch_stick(left)
        speed *= .7
    var forward := -head.global_basis.z
    forward.y = 0.0
    forward = forward.normalized()
    var velocity := body.basis * displacement / delta
    if stick.length() > DEADZONE:
        stick = stick.normalized() * minf(1., (stick.length() - DEADZONE) / (1. - DEADZONE))
        velocity += (forward * stick.y + forward.cross(Vector3.UP) * stick.x) * speed
    body.velocity = velocity
    body.velocity.y = -1.2
    body.move_and_slide()
