#!/usr/bin/env python3
"""Issue 461 G: executable *design* witness, not a product or structural solver.

The unchanged policy-A reference supplies RC framing.  Ordinary openings never
enter its RC-hole channel.  The new opening frame is an explicit, unapproved
research candidate.  No output authorizes a native commit or equipment load.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import types

BASE = "b3c4b981bb96b118c1c05b7a1bd98062d710c8b2"
REFERENCE_PATH = "geometry-core/framing-template/oracle/framing_oracle.py"
REFERENCE_SHA256 = "7aa56990aa36abab695aee816c64710ffa60974cf1880879634885259406b359"
COORD_LIMIT = 1_000_000_000


class InputError(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise InputError(code)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


_REFERENCE_MODULE = None


def reference(root):
    global _REFERENCE_MODULE
    path = Path(root) / REFERENCE_PATH
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == REFERENCE_SHA256, "G_REFERENCE_BYTES_CHANGED")
    if _REFERENCE_MODULE is None:
        mod = types.ModuleType("g_policy_a")
        mod.__file__ = str(path)
        exec(compile(data, str(path), "exec"), mod.__dict__)
        _REFERENCE_MODULE = mod
    return _REFERENCE_MODULE


def is_int(v):
    return type(v) is int and abs(v) <= COORD_LIMIT


def intersect(r, q):
    s = [max(r[0], q[0]), max(r[1], q[1]), min(r[2], q[2]), min(r[3], q[3])]
    return s if s[0] < s[2] and s[1] < s[3] else None


def subtract(r, q):
    hit = intersect(r, q)
    if hit is None:
        return [r]
    x0, y0, x1, y1 = hit
    parts = [[r[0], r[1], x0, r[3]], [x1, r[1], r[2], r[3]],
             [x0, r[1], x1, y0], [x0, y1, x1, r[3]]]
    return [s for s in parts if s[0] < s[2] and s[1] < s[3]]


def remaining(rectangles, cutters):
    out = rectangles
    for cutter in cutters:
        out = [part for r in out for part in subtract(r, cutter)]
    return out


def inside(ring, x, y):
    hits = 0
    for p, q in zip(ring, ring[1:] + ring[:1]):
        if p[0] == q[0] and min(p[1], q[1]) < y < max(p[1], q[1]) and p[0] > x:
            hits += 1
    return hits % 2 == 1


def outer_cells(ring):
    xs = sorted({p[0] for p in ring})
    ys = sorted({p[1] for p in ring})
    return [[x0, y0, x1, y1] for x0, x1 in zip(xs, xs[1:])
            for y0, y1 in zip(ys, ys[1:]) if inside(ring, (x0+x1)/2, (y0+y1)/2)]


def iv_subtract(interval, cutters):
    out = [list(interval)]
    for p, q in cutters:
        nxt = []
        for lo, hi in out:
            if lo < min(hi, p):
                nxt.append([lo, min(hi, p)])
            if max(lo, q) < hi:
                nxt.append([max(lo, q), hi])
        out = nxt
    return out


def edges_of(cells):
    """Cancel rectangle decomposition edges, then join collinear real edges."""
    raw = {}
    for r in cells:
        for axis, sign, at, lo, hi in ((0,-1,r[0],r[1],r[3]), (0,1,r[2],r[1],r[3]),
                                      (1,-1,r[1],r[0],r[2]), (1,1,r[3],r[0],r[2])):
            other = 1-axis
            cutters = [[s[other],s[other+2]] for s in cells
                       if s is not r and s[axis + (0 if sign > 0 else 2)] == at]
            raw.setdefault((axis,sign,at), []).extend(iv_subtract([lo,hi],cutters))
    edges = []
    for (axis,sign,at), spans in sorted(raw.items()):
        merged = []
        for lo,hi in sorted(spans):
            if merged and lo <= merged[-1][1]:
                merged[-1][1] = max(hi, merged[-1][1])
            else:
                merged.append([lo,hi])
        edges.extend(dict(axis=axis,sign=sign,at=at,span=s) for s in merged)
    return edges


def projected_room(outer, columns):
    """Reconstruct actual RC outline. Wall-touching columns are not interior holes."""
    if not columns:
        return {"outer": deepcopy(outer), "holes": []}
    occupied = remaining(outer_cells(outer), [c["rect"] for c in columns])
    edges = edges_of(occupied)
    successors = {}
    for e in edges:
        lo,hi = e["span"]
        if e["axis"] == 0:
            p,q = ((e["at"],lo),(e["at"],hi)) if e["sign"] == 1 else ((e["at"],hi),(e["at"],lo))
        else:
            p,q = ((lo,e["at"]),(hi,e["at"])) if e["sign"] == -1 else ((hi,e["at"]),(lo,e["at"]))
        require(p not in successors, "G_RC_POINT_CONTACT_NONMANIFOLD")
        successors[p] = q
    loops = []
    while successors:
        start = min(successors)
        p = start
        ring = []
        while True:
            require(p in successors, "G_RC_OUTLINE_NOT_CLOSED")
            ring.append(list(p))
            p = successors.pop(p)
            if p == start:
                break
        loops.append(ring)
    area2 = lambda r: sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(r,r[1:]+r[:1]))
    external = [r for r in loops if area2(r) > 0]
    require(len(external) == 1, "G_RC_MULTICOMPONENT_NEEDS_SEPARATE_HOSTS")
    return {"outer": external[0], "holes": sorted((r for r in loops if area2(r)<0),key=canonical)}


def validate(case):
    require(isinstance(case,dict), "G_CASE_OBJECT")
    require(set(case) == {"outer","layout","params","ceiling_z","obstacles"}, "G_CASE_FIELDS")
    outer = case["outer"]
    require(isinstance(outer,list) and 4 <= len(outer) <= 256, "G_OUTER_VERTICES")
    require(all(isinstance(p,list) and len(p)==2 and all(is_int(v) for v in p) for p in outer),"G_INTEGER_COORDINATES")
    es = list(zip(outer,outer[1:]+outer[:1]))
    for p,q in es:
        require((p[0]==q[0]) != (p[1]==q[1]), "G_ORTHOGONAL_NONZERO_EDGE")
    for i,(p,q) in enumerate(es):
        u,v=es[(i+1)%len(es)]
        if (p[0]==q[0]) == (u[0]==v[0]):
            require((q[0]-p[0])*(v[0]-u[0])+(q[1]-p[1])*(v[1]-u[1])>0,
                    "G_SIMPLE_OUTER_ADJACENT_BACKTRACK")
    for i,(p,q) in enumerate(es):
        for j,(u,v) in enumerate(es[i+1:],i+1):
            if j in ((i+1)%len(es),(i-1)%len(es)):
                continue
            hit = max(min(p[0],q[0]),min(u[0],v[0])) <= min(max(p[0],q[0]),max(u[0],v[0])) and max(min(p[1],q[1]),min(u[1],v[1])) <= min(max(p[1],q[1]),max(u[1],v[1]))
            require(not hit, "G_SIMPLE_OUTER")
    p=case["params"]
    require(isinstance(p,dict) and set(p)=={"P","L","gap","w","h","t","M","X","min_piece"},"G_EXPLICIT_PARAMS")
    require(all(is_int(v) for v in p.values()) and all(v>0 for k,v in p.items() if k!="gap") and p["gap"]>=0,"G_POSITIVE_PARAMS")
    require(p["w"]<=p["M"] and p["X"]<=p["w"],"G_PARAMETER_GEOMETRY")
    lay=case["layout"]
    require(isinstance(lay,dict) and set(lay)=={"A","a_start","b_start"} and lay["A"] in ("x","y") and lay["a_start"] in ("min","max") and lay["b_start"] in ("min","max"),"G_LAYOUT")
    require(is_int(case["ceiling_z"]) and is_int(case["ceiling_z"]+p["t"]+p["h"]),"G_HEIGHT_RANGE")
    obstacles=case["obstacles"]
    require(isinstance(obstacles,list) and len(obstacles)<=64,"G_OBSTACLE_LIST")
    ids=[]
    for o in obstacles:
        require(isinstance(o,dict) and isinstance(o.get("id"),str) and 0<len(o["id"])<=128,"G_OBSTACLE_ID")
        ids.append(o["id"])
        require(o.get("type") in ("hole","column","beam"),"G_TYPED_OBSTACLE")
        r=o.get("rect")
        require(isinstance(r,list) and len(r)==4 and all(is_int(v) for v in r) and r[0]<r[2] and r[1]<r[3],"G_OBSTACLE_RECT")
        if o["type"]=="hole":
            require(set(o)<= {"id","type","subtype","rect","suspension","classification_source"},"G_HOLE_FIELDS")
            require(o.get("subtype") in ("light_recessed","loaded_equipment","large_opening"),"G_OPENING_SUBTYPE_REQUIRED")
            require(isinstance(o.get("classification_source"),str) and bool(o["classification_source"].strip()),"G_OPENING_CLASSIFICATION_SOURCE")
            require(not remaining([r],outer_cells(outer)),"G_OPENING_INSIDE_OUTER")
            if "suspension" in o:
                require(o["subtype"]=="loaded_equipment","G_SUSPENSION_ONLY_EQUIPMENT")
                s=o["suspension"]
                require(isinstance(s,dict) and set(s)=={"source","anchors"} and isinstance(s["source"],str)
                        and bool(s["source"].strip()) and isinstance(s["anchors"],list) and len(s["anchors"])>0,
                        "G_SUSPENSION_SCHEMA")
                for anchor in s["anchors"]:
                    require(isinstance(anchor,dict) and {"id","source"}<=set(anchor)<={"id","source","rect"}
                            and all(isinstance(anchor[k],str) and bool(anchor[k].strip()) for k in ("id","source")),
                            "G_SUSPENSION_ANCHOR_SCHEMA")
                    if "rect" in anchor:
                        ar=anchor["rect"]
                        require(isinstance(ar,list) and len(ar)==4 and all(is_int(v) for v in ar)
                                and ar[0]<ar[2] and ar[1]<ar[3],"G_SUSPENSION_ANCHOR_RECT")
                require(len({v["id"] for v in s["anchors"]})==len(s["anchors"]),"G_SUSPENSION_ANCHOR_ID_UNIQUE")
        else:
            require(set(o)=={"id","type","rect","bottom_z","top_z"},"G_RC_FIELDS")
            require(is_int(o["bottom_z"]) and is_int(o["top_z"]) and o["bottom_z"]<o["top_z"],"G_RC_HEIGHTS")
    require(len(ids)==len(set(ids)),"G_UNIQUE_OBSTACLE_ID")
    for i,o in enumerate(obstacles):
        for q in obstacles[i+1:]:
            if o["type"]==q["type"]=="column":
                require(intersect(o["rect"],q["rect"]) is None,"G_COLUMN_XY_DISJOINT_I15")
            if o["type"]==q["type"]=="hole":
                require(intersect(o["rect"],q["rect"]) is None,"G_OVERLAPPING_OPENINGS_NEED_UNION_SPEC")
    return deepcopy(case)


def member_axis(t, a):
    return 1-a if t["kind"] in ("main","rc_parallel","doubling") else a


def old_members(raw, ref, z0, z1):
    out=[]
    for t in raw["timbers"]:
        axis=member_axis(t,raw["a"])
        if t.get("core_role")=="custom":
            role,priority="custom",t["priority"]
        elif t["kind"]=="boundary":
            role,priority=("boundary",1) if ref.pos_edge_outer(raw["region"],t["rect"],raw["a"]) else ("secondary",3)
        elif axis==raw["b"]:
            role,priority="primary",2
        else:
            role,priority="secondary",3
        row=deepcopy(t)
        if "role" in row:
            row["mark_role"]=row.pop("role")
        row.update(rect=list(t["rect"]),axis="xy"[axis],role=role,priority=priority,
                   length=t["rect"][axis+2]-t["rect"][axis],z0=z0,z1=z1)
        out.append(row)
    return out


def make_rect(a, ar, br):
    return [ar[0],br[0],ar[1],br[1]] if a==0 else [br[0],ar[0],br[1],ar[1]]


def add_opening_frame(members, o, a, p, new_id, diagnostics):
    """Research frame: headers between existing primaries; trimmers on headers.

    No RC edge, new wall, main cut, new board seam or automatic origin is invented.
    Only secondary pieces inside the frame bay can be split/removed.  All such
    changes are independently checked for true-edge bearing and spacing.
    """
    b=1-a; r=o["rect"]; w=p["w"]
    ar=[r[a],r[a+2]]; br=[r[b],r[b+2]]
    full=[br[0]-w,br[1]+w]
    primary=[t for t in members if t["axis"]=="xy"[b] and t["role"]=="primary"
             and t["rect"][b]<=full[0] and t["rect"][b+2]>=full[1]]
    left=[t for t in primary if t["rect"][a+2]<=ar[0]-w]
    right=[t for t in primary if t["rect"][a]>=ar[1]+w]
    if not left or not right:
        diagnostics.append(dict(code="G_OPENING_NEEDS_UNCUT_PRIMARY_BAY",obstacle=o["id"]))
        return members,new_id
    lt=max(left,key=lambda t:t["rect"][a+2]); rt=min(right,key=lambda t:t["rect"][a])
    lo,hi=lt["rect"][a+2],rt["rect"][a]
    headers=[make_rect(a,[lo,hi],[br[0]-w,br[0]]),make_rect(a,[lo,hi],[br[1],br[1]+w])]
    trimmers=[make_rect(a,[ar[0]-w,ar[0]],br),make_rect(a,[ar[1],ar[1]+w],br)]
    frame_rects=headers+trimmers
    if any(intersect(t["rect"],r) or any(intersect(t["rect"],q) for q in frame_rects)
           for t in members if t["kind"]!="secondary"):
        diagnostics.append(dict(code="G_OPENING_CANNOT_CUT_MAIN_OR_RC_MEMBER",obstacle=o["id"]))
        return members,new_id
    if br[1]-br[0]<p["min_piece"]:
        diagnostics.append(dict(code="G_OPENING_FRAME_SHORT_PIECE",obstacle=o["id"]))
        return members,new_id
    out=[]
    inner=make_rect(a,[ar[0]-w,ar[1]+w],br)
    for t in members:
        if t["kind"]!="secondary":
            out.append(t); continue
        rect=t["rect"]
        cuts=[]
        if any(intersect(rect,h) for h in headers):
            cuts.append([lo,hi])
        elif intersect(rect,inner):
            cuts.append([ar[0]-w,ar[1]+w])
        if not cuts:
            out.append(t); continue
        for j,iv in enumerate(iv_subtract([rect[a],rect[a+2]],cuts)):
            if iv[1]-iv[0]<p["min_piece"]:
                continue
            row=deepcopy(t)
            row["rect"]=make_rect(a,iv,[rect[b],rect[b+2]])
            row["length"]=iv[1]-iv[0]
            row["id"]=t["id"] if j==0 else new_id
            if j:
                new_id+=1
            row["source_member"]=t.get("source_member",t["id"])
            row["opening_trim"]=o["id"]
            if iv[0]==ar[1]+w or iv[1]==ar[0]-w:
                row["role"],row["priority"]="custom",5
            out.append(row)
    for i,q in enumerate(frame_rects):
        axis=a if i<2 else b
        out.append(dict(id=new_id,kind="opening_header" if i<2 else "opening_trimmer",
                        role="secondary" if i<2 else "custom",priority=3 if i<2 else 4,
                        rect=q,axis="xy"[axis],length=q[axis+2]-q[axis],
                        z0=lt["z0"],z1=lt["z1"],source_opening=o["id"]))
        new_id+=1
    return sorted(out,key=lambda t:t["id"]),new_id


def board_report(case, seams_a, seams_b, members, columns):
    p=case["params"]; a=0 if case["layout"]["A"]=="x" else 1
    base=outer_cells(case["outer"])
    box=[min(v[0] for v in case["outer"]),min(v[1] for v in case["outer"]),
         max(v[0] for v in case["outer"]),max(v[1] for v in case["outer"])]
    cutouts=columns+[o for o in case["obstacles"] if o["type"]=="hole"]
    spans={}
    for axis,seams in ((a,seams_a),(1-a,seams_b)):
        cur=box[axis]; spans[axis]=[]
        for c in sorted(seams):
            spans[axis].append([cur,c-p["gap"]//2]);cur=c+p["gap"]-p["gap"]//2
        spans[axis].append([cur,box[axis+2]])
    panels=[]
    for ix,x in enumerate(spans[0]):
        for iy,y in enumerate(spans[1]):
            nominal=[x[0],y[0],x[1],y[1]]
            if x[0]>=x[1] or y[0]>=y[1]:
                continue
            cells=remaining([s for q in base if (s:=intersect(q,nominal))], [q["rect"] for q in cutouts])
            if not cells:
                continue
            edges=[]
            for edge in edges_of(cells):
                k=edge["axis"];j=1-k;at=edge["at"];low,high=edge["span"]
                # Split at all semantic cutout endpoints so a light cut cannot
                # accidentally exempt an adjoining panel/RC edge.
                points=sorted({low,high}|{v for o in cutouts for v in (o["rect"][j],o["rect"][j+2]) if low<v<high})
                for lo,hi in zip(points,points[1:]):
                    row=dict(edge,span=[lo,hi],source="panel",unframed_light=False)
                    for o in cutouts:
                        r=o["rect"]
                        # The outward normal points into the removed obstacle.
                        face=r[k] if edge["sign"]>0 else r[k+2]
                        if at==face and r[j]<=lo and hi<=r[j+2]:
                            row["source"]=("opening:" if o["type"]=="hole" else o["type"]+":")+o["id"]
                            row["unframed_light"]=o.get("subtype")=="light_recessed"
                            break
                    across=sorted([at,at-edge["sign"]*p["X"]])
                    band=make_rect(k,across,[lo,hi])
                    bearing=[hit for q in cells if (hit:=intersect(q,band))]
                    row["support_ids"]=sorted(t["id"] for t in members if any(intersect(t["rect"],q) for q in bearing))
                    row["bearing_width"]=p["X"]
                    row["uncovered_bands"]=remaining(bearing,[t["rect"] for t in members])
                    row["bearing_runs"]=bearing_runs(row,cells,members)
                    edges.append(row)
            panels.append(dict(key=[ix,iy],nominal=nominal,cells=cells,edges=edges,components=components(cells,edges),
                               four_directions={d:[i for i,e in enumerate(edges) if "xy"[e["axis"]]+("+" if e["sign"]>0 else "-")==d] for d in ("x-","x+","y-","y+")}))
    return panels


def components(cells,edges):
    """Actual board pieces: positive-length shared edges join; points do not."""
    pending=set(range(len(cells)));groups=[]
    while pending:
        seed=min(pending);pending.remove(seed);group={seed};stack=[seed]
        while stack:
            r=cells[stack.pop()]
            adjacent=[]
            for i in pending:
                q=cells[i]
                vertical=(r[0]==q[2] or r[2]==q[0]) and max(r[1],q[1])<min(r[3],q[3])
                horizontal=(r[1]==q[3] or r[3]==q[1]) and max(r[0],q[0])<min(r[2],q[2])
                if vertical or horizontal:
                    adjacent.append(i)
            for i in adjacent:
                pending.remove(i);group.add(i);stack.append(i)
        owned=[]
        for i,e in enumerate(edges):
            k=e["axis"];j=1-k
            if any(cells[c][k+(2 if e["sign"]>0 else 0)]==e["at"]
                   and max(cells[c][j],e["span"][0])<min(cells[c][j+2],e["span"][1]) for c in group):
                owned.append(i)
        groups.append(dict(index=len(groups),cell_indices=sorted(group),edge_indices=owned))
    return groups


def bearing_runs(edge,cells,members):
    """Actual continuous depth from a board edge, not min(depth, threshold X)."""
    k=edge["axis"];j=1-k;lo,hi=edge["span"];at=edge["at"];sg=edge["sign"]
    cuts=sorted({lo,hi}|{v for t in members for v in (t["rect"][j],t["rect"][j+2]) if lo<v<hi}
                |{v for q in cells for v in (q[j],q[j+2]) if lo<v<hi})
    out=[]
    for a,b in zip(cuts,cuts[1:]):
        bands=[]
        for t in members:
            r=t["rect"]
            if not (r[j]<b and a<r[j+2]):
                continue
            for q in cells:
                if q[j]<b and a<q[j+2]:
                    n0,n1=max(r[k],q[k]),min(r[k+2],q[k+2])
                    if n0<n1:
                        bands.append([n0,n1,t["id"]])
        pos=at;owners=set()
        while True:
            touched=[q for q in bands if (q[0]<=pos<q[1] if sg<0 else q[0]<pos<=q[1])]
            end=(max(q[1] for q in touched) if sg<0 else min(q[0] for q in touched)) if touched else pos
            owners.update(q[2] for q in touched)
            if pos==end:
                break
            pos=end
        out.append(dict(span=[a,b],depth=abs(pos-at),support_ids=sorted(owners)))
    return out


def contact_report(case,members,columns):
    outer=case["outer"]
    rc=[]
    for i,(p,q) in enumerate(zip(outer,outer[1:]+outer[:1])):
        axis=0 if p[0]==q[0] else 1
        rc.append((axis,p[axis],sorted([p[1-axis],q[1-axis]]),"outer:"+str(i)))
    for o in columns:
        r=o["rect"]
        rc.extend((axis,at,[r[1-axis],r[3-axis]],"column:"+o["id"]) for axis in (0,1) for at in (r[axis],r[axis+2]))
    for t in members:
        r=t["rect"]; faces=[]
        for axis in (0,1):
            j=1-axis
            for sign in (-1,1):
                at=r[axis+(2 if sign>0 else 0)]; span=[r[j],r[j+2]]
                woods=[]
                for q in members:
                    s=q["rect"]
                    lo,hi=max(span[0],s[j]),min(span[1],s[j+2])
                    if q is not t and s[axis+(0 if sign>0 else 2)]==at and lo<hi:
                        woods.append(dict(id=q["id"],span=[lo,hi],priority=q["priority"]))
                rcs=[dict(source=src,span=[max(span[0],iv[0]),min(span[1],iv[1])]) for k,c,iv,src in rc if k==axis and c==at and max(span[0],iv[0])<min(span[1],iv[1])]
                faces.append(dict(axis=axis,sign=sign,at=at,span=span,is_end=t["axis"]=="xy"[axis],wood_contacts=woods,rc_contacts=rcs))
        t["four_faces"]=faces


def construct(case, reference_root):
    case=validate(case); p=case["params"]; z=case["ceiling_z"]
    layer0=[z,z+p["t"]]; layer1=[layer0[1],layer0[1]+p["h"]]
    diagnostics=[];requirements=[];cols=[]; board_rc=[]; wood_columns=[]; observations=[]
    base_cells=outer_cells(case["outer"])
    for o in sorted(case["obstacles"],key=lambda o:o["id"]):
        if o["type"]=="hole":
            requirements.append(dict(obstacle=o["id"],kind="opening_classification",source=o["classification_source"],adoption="candidate_G1"))
            if o["subtype"]=="loaded_equipment":
                s=o.get("suspension")
                complete=isinstance(s,dict) and isinstance(s.get("source"),str) and bool(s["source"].strip()) and isinstance(s.get("anchors"),list) and len(s["anchors"])>0 and all(isinstance(v,dict) and isinstance(v.get("id"),str) and v["id"] and isinstance(v.get("source"),str) and v["source"] for v in s["anchors"])
                requirements.append(dict(obstacle=o["id"],kind="independent_suspension",declaration_present=bool(complete),details=deepcopy(s),structural_verified=False))
                if not complete:
                    diagnostics.append(dict(code="G_EQUIPMENT_INDEPENDENT_SUSPENSION_REQUIRED",obstacle=o["id"]))
            continue
        area=any(intersect(o["rect"],r) for r in base_cells)
        board=bool(area and max(layer0[0],o["bottom_z"])<min(layer0[1],o["top_z"]))
        frame=bool(area and max(layer1[0],o["bottom_z"])<min(layer1[1],o["top_z"]))
        observations.append(dict(id=o["id"],type=o["type"],plan_positive_area=area,board_intersection=board,frame_intersection=frame))
        if board:
            board_rc.append(o)
        if frame and o["type"]=="column":
            wood_columns.append(o)
        if o["type"]=="beam":
            if board or frame:
                diagnostics.append(dict(code="G_BEAM_INTERSECTS_FLAT_LAYERS",obstacle=o["id"],board=board,frame=frame,
                                        below_limit=o["bottom_z"]-p["t"]-p["h"],required_drop=max(0,z-(o["bottom_z"]-p["t"]-p["h"]))))
        elif board and frame:
            cols.append(o)
        elif board or frame:
            diagnostics.append(dict(code="G_COLUMN_PARTIAL_LAYER_NEEDS_LAYERED_HOST",obstacle=o["id"],board=board,frame=frame))
    room=projected_room(case["outer"],cols)
    ref=reference(str(Path(reference_root).resolve()))
    raw=ref.build(room,case["layout"],p)
    failures=ref.check(raw,p)
    verdict,problems=ref.verdict(raw,p,failures)
    members=old_members(raw,ref,*layer1)
    baseline=deepcopy(members)
    if verdict!="buildable":
        diagnostics.append(dict(code="G_POLICY_A_NOT_BUILDABLE",verdict=verdict,conflicts=deepcopy(raw["conflicts"]),failures=failures,core_limits=deepcopy(raw["core_limits"]),problems=problems))
    new_id=max((t["id"] for t in members),default=-1)+1
    holes=sorted([o for o in case["obstacles"] if o["type"]=="hole"],key=lambda o:o["id"])
    # Classification is explicit.  Light cutouts do not instantiate any frame.
    for o in holes:
        if o["subtype"] != "light_recessed":
            members,new_id=add_opening_frame(members,o,raw["a"],p,new_id,diagnostics)
    panels=board_report(case,raw["seams_a"],raw["seams_b"],members,board_rc)
    # A light cut is wholly inside one original board and clear of every member.
    for o in holes:
        if o["subtype"]!="light_recessed":
            continue
        r=o["rect"]
        owners=[q for q in panels if q["nominal"][0]<r[0]<r[2]<q["nominal"][2] and q["nominal"][1]<r[1]<r[3]<q["nominal"][3]]
        boundary_touch=any(max(min(s[0],t[0]),r[0])<=min(max(s[0],t[0]),r[2])
                           and max(min(s[1],t[1]),r[1])<=min(max(s[1],t[1]),r[3])
                           for s,t in zip(case["outer"],case["outer"][1:]+case["outer"][:1]))
        cut_touch=any(max(r[0],q["rect"][0])<=min(r[2],q["rect"][2])
                      and max(r[1],q["rect"][1])<=min(r[3],q["rect"][3])
                      for q in board_rc+[q for q in holes if q["id"]!=o["id"]])
        if boundary_touch or cut_touch:
            diagnostics.append(dict(code="G_LIGHT_TOUCHES_EXISTING_BOUNDARY",obstacle=o["id"]))
        if len(owners)!=1 or any(intersect(r,t["rect"]) for t in members) or any(intersect(r,c["rect"]) for c in cols):
            diagnostics.append(dict(code="G_LIGHT_CUT_NOT_IN_ONE_CLEAR_BOARD",obstacle=o["id"]))
    contact_report(case,members,wood_columns)
    result=dict(schema="r03-obstacle-design-reference/1",base=BASE,reference_sha256=REFERENCE_SHA256,
                case=case,scope="research_candidate_not_product",approval="G_opening_clauses_pending",
                native_world_validation="not_run",structural_validation="not_run",
                status="candidate" if not diagnostics else "conflict",diagnostics=diagnostics,
                requirements=requirements,layer_observations=observations,reference_verdict=verdict,
                seams_a=list(raw["seams_a"]),seams_b=list(raw["seams_b"]),moved_a=raw["moved_a"],moved_b=raw["moved_b"],
                policy_a_members=baseline,members=members,panels=panels,
                effective_rc_room=room)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",type=Path)
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    try:
        case=json.loads(args.case.read_text())
        result=construct(case,args.repo)
        from obstacle_check import check
        result["independent_failures"]=check(case,result)
        if result["independent_failures"] and result["status"]=="candidate":
            result["status"]="checker_rejected"
        elif result["status"]=="candidate":
            result["status"]="geometry_ok"
        text=json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n"
        if args.out:
            args.out.write_text(text)
        else:
            print(text,end="")
        return 0 if result["status"]=="geometry_ok" else 1
    except (InputError,json.JSONDecodeError) as exc:
        print(canonical(dict(status="input_rejected",code=str(exc))))
        return 2


if __name__=="__main__":
    raise SystemExit(main())
