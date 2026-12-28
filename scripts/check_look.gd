extends SceneTree

func _initialize():
    call_deferred("check")

func check():
    var base = OS.get_cmdline_user_args()[0]
    for key in ["cat","capy","fisher"]:
        for original in [true,false]:
            var file = base.get_base_dir().path_join("cargo-v1/"+key+"/result.glb") if original else base.path_join(key+".glb")
            var doc = GLTFDocument.new()
            var state = GLTFState.new()
            if doc.append_from_file(file,state)!=OK:
                quit(1)
                return
            var scene = doc.generate_scene(state)
            root.add_child(scene)
            var player = scene.find_children("*","AnimationPlayer",true,false)[0]
            var skeleton = scene.find_children("*","Skeleton3D",true,false)[0]
            player.play("Motion")
            player.pause()
            var frames = []
            for i in range(33):
                player.seek(i/16.0,true)
                await process_frame
                await process_frame
                var frame = {}
                for j in range(skeleton.get_bone_count()):
                    var label = skeleton.get_bone_name(j)
                    var pose = skeleton.get_bone_global_pose(j)
                    var delta = pose*skeleton.get_bone_global_rest(j).affine_inverse()
                    if (i==0 or i==32 or label=="BoneBody") and not delta.is_equal_approx(Transform3D.IDENTITY):
                        print(key,label,i,delta)
                        quit(2)
                        return
                    if i==8 and label=="BoneNeck" and abs(delta.basis.get_euler().y)<0.01:
                        quit(3)
                        return
                    var rows = []
                    for v in [pose.basis.x,pose.basis.y,pose.basis.z,pose.origin]:
                        rows.append([v.x,v.y,v.z])
                    frame[label]=rows
                frames.append(frame)
            var suffix = "-original" if original else ""
            var output = FileAccess.open(base.path_join(key+suffix+".json"),FileAccess.WRITE)
            output.store_string(JSON.stringify(frames,"",true,true))
            output.close()
            print(key,suffix," 33 poses ",frames[0].keys())
            scene.free()
    quit()
