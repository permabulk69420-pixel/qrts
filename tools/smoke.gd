## Run with godot --headless --script tools/smoke.gd after asset import.
extends SceneTree

var game
var checks := 0
var errors := 0

func _initialize() -> void:
    call_deferred("check_rooms")

func check(ok: bool, message: String) -> void:
    checks += 1
    if not ok:
        errors += 1
        push_error(message)

func route(points: Array[Vector2], clear: bool) -> void:
    for index in range(points.size()-1):
        var a := points[index]
        var b := points[index+1]
        var start := Transform3D(Basis.IDENTITY,Vector3(a.x,0.012,a.y))
        var move := Vector3(b.x-a.x,0.0,b.y-a.y)
        var blocked: bool = game.walker.test_move(start,move)
        check(blocked != clear, "Unexpected collision state from %s to %s" % [a,b])

func check_entry_and_window() -> void:
    # Sweep the full 44 cm player capsule along both stiles and the centre.
    for x in [3.66, 3.93, 4.20]:
        route([Vector2(x,5.68), Vector2(x,6.99)],true)
        route([Vector2(x,6.99), Vector2(x,7.45)],false)
    route([Vector2(3.66,6.91),Vector2(4.2,6.91)],true)
    check(not game.room.has_node("Courtyard"), "Exterior geometry behind frosted bedroom window")
    var panels := 0
    var glazing: Mesh = game.room.get_node("Glazing").mesh
    for i in glazing.get_surface_count():
        var mat := glazing.surface_get_material(i) as ShaderMaterial
        if mat.resource_name == "frost":
            var points: PackedVector3Array = glazing.surface_get_arrays(i)[Mesh.ARRAY_VERTEX]
            for vertex in points:
                if vertex.x > 8.2:
                    panels += 1
            check(not mat.shader.code.contains("ALPHA"), "Bedroom frost must be opaque")
    check(panels == 8, "Both bedroom panes must be frosted")

func check_rooms() -> void:
    game = load("res://scenes/walkthrough.tscn").instantiate()
    root.add_child(game)
    await physics_frame
    await physics_frame
    check(game.walker.is_on_floor(),"Apartment spawn must be supported")
    check(not game.facing_slider(),"Entry too far from slider")
    check(game.room.has_node("Furniture/LoungeProps"),"The furnishings are missing")
    check(not game.room.has_node("Balcony") and not game.room.has_node("NorthCourt"),"Unneeded exterior")
    check_entry_and_window()
    route([Vector2(3.93,6.7), Vector2(3.93,3.55), Vector2(1.1,3.55),
        Vector2(1.1,5.73),Vector2(3.93,5.73),Vector2(6.5,5.73)],true)
    route([Vector2(3.35,3.55),Vector2(3.35,.88),Vector2(2.68,.88)],true)
    route([Vector2(2.81,2.25),Vector2(1.81,2.25)],false)
    route([Vector2(3.01,1.91),Vector2(4.16,1.91)],false)
    route([Vector2(2.77,5.69),Vector2(2.77,6.81)],false)
    route([Vector2(6.33,5.75),Vector2(7.62,5.75)],false)
    route([Vector2(3.93,3.65),Vector2(5.98,3.65),Vector2(5.98,2.87),
        Vector2(7.695,2.87), Vector2(7.695,1.9)],true)
    route([Vector2(6.41,2.87),Vector2(6.41,1.9)],false)
    route([Vector2(7.695,1.9),Vector2(9.1,1.9)],false)
    route([Vector2(3.93,6.5),Vector2(3.93,7.9)],false)
    route([Vector2(2.68,1.2),Vector2(2.68,-.6)],false)
    game.walker.position=Vector3(2.53,.01,1.18)
    check(not game.facing_slider(),"Desktop touch must be within reach")
    for pass_index in range(2):
        game.walker.position = Vector3(2.63,0.01,.63)
        game.walker.rotation.y = PI
        check(not game.facing_slider(),"Cannot interact facing away")
        game.walker.rotation.y = 0
        check(game.facing_slider(),"Slider must be reachable")
        var previous: WeakRef = weakref(game.room)
        await game.cross_threshold()
        await physics_frame
        await physics_frame
        check(game.outside and game.room.name == "Balcony","Missing balcony")
        check(previous.get_ref() == null,"Interior scene still active")
        check(not game.room.has_node("Furniture"),"Balcony must not contain interior")
        check(game.room.get_node("Slider").position.x == 0.0, "Frosted door should stay shut")
        check(game.walker.is_on_floor(),"Balcony spawn must be supported")
        route([Vector2(.46,-.87),Vector2(4.17,-.87)],true)
        route([Vector2(2.34,-.87),Vector2(2.34,-2.3)],false)
        game.walker.rotation.y = PI
        check(game.facing_slider(),"Return slider must be reachable")
        previous = weakref(game.room)
        await game.cross_threshold()
        await physics_frame
        await physics_frame
        check(previous.get_ref() == null,"Balcony scene still active")
        check(not game.outside and game.walker.is_on_floor(),"Re-entry must be supported")
    check_palm()
    check_controls()
    await check_xr_crossing()
    print("%d checks, %d failures" % [checks,errors])
    quit(1 if errors else 0)

