extends SceneTree

func _initialize():
    call_deferred("check")

func check():
    var tracks = 0
    for key in ["cat","capy","fisher","chest"]:
        for level in range(3):
            var folder = "res://" + key + str(level) + "/"
            var report = JSON.parse_string(FileAccess.get_file_as_string(folder+"report.json"))
            var doc = GLTFDocument.new()
            var state = GLTFState.new()
            var control = report.has("control")
            var file = "static.glb" if control else "motion.glb"
            assert(doc.append_from_file(ProjectSettings.globalize_path(folder+file),state)==OK)
            var scene = doc.generate_scene(state)
            root.add_child(scene)
            if not control:
                var skeleton = scene.find_children("*","Skeleton3D",true,false)[0]
                var player = scene.find_children("*","AnimationPlayer",true,false)[0]
                player.play("Motion")
                player.pause()
                var rest = {}
                for time in [0.0,1.0,2.0]:
                    player.seek(time,true)
                    await process_frame
                    for label in report.rig:
                        var bone = skeleton.find_bone("Bone"+label)
                        assert(bone>=0)
                        var pose = skeleton.get_bone_global_pose(bone)
                        if time==0:
                            rest[label] = pose
                        elif time==1:
                            assert(not rest[label].basis.is_equal_approx(pose.basis))
                            assert(rest[label].origin.is_equal_approx(pose.origin))
                            tracks+=1
                        else:
                            assert(rest[label].is_equal_approx(pose))
            scene.queue_free()
            await process_frame
    print("VERIFIED ",tracks)
    quit()
