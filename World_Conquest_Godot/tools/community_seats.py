"""Limit direct opening control to the inhabited seat and its immediate villages.

Political ownership is independent of the local population, market, coast,
movement network and map labels. Apply only to the 1400 scenario, never saves.
"""
import math
from collections import defaultdict

# The older frontier has no settlement_kind. Use the named local networks
# rather than the 'tribal' government (also used by confederations and guards).
# The figures are bounds on connected holdings, including the seat itself.
OLDER_SEATS = {
    'JAIN': 3, 'JAMA': 2, 'JYAE': 2,
    'XBAI': 2, 'XSUN': 3, 'XNIV': 2, 'XAIN': 1, 'XEVK': 1, 'XSAK': 3,
    'XYUK': 1, 'XCHK': 1, 'XKOR': 2, 'XITL': 2,
    'PIFU': 2, 'PCAG': 3, 'PBIK': 3, 'PPAL': 2, 'PMAD': 3, 'PWAR': 2,
    'VJAR': 2,
    'TKEG': 2, 'TTKS': 2, 'TATA': 1, 'TKAV': 2, 'TSIR': 3, 'TBUN': 1,
    'TPAI': 3, 'TAMI': 2, 'TPYU': 1,
}
# Seasonal gathering places and compact island settlements start at one
# anchor. A few denser river and agricultural communities receive two lots
# beside their seat. All other community entries receive at most one.
SINGLE = set("""SSEL SENE SINU SKOY SDEN SYOL STIW SKIM SPIL SDES SARR
                SGUG SWAN STOR STAS SNTH SOTA SKAN SVAN""".split())
VILLAGES = set("SKHA SAMD SISA SBAT SKAP SBAR STIM SKUK SSEP SMOT STAM".split())


def seat_limits(countries):
    limits = OLDER_SEATS.copy()
    for tag, country in countries.items():
        if country.get('region_pack') == 'southern' and country['settlement_kind'] == 'community':
            limits[tag] = 1 if tag in SINGLE else 3 if tag in VILLAGES else 2
    return limits


def connected_lots(ps, seat, lots, limit):
    center = ps[seat]
    def distance(k):
        return math.hypot(ps[k]['x']-center['x'], ps[k]['y']-center['y'])
    selected = {seat}
    for _ in range(limit-1):
        choices = set()
        for k in selected:
            p = ps[k]
            choices.update(n for n in p.get('travel_neighbors',p['neighbors'])
                           if n in lots and n not in selected and n not in p.get('ferry_neighbors',{}))
        if not choices:
            break
        selected.add(min(choices, key=lambda n: (distance(n), n)))
    return selected


def apply_seats(world):
    ps = world['provinces']
    countries = world['countries']
    limits = seat_limits(countries)
    lots = defaultdict(set)
    for k,p in ps.items():
        if p['owner'] in limits and not p['water']:
            lots[p['owner']].add(k)
    for tag, limit in limits.items():
        seat = countries[tag]['capital']
        if seat not in lots[tag]:
            raise ValueError(f'Missing community seat for {tag}')
        held = connected_lots(ps, seat, lots[tag], limit)
        relinquished = lots[tag] - held
        # The generated villages sometimes contain more people than the seat.
        # Keep a viable adjacent settler target without changing regional totals,
        # cultural shares, or any of the earlier surveyed population figures.
        if countries[tag].get('region_pack') == 'southern':
            available = sum(max(0,ps[k]['rural']-100) for k in held)
            options = {n for k in held for n in ps[k]['neighbors']
                       if n in relinquished and ps[n]['demographics'] == ps[seat]['demographics']}
            if options:
                target = ps[min(options,key=lambda k: (ps[k]['urban']+ps[k]['rural'],k))]
                required = 2*(target['urban']+target['rural'])
                if available < required:
                    shift = min(target['rural']//2, math.ceil((required*1.2-available)/3.4))
                    target['rural'] -= shift
                    ps[seat]['rural'] += shift
        for k in held:
            ps[k]['community_home'] = tag
        for k in relinquished:
            p = ps[k]
            p.update(owner='Neutral',controller='Neutral',cores={},claims={},buildings={},
                     development={'Agriculture':int(p['rural']>=1000 and p['terrain'] not in
                         ('Desert','Mountains')), 'Commerce':0,'Infrastructure':0})
            p.pop('seed_workforce_buildings',None)
            if tag == 'PPAL':
                p['landing_network'] = tag
            if p.get('region_pack') == 'southern':
                # District and market identities survive changes in sovereignty.
                p['administrative_source_area'] = p['region']
                p['region_color'] = '#737d73'
                if int(k.split('-')[1]) % 7 == 0:
                    p['local_camp'] = True
    return lots

