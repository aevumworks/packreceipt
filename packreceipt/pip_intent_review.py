"""Review selected wheel identity and explicit root/extra intent in a pip report."""
import hashlib, re
from pathlib import Path
from .pip_plan_review import canonical, approved_contract, observed_plan, read, HEX

def extras(value, *, approved=False):
    if not isinstance(value,list) or len(value)>128:raise ValueError('bounded extra list required')
    out=[]
    for name in value:
        n=canonical(name)
        if approved and name!=n:raise ValueError('canonical approved extra required')
        if n in out:raise ValueError('duplicate normalized extra')
        out.append(n)
    return sorted(out)

def approved_intent(contract):
    if not isinstance(contract,dict) or not 1<=len(contract)<=4096:raise ValueError('nonempty approved roster required')
    identities={};intent={}
    for name,row in contract.items():
        if not isinstance(row,dict) or set(row)!={'version','sha256','requested','extras'} or type(row['requested']) is not bool:raise ValueError('explicit root and extra contract required')
        x=extras(row['extras'],approved=True)
        if x and not row['requested']:raise ValueError('only explicit root extras supported')
        identities[name]={k:row[k] for k in ('version','sha256')}
        intent[name]=(row['requested'],x)
    return approved_contract(identities),intent

def compare(contract,report):
    expected,intent=approved_intent(contract);observed=observed_plan(report)
    actual={};undeclared=[]
    for row in report['install']:
        n=canonical(row['metadata']['name'])
        root=row.get('requested')
        if type(root) is not bool:raise ValueError('requested flag unavailable')
        x=extras(row.get('requested_extras',[]))
        if x and not root:raise ValueError('non-root extra evidence unsupported')
        provides=extras(row['metadata'].get('provides_extra',[]))
        if set(x)-set(provides):undeclared.append(n)
        actual[n]=(root,x)
    common=expected.keys()&observed.keys()
    missing=sorted(expected.keys()-observed.keys());unexpected=sorted(observed.keys()-expected.keys())
    identity=sorted(n for n in common if expected[n]!=observed[n])
    roots=sorted(n for n in common if intent[n][0]!=actual[n][0])
    changed=sorted(n for n in common if intent[n][1]!=actual[n][1])
    return {'matched':not(missing or unexpected or identity or roots or changed or undeclared),
            'missing':missing,'unexpected':unexpected,'identity_changed':identity,
            'requested_root_changed':roots,'requested_extras_changed':changed,'undeclared_requested_extras':sorted(undeclared),
            'planned_count':len(observed),'scope':'admitted_pip_v1_wheel_report_explicit_root_extra_intent_not_resolution_proof'}

def review(contract_path,report_path,pin):
    contract,actual_pin=read(contract_path)
    if not isinstance(pin,str) or not HEX.fullmatch(pin) or pin!=actual_pin:raise ValueError('approved contract digest mismatch')
    report,report_pin=read(report_path)
    return {**compare(contract,report),'contract_sha256':actual_pin,'report_sha256':report_pin}


def compile_intent(contract_path,out_dir,pin):
    """Write roots and constraints separately; never run the resolver."""
    contract,digest=read(contract_path)
    if not isinstance(pin,str) or not HEX.fullmatch(pin) or pin!=digest:raise ValueError("approved contract digest mismatch")
    identities,intent=approved_intent(contract)
    version=re.compile(r"(?:[0-9]+!)?[0-9]+(?:\.[0-9]+)*(?:(?:a|b|rc)[0-9]+)?(?:\.post[0-9]+)?(?:\.dev[0-9]+)?(?:\+[a-z0-9]+(?:\.[a-z0-9]+)*)?\Z")
    roots=[];constraints=[]
    for n in sorted(identities):
        row=identities[n];root,ex=intent[n]
        if not version.fullmatch(row["version"]):raise ValueError("unsupported pinned requirement version")
        suffix="["+",".join(ex)+"]" if ex else ""
        line=n+suffix+"=="+row["version"]+" --hash=sha256:"+row["sha256"]
        (roots if root else constraints).append(line)
    if not roots:raise ValueError("at least one explicit root required")
    encode=lambda lines: ("\n".join(lines)+("\n" if lines else "")).encode("ascii")
    payloads={"roots.txt":encode(roots),"constraints.txt":encode(constraints)}
    out=Path(out_dir)
    out.mkdir()  # exclusive new directory; never replace existing artifacts
    created=[]
    try:
        for name,raw in payloads.items():
            path=out/name
            with path.open("xb") as f:
                created.append(path)
                f.write(raw)
    except OSError:
        for path in created:path.unlink()
        out.rmdir()
        raise
    return {"scope":"explicit_pip_roots_and_transitive_hash_constraints_not_resolver_proof",
            "contract_sha256":digest,"root_count":len(roots),"constraint_count":len(constraints),
            "files":{name:hashlib.sha256(raw).hexdigest() for name,raw in payloads.items()}}
