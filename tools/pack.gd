## Convert the offline builder's data to native meshes, materials, and editable scenes.
extends SceneTree

var parts: Dictionary
var surfaces := {}

func _init() -> void:
    parts = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
    for part in parts:
        save_mesh(part)
    save_furniture(OS.get_cmdline_user_args()[0].get_base_dir())
    save_room("Apartment", ["Floor","Ceiling","Walls","Trim","Casings","Lintels","Bathroom","Kitchen",
        "Entry","BedroomDoor","BathDoor","Electrics","Slider","Glazing"])
    save_room("Balcony", ["Balcony","Slider","BalconyReturn","Courtyard","NorthCourt","BalconySides"])
    quit()

func material(key: String) -> Material:
    if surfaces.has(key):
        return surfaces[key]
    var mat := ShaderMaterial.new()
    if key in ["facade","glow","frost"]:
        mat.shader = load("res://materials/%s.gdshader" % key)
        if key == "frost":
            mat.set_shader_parameter("patina",load("res://art/paper.jpg"))
        if key == "facade":
            mat.set_shader_parameter("weather",load("res://art/plaster.jpg"))
    else:
        mat.shader = load("res://materials/interior.gdshader")
        mat.set_shader_parameter("albedo",load("res://art/%s.jpg" % key))
        mat.set_shader_parameter("normal_roughness",load("res://art/%s_nr.jpg" % key))
        mat.set_shader_parameter("light_atlas",load("res://art/irradiance.png"))
        var shine := {"tile":0.39, "carpet":0.035, "oak":0.17, "plaster":0.04, "paper":0.035,
            "boards":0.22,"enamel":0.36, "iron":0.56, "vinyl":0.31,"concrete":0.07}
        mat.set_shader_parameter("sheen",shine[key])
    mat.resource_name = key
    assert_save(mat, "res://materials/%s.tres" % key)
    surfaces[key] = mat
    return mat

func vec(data: Array,i: int) -> Vector3:
    return Vector3(data[i],data[i+1],data[i+2])

func assert_save(res: Resource,path: String) -> void:
    var status := ResourceSaver.save(res,path,ResourceSaver.FLAG_COMPRESS|ResourceSaver.FLAG_CHANGE_PATH)
    if status != OK:
        push_error("Couldn't save %s" % path)
        quit(1)

func save_mesh(part: String) -> void:
    var mesh := ArrayMesh.new()
    var batches: Dictionary = parts[part][0]
    for key in batches:
        var data: Array = batches[key]
        var positions := PackedVector3Array()
        var normals := PackedVector3Array()
        var tangents := PackedFloat32Array()
        var colors := PackedColorArray()
        var uv := PackedVector2Array()
        var uv2 := PackedVector2Array()
        var indices := PackedInt32Array()
        for i in range(0,data.size(),16):
            var k := positions.size()
            positions.push_back(vec(data,i))
            normals.push_back(vec(data,i+3))
            tangents.append_array([data[i+6],data[i+7],data[i+8],1.0])
            uv.append(Vector2(data[i+9],data[i+10]))
            uv2.append(Vector2(data[i+11],data[i+12]))
            colors.push_back(Color(data[i+13]/255.,data[i+14]/255.,data[i+15]/255.))
            if k%4 == 0:
                indices.append_array([k,k+2,k+1,k,k+3,k+2])
        var arrays := []
        arrays.resize(Mesh.ARRAY_MAX)
        arrays[Mesh.ARRAY_VERTEX]=positions
        arrays[Mesh.ARRAY_NORMAL]=normals
        arrays[Mesh.ARRAY_TANGENT]=tangents
        arrays[Mesh.ARRAY_TEX_UV]=uv
        arrays[Mesh.ARRAY_TEX_UV2]=uv2
        arrays[Mesh.ARRAY_COLOR]=colors
        arrays[Mesh.ARRAY_INDEX]=indices
        mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
        mesh.surface_set_material(mesh.get_surface_count()-1,material(key))
    assert_save(mesh,"res://geometry/%s.res" % part)

