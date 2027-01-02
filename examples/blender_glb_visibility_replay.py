import bpy, json, struct
from pathlib import Path
import sys
root=Path(sys.argv[sys.argv.index('--')+1]);root.mkdir(parents=True,exist_ok=False)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
for name,viewport,render in [('both',True,True),('viewport_only',True,False),('render_only',False,True),('neither',False,False)]:
    bpy.ops.mesh.primitive_cube_add(size=1,location=(len(bpy.data.objects)*2,0,0))
    obj=bpy.context.object;obj.name=name;obj.hide_viewport=not viewport;obj.hide_render=not render
# Add two collection scoped objects.
for name,viewport,render in [('collection_viewport_only',True,False),('collection_render_only',False,True)]:
    coll=bpy.data.collections.new(name+'-group');scene.collection.children.link(coll)
    bpy.ops.mesh.primitive_cube_add(size=1,location=(len(bpy.data.objects)*2,0,0))
    obj=bpy.context.object;obj.name=name
    for old in list(obj.users_collection):old.objects.unlink(obj)
    coll.objects.link(obj);coll.hide_viewport=not viewport;coll.hide_render=not render
results=[]
expected={'default':set(['both','viewport_only','render_only','neither','collection_viewport_only','collection_render_only']),
          'visible':set(['both','viewport_only','collection_viewport_only']),
          'renderable':set(['both','render_only','collection_render_only']),
          'both':set(['both'])}
for name,visible,renderable in [('default',False,False),('visible',True,False),('renderable',False,True),('both',True,True)]:
    output=root/(name+'.glb')
    status=bpy.ops.export_scene.gltf(filepath=str(output),export_format='GLB',use_visible=visible,use_renderable=renderable,export_animations=False,export_cameras=False,export_lights=False)
    raw=output.read_bytes(); magic,version,length=struct.unpack_from('<4sII',raw)
    assert magic==b'glTF' and version==2 and length==len(raw)
    chunk,kind=struct.unpack_from('<I4s',raw,12);assert kind==b'JSON'
    data=json.loads(raw[20:20+chunk])
    names={n['name'] for n in data['nodes'] if 'mesh' in n}
    results.append(dict(policy=name,status=sorted(status),actual=sorted(names),expected=sorted(expected[name]),exact=names==expected[name]))
(root/'observed.json').write_text(json.dumps(dict(blender=bpy.app.version_string,cases=results),indent=2)+'\n')
print('RESULT',json.dumps(dict(blender=bpy.app.version_string,cases=results)))
