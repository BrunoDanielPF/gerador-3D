extends SceneTree
func _initialize():
    call_deferred("check")
func check():
    var expected = JSON.parse_string(FileAccess.get_file_as_string("res://expected.json"))
    var passed = {}
    for key in expected:
        var model = load("res://" + key + ".glb").instantiate()
        root.add_child(model)
        var skeleton = model.find_children("*","Skeleton3D",true,false)[0]
        var player = model.find_children("*","AnimationPlayer",true,false)[0]
        player.play("Motion")
        player.seek(0.5,true)
        var names = []
        for part in expected[key]:
            var i = skeleton.find_bone("Bone"+part)
            var p = expected[key][part]
            if i < 0 or skeleton.get_bone_rest(i).origin.distance_to(Vector3(p[0],p[1],p[2])) > 0.0001 or skeleton.get_bone_pose_rotation(i).is_equal_approx(Quaternion.IDENTITY):
                print(key,part,i)
                quit(2)
                return
            names.append(part)
        var meshes = model.find_children("*","MeshInstance3D",true,false)
        if meshes.size()!=names.size()+1:
            quit(3)
            return
        for mesh in meshes:
            if mesh.skin==null or mesh.get_active_material(0).albedo_texture==null:
                quit(4)
                return
        passed[key]=names
        model.queue_free()
        await process_frame
    var f=FileAccess.open("res://verified.json",FileAccess.WRITE)
    f.store_string(JSON.stringify(passed))
    f.close()
    print(passed.size()," clips verified")
    quit()
