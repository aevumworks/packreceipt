"""Review selected wheel identity and explicit root/extra intent in a pip report."""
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

def compare(contract,report):
    if not isinstance(contract,dict) or not 1<=len(contract)<=4096:raise ValueError('nonempty approved roster required')
    identities={};intent={}
    for name,row in contract.items():
        if not isinstance(row,dict) or set(row)!={'version','sha256','requested','extras'} or type(row['requested']) is not bool:raise ValueError('explicit root and extra contract required')
        x=extras(row['extras'],approved=True)
        if x and not row['requested']:raise ValueError('only explicit root extras supported')
        identities[name]={k:row[k] for k in ('version','sha256')}
        intent[name]=(row['requested'],x)
    expected=approved_contract(identities);observed=observed_plan(report)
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
