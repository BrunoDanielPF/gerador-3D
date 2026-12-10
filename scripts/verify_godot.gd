extends SceneTree

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty():
		push_error("Informe a pasta do modelo após --")
		quit(2)
		return
	var filenames := args.slice(1) if args.size() > 1 else PackedStringArray(["model.glb", "model-lod1.glb", "model-lod2.glb", "collision.glb"])
	for filename in filenames:
		var document := GLTFDocument.new()
		var state := GLTFState.new()
		var error := document.append_from_file(args[0].path_join(filename), state)
		if error != OK:
			push_error("Falha ao importar " + filename + ": " + str(error))
			quit(1)
			return
		var scene := document.generate_scene(state)
		if scene == null:
			push_error("Cena vazia: " + filename)
			quit(1)
			return
		var instances := scene.find_children("*", "MeshInstance3D", true, false)
		if instances.is_empty():
			push_error("Malha não encontrada: " + filename)
			quit(1)
			return
		var triangles := 0
		var colors := 0
		var textures := 0
		var normal_maps := 0
		var tangent_vertices := 0
		for instance in instances:
			for surface in range(instance.mesh.get_surface_count()):
				var arrays: Array = instance.mesh.surface_get_arrays(surface)
				var indices = arrays[Mesh.ARRAY_INDEX]
				triangles += indices.size() / 3 if indices != null and indices.size() > 0 else arrays[Mesh.ARRAY_VERTEX].size() / 3
				if arrays[Mesh.ARRAY_COLOR] != null:
					colors += arrays[Mesh.ARRAY_COLOR].size()
				var material: Material = instance.mesh.surface_get_material(surface)
				if material is BaseMaterial3D and material.albedo_texture != null:
					textures += 1
				if material is BaseMaterial3D and material.normal_enabled and material.normal_texture != null:
					normal_maps += 1
					if arrays[Mesh.ARRAY_TANGENT] == null or arrays[Mesh.ARRAY_TANGENT].is_empty():
						push_error("Mapa de normais sem tangentes: " + filename)
						quit(1)
						return
					tangent_vertices += arrays[Mesh.ARRAY_TANGENT].size() / 4
		if triangles < 1 or (filename != "collision.glb" and colors < 1 and textures < 1):
			push_error("Geometria ou cores ausentes: " + filename)
			quit(1)
			return
		print("GODOT_OK ", filename, " triangles=", triangles, " colored_vertices=", colors, " textures=", textures, " normal_maps=", normal_maps, " tangent_vertices=", tangent_vertices)
		scene.free()
	quit(0)
