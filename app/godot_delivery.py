"""Godot scene wrapper enabling vertex albedo without rewriting source GLBs."""
from pathlib import Path

VERTEX_SCRIPT='''@tool
extends Node3D

var vertex_color_adaptations: int = 0

func _ready() -> void:
    vertex_color_adaptations = prepare_vertex_colors()

func prepare_vertex_colors() -> int:
    var changed := 0
    var nodes: Array[Node] = [self]
    while not nodes.is_empty():
        var node = nodes.pop_back()
        nodes.append_array(node.get_children())
        if node is MeshInstance3D and node.mesh is ArrayMesh:
            var prepared_mesh: ArrayMesh = null
            for surface in node.mesh.get_surface_count():
                var arrays = node.mesh.surface_get_arrays(surface)
                var colors = arrays[Mesh.ARRAY_COLOR]
                if colors == null or colors.size() == 0:
                    continue
                var original = node.get_active_material(surface)
                if original is BaseMaterial3D and original.vertex_color_use_as_albedo:
                    continue
                # Preserve texture/PBR settings when a standard material exists.
                # Custom shaders own their color behavior and remain untouched.
                if original != null and not original is BaseMaterial3D:
                    continue
                var material: BaseMaterial3D = original.duplicate() if original != null else StandardMaterial3D.new()
                material.vertex_color_use_as_albedo = true
                if prepared_mesh == null:
                    prepared_mesh = node.mesh.duplicate()
                prepared_mesh.surface_set_material(surface, material)
                changed += 1
            if prepared_mesh != null:
                node.mesh = prepared_mesh
    return changed
'''

SCENE='''[gd_scene load_steps=3 format=3]

[ext_resource type="PackedScene" path="model.glb" id="1_model"]
[ext_resource type="Script" path="godot_vertex_colors.gd" id="2_script"]

[node name="GeneratedAsset" type="Node3D"]
script = ExtResource("2_script")

[node name="Model" parent="." instance=ExtResource("1_model")]
'''


def write_godot_delivery(folder):
    folder=Path(folder)
    (folder/'godot_vertex_colors.gd').write_text(VERTEX_SCRIPT,encoding='utf-8')
    (folder/'model.tscn').write_text(SCENE,encoding='utf-8')
