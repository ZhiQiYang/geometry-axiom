"""Source-independent checker: scans every integer-mm relation around the soffit."""
from __future__ import annotations
from .oracle import classify

def scan():
    bounds=(0,0,3000,400); t=6; h=33; rows=[]
    for q0 in range(0,80):
        rows.append((q0,classify(bounds,bounds,(q0,300),t,h)))
    for index in range(4):
        for delta in (-1,1):
            changed=list(bounds);changed[index]+=delta
            rows.append(((index,delta),classify(bounds,changed,(39,300),t,h)))
    return rows

def check():
    rows=scan(); problems=[]
    for key,code in rows:
        if isinstance(key,int):
            expected='BEAM_LOW_OVERLAP' if key<39 else 'OK' if key==39 else 'BEAM_LOW_CONTACT'
        else: expected='BEAM_LOW_PLAN'
        if code!=expected: problems.append((key,expected,code))
    return problems
