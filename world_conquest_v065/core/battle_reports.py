"""Deterministic battle reporting and exact casualty attribution."""
def split_losses(total,weights):
    amount=sum(weights.values())
    if not amount:return {}
    shares={k:total*v//amount for k,v in weights.items()} if amount else {}
    for key in sorted(weights,key=lambda k:(-(total*weights[k]%amount),str(k)))[:total-sum(shares.values())]:shares[key]+=1
    return shares

def daily_report(battle,registry,names,turn,location):
    participants=battle.get('initial_men',{});armies=[registry.records[k] for k in participants if k in registry.records]
    lines=[f"[{battle['battle_id']}] Battle at {location} | Day {turn} | {battle['status'].upper()}"]
    lines.append('Armies: '+'; '.join(f'{names[a.owner]} / {a.name} ({a.formation})' for a in armies))
    for entry in battle['history']:
        if entry['turn']!=turn:continue
        losses=entry.get('losses_by_owner',{})
        if not losses:
            for casualty in entry['casualties']:
                owner=str(registry.records[casualty['army_id']].owner);losses[owner]=losses.get(owner,0)+casualty['men_lost']
        rolls=entry.get('rolls_by_owner',{})
        roll_text='; '.join(f"{names[int(owner)]} {r['count']}D10={r['sum']}" for owner,r in sorted(rolls.items())) or f"{entry['rolls']} attack rolls"
        casualty_text=', '.join(f'{names[int(owner)]} -{loss} men' for owner,loss in sorted(losses.items())) or 'no casualties'
        lines.append(f"  {entry['phase']}: {roll_text} | {casualty_text}")
    for owner,opening in battle.get('day_opening',{}).items():
        remaining=[a for a in armies if a.owner==int(owner)];men=sum(r['men'] for a in remaining for r in a.regiments);morale=sum(r['men']*r['morale'] for a in remaining for r in a.regiments)/max(1,men)
        lines.append(f"  {names[int(owner)]}: {opening['men']} -> {men} men; morale {opening['morale']:.0%} -> {morale:.0%}; total battle losses {battle.get('total_losses',{}).get(owner,0)}")
    if battle['status']=='resolved':lines.append('Result: '+('; '.join(f"{names[int(o)]} {result}" for o,result in battle.get('outcomes',{}).items()) or 'combat ended'))
    else:lines.append('Combat continues next day. Retreat is available only after Dusk.')
    return '\n'.join(lines)
