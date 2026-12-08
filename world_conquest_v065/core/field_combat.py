"""One simultaneous D10 field-combat round over army compositions."""
from core.army_identity import UNITS,units


def field_round(attacker,defenders,hit_faces,roll):
    """Return surviving compositions; caller supplies rules, RNG and fort effects."""
    attacking=units(attacker);defending={key:units(value) for key,value in defenders.items()}
    def hits(composition,attack):
        return sum(roll(1,10) in hit_faces(unit,attack)
            for unit,count in composition.items() for _ in range(count))
    attack_hits=hits(attacking,True)
    defense_hits=sum(hits(counts,False) for counts in defending.values())
    def lose(composition,amount):
        for unit in ('artillery','cavalry','infantry'):
            taken=min(amount,composition[unit]);composition[unit]-=taken;amount-=taken
        return amount
    lose(attacking,defense_hits)
    for counts in defending.values():attack_hits=lose(counts,attack_hits)
    return attacking,defending
