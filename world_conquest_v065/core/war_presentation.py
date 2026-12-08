"""Japan laboratory war presentation; no simulation or graphics-loop polling."""
import tkinter as tk
from tkinter import ttk


def player_wars(campaign, player):
    groups={}
    for key,war in campaign.wars.items():
        if not war['active']:continue
        declaration=campaign.declaration_for(war)
        attackers=declaration.get('attackers',[war['leader']])
        defenders=declaration.get('defenders',[p for p in war['sides'] if p!=war['leader']])
        if player not in attackers+defenders:continue
        identifier=war.get('declaration_id',key)
        entry=groups.setdefault(identifier,dict(id=identifier,own=attackers if player in attackers else defenders,
            enemy=defenders if player in attackers else attackers,wars=[]))
        entry['wars'].append(war)
    for entry in groups.values():
        # Prefer the original opposing leader while its bilateral war is active.
        targets=[p for p in entry['enemy'] if any(w['active'] and player in w['sides'] and p in w['sides'] for w in entry['wars'])]
        if not targets:targets=entry['enemy']
        entry['target']=targets[0]
        entry['score']=campaign.score(player,entry['target'])
    return list(groups.values())


def recorded_losses(entry, battles):
    """Exact battle totals, never the score-derived contribution estimates."""
    totals={p:0 for p in entry['own']+entry['enemy']}
    start=min(w['start_turn'] for w in entry['wars'])
    for battle in battles:
        owners=set(map(int,battle.get('total_losses',{})))|set(map(int,battle.get('total_inflicted',{})))
        if battle.get('start_turn',-1)<start or not owners.intersection(entry['own']) or not owners.intersection(entry['enemy']):continue
        if owners-set(totals):continue # ambiguous concurrent multi-war combat
        for owner,loss in battle.get('total_losses',{}).items():totals[int(owner)]+=loss
    return totals


def retain_losses(campaign, battles):
    """Keep exact per-battle totals after completed battle records are replaced."""
    grouped={}
    for key,war in campaign.wars.items():
        if war['active']:grouped.setdefault(war.get('declaration_id',key),[]).append(war)
    for wars in grouped.values():
        first=wars[0];declaration=campaign.declaration_for(first)
        entry=dict(own=declaration.get('attackers',[first['leader']]),
                   enemy=declaration.get('defenders',[p for p in first['sides'] if p!=first['leader']]),wars=wars)
        ledger=first.setdefault('presentation_battle_losses',{})
        for battle in battles:
            losses=recorded_losses(entry,[battle])
            if any(losses.values()):ledger[str(battle['battle_id'])]=losses


def retained_losses(entry):
    totals={p:0 for p in entry['own']+entry['enemy']}
    for losses in entry['wars'][0].get('presentation_battle_losses',{}).values():
        for owner,loss in losses.items():
            if int(owner) in totals:totals[int(owner)]+=loss
    return totals


def participant_details(e, owner):
    if owner!=e['PLAYER']:
        return dict(exhaustion='??',manpower='??',armies='??')
    records=[r for r in getattr(e.get('ARMY_REGISTRY'),'records',{}).values() if r.owner==owner and e.get('army_men',lambda r:0)(r)>0]
    men=sum(e.get('army_men',lambda r:0)(r) for r in records)
    maximum=e.get('national_manpower_limits',lambda owner:(0,0))(owner)[0]
    return dict(exhaustion=f"{e['WAR_CAMPAIGN'].exhaustion.get(str(owner),0):.1f}%",
                manpower=f"{e.get('player_manpower',{}).get(str(owner),0):,} / {maximum:,}",
                armies=f"{len(records)} {'army' if len(records)==1 else 'armies'} | {men:,} men")


