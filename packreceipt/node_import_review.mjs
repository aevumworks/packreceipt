/** Resolve an explicit Node import without executing the selected module. */
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const validRel=s=>typeof s==='string'&&s.length>0&&s.length<=4096&&
 !s.includes('\\')&&!s.includes(':')&&!s.includes('\0')&&s.split('/').every(x=>x&&x!=='.'&&x!=='..');
const within=(root,file)=>{const rel=path.relative(root,file);return !path.isAbsolute(rel)&&rel!=='..'&&!rel.startsWith('..'+path.sep);};
const slash=s=>s.split(path.sep).join('/');
const digest=s=>createHash('sha256').update(s).digest('hex');
export function review(root,contract){
 if(!contract||!validRel(contract.caller)||!validRel(contract.target)||typeof contract.specifier!=='string'||
    !/^(?:@[A-Za-z0-9._-]+\/)?[A-Za-z0-9._-]+(?:\/[A-Za-z0-9._-]+)*$/.test(contract.specifier??'')||
    contract.specifier.split('/').some(x=>x==='.'||x==='..')||
    !['import','require'].includes(contract.mode)||!/^[a-f0-9]{64}$/.test(contract.sha256??''))
   throw Error('invalid approved import contract');
 root=fs.realpathSync(root);
 if(!fs.statSync(root).isDirectory())throw Error('expected root directory');
 const caller=fs.realpathSync(path.join(root,contract.caller));
 if(!within(root,caller)||slash(path.relative(root,caller))!==contract.caller||!fs.statSync(caller).isFile())
   throw Error('caller is not an exact regular file path in root');
 const parent=pathToFileURL(caller).href;
 let resolved;
 if(contract.mode==='import'&&import.meta.resolve('./packreceipt-parent-probe',parent)!==
     new URL('./packreceipt-parent-probe',parent).href)throw Error('Node parent resolver flag required');
 try{
  if(contract.mode==='import'){
   const url=import.meta.resolve(contract.specifier,parent);
   if(!url.startsWith('file:'))return {matched:false,reason:'not_file'};
   if(new URL(url).search||new URL(url).hash)return {matched:false,reason:'unsupported_url'};
   resolved=fileURLToPath(url);
  }else{
   resolved=createRequire(parent).resolve(contract.specifier);
   if(!path.isAbsolute(resolved))return {matched:false,reason:'not_file'};
  }
 }catch(e){
  if(['ERR_MODULE_NOT_FOUND','MODULE_NOT_FOUND','ERR_PACKAGE_PATH_NOT_EXPORTED'].includes(e.code))
   return {matched:false,reason:'unresolved'};
  throw e;
 }
 // Never open selected source bytes outside the authorized root.
 if(!within(root,resolved))return {matched:false,reason:'outside_root'};
 let target;
 try{target=fs.realpathSync(resolved);}catch(e){
  if(e.code==='ENOENT'||e.code==='ENOTDIR')return {matched:false,reason:'missing_target'};
  throw e;
 }
 if(!within(root,target))return {matched:false,reason:'outside_root'};
 const actual=slash(path.relative(root,target));
 const stat=fs.statSync(target);
 if(!stat.isFile()||stat.size>16*1024*1024)return {matched:false,reason:'unsupported_target',actual};
 if(actual!==contract.target)return {matched:false,reason:'wrong_target',actual};
 const hash=digest(fs.readFileSync(target));
 return {matched:hash===contract.sha256,reason:hash===contract.sha256?'exact':'wrong_digest',actual,sha256:hash};
}
export function main(){
 try{
  const [root,contractPath]=process.argv.slice(2);
  if(!root||!contractPath||fs.statSync(contractPath).size>65536)throw Error('usage: root contract.json');
  const result=review(root,JSON.parse(fs.readFileSync(contractPath,'utf8')));
  console.log(JSON.stringify(result));
  process.exitCode=result.matched?0:1;
 }catch(e){console.error(String(e.message));process.exitCode=2;}
}

if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url)main();
