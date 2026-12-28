extends SceneTree

func _initialize():
    call_deferred("check")

func check():
    var base = OS.get_cmdline_user_args()[0]
    for key in ["owl","seal","radio","tricycle","robot","cat","capy","fisher","chest","rabbit","bear"]:
        var folder = base.path_join(key)
        var report = JSON.parse_string(FileAccess.get_file_as_string(folder.path_join("scores.json")))
        var gltf = GLTFDocument.new()
        var state = GLTFState.new()
        if gltf.append_from_file(folder.path_join("result.glb"),state)!=OK:
            quit(1)
            return
        var scene = gltf.generate_scene(state)
        root.add_child(scene)
        if report.get("look",false):
            var player = scene.find_children("*","AnimationPlayer",true,false)[0]
            player.play("Look")
            player.pause()
            var start = {}
            var offsets = {}
            var neck = scene.find_child("NeckPivot",true,false)
            var labels = ["head","nose","eye1","eye-1","muzzle","ear1","ear-1","body"]
            for sample in range(33):
                player.seek(sample/16.0,true)
                await process_frame
                for label in labels:
                    var obj = scene.find_child(label,true,false)
                    var pose = obj.global_transform
                    if sample == 0:
                        start[label]=pose
                        offsets[label]=neck.global_transform.affine_inverse()*pose
                    if (sample == 32 or label=="body") and not pose.is_equal_approx(start[label]):
                        quit(4)
                        return
                    if not label.begins_with("ear") and label!="body":
                        if not (neck.global_transform.affine_inverse()*pose).is_equal_approx(offsets[label]):
                            quit(5)
                            return
                    if sample==8 and label.begins_with("ear") and (neck.global_transform.affine_inverse()*pose).is_equal_approx(offsets[label]):
                        quit(7)
                        return
                    if sample==8 and label!="body" and pose.is_equal_approx(start[label]):
                        quit(6)
                        return
            print(key," 33 poses verified")
        if report.accepted:
            var player = scene.find_children("*","AnimationPlayer",true,false)[0]
            var wheels = ["Front", "RearLeft", "RearRight"]
            var pivots = {}
            var initial = {}
            for label in wheels + ["Shell","Frame"]:
                initial[label] = scene.find_child(label,true,false).global_transform
                pivots[label] = initial[label].origin
            player.play("Roll")
            player.pause()
            var distance = TAU*report.params[4]
            for sample in range(33):
                var fraction = sample/32.0
                player.seek(2*fraction,true)
                await process_frame
                for label in wheels:
                    var w = scene.find_child(label,true,false)
                    var radius = report.params[4 if label=="Front" else 5]
                    var angle = distance*fraction/radius
                    var expected = Basis(Vector3.RIGHT,angle)
                    if w.global_position.distance_to(pivots[label])>0.00001 or w.global_basis.y.distance_to(expected.y)>0.0001 or w.global_basis.x.distance_to(expected.x)>0.0001:
                        print("Unexpected pivot or rotation ",label," ",fraction," ",w.global_transform)
                        quit(2)
                        return
                for label in ["Frame","Shell"]:
                    if not initial[label].is_equal_approx(scene.find_child(label,true,false).global_transform):
                        quit(3)
                        return
            print(key," 99 wheel poses verified")
        scene.queue_free()
        await process_frame
        print("Loaded ",key)
    print("VERIFIED 11")
    quit()
