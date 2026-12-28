extends SceneTree

func _initialize():
    call_deferred("check")

func check():
    var total = 0
    for key in ["owl","seal","radio","robot","tricycle","cat","capy","fisher","chest","rabbit","bear"]:
        var folder = OS.get_cmdline_user_args()[0].path_join(key)
        var controls = folder
        if OS.get_cmdline_user_args().size()>1:
            controls = OS.get_cmdline_user_args()[1].path_join(key)
            var pieces = JSON.parse_string(FileAccess.get_file_as_string(folder.path_join("pieces.json")))
            for piece in pieces:
                var importer = GLTFDocument.new()
                var imported = GLTFState.new()
                if importer.append_from_file(folder.path_join(piece.file), imported)!=OK:
                    quit(6)
                    return
                var solid = importer.generate_scene(imported)
                if solid.find_children("*","MeshInstance3D",true,false).size()!=1:
                    quit(7)
                    return
                solid.free()
            print(key," independent ",pieces.size())
        var report = JSON.parse_string(FileAccess.get_file_as_string(controls.path_join("scores.json")))
        var doc = GLTFDocument.new()
        var state = GLTFState.new()
        if doc.append_from_file(folder.path_join("result.glb"),state)!=OK:
            quit(1)
            return
        var scene = doc.generate_scene(state)
        root.add_child(scene)
        var parts = scene.find_children("Volume_*","MeshInstance3D",true,false)
        print(key," ",parts.size())
        if parts.size()!=report.owners.size():
            quit(2)
            return
        total+=parts.size()
        if key in ["cat","capy","fisher"]:
            var player = scene.find_children("*","AnimationPlayer",true,false)[0]
            player.play("Motion")
            player.pause()
            var rest = {}
            var skeleton = scene.find_children("*","Skeleton3D",true,false)[0]
            for t in [0.0,1.0,2.0]:
                player.seek(t,true)
                await process_frame
                await process_frame
                for part in parts:
                    var owner = report.owners[int(part.name.get_slice("_",part.name.get_slice_count("_")-1))]
                    var bone = skeleton.find_bone("Bone"+owner)
                    if bone<0:
                        quit(4)
                        return
                    var pose = skeleton.global_transform*skeleton.get_bone_global_pose(bone)
                    if not pose.is_equal_approx(part.global_transform):
                        print("Invalid parent ",part.name," ",pose," ",part.global_transform)
                        quit(5)
                        return
                    if t==0.0:
                        rest[part]=part.global_transform
                    elif rest[part].is_equal_approx(part.global_transform)!=(t==2.0 or owner=="Body"):
                        print("Unexpected motion ",part.name," ",t)
                        quit(3)
                        return
        scene.queue_free()
        await process_frame
    print("VERIFIED ",total)
    quit()
