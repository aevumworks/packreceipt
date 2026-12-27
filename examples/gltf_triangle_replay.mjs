/** Actual three.js GLTFLoader, one original indexed square, no renderer. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtempSync,readFileSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {spawnSync} from 'node:child_process';

const sha=b=>createHash('sha256').update(b).digest('hex');
export function fixture(){
  const bin=Buffer.alloc(132);
  const pos=[0,0,0, 1,0,0, 1,1,0, 0,1,0],reordered=[0,0,0, 1,1,0, 1,0,0, 0,1,0];
  pos.forEach((x,i)=>bin.writeFloatLE(x,i*4));reordered.forEach((x,i)=>bin.writeFloatLE(x,48+i*4));
  [0,1,2,0,2,3].forEach((x,i)=>bin.writeUInt16LE(x,96+i*2));
  [0,2,1,0,1,3].forEach((x,i)=>bin.writeUInt16LE(x,108+i*2));
  [0,2,1,0,3,2].forEach((x,i)=>bin.writeUInt16LE(x,120+i*2));
  const doc={asset:{version:'2.0'},buffers:[{byteLength:bin.length}],
    bufferViews:[[0,48,34962],[48,48,34962],[96,12,34963],[108,12,34963],[120,12,34963]].map(([byteOffset,byteLength,target])=>({buffer:0,byteOffset,byteLength,target})),
    accessors:[0,1].map(bufferView=>({bufferView,componentType:5126,count:4,type:'VEC3',min:[0,0,0],max:[1,1,0]})).concat([2,3,4].map(bufferView=>({bufferView,componentType:5123,count:6,type:'SCALAR',min:[0],max:[3]}))),
    meshes:[{primitives:[{attributes:{POSITION:0},indices:2}]}],nodes:[{mesh:0}],scenes:[{nodes:[0]}],scene:0};
  return {doc,bin};
}
export function glb(doc,bin){
  const j=Buffer.from(JSON.stringify(doc)),pad=Buffer.alloc(Math.ceil(j.length/4)*4,32);j.copy(pad);
  const b=Buffer.alloc(28+pad.length+bin.length);
  b.write('glTF');b.writeUInt32LE(2,4);b.writeUInt32LE(b.length,8);
  b.writeUInt32LE(pad.length,12);b.writeUInt32LE(0x4e4f534a,16);pad.copy(b,20);
  b.writeUInt32LE(bin.length,20+pad.length);b.writeUInt32LE(0x004e4942,24+pad.length);bin.copy(b,28+pad.length);
  return b;
}
function native(scene){
  let geometry;
  scene.traverse(o=>{if(o.isMesh){assert.equal(geometry,undefined);geometry=o.geometry;}});
  const position=geometry.attributes.position,idx=geometry.index;
  const bytes=Buffer.alloc(idx.count*12);
  for(let i=0;i<idx.count;i++){
    const v=idx.getX(i);
    [position.getX(v),position.getY(v),position.getZ(v)].forEach((x,k)=>bytes.writeFloatLE(x,i*12+k*4));
  }
  return {vertices:position.count,triangles:idx.count/3,ordered_position_sha256:sha(bytes)};
}
async function replay(root){
  const version=JSON.parse(readFileSync(join(root,'package.json'))).version;assert.equal(version,'0.182.0');
  const {GLTFLoader}=await import(pathToFileURL(join(root,'examples/jsm/loaders/GLTFLoader.js')));
  const {doc,bin}=fixture(),tmp=mkdtempSync(join(tmpdir(),'triangle-binding-'));
  const results={};
  try {
  for(const [name,p,i,expected] of [['baseline',0,2,true],['wrong_reorder',1,2,false],['consistent_reindex',1,3,true],['flipped_winding',0,4,false]]){
    const d=structuredClone(doc);d.meshes[0].primitives[0].attributes.POSITION=p;d.meshes[0].primitives[0].indices=i;
    const b=glb(d,bin),path=join(tmp,name+'.glb');writeFileSync(path,b);
    const parsed=await new GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),'');
    const decoded=native(parsed.scene);
    const cli=spawnSync(process.env.PYTHON||'python3',['-B','-m','packreceipt','gltf-triangle-review',join(tmp,'baseline.glb'),path],{encoding:'utf8',timeout:30000});
    assert.equal(cli.status,expected?0:1,cli.stderr);
    const receipt=JSON.parse(cli.stdout);assert.equal(receipt.matched,expected);
    for(const [k,v] of Object.entries(decoded))assert.equal(receipt.received[k],v);
    assert.equal(receipt.received.bin_sha256,sha(bin));
    assert.deepEqual(receipt.received.bounds,[[0,0,0],[1,1,0]]);
    results[name]={...decoded,matched:receipt.matched,bounds:receipt.received.bounds,same_bin:true};
  }
  const contiguous=Buffer.alloc(156);
    bin.copy(contiguous,0,0,48);
    const pts=[0,0,0,1,0,0,1,1,0,0,1,0],alt=[0,0,0,1,1,0,1,0,0,0,1,0];
    for(let v=0;v<4;v++)for(let k=0;k<3;k++){
      contiguous.writeFloatLE(pts[v*3+k],48+v*24+k*4);
      contiguous.writeFloatLE(alt[v*3+k],60+v*24+k*4);
    }
    bin.copy(contiguous,144,96,108);
    const inter=structuredClone(doc);
    inter.buffers=[{byteLength:contiguous.length}];
    inter.bufferViews=[{buffer:0,byteOffset:0,byteLength:48,target:34962},
      {buffer:0,byteOffset:48,byteLength:96,byteStride:24,target:34962},
      {buffer:0,byteOffset:144,byteLength:12,target:34963}];
    inter.accessors=[structuredClone(doc.accessors[0]),
      {...structuredClone(doc.accessors[0]),bufferView:1},
      {...structuredClone(doc.accessors[0]),bufferView:1,byteOffset:12},
      {...structuredClone(doc.accessors[2]),bufferView:2}];
    const layouts={};
    for(const [name,position,expected] of [['packed',0,true],['strided',1,true],['wrong_offset',2,false]]){
      const d=structuredClone(inter);d.meshes[0].primitives[0].attributes.POSITION=position;d.meshes[0].primitives[0].indices=3;
      const b=glb(d,contiguous),path=join(tmp,name+'.glb');writeFileSync(path,b);
      const parsed=await new GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),'');
      const decoded=native(parsed.scene);
      const cli=spawnSync(process.env.PYTHON||'python3',['-B','-m','packreceipt','gltf-triangle-review',join(tmp,'packed.glb'),path],{encoding:'utf8',timeout:30000});
      assert.equal(cli.status,expected?0:1,cli.stderr);
      const receipt=JSON.parse(cli.stdout);
      assert.equal(receipt.matched,expected);
      for(const [k,v] of Object.entries(decoded))assert.equal(receipt.received[k],v);
      assert.deepEqual(receipt.received.bounds,[[0,0,0],[1,1,0]]);
      assert.equal(receipt.received.bin_sha256,sha(contiguous));
      layouts[name]={...decoded,matched:receipt.matched,bounds:receipt.received.bounds,same_bin:true};
    }
    return {three:version,bin_sha256:sha(bin),cases:results,strided_bin_sha256:sha(contiguous),strided_cases:layouts};
  } finally {rmSync(tmp,{recursive:true,force:true});}
}
if(process.argv.length!==3)throw Error('usage: node examples/gltf_triangle_replay.mjs /path/to/three/package');
console.log(JSON.stringify(await replay(resolve(process.argv[2])),null,2));
