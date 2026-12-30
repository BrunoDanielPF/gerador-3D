extends SceneTree

func _initialize():
    call_deferred("render_set")

func render_set():
    var args = OS.get_cmdline_user_args()
    var offline = OS.get_environment("FORMA_FORCE_DRAW") == "1"
    var base = args[0]
    var target = base.path_join("renders")
    DirAccess.make_dir_recursive_absolute(target)
    var cases = JSON.parse_string(FileAccess.get_file_as_string(base.path_join("sources.json")))
    var port = SubViewport.new()
    port.size=Vector2i(768,768)
    port.transparent_bg=true
    port.msaa_3d=Viewport.MSAA_4X
    port.render_target_update_mode=SubViewport.UPDATE_ALWAYS
    root.add_child(port)
    var camera=Camera3D.new()
    port.add_child(camera)
    camera.current=true
    camera.projection=Camera3D.PROJECTION_ORTHOGONAL
    camera.size=2.7
    var env=Environment.new()
    env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color=Color.WHITE
    env.ambient_light_energy=0.60
    camera.environment=env
    var light=DirectionalLight3D.new()
    port.add_child(light)
    light.rotation_degrees=Vector3(-48,-32,0)
    light.light_energy=1.25
    light.light_specular=0.1
    for item in cases:
        var key=item.id
        if args.size()>1 and not args.has(key):
            continue
        var doc=GLTFDocument.new()
        var state=GLTFState.new()
        if doc.append_from_file(base.path_join("source/"+key+".glb"),state)!=OK:
            quit(1)
            return
        var scene=doc.generate_scene(state)
        var pivot=Node3D.new()
        port.add_child(pivot)
        pivot.add_child(scene)
        await process_frame
        if offline:
            RenderingServer.force_draw(false)
        else:
            await RenderingServer.frame_post_draw
        var bounds
        var objects=scene.find_children("*","MeshInstance3D",true,false)
        if scene is MeshInstance3D:
            objects.append(scene)
        for obj in objects:
            var mesh=obj.mesh
            for surface in range(mesh.get_surface_count()):
                var material = obj.get_active_material(surface)
                if item.get("unlit", false) and material is BaseMaterial3D:
                    var raw = material.duplicate()
                    raw.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
                    obj.set_surface_override_material(surface,raw)
                elif material is BaseMaterial3D and not material.albedo_texture:
                    var matte = material.duplicate()
                    matte.metallic=0.0
                    matte.roughness=0.85
                    if matte.albedo_color.v > 0.72 and matte.albedo_color.s < 0.1:
                        matte.albedo_color = Color("#849bb2") if mesh.get_surface_count()==1 else Color("#bfc6cd")
                    obj.set_surface_override_material(surface,matte)
            if obj.skin:
                mesh=obj.bake_mesh_from_current_skeleton_pose()
            if mesh:
                var box=obj.global_transform*mesh.get_aabb()
                bounds=box if bounds==null else bounds.merge(box)
        if bounds==null or bounds.size.length()==0:
            printerr(key," no geometry")
            quit(2)
            return
        var factor=2.5/bounds.size.length()
        pivot.scale=Vector3.ONE*factor
        pivot.position=-bounds.get_center()*factor
        var motion = item.get("motion", false)
        camera.size = item.get("size", 2.7)
        var target_point = Vector3(0,item.get("height",0.0),0)
        var width = 384 if motion else 768
        port.size = Vector2i(width,width)
        var player
        if motion:
            player = scene.find_children("*","AnimationPlayer",true,false)[0]
            player.play("Motion")
            player.pause()
        if offline:
            await process_frame
        for frame in range(24 if motion else 1):
            if motion:
                player.seek(frame*player.current_animation_length/24.0,true)
                await process_frame
            var atlas=Image.create(width*4,width*2,false,Image.FORMAT_RGBA8)
            for i in range(8):
                var angle=deg_to_rad(i*45.0+item.get("yaw",0))
                light.rotation_degrees=Vector3(-48,rad_to_deg(angle)-32,0)
                camera.position=target_point+Vector3(sin(angle),item.get("slope",0.14),cos(angle))*5
                camera.look_at(target_point)
                if offline:
                    pivot.force_update_transform()
                    for obj in objects:
                        obj.force_update_transform()
                    light.force_update_transform()
                    camera.force_update_transform()
                    RenderingServer.force_sync()
                    RenderingServer.force_draw(false)
                    RenderingServer.force_sync()
                else:
                    await RenderingServer.frame_post_draw
                var im=port.get_texture().get_image()
                im.convert(Image.FORMAT_RGBA8)
                atlas.blit_rect(im,Rect2i(0,0,width,width),Vector2i(i%4,i/4)*width)
            var suffix = ("-%02d" % frame) if motion else ""
            if atlas.save_png(target.path_join(key+suffix+".png"))!=OK:
                quit(3)
                return
        print(key)
        pivot.free()
    quit()
