"""Run exact inspected TorchVersion and vendored packaging sources, no torch install."""
import ast,hashlib,itertools,json,operator,sys,types
from collections.abc import Iterable
from pathlib import Path
from typing import Any
from packreceipt.version_gate_receipt import review

PINS={
 'release': {'torch_version.py':'321797843af8af43b49833bf11ac73eef60b9741d15abf219d07223e0c7842e2'},
 'main': {'torch_version.py':'d2200ca61b6cf27168a5c1717ae5f67f20a9263d9acb7da70e8d33c5a42df05e'},
}
VENDOR={'_structures.py':'ab77953666d62461bf4b40e2b7f4b7028f2a42acffe4f6135c500a0597b9cabe','version.py':'5e34412cd2b5ed430380b78ff141e7ab0898dd37528b4df1150511b5e736d750'}

def load(root,profile):
    pins={**PINS[profile],**VENDOR};raw={}
    for name,h in pins.items():
        with (root/name).open('rb') as f:b=f.read(65537)
        if len(b)>65536 or hashlib.sha256(b).hexdigest()!=h:raise ValueError('exact reviewed source required')
        raw[name]=b
    package=types.ModuleType('_receipt_packaging');package.__path__=[]
    sys.modules[package.__name__]=package
    try:
        for name in ('_structures','version'):
            mod=types.ModuleType(package.__name__+'.'+name);mod.__package__=package.__name__
            sys.modules[mod.__name__]=mod
            exec(compile(raw[name+'.py'],name+'.py','exec'),mod.__dict__)
        ns=dict(Iterable=Iterable,Any=Any,Version=mod.Version,InvalidVersion=mod.InvalidVersion,__name__='reviewed_torch_version')
        tree=ast.parse(raw['torch_version.py'])
        nodes=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='TorchVersion' or isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id=='cmp_method']
        if len(nodes)!=2:raise ValueError('reviewed version class and wrapper required')
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'torch_version.py','exec'),ns)
        return ns['TorchVersion'],mod.Version
    finally:
        for name in ('_receipt_packaging._structures','_receipt_packaging.version','_receipt_packaging'):sys.modules.pop(name,None)

def run(root,profile):
    TorchVersion,Version=load(root,profile)
    pairs=[('0','0.0'),('1','1.0.0'),('1.2','1.2.0'),('1.2.0','1.2'),('1.2','1.2'),('1.10','1.2'),('1.2','1.10'),('2.0','1.9.9'),('0.1','0.0.1'),('1.1','1.1.0.1'),('1.1.0.1','1.1'),('2.3.4','2.3.4.0')]
    plan=[];actual=[]
    for i,((left,right),kind,reverse) in enumerate(itertools.product(pairs,('string','tuple','version'),(False,True))):
        if reverse:left,right=right,left
        x=TorchVersion(left);y=right if kind=='string' else tuple(map(int,right.split('.'))) if kind=='tuple' else Version(right)
        row=dict(id=str(i),left=left,right=right,representation=kind)
        plan.append(row);actual.append(dict(id=str(i),**{op:getattr(operator,op)(x,y) for op in ('eq','ne','lt','le','gt','ge')}))
    result=review(plan,actual)
    controls=review(plan,[dict(id=p['id'],**{op:getattr(operator,op)(Version(p['left']),Version(p['right'])) for op in ('eq','ne','lt','le','gt','ge')}) for p in plan])
    return dict(profile=profile,comparisons=result['comparisons'],mismatches=result['mismatches'],contradictions=result['contradictions'],by_representation={k:sum(bool(r['different']) and r['representation']==k for r in result['rows']) for k in ('string','tuple','version')},control_matches=controls['matched'],rows_sha256=hashlib.sha256(json.dumps(dict(plan=plan,actual=actual,report=result),sort_keys=True,separators=(',',':')).encode()).hexdigest(),source_sha256={**PINS[profile],**VENDOR})
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,indent=2))