class WarBanners:
    def __init__(self,env,parent):
        self.e=env;self.frame=tk.Frame(parent,bg='#17202c');self.signature=None
        self.frame.pack(side='bottom',fill='x')
    def refresh(self):
        e=self.e;campaign=e.get('WAR_CAMPAIGN')
        entries=player_wars(campaign,e['PLAYER']) if campaign else []
        signature=repr(entries)
        if signature==self.signature:return
        self.signature=signature
        for child in self.frame.winfo_children():child.destroy()
        for entry in entries:
            target=entry['target'];photo=e['_location_flag_photo'](e['_nation_tag'](target))
            b=tk.Button(self.frame,text=f" {e['PLAYER_NAMES'][target]}  {entry['score']:+.1f}% ",image=photo,compound='left',
                bg='#613d3d',fg='white',relief='flat',command=lambda x=entry:self.summary(x))
            b.image=photo;b.pack(side='left',padx=3,pady=3)
            b.bind('<Button-3>',lambda event,t=target:e['run_province_diplomacy'](t,e['negotiate_peace_deal']))
    def summary(self,entry):
        e=self.e;e['set_game_speed']('Paused')
        # Resolve fresh state so peace/load cannot leave a stale active summary.
        current=next((x for x in player_wars(e['WAR_CAMPAIGN'],e['PLAYER']) if x['id']==entry['id']),None)
        if not current:return
        entry=current;w=tk.Toplevel(e['root']);w.title('War summary');w.transient(e['root'])
        w.geometry(f"560x{min(780,e['root'].winfo_screenheight()-100)}");w.minsize(420,360)
        ttk.Label(w,text='War summary',font=('Segoe UI',16,'bold')).pack(pady=12)
        from core.graphics_lab_ui import palette
        body=tk.Canvas(w,highlightthickness=0,bg=palette(e['root'])['bg']);scroll=ttk.Scrollbar(w,orient='vertical',command=body.yview)
        scroll.pack(side='right',fill='y');body.pack(fill='both',expand=True);body.configure(yscrollcommand=scroll.set)
        content=ttk.Frame(body);item=body.create_window((0,0),window=content,anchor='nw')
        body.bind('<Configure>',lambda event:body.itemconfigure(item,width=event.width))
        content.bind('<Configure>',lambda event:body.configure(scrollregion=body.bbox('all')))
        losses=retained_losses(entry)
        for title,side in [('Your side',entry['own']),('Opposing side',entry['enemy'])]:
            box=ttk.LabelFrame(content,text=title);box.pack(fill='x',padx=15,pady=7)
            for owner in side:
                card=ttk.Frame(box,padding=10);card.pack(fill='x')
                heading=ttk.Frame(card);heading.pack(fill='x')
                photo=e['_location_flag_photo'](e['_nation_tag'](owner))
                flag=ttk.Label(heading,image=photo);flag.image=photo;flag.pack(side='left');e['bind_country_flag'](flag,owner)
                ttk.Label(heading,text=e['PLAYER_NAMES'][owner],font=('Segoe UI',11,'bold')).pack(side='left',padx=8)
                details=participant_details(e,owner)
                for text in (f"Recorded battle losses: {losses[owner]:,}",f"War exhaustion: {details['exhaustion']}",f"Manpower: {details['manpower']}",f"Armies: {details['armies']}"):
                    ttk.Label(card,text=text).pack(anchor='w',pady=2)
                ttk.Separator(box).pack(fill='x',padx=10,pady=4)
        scores=ttk.LabelFrame(content,text='Warscore breakdown');scores.pack(fill='x',padx=15,pady=7)
        for war in entry['wars']:
            a,b=war['sides']
            if b in entry['own']:a,b=b,a
            ttk.Label(scores,text=f"{e['PLAYER_NAMES'][a]} / {e['PLAYER_NAMES'][b]}: {e['WAR_CAMPAIGN'].score(a,b):+.1f}%",wraplength=460).pack(anchor='w',padx=10,pady=5)
            for kind,value in e['WAR_CAMPAIGN'].breakdown(a,b).items():ttk.Label(scores,text=f"  {kind.title()}: {value:+.1f}").pack(anchor='w',padx=10)
        ttk.Label(content,text='Recorded losses begin with this version; older or ambiguous multi-war battles are unavailable. Foreign intelligence: espionage TODO.',wraplength=460).pack(padx=15,pady=10)
        ttk.Button(w,text='Close',command=w.destroy).pack(pady=10)
        return w
