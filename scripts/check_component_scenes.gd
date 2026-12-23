extends SceneTree
func _initialize():
    call_deferred("check")
func check():
    var expected=JSON.parse_string(FileAccess.get_file_as_string("res://expected.json"))
    var verified={}
    for key in expected:
        var model=load("res://"+key+".tscn").instantiate()
        root.add_child(model)
        var player=model.find_children("*","AnimationPlayer",true,false)[0]
        var skeleton=model.find_children("*","Skeleton3D",true,false)[0]
        player.play("Motion")
        player.pause()
        player.seek(0,true)
        await physics_frame
        await process_frame
        var start={}
        for label in expected[key].shapes:
            var proxy=model.find_child("Proxy"+label,true,false)
            assert(proxy!=null and proxy.get_child_count()==expected[key].shapes[label].size())
            for shape in proxy.get_children():
                assert(shape.shape!=null and not shape.disabled)
            start[label]=proxy.global_transform
        player.seek(0.5,true)
        await process_frame
        await physics_frame
        await process_frame
        for label in start:
            var proxy=model.find_child("Proxy"+label,true,false)
            var bone=skeleton.find_bone("Bone"+label)
            assert(bone>=0)
            assert(proxy.global_transform.is_equal_approx(skeleton.global_transform*skeleton.get_bone_global_pose(bone)))
            if label!="Body":
                assert(not proxy.global_transform.is_equal_approx(start[label]))
        verified[key]=start.keys()
        print(key," ",start.size())
        model.queue_free()
        await process_frame
    var file=FileAccess.open("res://checked.json",FileAccess.WRITE)
    file.store_string(JSON.stringify(verified))
    file.close()
    quit()
