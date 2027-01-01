## Capture the real viewport with the same meshes, lights and renderer as play.
extends SceneTree

func _initialize() -> void:
    call_deferred("capture")

func capture() -> void:
    var destination := OS.get_cmdline_user_args()[0]
    DirAccess.make_dir_recursive_absolute(destination)
    var game = load("res://scenes/walkthrough.tscn").instantiate()
    root.add_child(game)
    game.get_node("Overlay").hide()
    var camera := Camera3D.new()
    game.add_child(camera)
    camera.make_current()
    var original := root.size
    var views := [
        ["01-living", Vector3(3.81,1.42,3.86),Vector3(1.45,.964,1.72)],
        ["02-hall", Vector3(3.96,1.52,6.94), Vector3(3.41,1.20,2.14)],
        ["03-bedroom",Vector3(5.23,1.44,3.05), Vector3(6.72,1.02,1.06)],
        ["04-kitchen",Vector3(3.013,1.42,4.42),Vector3(1.17,1.13,6.146)],
        ["05-bathroom",Vector3(5.54,1.5,6.59),Vector3(7.11,1.13,5.057)],
        ["06-entry", Vector3(3.82,1.48,3.67),Vector3(3.93,1.12,6.94)],
        ["07-reverse",Vector3(1.22,1.46,.48),Vector3(3.798,.971,2.079)],
        ["11-dresser",Vector3(7.683,1.52,.749),Vector3(6.76,1.025,3.816)],
        ["12-table",Vector3(.82,1.42,6.373),Vector3(2.48,1.072,4.824)],
        ["13-vanity",Vector3(6.065,1.43,4.527),Vector3(6.183,1.222,6.98)],
        ["14-sofa",Vector3(3.29,1.26,1.049),Vector3(.635,.95,2.044)],
        ["15-tv",Vector3(2.152,1.173,2.20),Vector3(4.09,.945,1.695)],
        ["16-front-door",Vector3(3.97,1.26,5.48),Vector3(3.93,1.098,7.23)],
        ["17-hardware",Vector3(3.794,1.26,6.69),Vector3(3.621,1.116,7.217)],
        ["18-bedroom-glass",Vector3(6.827,1.58,2.73),Vector3(8.19,1.457,2.094)],
        ["19-doorways",Vector3(2.895,1.49,2.955),Vector3(4.24,1.16,4.04)],
        ["08-plan",Vector3(4.1,13,3.6),Vector3(4.1,0,3.6)],
        ["09-balcony",Vector3(.39,1.55,-.49),Vector3(3.25,1.22,-1.73)],
        ["10-return",Vector3(4.32,1.55,-1.34),Vector3(2.09,1.19,-.13)],
    ]
    for shot in views:
        var plan: bool = shot[0] == "08-plan"
        if plan:
            root.size = Vector2i(root.size.y,root.size.y)
            for part in ["Ceiling","Lintels"]:
                game.room.get_node(part).hide()
            camera.set_orthogonal(9.08,.035,80.)
            game.get_node("World").environment.background_color = Color("252627")
        else:
            if shot[0] == "09-balcony":
                root.size = original
                game.load_room(true)
                game.get_node("World").environment.background_color = Color("d5d9d6")
            camera.set_perspective(69.0,.035,80.)
        camera.look_at_from_position(shot[1],shot[2],Vector3.FORWARD if plan else Vector3.UP)
        for i in range(3):
            await RenderingServer.frame_post_draw
        var filename: String = destination.path_join(shot[0]+".png")
        var err := root.get_texture().get_image().save_png(filename)
        if err != OK:
            quit(1)
            return
        print(shot[0], "   primitives: ",root.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE,Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME),
            "   draws: ",root.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE,Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME))
    quit()
