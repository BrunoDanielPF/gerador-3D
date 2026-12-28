extends SceneTree

# Verify the static meshes after GLB serialization, without requiring editor imports.
func check_mesh(path: String) -> bool:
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
    scene.free()
    return valid

func _initialize():
    var folder = OS.get_cmdline_user_args()[0]
    for key in ["cat", "capy", "fisher", "chest"]:
        for file in ["model.glb", "model-lod1.glb", "model-lod2.glb"]:
            var path = folder.path_join(key).path_join(file)
            if not check_mesh(path):
                printerr("Failed: ", path)
                quit(1)
                return
        print(key, " 3 textured levels verified")
    quit()
