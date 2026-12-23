extends SceneTree
func _initialize():
    call_deferred("render_models")

func render_models():
    var port=SubViewport.new()
    port.size=Vector2i(640,640)
    port.render_target_update_mode=SubViewport.UPDATE_ALWAYS
    root.add_child(port)
    var camera=Camera3D.new()
    port.add_child(camera)
    camera.current=true
    camera.projection=Camera3D.PROJECTION_ORTHOGONAL
    var env=Environment.new()
    env.background_mode=Environment.BG_COLOR
    env.background_color=Color("#142030")
    env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color=Color.WHITE
    env.ambient_light_energy=1.15
    camera.environment=env
    var light=DirectionalLight3D.new()
    port.add_child(light)
    light.rotation_degrees=Vector3(-45,-30,0)
    light.light_energy=1.45
    for key in ["fisher","chest","cat","capy"]:
        var instance=load("res://"+key+"0.tscn").instantiate()
        port.add_child(instance)
        var player=instance.find_children("*","AnimationPlayer",true,false)[0]
        player.play("Motion")
        player.pause()
        for step in [0,1,2]:
            var center=Vector3(0,1,0)
            var view=Vector3(2,0.9,4)
            camera.size=2.36
            if key=="chest":
                center=Vector3(0,.79,0)
                view=Vector3(2,2.6,4) if step<2 else Vector3(-2,1.4,-4)
                camera.size=2.75
            camera.position=center+view
            camera.look_at(center)
            player.seek(([0.,1.,.8] if key=="chest" else [0.,.5,1.5])[step],true)
            await process_frame
            await RenderingServer.frame_post_draw
            await RenderingServer.frame_post_draw
            var image=port.get_texture().get_image()
            image.save_png("res://"+key+str(step)+".png")
        instance.queue_free()
        await process_frame
    quit()
