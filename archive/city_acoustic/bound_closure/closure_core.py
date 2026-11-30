"""Supplemental bound evidence, separate from unmodified single-run endpoints."""
from pathlib import Path
import sys
BASE=Path(__file__).resolve().parent
CITY=BASE.parent
ROOT=CITY.parent
sys.path.insert(0,str(CITY/'interaction'))
import interaction_core as prior
core,legacy=prior.core,prior.legacy
configure,independent,reconstruct=prior.configure,prior.independent,prior.reconstruct
compare=prior.compare
NOMINAL_BUDGET=60.0
KEYS=['environment','seed','regime','condition']
def key(r):return tuple(r[k] for k in KEYS)

def interval(record):
    lo,hi=record['metrics']['served'],record['capacity_upper']
    assert isinstance(lo,int) and isinstance(hi,int) and 0<=lo<=hi
    return lo,hi

def combine(old,new,relaxed):
    l0,u0=interval(old);lr,ur=interval(relaxed)
    assert lr==ur
    bounds=[('F_original',l0,u0)]
    if new is not None:
        l,u=interval(new);bounds.append(('F60',l,u))
    lower=max(b[1] for b in bounds)
    witness=next(b[0] for b in bounds if b[1]==lower)
    upper=min([b[2] for b in bounds]+[ur])
    assert lower<=upper,'Contradictory certified model bounds'
    upper_sources=[b[0] for b in bounds if b[2]==upper]+(['R_optimum'] if ur==upper else [])
    pseudo=dict(metrics=dict(served=lower),capacity_upper=upper)
    paired=compare(pseudo,relaxed)
    paired.update(lower_witness=witness,upper_sources=upper_sources,
                  bound_semantics='intersection of independently recorded bounds; not a single solver result')
    return paired

def supplemental_solve(master,instance,data,q):
    r=legacy.enhance(master,instance,data,q,budget=NOMINAL_BUDGET)
    r.update(algorithm='F60_unchanged_C3',nominal_budget_seconds=NOMINAL_BUDGET)
    return r
