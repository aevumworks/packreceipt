/** Native three.js GLTFLoader test, original two-primitive GLB, no renderer. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtempSync, mkdirSync, readFileSync, writeFileSync, copyFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {spawnSync} from 'node:child_process';

const sha = data => createHash('sha256').update(data).digest('hex');
const THREE_VERSION = '0.182.0';
const EXPECTED = {
  baseline: {explicit:true, selected:[4,6], contract:'match'},
  wrong_default: {explicit:true, selected:[3,3], contract:'different'},
  reordered: {explicit:true, selected:[4,6], contract:'match'},
  missing_default: {explicit:false, selected:[3,3], contract:'unverified'},
  missing_after_reorder: {explicit:false, selected:[4,6], contract:'unverified'}
};

function fixture() {
  const bin = Buffer.alloc(104);
  const positions = [
    [0,0,0, 1,0,0, 0,1,0],
    [0,0,0, 1,0,0, 1,1,0, 0,1,0]
  ];
  positions[0].forEach((n,i)=>bin.writeFloatLE(n,i*4));
  [0,1,2].forEach((n,i)=>bin.writeUInt16LE(n,36+i*2));
  positions[1].forEach((n,i)=>bin.writeFloatLE(n,44+i*4));
  [0,1,2,0,2,3].forEach((n,i)=>bin.writeUInt16LE(n,92+i*2));
  const gltf={
    asset:{version:'2.0'},
    buffers:[{byteLength:bin.length}],
    bufferViews:[
      {buffer:0,byteOffset:0,byteLength:36,target:34962},
      {buffer:0,byteOffset:36,byteLength:6,target:34963},
      {buffer:0,byteOffset:44,byteLength:48,target:34962},
      {buffer:0,byteOffset:92,byteLength:12,target:34963}
    ],
    accessors:[
      {bufferView:0,componentType:5126,count:3,type:'VEC3',min:[0,0,0],max:[1,1,0]},
      {bufferView:1,componentType:5123,count:3,type:'SCALAR',min:[0],max:[2]},
      {bufferView:2,componentType:5126,count:4,type:'VEC3',min:[0,0,0],max:[1,1,0]},
      {bufferView:3,componentType:5123,count:6,type:'SCALAR',min:[0],max:[3]}
    ],
    meshes:[{primitives:[{attributes:{POSITION:0},indices:1}]},{primitives:[{attributes:{POSITION:2},indices:3}]}],
    nodes:[{mesh:0},{mesh:1}],
    scenes:[{nodes:[0]},{nodes:[1]}],
    scene:1
  };
  return {gltf,bin};
}

function glb(json,bin) {
  const bytes=Buffer.from(JSON.stringify(json));
  const padded=Buffer.alloc(Math.ceil(bytes.length/4)*4,0x20);
  bytes.copy(padded);
  const out=Buffer.alloc(12+8+padded.length+8+bin.length);
  out.writeUInt32LE(0x46546c67,0);out.writeUInt32LE(2,4);out.writeUInt32LE(out.length,8);
  out.writeUInt32LE(padded.length,12);out.writeUInt32LE(0x4e4f534a,16);padded.copy(out,20);
  const offset=20+padded.length;
  out.writeUInt32LE(bin.length,offset);out.writeUInt32LE(0x004e4942,offset+4);bin.copy(out,offset+8);
  return out;
}
function shape(scene) {
  const counts=[];
  scene.traverse(o=>{if(o.isMesh)counts.push([o.geometry.attributes.position.count,o.geometry.index.count]);});
  assert.equal(counts.length,1);
  return counts[0];
}

function runPack(cwd,...args) {
  const run=spawnSync(process.env.PYTHON || 'python3',['-S','-B','-m','packreceipt',...args],{cwd,encoding:'utf8',timeout:30000});
  if(run.error)throw run.error;
  if(run.status===null||run.status===2) throw Error('PackReceipt failed: '+run.stderr);
  return run.status;
}

export async function replay(threeRoot,cwd=process.cwd()) {
  const version=JSON.parse(readFileSync(join(threeRoot,'package.json'),'utf8')).version;
  assert.equal(version,THREE_VERSION);
  const {GLTFLoader}=await import(pathToFileURL(join(threeRoot,'examples/jsm/loaders/GLTFLoader.js')));
  const {gltf,bin}=fixture();
  const root=mkdtempSync(join(tmpdir(),'default-scene-replay-'));
  try {
    const results={};
    for(const [name,expectation] of Object.entries(EXPECTED)) {
      const json=structuredClone(gltf);
      if(name==='reordered'||name==='missing_after_reorder')json.scenes.reverse();
      if(name==='wrong_default'||name==='reordered')json.scene=0;
      if(name.startsWith('missing_'))delete json.scene;
      const bytes=glb(json,bin);
      const folder=join(root,name);mkdirSync(folder);
      writeFileSync(join(folder,'model.glb'),bytes);
      const original=bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
      const parsed=await new GLTFLoader().parseAsync(original,'');
      const selected=shape(parsed.scene);
      const all=parsed.scenes.map(shape).sort((a,b)=>a[0]-b[0]);
      assert.deepEqual(all,[[3,3],[4,6]]);
      const explicit=Object.hasOwn(json,'scene');
      const contract=explicit?(selected[0]===4&&selected[1]===6?'match':'different'):'unverified';
      assert.deepEqual({explicit,selected,contract},expectation);
      assert.equal(sha(bytes.subarray(bytes.length-bin.length)),sha(bin));
      results[name]={explicit,selected,all,contract,same_bin:true};
    }
    const approved=join(root,'approved.json'),wrong=join(root,'wrong.json'),received=join(root,'received');
    mkdirSync(received);
    copyFileSync(join(root,'wrong_default','model.glb'),join(received,'model.glb'));
    const scan_approved=runPack(cwd,'scan',join(root,'baseline'),'--out',approved);
    const scan_wrong=runPack(cwd,'scan',join(root,'wrong_default'),'--out',wrong);
    const transfer={
      scan_approved,scan_wrong,
      received_against_wrong_freeze:runPack(cwd,'verify',wrong,received,'--require-manifest-sha256',sha(readFileSync(wrong)),'--html',join(root,'wrong.html')),
      received_against_approved_freeze:runPack(cwd,'verify',approved,received,'--require-manifest-sha256',sha(readFileSync(approved)),'--html',join(root,'approved.html'))
    };
    assert.deepEqual(transfer,{scan_approved:0,scan_wrong:0,received_against_wrong_freeze:0,received_against_approved_freeze:1});
    return {three:version,geometry_bin_sha256:sha(bin),cases:results,transfer};
  } finally {rmSync(root,{recursive:true,force:true});}
}

if(process.argv.length!==3)throw Error('usage: node examples/gltf_default_scene_replay.mjs /path/to/trusted/three/package');
console.log(JSON.stringify(await replay(resolve(process.argv[2])),null,2));
