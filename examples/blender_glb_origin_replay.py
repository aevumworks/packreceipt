"""Create original native Blender GLBs with translated hierarchy variants."""
import bpy
from pathlib import Path
import sys
root=Path(sys.argv[sys.argv.index("--")+1]);root.mkdir(parents=True,exist_ok=False)
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_cube_add(size=1,location=(2,0,0));a=bpy.context.object;a.name="left"
bpy.ops.mesh.primitive_cube_add(size=1,location=(8,0,0));b=bpy.context.object;b.name="right"

def export(name):
    output=root/(name+".glb")
    result=bpy.ops.export_scene.gltf(filepath=str(output),export_format="GLB",export_animations=False)
    if result!={"FINISHED"}:raise ValueError("export failure")

export("baseline")
b.location.x=9;export("shifted")
b.location.x=8
parent=bpy.data.objects.new("group",None);bpy.context.scene.collection.objects.link(parent)
parent.location.x=5
a.parent=parent;a.location.x=-3
b.parent=parent;b.location.x=3
export("compensated")
parent.location.x=6;export("parent_shifted")
# Export a separately declared unsupported case.
parent.rotation_euler.z=0.5;export("rotated")
