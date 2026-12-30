from clio_agent.sdk import tool
from fractions import Fraction
from math import isfinite

@tool(read_only=True)
def ct_porosity_audit(expected: list[str], rows: list[dict], common_d: int, max_change: float, min_coverage: float, min_match: float) -> dict:
    """Audit counts only. Ordered unique IDs nominal first; rows have id,n,d,parts,common_n,common_parts,matches (zero-based nominal/variant common index pairs). Limits are fractions. min_match credits the entire common volume of matched nominal objects, not voxel overlap. See results.md."""
    def require(ok, message):
        if not ok:
            raise ValueError(message)
    def count(x):
        return type(x) is int and 0 <= x < 2**63
    require(isinstance(expected,list) and len(expected)>=2 and all(type(x) is str and x.strip()==x and x for x in expected) and len(set(expected))==len(expected), 'Need nominal and distinct variant IDs')
    require(isinstance(rows,list) and len(rows)==len(expected) and count(common_d) and common_d>0,'Missing rows or invalid common denominator')
    for x in (max_change,min_coverage,min_match):
        require(type(x) in (float,int) and isfinite(x) and x>=0,'Invalid limits')
    require(min_coverage<=1 and min_match<=1,'Use fractions')
    limit,cover,match=map(lambda x:Fraction(str(x)),(max_change,min_coverage,min_match))
    out=[]
    keys='id n d parts common_n common_parts matches'.split()
    for j,(key,r) in enumerate(zip(expected,rows)):
        require(isinstance(r,dict) and set(r)==set(keys) and r['id']==key,'Check fields and approved row order')
        n,d,p,c,q,pairs=[r[k] for k in keys[1:]]
        require(all(map(count,(n,d,c))) and common_d<=d and c<=common_d and 0<=n-c<=d-common_d,'Impossible nested counts')
        for items,total in ((p,n),(q,c)):
            require(type(items) is list and all(count(x) and x for x in items) and sum(items)==total,'Component conservation failed')
        require(len(q)<=len(p) and all(a<=b for a,b in zip(sorted(q,reverse=True),sorted(p,reverse=True))),'Impossible component clipping')
        own,shared=Fraction(n,d),Fraction(c,common_d)
        if not j:
            ref,base,parts=own,shared,q
            coverage=Fraction(common_d,d)
            stable=coverage>=cover
            require(pairs==[[i,i] for i in range(len(q))],'Nominal self matches required')
        require(type(pairs) is list,'Missing matches')
        left,right=set(),set()
        for pair in pairs:
            require(type(pair) is list and len(pair)==2 and all(map(count,pair)),'Invalid match')
            a,b=pair
            require(a<len(parts) and b<len(q) and a not in left and b not in right,'Match must be in range and one-to-one')
            left.add(a);right.add(b)
        retained=Fraction(sum(parts[a] for a in left),sum(parts)) if base else None
        delta=own/ref-1 if ref else None
        shift=shared/base-1 if base else None
        stable=bool(stable and shared and base and abs(delta)<=limit and abs(shift)<=limit and retained>=match)
        def number(x): return None if x is None else float(x)
        out.append(dict(id=key,vol_percent=float(100*own),ppm=float(1000000*own),common_vol_percent=float(100*shared),common_ppm=float(1000000*shared),own_change=number(delta),common_change=number(shift),matched_fraction=number(retained)))
    return dict(rows=out,coverage=float(coverage),coverage_ok=coverage>=cover,stable_arithmetic=stable,all_zero=all(r['n']==0 for r in rows))