func check_palm() -> void:
    # Synthetic runtime palm samples use the same tracking path as the headset.
    var rig = preload("res://scripts/xr_walk.gd").new()
    root.add_child(rig)
    var hand := XRHandTracker.new()
    hand.name = &"/user/hand_tracker/left"
    XRServer.add_tracker(hand)
    var palm := XRHandTracker.HAND_JOINT_PALM
    hand.set_hand_joint_transform(palm,Transform3D(Basis.IDENTITY,Vector3(2.5,1.24,-.02)))
    check(not rig.touched(),"Invalid tracking triggered the door")
    hand.has_tracking_data = true
    hand.set_hand_joint_flags(palm,XRHandTracker.HAND_JOINT_FLAG_POSITION_VALID | XRHandTracker.HAND_JOINT_FLAG_POSITION_TRACKED)
    check(rig.touched(),"Palm contact must trigger")
    check(not rig.touched(),"Touch should latch until released")
    hand.set_hand_joint_transform(palm,Transform3D(Basis.IDENTITY,Vector3(2.5,1.24,.41)))
    check(not rig.touched(),"Distant hand triggered")
    hand.set_hand_joint_transform(palm,Transform3D(Basis.IDENTITY,Vector3(.45,1.24,-.03)))
    check(not rig.touched(),"Touch beyond pane triggered")
    hand.set_hand_joint_transform(palm,Transform3D(Basis.IDENTITY,Vector3(3.13,1.24,-.13)))
    check(rig.touched(),"Balcony side of pane must work")
    XRServer.remove_tracker(hand)
    rig.free()

func check_xr_crossing() -> void:
    # A world-space crossing with the player's origin offset and facing the pane.
    var rig = preload("res://scripts/xr_walk.gd").new()
    game.walker.rotation.y = 0
    game.walker.position = Vector3(2.68,.01,.52)
    game.rig = rig
    game.walker.add_child(rig)
    var hand := XRHandTracker.new()
    hand.name = &"/user/hand_tracker/right"
    XRServer.add_tracker(hand)
    var palm := XRHandTracker.HAND_JOINT_PALM
    hand.has_tracking_data = true
    hand.set_hand_joint_flags(palm,XRHandTracker.HAND_JOINT_FLAG_POSITION_VALID | XRHandTracker.HAND_JOINT_FLAG_POSITION_TRACKED)
    hand.set_hand_joint_transform(palm,Transform3D(Basis.IDENTITY,Vector3(.12,1.22,-.56)))
    await physics_frame
    await physics_frame
    check(game.changing,"Tracked palm should start the loading screen")
    await create_timer(.27).timeout
    check(rig.curtain.visible and rig.title.visible and rig.title.text == "BALCONY","XR loading screen")
    await create_timer(.65).timeout
    check(game.outside and not game.changing,"Tracked palm should load balcony")
    XRServer.remove_tracker(hand)
    await physics_frame
    await physics_frame
    var controller := XRControllerTracker.new()
    controller.name = &"left_hand"
    XRServer.add_tracker(controller)
    game.walker.rotation.y = PI
    controller.set_pose(&"grip",Transform3D(Basis.IDENTITY,Vector3(-.12,1.25,-.55)),Vector3.ZERO,Vector3.ZERO,XRPose.XR_TRACKING_CONFIDENCE_HIGH)
    await physics_frame
    await physics_frame
    check(game.changing,"Controller fallback should start return")
    XRServer.remove_tracker(controller)
    await create_timer(.92).timeout
    check(not game.outside and not game.changing,"Controller should return to apartment")

