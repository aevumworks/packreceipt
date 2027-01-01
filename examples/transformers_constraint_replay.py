"""Native offline Transformers version-constraint comparison."""
import json
import sys
import transformers
from packaging.specifiers import SpecifierSet
from transformers.utils.versions import require_version
from packreceipt.constraint_gate_receipt import review

def replay():
    cur='.'.join(map(str,sys.version_info[:3]))
    pairs=[(f'!={cur}','!=9.9.9'),('>=99.0','>=3.0'),('<3.0','<99.0'),('<=3.0','<=99.0'),
           ('>99.0','>3.0'),('==9.9.9',f'=={cur}'),('>=3.0','<99.0'),(f'=={cur}','!=9.9.9'),
           ('>=3.0','>=2.0'),('!=9.9.9','!=8.8.8')]
    rows=[]
    for p in pairs:
      for order in [p,p[::-1]]:
       for separator in [',',', ']:
        spec=separator.join(order)
        declared=review(cur,spec)
        assert declared['all_satisfied']==SpecifierSet(spec).contains(cur)
        try:require_version('python'+spec);out='pass'
        except ImportError:out='reject'
        except ValueError:out='error'
        r=review(cur,spec,out)
        rows.append(dict(specifiers=spec,**r))
    return {'transformers':transformers.__version__,'python':cur,'rows':rows}
if __name__=='__main__':print(json.dumps(replay(),indent=2))
