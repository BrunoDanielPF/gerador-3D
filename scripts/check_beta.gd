extends SceneTree

# Verify the static meshes after GLB serialization, without requiring editor imports.
func check_mesh(path: String, motion: bool) -> bool:
    var doc = GLTFDocument.new()
    var state = GLTFState.new()
    if doc.append_from_file(path, state) != OK:
        return false
    var scene = doc.generate_scene(state)
    if scene == null:
        return false
    var objects = scene.find_children("*", "MeshInstance3D", true, false)
    if scene is MeshInstance3D:
        objects.append(scene)
    var valid = not objects.is_empty()
    for obj in objects:
        var mesh = obj.mesh
        if mesh == null or mesh.get_surface_count() == 0:
            valid = false
            break
        for surface in range(mesh.get_surface_count()):
            var material = obj.get_active_material(surface)
            var arrays = mesh.surface_get_arrays(surface)
            var uv = arrays[Mesh.ARRAY_TEX_UV]
            var vertices = arrays[Mesh.ARRAY_VERTEX]
            if not material is BaseMaterial3D or material.albedo_texture == null:
                valid = false
            if uv == null or vertices == null or vertices.is_empty() or uv.size() != vertices.size():
                valid = false
    if motion:
        var animated = false
        for player in scene.find_children("*", "AnimationPlayer", true, false):
            for clip in player.get_animation_list():
                var animation = player.get_animation(clip)
                if animation.length > 0 and animation.get_track_count() > 0:
                    animated = true
        valid = valid and animated
    scene.free()
    return valid

func _initialize():
    var args = OS.get_cmdline_user_args()
    var files = ["model.glb", "model-lod1.glb", "model-lod2.glb"]
    if args[1] == "primary":
        files = ["model.glb"]
    if args[1] == "motion":
        files.append_array(["motion-0.glb", "motion-1.glb", "motion-2.glb"])
    for file in files:
        if not check_mesh(args[0].path_join(file), file.begins_with("motion")):
            printerr("Failed ", file)
            quit(1)
            return
    var receipt = FileAccess.open(args[0].path_join("godot.ok"), FileAccess.WRITE)
    receipt.store_line(Engine.get_version_info().string)
    receipt.close()
    quit()
