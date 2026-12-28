extends SceneTree

func _initialize():
    call_deferred("run")

func check_clip(data: PackedByteArray, expected: Array, capture: String) -> bool:
    var doc = GLTFDocument.new()
    var state = GLTFState.new()
    if doc.append_from_buffer(data, "", state) != OK:
        return false
    var scene = doc.generate_scene(state)
    if scene == null:
        return false
    root.add_child(scene)
    var players = scene.find_children("*","AnimationPlayer",true,false)
    var rigs = scene.find_children("*","Skeleton3D",true,false)
    if players.size()!=1 or rigs.size()!=1 or not players[0].has_animation("Motion"):
        return false
    var skeleton = rigs[0]
    var player = players[0]
    var meshes = scene.find_children("*","MeshInstance3D",true,false)
    if meshes.is_empty():
        return false
    for mesh in meshes:
        if mesh.skin==null or mesh.get_active_material(0).albedo_texture==null:
            return false
    player.play("Motion")
    player.pause()
    var moved = {}
    var frames = []
    for step in range(33):
        var frame = {}
        player.seek(step*player.current_animation_length/32.0,true)
        await process_frame
        for i in range(skeleton.get_bone_count()):
            var name = skeleton.get_bone_name(i)
            if capture:
                var global_pose = skeleton.get_bone_global_pose(i)
                var rows = []
                for v in [global_pose.basis.x,global_pose.basis.y,global_pose.basis.z,global_pose.origin]:
                    rows.append([v.x,v.y,v.z])
                frame[name]=rows
            var pose = skeleton.get_bone_pose(i)
            var rest = skeleton.get_bone_rest(i)
            if not pose.is_finite() or not pose.origin.is_equal_approx(rest.origin):
                printerr("Invalid pivot ", name, " at ", step)
                return false
            if not pose.basis.is_equal_approx(rest.basis):
                if step==0 or step==32 or not expected.has(name):
                    printerr("Unexpected rotation ", name, " at ", step)
                    return false
                moved[name]=true
        frames.append(frame)
    scene.free()
    if capture:
        var stream = FileAccess.open(capture,FileAccess.WRITE)
        stream.store_string(JSON.stringify(frames,"",true,true))
        stream.close()
    return moved.size()==expected.size()

func run():
    var args = OS.get_cmdline_user_args()
    var expected = {
        "cat":["BoneWheelFrontLeft","BoneWheelFrontRight","BoneWheelRearLeft","BoneWheelRearRight"],
        "chest":["BoneLid"],
        "fisher":["BoneHead","BoneArmR","BoneElbowR","BoneThighR","BoneKneeR","BoneArmL","BoneElbowL","BoneThighL","BoneKneeL"]
    }
    expected.capy=expected.cat
    expected.car=expected.cat
    expected.head=["BoneHead"]
    expected.head2=expected.head
    for i in range(1,args.size()):
        var key = args[i]
        var path = args[0].path_join(key+".txt")
        var local_package = args[0].path_join(key+"/godot-asset.zip")
        var package = local_package
        if not FileAccess.file_exists(local_package):
            var id = FileAccess.get_file_as_string(path).strip_edges()
            package = args[0].get_base_dir().get_base_dir().path_join("models/"+id+"/godot-asset.zip")
        var zip = ZIPReader.new()
        if zip.open(package)!=OK:
            quit(1)
            return
        var labels=expected[key].duplicate()
        if package==local_package and key in ["cat","capy"]:
            labels.append("BonePassenger")
        for level in range(3):
            var data = zip.read_file("motion-%d.glb"%level)
            var capture = args[0].path_join(key+"/poses-%d.json"%level) if package==local_package else ""
            if not await check_clip(data,labels,capture):
                printerr("Invalid clip ",key,level)
                quit(2)
                return
        zip.close()
        print(key," 3 clips x 33 poses verified")
    quit()
