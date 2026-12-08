"""Player-only cultural acceptance colors, independent of renderer state."""
from core.culture_policy import ABSENCE_LABELS,status
COLORS={'Primary':'#15803d','Integrated':'#65a30d','Accepted':'#a3c84a','Neutral':'#eab308','Discriminated':'#f97316','Hostile':'#dc2626'}
OUTSIDE='#36434b'
def acceptance_color(system,player,owner,parts):
    if owner!=player or system is None:return OUTSIDE
    values={k:float(v) for k,v in parts.items() if k not in ABSENCE_LABELS and float(v)>0}
    if not values:return OUTSIDE
    culture=min(values,key=lambda k:(-values[k],k))
    return COLORS[status(system,player,culture)]
