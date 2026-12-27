/** Optional pinned Khronos MultipleScenes native loader replay; no asset bundling. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,lstatSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const REVISION='6927e3f720516e33929f0361d564a2c075f4b3d2';
const FILES={
  'MultipleScenes.gltf':[1913,'ae2aac8c01c8e9acd588d699fa6fceebb8ba1b5c2b5cc4a9c7ed64c60f356348'],
  'MultipleScenes_triangle.bin':[44,'898ed7f560dca9907a80c98be57fbbc0f3a092d2e3683b964ffcfa75c549ac62'],
  'MultipleScenes_square.bin':[60,'2d73fc484aab11784e8773862e69b28cb7e0d7d1aadac6032ceea7c490cfd15e']
};
const CASES=['baseline','wrong_default','reordered','missing_default','missing_after_reorder'];
const checked=files=>Object.fromEntries(Object.entries(files).map(([key,bytes])=>[key,createHash('sha256').update(bytes).digest('hex')]));

function readPinned(root) {
  const files={};
  for(const [name,[length,digest]] of Object.entries(FILES)){
    const path=join(root,name);
    const stat=lstatSync(path);
    assert(stat.isFile() && stat.size===length);
    const bytes=readFileSync(path);
    assert.equal(bytes.length,length);
    assert.equal(checked({[name]:bytes})[name],digest);
    files[name]=bytes;
  }
  return files;
}
function shape(scene) {
  const counts=[];
  scene.traverse(o=>{if(o.isMesh)counts.push([o.geometry.attributes.position.count,o.geometry.index.count]);});
  assert.equal(counts.length,1);
  return counts[0];
}

async function replay(threeRoot,sampleRoot) {
  const version=JSON.parse(readFileSync(join(threeRoot,'package.json'),'utf8')).version;
  assert.equal(version,'0.182.0');
  // Node's fetch can consume data URLs; adapt the browser progress event used
  // by FileLoader without changing loader geometry, scene or URI handling.
  if(typeof globalThis.ProgressEvent==='undefined'){
    globalThis.ProgressEvent=class ProgressEvent extends Event {
      constructor(type,init={}) {super(type);this.lengthComputable=!!init.lengthComputable;this.loaded=init.loaded||0;this.total=init.total||0;}
    };
  }
  const {GLTFLoader}=await import(pathToFileURL(join(threeRoot,'examples/jsm/loaders/GLTFLoader.js')));
  const {LoadingManager}=await import(pathToFileURL(join(threeRoot,'build/three.module.js')));
  const before=readPinned(sampleRoot);
  const original=JSON.parse(before['MultipleScenes.gltf']);
  const expectedUris=Object.keys(FILES).filter(n=>n.endsWith('.bin'));
  assert.deepEqual(original.buffers.map(b=>b.uri),expectedUris);
  const cases={};
  for(const name of CASES){
    const json=structuredClone(original);
    if(name==='reordered'||name==='missing_after_reorder')json.scenes.reverse();
    if(name==='wrong_default'||name==='reordered')json.scene=0;
    if(name.startsWith('missing_'))delete json.scene;
    assert.deepEqual(json.buffers.map(b=>b.uri),expectedUris);
    const resolved=new Set();
    const manager=new LoadingManager();
    manager.setURLModifier(uri=>{
      if(!expectedUris.includes(uri)) throw Error('unexpected URI requested by fixture');
      resolved.add(uri);
      return 'data:application/octet-stream;base64,'+before[uri].toString('base64');
    });
    const result=await new GLTFLoader(manager).parseAsync(JSON.stringify(json),'');
    assert.deepEqual([...resolved].sort(),[...expectedUris].sort());
    const selected=shape(result.scene);
    const all=result.scenes.map(shape).sort((a,b)=>a[0]-b[0]);
    assert.deepEqual(all,[[3,3],[4,6]]);
    const explicit=Object.hasOwn(json,'scene');
    const contract=explicit?(selected[0]===4&&selected[1]===6?'match':'different'):'unverified';
    const expected={baseline:[4,6],wrong_default:[3,3],reordered:[4,6],missing_default:[3,3],missing_after_reorder:[4,6]};
    assert.deepEqual(selected,expected[name]);
    cases[name]={explicit,selected,all,contract,resolved_uris:[...resolved].sort()};
  }
  assert.deepEqual(checked(readPinned(sampleRoot)),checked(before));
  return {three:version,sample_revision:REVISION,verified_files:checked(before),source_unchanged:true,cases};
}
if(process.argv.length!==4)throw Error('usage: node examples/gltf_public_default_scene_replay.mjs /path/to/three/package /path/to/pinned/MultipleScenes/glTF');
console.log(JSON.stringify(await replay(resolve(process.argv[2]),resolve(process.argv[3])),null,2));