func set_sample(hand: XRHandTracker, joint: int, pos: Vector3) -> void:
    hand.set_hand_joint_transform(joint,Transform3D(Basis.IDENTITY,pos))
    hand.set_hand_joint_flags(joint,XRHandTracker.HAND_JOINT_FLAG_POSITION_VALID | XRHandTracker.HAND_JOINT_FLAG_POSITION_TRACKED)

func check_controls() -> void:
    var rig = preload("res://scripts/xr_walk.gd").new()
    root.add_child(rig)
    check(rig.turn_angle(.15, .04) == 0., "Turn stick centre must be quiet")
    check(absf(rig.turn_angle(.5, .01)) < absf(rig.turn_angle(1., .01)), "Analog turn speed")
    for hz in [60,72,90,120]:
        var step: float = rig.turn_angle(1., 1. / hz)
        check(step < 0 and is_equal_approx(step*hz,-deg_to_rad(100.)), "Frame-independent continuous yaw")
    var hand := XRHandTracker.new()
    hand.has_tracking_data = true
    var thumb := XRHandTracker.HAND_JOINT_THUMB_TIP
    var index := XRHandTracker.HAND_JOINT_INDEX_FINGER_TIP
    var base := Vector3(-.22,1.2,-.36)
    set_sample(hand,thumb,base)
    set_sample(hand,index,base + .065 * Vector3.RIGHT)
    check(rig.pinch_stick(hand) == Vector2.ZERO,"Open hand cannot walk")
    set_sample(hand,index,base + .01 * Vector3.RIGHT)
    check(rig.pinch_stick(hand) == Vector2.ZERO,"Pinch alone cannot walk")
    set_sample(hand,index,base + .01 * Vector3.RIGHT + .14 * Vector3.FORWARD)
    set_sample(hand,thumb,base + .14 * Vector3.FORWARD)
    check(rig.pinch_stick(hand).y > .7,"Pushing the pinch forward must move")
    hand.has_tracking_data = false
    check(rig.pinch_stick(hand) == Vector2.ZERO,"Dropout must stop walking")
    hand.has_tracking_data = true
    check(rig.pinch_stick(hand) == Vector2.ZERO,"A held pinch cannot restart after loss of tracking")
    set_sample(hand,index,base + .1 * Vector3.RIGHT)
    check(rig.pinch_stick(hand) == Vector2.ZERO,"Release must stop walking")
    for i in 2:
        var model = rig.hands[i]
        var wrist := Vector3(.25*i,1.25,-.28)
        var pose := Basis.from_euler(Vector3(.22,-.33,.85))
        var fingers := XRHandTracker.new()
        fingers.has_tracking_data = true
        set_sample(fingers, XRHandTracker.HAND_JOINT_WRIST,wrist)
        for j in model.joints:
            var next: int = model.skeleton.get_bone_children(j.bone)[0]
            set_sample(fingers,j.xr_id,wrist + pose * model.skeleton.get_bone_global_pose(j.bone).origin)
            set_sample(fingers,j.xr_id+1,wrist + pose * model.skeleton.get_bone_global_pose(next).origin)
        check(model.follow_joints(fingers) and model.visible, "Both optical hands must be visible")
        var target := fingers.get_hand_joint_transform(index).origin
        check(model.index_tip().distance_to(target)<.001,"Tracked index tip should align with rig")
        var distal := fingers.get_hand_joint_transform(index-1).origin
        var bent := distal + pose * Vector3.DOWN * target.distance_to(distal)
        set_sample(fingers,index,bent)
        model.follow_joints(fingers)
        check(model.index_tip().distance_to(bent)<.001, "Tracked distal joint must flex independently")
        model.follow_controller(rig.grips[i], .01)
        check(not model.visible, "Untracked hands should disappear")
    rig.free()
