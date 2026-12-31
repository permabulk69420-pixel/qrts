extends Node3D

# Rooms are loaded by path to keep the other scene out of the active tree.
const APARTMENT := "res://scenes/apartment.tscn"
const BALCONY := "res://scenes/balcony.tscn"
const XRRig = preload("res://scripts/xr_walk.gd")
const SLIDER := Vector3(2.34, 1.05, -0.07)

@onready var walker: CharacterBody3D = $Walker
@onready var eyes: Camera3D = $Walker/Eyes
@onready var fade: ColorRect = $Overlay/Fade
@onready var hint: Label = $Overlay/Hint
var rig: XRRig
var room: Node3D
var outside := false
var changing := false

func _ready() -> void:
    load_room(false)
    var xr := XRServer.find_interface("OpenXR")
    if xr and xr.is_initialized():
        rig = XRRig.new()
        walker.add_child(rig)
        get_viewport().use_xr = true
        $Overlay.hide()
    else:
        Input.mouse_mode = Input.MOUSE_MODE_CAPTURED

func load_room(to_balcony: bool) -> void:
    var packed := load(BALCONY if to_balcony else APARTMENT) as PackedScene
    if room:
        room.free()
    room = packed.instantiate()
    add_child(room)
    outside = to_balcony

func facing_slider() -> bool:
    # Keep contact available even when standing against the fixed pane.
    var forward := -eyes.global_basis.z
    if (outside and forward.z < 0.28) or (not outside and forward.z > -0.28):
        return false
    var distance := (SLIDER.z - eyes.global_position.z) / forward.z
    var hit := eyes.global_position + forward * distance
    return distance > 0.0 and distance <= 0.90 and absf(hit.x - SLIDER.x) < 1.32 and hit.y > 0.0 and hit.y < 2.32

func _unhandled_input(event: InputEvent) -> void:
    if changing or rig:
        return
    if event.is_action_pressed("ui_cancel"):
        Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    elif event is InputEventMouseButton and event.pressed:
        if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
            Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
        elif event.button_index == MOUSE_BUTTON_LEFT and facing_slider():
            cross_threshold()
    elif event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
        walker.rotate_y(-event.screen_relative.x * 0.0023)
        eyes.rotation.x = clampf(eyes.rotation.x - event.screen_relative.y * 0.0023, -1.52, 1.52)
    elif event is InputEventKey and event.pressed and not event.echo:
        if event.physical_keycode == KEY_E and facing_slider():
            cross_threshold()

func _physics_process(delta: float) -> void:
    if changing:
        return
    if rig:
        rig.move_walker(walker, 1.15 if outside else 1.65, delta)
        if rig.touched():
            cross_threshold()
        return
    hint.text = ""
    if facing_slider():
        hint.text = "[E]   Touch glass to go inside" if outside else "[E]   Touch glass to step outside"
    var direction := Vector3.ZERO
    if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
        direction.x = float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A))
        direction.z = float(Input.is_physical_key_pressed(KEY_S)) - float(Input.is_physical_key_pressed(KEY_W))
    var speed := 1.4 if outside else 2.15
    walker.velocity = walker.basis * direction.normalized() * speed
    walker.velocity.y = -1.2
    walker.move_and_slide()

func transition_opacity(amount: float) -> void:
    if rig:
        rig.fade(amount, $Overlay/Fade/Loading.text)
    else:
        fade.modulate.a = amount

func cross_threshold() -> void:
    if changing:
        return
    changing = true
    hint.text = ""
    # Never animate the opaque doors open. Only one side exists at a time.
    $Overlay/Fade/Loading.text = "APARTMENT" if outside else "BALCONY"
    await create_tween().tween_method(transition_opacity, 0.0, 1.0, 0.19).finished
    await get_tree().process_frame
    load_room(not outside)
    walker.position = Vector3(2.88, 0.01, -0.65 if outside else 0.7)
    walker.rotation.y = 0 if outside else PI
    if rig:
        rig.reset_tracking_offset()
        walker.rotation.y -= rig.head.rotation.y
    else:
        eyes.rotation.x = -0.12
    await get_tree().create_timer(0.24).timeout
    await create_tween().tween_method(transition_opacity, 1.0, 0.0, 0.24).finished
    changing = false
