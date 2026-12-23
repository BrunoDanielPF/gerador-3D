extends Node3D
@export var configuration: Dictionary

func vec(values):
    return Vector3(values[0],values[1],values[2])

func decoration(parent_node,dimensions,offset,color,round_part=false):
    var part=MeshInstance3D.new()
    if round_part:
        var tube=CylinderMesh.new()
        tube.top_radius=dimensions.y/2
        tube.bottom_radius=tube.top_radius
        tube.height=dimensions.x
        tube.radial_segments=12
        part.mesh=tube
        part.rotation.z=PI/2
    else:
        var block=BoxMesh.new()
        block.size=dimensions
        part.mesh=block
    var surface=StandardMaterial3D.new()
    surface.albedo_color=Color(color)
    part.material_override=surface
    part.position=offset
    parent_node.add_child(part)

func fittings(body,lid):
    var cavity=vec(configuration.cavity)
    var pivot=vec(configuration.hinge)
    var scale_unit=cavity.x
    var floor_y=pivot.y-cavity.y
    for i in range(5):
        var width=cavity.x/5
        decoration(body,Vector3(width*0.99,scale_unit*0.009,cavity.z*0.99),Vector3((i-2)*width,floor_y,0),"#773d25" if i%2==0 else "#854830")
    for side in [-1,1]:
        var pin=Vector3(side*scale_unit*0.38,0,0)
        decoration(body,Vector3(0.19,0.045,0.045)*scale_unit,pivot+pin,"#633f22",true)
        decoration(lid,Vector3(0.09,0.052,0.052)*scale_unit,pin,"#d99b42",true)
        decoration(lid,Vector3(0.09,0.085,0.014)*scale_unit,pin+Vector3(0,0.043,-0.004)*scale_unit,"#c18539")
    var front=configuration.shapes.Body[0].center[2]+configuration.shapes.Body[0].size[2]/2
    var clasp=Vector3(0,0.013*scale_unit,front-pivot.z)
    decoration(lid,Vector3(0.17,0.037,0.019)*scale_unit,clasp,"#be863a")
    decoration(lid,Vector3(0.032,0.043,0.018)*scale_unit,clasp+Vector3(0,-0.026,0.007)*scale_unit,"#c89c49")
    for side in [-1,1]:
        decoration(body,Vector3(cavity.x,cavity.y*0.99,scale_unit*0.008),Vector3(0,floor_y+cavity.y/2,side*cavity.z/2),"#462418")
        decoration(body,Vector3(scale_unit*0.008,cavity.y*0.99,cavity.z),Vector3(side*cavity.x/2,floor_y+cavity.y/2,0),"#582d1c")

func _ready():
    var skeleton=find_children("*","Skeleton3D",true,false)[0]
    var attachments={}
    for label in configuration.shapes:
        var joint=BoneAttachment3D.new()
        joint.name="Mount"+label
        skeleton.add_child(joint)
        joint.bone_name="Bone"+label
        attachments[label]=joint
        var proxy=AnimatableBody3D.new()
        proxy.name="Proxy"+label
        proxy.sync_to_physics=false
        joint.add_child(proxy)
        for spec in configuration.shapes[label]:
            var collider=CollisionShape3D.new()
            collider.position=vec(spec.center)
            if spec.has("radius"):
                var wheel=CylinderShape3D.new()
                wheel.height=spec.height
                wheel.radius=spec.radius
                collider.shape=wheel
                collider.rotation.z=PI/2
            else:
                var box=BoxShape3D.new()
                box.size=vec(spec.size)
                collider.shape=box
            proxy.add_child(collider)
    if configuration.cavity!=null:
        fittings(attachments.Body,attachments.Lid)
