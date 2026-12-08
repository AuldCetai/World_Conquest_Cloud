"""Offline fragment guards; preserve inherited province pieces as well as islands."""
import json
from tools import us_states_v186 as mesh

def preserve_islets(payload,original,rows,selected,changed):
    old={p:mesh.geometry(original['polygons'][p]) for p in selected};new={p:mesh.geometry(payload['polygons'][p]) for p in changed if not json.loads(rows[p][12]).get('impassable')};edits=[]
    for tag in sorted({rows[p][4] for p in new}):
        front=mesh.U([g for p,g in old.items() if rows[p][4]==tag]);local=[p for p in new if rows[p][4]==tag]
        inherited=mesh.parts(front)
        inherited_province_parts=[piece for p,g in old.items() if rows[p][4]==tag for piece in mesh.parts(g)]
        for component in inherited:
            if component.area>=10:continue
            owners=[p for p in local if new[p].intersection(component).area>1e-8]
            if len(owners)<2:continue
            target=max(owners,key=lambda p:new[p].intersection(component).area)
            for p in owners:new[p]=new[p].difference(component)
            new[target]=new[target].union(component);edits.append(dict(owner=tag,province=target,area=component.area))
        # A curved cell can cut off a tiny peninsula tip. Transfer such a new
        # detached part across its actual shared edge; inherited islands stay.
        for attempt in range(100):
            transfer=None
            for p in sorted(local):
                for piece in sorted(mesh.parts(new[p]),key=lambda s:-s.area)[1:]:
                    if piece.area<1e-8 or any(abs(piece.area-s.area)<1e-8 and piece.symmetric_difference(s).area<1e-8 for s in inherited+inherited_province_parts):continue
                    candidates=[q for q in local if q!=p and piece.boundary.intersection(new[q].boundary.buffer(1e-7)).length>1e-5]
                    if not candidates:raise ValueError(('Detached peninsula has no shared-edge recipient',p,piece.area))
                    q=max(candidates,key=lambda q:piece.boundary.intersection(new[q].boundary.buffer(1e-7)).length)
                    transfer=(p,q,piece);break
                if transfer:break
            if not transfer:break
            p,q,piece=transfer;new[p]=new[p].difference(piece);new[q]=new[q].union(piece)
            edits.append(dict(owner=tag,province=q,from_province=p,area=piece.area,kind='detached peninsula transfer'))
        else:raise ValueError('Coastal fragment transfer did not converge')
    for p,g in new.items():payload['polygons'][p]=mesh.encode_compact(g)
    return edits