func save_room(title: String, names: Array) -> void:
    var room := Node3D.new()
    room.name = title
    for part in names:
        var instance := MeshInstance3D.new()
        instance.name = part
        instance.mesh = load("res://geometry/%s.res" % part)
        instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        room.add_child(instance)
        instance.owner = room
        var shapes: Array = parts[part][1]
        if shapes.is_empty():
            continue
        var body := StaticBody3D.new()
        instance.add_child(body,true)
        body.owner = room
        for box in shapes:
            var collision := CollisionShape3D.new()
            var shape := BoxShape3D.new()
            shape.size = vec(box,3)
            collision.shape = shape
            collision.position = vec(box,0)
            body.add_child(collision,true)
            collision.owner = room
    if title == "Apartment":
        var furniture := (load("res://scenes/furniture.tscn") as PackedScene).instantiate()
        room.add_child(furniture)
        furniture.owner = room
    var scene := PackedScene.new()
    scene.pack(room)
    assert_save(scene,"res://scenes/%s.tscn" % title.to_snake_case())
    room.free()

func finish(key: String) -> ShaderMaterial:
    var id := "props_" + key
    if surfaces.has(id):
        return surfaces[id]
    var mat := ShaderMaterial.new()
    if key == "brass":
        mat.shader = load("res://materials/brass.gdshader")
        mat.set_shader_parameter("patina",load("res://art/iron.jpg"))
        mat.resource_name = id
        assert_save(mat,"res://materials/%s.tres" % id)
        surfaces[id] = mat
        return mat
    mat.shader = load("res://materials/props.gdshader")
    var src := key if key in ["oak","tweed","linen","plaid","prints"] else "enamel"
    mat.set_shader_parameter("finish",load("res://art/%s.jpg" % src))
    var shine := {"china":0.24,"metal":0.64,"screen":0.39,"enamel":0.12,"oak":0.10}
    mat.set_shader_parameter("shine",shine.get(key,0.03))
    mat.set_shader_parameter("gloss",36.0 if key == "metal" else 11.0)
    mat.set_shader_parameter("gain",1.0 if key == "prints" else 1.415)
    mat.set_shader_parameter("crt",key == "screen")
    mat.set_shader_parameter("emissive",key == "lamp")
    mat.resource_name = id
    assert_save(mat,"res://materials/%s.tres" % id)
    surfaces[id] = mat
    return mat

func save_furniture(path: String) -> void:
    var manifest: Array = JSON.parse_string(FileAccess.get_file_as_string(path.path_join("props.json")))
    var file := FileAccess.open(path.path_join("props.bin"), FileAccess.READ)
    var room_names := []
    for room in manifest[0]:
        var mesh := ArrayMesh.new()
        var key: String = room+"Props"
        room_names.append(key)
        for entry in manifest[0][room]:
            var count: int = entry[1]
            var a := []
            a.resize(Mesh.ARRAY_MAX)
            # Packed arrays recorded as float32 xyz, normal xyz, uv, baked rgba and int32 indices.
            a[Mesh.ARRAY_VERTEX] = bytes_to_var(type_header(TYPE_PACKED_VECTOR3_ARRAY,count)+file.get_buffer(count*12))
            a[Mesh.ARRAY_NORMAL] = bytes_to_var(type_header(TYPE_PACKED_VECTOR3_ARRAY,count)+file.get_buffer(count*12))
            a[Mesh.ARRAY_TEX_UV] = bytes_to_var(type_header(TYPE_PACKED_VECTOR2_ARRAY,count)+file.get_buffer(count*8))
            a[Mesh.ARRAY_COLOR] = bytes_to_var(type_header(TYPE_PACKED_COLOR_ARRAY,count)+file.get_buffer(count*16))
            a[Mesh.ARRAY_INDEX] = file.get_buffer(entry[2]*4).to_int32_array()
            mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,a)
            mesh.surface_set_material(mesh.get_surface_count()-1,finish(entry[0]))
        assert_save(mesh,"res://geometry/%s.res" % key)
        parts[key] = [null,manifest[1].get(room, [])]
    assert(file.get_position()==file.get_length())
    save_room("Furniture",room_names)

func type_header(kind: int, length: int) -> PackedByteArray:
    return PackedInt32Array([kind,length]).to_byte_array()
