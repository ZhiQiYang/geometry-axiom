"""Exact rectangle operations for the single R03 composition constructor.

The opening and report operations retain G's arithmetic and member order.
Origin: issue #205 comments 7173437704 / 7229966888; obstacle_oracle.py
SHA256 40458176160c02a1c119bf791f1466512e9ba096965f79292cabb14c35c73f55.
They are new test-only constructor code, not the independent checker and not a
runtime import of any retired product patch or archived oracle.
"""
from copy import deepcopy
from fractions import Fraction
import json


def require(condition, code):
    if not condition:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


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
            for y0, y1 in zip(ys, ys[1:]) if inside(ring, Fraction(x0+x1, 2), Fraction(y0+y1, 2))]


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
