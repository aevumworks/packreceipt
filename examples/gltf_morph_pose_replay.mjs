/** Native GLTFLoader default morph pose: identical geometry bytes, different shape. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync,writeFileSync,mkdtempSync,rmSync } from 'node:fs';
import {tmpdir} from 'node:os';
import {spawnSync} from 'node:child_process';
import { join,resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const sha=b=>createHash('sha256').update(b).digest('hex');
function glb(doc,bin){
  const json=Buffer.from(JSON.stringify(doc)),n=Math.ceil(json.length/4)*4;
  const result=Buffer.alloc(28+n+bin.length);
  result.write('glTF');result.writeUInt32LE(2,4);result.writeUInt32LE(result.length,8);
  result.writeUInt32LE(n,12);result.writeUInt32LE(0x4e4f534a,16);result.fill(32,20,20+n);json.copy(result,20);
  result.writeUInt32LE(bin.length,20+n);result.writeUInt32LE(0x004e4942,24+n);bin.copy(result,28+n);
  return result;
}
const root=resolve(process.argv[2]||'');
const version=JSON.parse(readFileSync(join(root,'package.json'))).version;
assert.equal(version,'0.182.0');
const {GLTFLoader}=await import(pathToFileURL(join(root,'examples/jsm/loaders/GLTFLoader.js')));
const {Vector3}=await import(pathToFileURL(join(root,'build/three.module.js')));
const base=[0,0,0,1,0,0,1,1,0,0,1,0];
const left=[0,0,1,0,0,0,0,0,0,0,0,0],right=[0,0,0,0,0,1,0,0,0,0,0,0];
const indices=[0,1,2,0,2,3];
const bin=Buffer.alloc(156);
[...base,...left,...right].forEach((v,i)=>bin.writeFloatLE(v,i*4));
indices.forEach((v,i)=>bin.writeUInt16LE(v,144+i*2));
const doc={asset:{version:'2.0'},buffers:[{byteLength:bin.length}],
 bufferViews:[0,48,96].map(byteOffset=>({buffer:0,byteOffset,byteLength:48,target:34962})).concat([{buffer:0,byteOffset:144,byteLength:12,target:34963}]),
 accessors:[0,1,2].map(bufferView=>({bufferView,componentType:5126,count:4,type:'VEC3',min:[0,0,0],max:bufferView===0?[1,1,0]:[0,0,1]})).concat([{bufferView:3,componentType:5123,count:6,type:'SCALAR',min:[0],max:[3]}]),
 meshes:[{weights:[1,0],primitives:[{attributes:{POSITION:0},indices:3,targets:[{POSITION:1},{POSITION:2}]}]}],
 nodes:[{mesh:0}],scenes:[{nodes:[0]}],scene:0};
const cases=[
 ['approved',d=>{},true],
 ['wrong_mesh_weights',d=>{d.meshes[0].weights=[0,1]},false],
 ['wrong_node_override',d=>{d.nodes[0].weights=[0,1]},false],
 ['equivalent_node_override',d=>{d.meshes[0].weights=[0,1];d.nodes[0].weights=[1,0]},true],
 ['equivalent_target_reorder',d=>{d.meshes[0].primitives[0].targets.reverse();d.meshes[0].weights=[0,1]},true],
 ['missing_mesh_weights',d=>{delete d.meshes[0].weights},false],
 ['fractional_weights',d=>{d.meshes[0].weights=[0.5,0.5]},false],
];
const report={three:version,bin_sha256:sha(bin),cases:{}};
const temp=mkdtempSync(join(tmpdir(),'morph-receipt-'));
try {
for(const [name,change,want] of cases){
 const d=structuredClone(doc);change(d);
 const bytes=glb(d,bin);
 const path=join(temp,name+'.glb');writeFileSync(path,bytes);
 const parsed=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'');
 let mesh;parsed.scene.traverse(o=>{if(o.isMesh){assert.equal(mesh,undefined);mesh=o}});
 assert(mesh);const p=mesh.geometry.attributes.position,i=mesh.geometry.index;
 const v=new Vector3(),posed=[],baseOrder=[];
 for(let k=0;k<i.count;k++){
   const idx=i.getX(k);
   mesh.getVertexPosition(idx,v);posed.push(...v.toArray());
   baseOrder.push(p.getX(idx),p.getY(idx),p.getZ(idx));
 }
 const f32=values=>{const b=Buffer.alloc(values.length*4);values.forEach((x,i)=>b.writeFloatLE(x,4*i));return b;};
 const bounds=[Math.min,Math.max].map(fn=>[0,1,2].map(k=>fn(...posed.filter((_,i)=>i%3===k))));
 const pose=sha(f32(posed)),baseHash=sha(f32(baseOrder));
 const anchor=report.cases.approved;
 assert.equal(pose===(anchor?.pose_sha256||pose),want,name);
 assert.equal(baseHash,anchor?.base_sha256||baseHash);
 if(['wrong_mesh_weights','wrong_node_override','equivalent_node_override','equivalent_target_reorder'].includes(name))
   assert.deepEqual(bounds,anchor.bounds);
 const cli=spawnSync(process.env.PYTHON||'python3',['-B','-m','packreceipt','gltf-triangle-review',join(temp,'approved.glb'),path,'--default-morph-pose'],{encoding:'utf8',timeout:30000});
 assert.equal(cli.status,want?0:1,cli.stderr);const receipt=JSON.parse(cli.stdout);
 assert.equal(receipt.scope,'ordered_triangle_default_morph_pose_f32');assert.equal(receipt.matched,want);
 assert.equal(receipt.received.ordered_position_sha256,pose);assert.equal(receipt.received.bin_sha256,sha(bin));assert.deepEqual(receipt.received.bounds,bounds);
 report.cases[name]={vertices:p.count,triangles:i.count/3,base_sha256:baseHash,pose_sha256:pose,bounds,weights:mesh.morphTargetInfluences,matched:want};
}
console.log(JSON.stringify(report,null,2));
} finally {rmSync(temp,{recursive:true,force:true});}
