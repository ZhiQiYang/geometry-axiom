"""Explicit research inputs: all dimensions are mm, not product defaults."""
from copy import deepcopy

PARAMS = dict(P=915,L=1830,gap=2,w=27,h=33,t=6,M=367,X=8,min_piece=27)


def rectangle():
    return dict(outer=[[0,0],[3740,0],[3740,3301],[0,3301]],
                layout=dict(A="x",a_start="min",b_start="min"),
                params=deepcopy(PARAMS),ceiling_z=2500,obstacles=[])


def hole(kind="light_recessed", rect=None, name="hole-1"):
    return dict(id=name,type="hole",subtype=kind,rect=rect or [200,500,280,580],
                classification_source="explicit research fixture; not a rated installation")


def column(rect=None, name="column-1"):
    return dict(id=name,type="column",rect=rect or [1200,600,1650,1050],bottom_z=0,top_z=3000)


def beam(bottom=2539, rect=None, name="beam-1"):
    return dict(id=name,type="beam",rect=rect or [0,1000,3740,1300],bottom_z=bottom,top_z=2800)


def cases():
    out={"rectangle": rectangle()}
    def put(name,*obs):
        c=rectangle();c["obstacles"]=list(obs);out[name]=c
    put("light_clear",hole())
    put("light_hits_main",hole(rect=[900,500,980,580]))
    put("light_crosses_board_joint",hole(rect=[900,1700,950,1760]))
    put("large_frame",hole("large_opening",[200,500,500,900]))
    e=hole("loaded_equipment",[200,500,500,900])
    e["suspension"]={"source":"external design required; fixture declaration only",
                      "anchors":[{"id":"declared-anchor","source":"independent structure; capacity unverified"}]}
    put("equipment_frame",e)
    e=deepcopy(e);e.pop("suspension")
    put("equipment_missing_suspension",e)
    put("large_cuts_main",hole("large_opening",[800,500,1100,900]))
    put("column_independent",column())
    put("column_crosses_main",column([800,600,1200,1050]))
    put("column_wall_step_13",column([0,0,500,13]))
    cb=column([930,500,1100,600]);cb["bottom_z"]=2500;cb["top_z"]=2506
    put("column_board_only",cb)
    cw=column([930,500,1100,600]);cw["bottom_z"]=2506;cw["top_z"]=2539
    put("column_wood_only_adjacent",cw)
    put("beam_touch",beam())
    put("beam_overlap_1mm",beam(2538))
    put("beam_intrudes_board",beam(2505))
    put("beam_need_drop_139",beam(2400))
    put("beam_plan_disjoint",beam(2400,[5000,0,5400,3000]))
    below=beam(1000);below["top_z"]=2000;put("beam_below_layers",below)
    put("multi_typed",hole(),column(),beam())
    put("two_large",hole("large_opening",[200,500,500,900],"hole-a"),
        hole("large_opening",[2100,2100,2400,2500],"hole-b"))
    l=rectangle();l["outer"]=[[0,0],[3740,0],[3740,2000],[2500,2000],[2500,3301],[0,3301]]
    out["L_no_obstacle"]=l
    l=deepcopy(l);l["obstacles"]=[hole()];out["L_light"]=l
    l=deepcopy(l);l["obstacles"]=[hole(rect=[2440,2200,2500,2260])];out["L_light_touches_true_outline"]=l
    return out
