extends SceneTree

func _initialize():
    call_deferred("check")

func check():
    var count = 0
    for key in ["cat", "capy", "fisher", "chest"]:
        var folder = ProjectSettings.globalize_path("res://../../volumes-v1/" + key + "/")
        var reports = JSON.parse_string(FileAccess.get_file_as_string(folder + "report.json"))
        for level in range(3):
            var id = key + str(level)
            var model = load("res://" + id + ".tscn").instantiate()
            root.add_child(model)
            var player = model.find_children("*","AnimationPlayer",true,false)[0]
            player.play("Motion")
            player.pause()
            player.seek(0,true)
            await physics_frame
            await process_frame
            var anchor = model.find_child("ProxyHead" if key=="fisher" else "ProxyBody",true,false)
            var initial = anchor.global_transform
            var file = "model.glb" if level==0 else "model-lod%d.glb" % level
            var doc = GLTFDocument.new()
            var state = GLTFState.new()
            assert(doc.append_from_file(folder+file,state)==OK)
            var parts = doc.generate_scene(state)
            root.add_child(parts)
            var attached = []
            for label in reports[level].parts:
                if label=="body":
                    continue
                var piece = parts.find_child(label,true,false)
                assert(piece is MeshInstance3D)
                var rest = piece.global_transform
                piece.reparent(anchor,true)
                assert(piece.global_transform.is_equal_approx(rest))
                attached.append([piece,rest])
                count += 1
            player.seek(0.5,true)
            await process_frame
            await physics_frame
            await process_frame
            if key=="fisher":
                assert(not initial.is_equal_approx(anchor.global_transform))
            for item in attached:
                assert(item[0].global_transform.is_equal_approx(anchor.global_transform * initial.affine_inverse() * item[1]))
            print(id," ",attached.size())
            parts.queue_free()
            model.queue_free()
            await process_frame
    print("VERIFIED ",count)
    quit()
