import {newCommand} from "./new.ts";
import {validateName} from "./validate.ts";
import {log} from "./stub.mjs";
import {mkdtemp,readFile,rm,stat} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
const owned=process.argv.length===2;
const root=owned?await mkdtemp(join(tmpdir(),"gemini-extension-proof-")):process.argv[2];
const out=[];
try{
 for (const [index,name] of ["my-ext","MYext3","letters9","a","my_ext","my.ext","my ext","示例","my+ext"].entries()) {
  for(const template of [undefined,"custom-commands"]){
   const parent=join(root,String(index),template?"template":"plain");
   const path=join(parent,name);
   log.length=0;
   let created=false,accepted=false,manifestName=null,scaffoldExit=false;
   await newCommand.handler({path,template});
   scaffoldExit=log.includes("exitCli");
   created=(await stat(path)).isDirectory();
   const manifest=JSON.parse(await readFile(join(path,"gemini-extension.json"),"utf8"));
   manifestName=manifest.name;
   try { validateName(manifestName); accepted=true; } catch(e) { if(!String(e.message).startsWith("Invalid extension name")) throw e; }
   out.push({name,template:template??null,created,scaffoldExit,manifestName,accepted});
  }
 }
} finally { if(owned) await rm(root,{recursive:true,force:true}); }
if(out.length!==18||out.some(x=>!x.created||!x.scaffoldExit)||out.filter(x=>!x.accepted).length!==5)throw Error(JSON.stringify(out));
console.log(JSON.stringify({node:process.version,rows:out},null,2));
