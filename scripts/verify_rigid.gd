extends SceneTree

func _initialize():
    call_deferred("run_checks")

func run_checks():
    var expected = JSON.parse_string(FileAccess.get_file_as_string("res://expected.json"))
    var passed = []
    for asset in expected:
        var model = load("res://" + asset + ".glb").instantiate()
        root.add_child(model)
        var body = model.find_child("Body",true,false)
        if not body is MeshInstance3D:
            quit(1)
            return
        var base = body.global_transform
        for label in expected[asset]:
            var node = model.find_child(label,true,false)
            var info = expected[asset][label]
            if not node is MeshInstance3D or node.get_active_material(0).albedo_texture == null:
                quit(2)
                return
            var start = node.global_transform
            var p = info.pivot
            var a = info.axis
            if start.origin.distance_to(Vector3(p[0],p[1],p[2])) > 0.0001:
                quit(3)
                return
            var axis = Vector3(a[0],a[1],a[2])
            for angle in info.sampled_degrees:
                node.global_transform = start
                node.rotate_object_local(axis,deg_to_rad(angle))
                await process_frame
                var expected_basis = start.basis * Basis(axis,deg_to_rad(angle))
                if not node.global_transform.basis.is_equal_approx(expected_basis) or not node.global_position.is_equal_approx(start.origin) or not base.is_equal_approx(body.global_transform):
                    quit(4)
                    return
            node.global_transform = start
            passed.append(asset + "/" + label)
        model.queue_free()
        await process_frame
    var file = FileAccess.open("res://passed.json",FileAccess.WRITE)
    file.store_string(JSON.stringify(passed))
    file.close()
    print(passed)
    quit(0)
