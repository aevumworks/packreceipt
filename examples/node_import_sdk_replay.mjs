// Read-only installed-source probe and copied resolver-only negative controls.
import path from 'node:path';import fs from 'node:fs';import os from 'node:os';import {spawnSync} from 'node:child_process';import {fileURLToPath} from 'node:url';
const source=process.argv[2];if(!source)throw Error('supply the pinned fully installed CueTax session-compaction directory');
const contract={caller:'node_modules/agents-old/node_modules/@openai/agents-core/dist/shims/mcp-server/node.mjs',
 specifier:'@modelcontextprotocol/client',mode:'import',target:'node_modules/@modelcontextprotocol/client/dist/index.mjs',
 sha256:'7a4841c6d1a8295d82a12b26442e41fa1e03dcfc5a4d5e35ef9358865f4505f7'};
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'pack-real-sdk-import-'));
const contractFile=path.join(dir,'contract.json');fs.writeFileSync(contractFile,JSON.stringify(contract));
const script=fileURLToPath(new URL('./node_import_review.mjs',import.meta.url));
function probe(root){
 const p=spawnSync(process.execPath,['--experimental-import-meta-resolve',script,root,contractFile],{encoding:'utf8'});
 if(![0,1].includes(p.status))throw Error(p.stderr);return JSON.parse(p.stdout);
}
function copy(from,to){fs.mkdirSync(path.dirname(to),{recursive:true});fs.copyFileSync(from,to);}
try{
 const complete=probe(source), app=path.join(dir,'app');
 copy(path.join(source,contract.caller),path.join(app,contract.caller));
 const dep='node_modules/@modelcontextprotocol/client';
 for(const file of ['package.json','dist/index.mjs']){
  copy(path.join(source,dep,file),path.join(dir,dep,file));
 }
 const ancestor=probe(app);
 fs.rmSync(path.join(dir,dep),{recursive:true});
 const missing=probe(app);
 if(!complete.matched||ancestor.reason!=='outside_root'||missing.reason!=='unresolved')throw Error('unexpected resolver control');
 console.log(JSON.stringify({complete,ancestor,missing},null,2));
}finally{fs.rmSync(dir,{recursive:true,force:true});}
