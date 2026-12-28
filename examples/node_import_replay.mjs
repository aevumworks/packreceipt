import fs from 'node:fs';import path from 'node:path';import os from 'node:os';
import {createHash} from 'node:crypto';import {spawnSync} from 'node:child_process';import {fileURLToPath} from 'node:url';
// Resolver caches can retain a previous package graph; each case uses a fresh process.
function review(app,contract){
 const file=path.join(app,'approved.json');fs.writeFileSync(file,JSON.stringify(contract));
 const child=spawnSync(process.execPath,['--experimental-import-meta-resolve',fileURLToPath(new URL('./node_import_review.mjs',import.meta.url)),app,file],{encoding:'utf8'});
 if(![0,1].includes(child.status))throw Error(child.stderr);return JSON.parse(child.stdout);
}
const root=fs.mkdtempSync(path.join(os.tmpdir(),'pack-node-import-'));
const app=path.join(root,'app'), inside=path.join(app,'node_modules','fixture-dep'),
 outside=path.join(root,'node_modules','fixture-dep');
const code="throw new Error('this selected module must never execute');\n";
const sha=createHash('sha256').update(code).digest('hex');
const spec={caller:'src/caller.mjs',specifier:'fixture-dep',mode:'import',
 target:'node_modules/fixture-dep/esm.mjs',sha256:sha};
const rows={};
function packageAt(dir,contents=code,missing=false){
 fs.mkdirSync(dir,{recursive:true});
 fs.writeFileSync(path.join(dir,'package.json'),JSON.stringify({name:'fixture-dep',exports:{import:'./esm.mjs',require:'./cjs.cjs'}}));
 if(!missing)fs.writeFileSync(path.join(dir,'esm.mjs'),contents);
 fs.writeFileSync(path.join(dir,'cjs.cjs'),contents);
}
try{
 fs.mkdirSync(path.join(app,'src'),{recursive:true});fs.writeFileSync(path.join(app,spec.caller),'');
 packageAt(inside);
 rows.inside_import=review(app,spec);
 rows.inside_require=review(app,{...spec,mode:'require',target:'node_modules/fixture-dep/cjs.cjs'});
 rows.wrong_condition=review(app,{...spec,mode:'require'});
 packageAt(inside,code+'// changed\n');rows.changed=review(app,spec);
 fs.rmSync(inside,{recursive:true});packageAt(outside);
 rows.ancestor_same_bytes=review(app,spec);
 packageAt(outside,code+'// changed\n');rows.ancestor_changed=review(app,spec);
 fs.rmSync(outside,{recursive:true});rows.unresolved=review(app,spec);
 packageAt(inside,code,true);rows.missing_export_target=review(app,spec);
 console.log(JSON.stringify(rows,null,2));
}finally{fs.rmSync(root,{recursive:true,force:true})}
