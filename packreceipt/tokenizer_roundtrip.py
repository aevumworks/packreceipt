"""Compare approved versus restored token IDs; no model execution."""
def compare_ids(approved,observed):
    for roster in (approved,observed):
        if type(roster) is not list or not 1<=len(roster)<=10000:
            raise ValueError("nonempty bounded probe roster required")
        for row in roster:
            if type(row) is not list or len(row)>10000 or any(type(i) is not int or not 0<=i<2**32 for i in row):
                raise ValueError("unsigned 32-bit token IDs required")
    if len(approved)!=len(observed):raise ValueError("probe roster mismatch")
    different=[i for i,(a,b) in enumerate(zip(approved,observed)) if a!=b]
    return {"probes":len(approved),"different_probes":different,"matches":not different}
