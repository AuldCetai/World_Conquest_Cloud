"""Runtime/UI adapter for the pure nation systems; all callbacks use live state."""
from core.nation_systems import RULES
from core.regiments import army_men,format_men


class NationRuntime:
    def __init__(self,env):self.e=env

    def province_changed(self,province,field):
        if field!='territory_owner':return
        e=self.e;system=e.get('NATION_SYSTEMS')
        if system is None:return
        for _,p,owner in system.cancel_invalid_projects(e['territory_owner'],province):
            e['log'](f'Cancelled: {e["location_display_name"](p)} ({e["PLAYER_NAMES"][owner]}).')

    def obligations(self,owner,gross):
        e=self.e;system=e['NATION_SYSTEMS'];month=e['market_month']()
        paid=system.tribute(owner,gross,e['player_treasury'],month)
        key=str(owner);nomadic=e.get('COUNTRY_BY_INDEX',{}).get(owner,{}).get('nomadic') is True
        if nomadic and key not in system.nomadic:system.nomadic.append(key)
        elif not nomadic and key in system.nomadic:system.nomadic.remove(key)
        development=sum(sum(e['territory_economy'][p].get('development',{}).values()) for p in e['owned_by'](owner))
        value=e.get('TRADE_TYPE_1')
        system.monthly(owner,month,e['player_treasury'],e['player_budgets'].get(str(owner),{}),e['player_resources'].get(str(owner),{}),development,
                       goods_availability=value.estate_availability if value else None)
        if paid:e['log'](f'{e["PLAYER_NAMES"][owner]} paid {paid} gold to its overlord.')

    def production(self,owner):
        if self.e.get('TRADE_TYPE_1'):return
        e=self.e;market=e['ensure_market_state']();system=e['NATION_SYSTEMS'];month=e['market_month']()
        for province in e['owned_by'](owner):
            if e['territory_controller'].get(province)!=owner:continue
            for building,rule in RULES['production_buildings'].items():
                receipt=f'production:{month}:{province}:{building}'
                if receipt in system.receipts or building not in e['territory_economy'][province]['buildings']:continue
                system.receipts[receipt]=True
                key=market.assignment.get(province)
                if key and market.markets[key]['owner']==owner:
                    market.craft(key,rule['good'],rule['batches'],e['player_treasury'],e['player_resources'],e['territory_economy'])

    def advance(self):
        for _ in self.advance_steps():pass

    def advance_steps(self):
        e=self.e;system=e.get('NATION_SYSTEMS')
        if system is None:return
        e['_sync_army_registry']()
        events=yield from system.advance_steps(e['turn_number'],e['territory_owner'],e['territory_controller'],
            e['territory_economy'],e['LOCATION_TITLES'],e['_nation_tag'],e['WAR_CAMPAIGN'].exhaustion,
            e['player_stability'],e['player_budgets'],e['armies'])
        for owner,stats in e['COMBAT_ENGINE'].statistics.items():
            key=str(owner);receipt=f'tradition:{e["market_month"]()}:{owner}:{e["COMBAT_ENGINE"].last_turn}'
            if receipt not in system.receipts:
                system.receipts[receipt]=True
                system.tradition[key]=min(100,system.tradition.get(key,0)+min(2,stats.get('combat_rounds',0)*.05))
        neutral=e['PLAYER_NAMES'].index('Neutral');registry=e['ARMY_REGISTRY']
        for kind,province,owner in events:
            if kind=='rebellion':
                # Real armies use the same automated combat as every nation.
                number=max(3,min(10,2+int(sum(e['territory_economy'][province]['development'].values())/5)))
                record=registry.create_army(neutral,dict(infantry=number,cavalry=0,artillery=0),province,
                    name=f'Rebels of {e["location_display_name"](province)}',visiting=True)
                system.rebellions[province]['army_id']=record
                e['rebellion_history'].append(dict(turn=e['turn_number'],province=province,owner=owner))
            e['log'](f'{kind.title()}: {e["location_display_name"](province)} ({e["PLAYER_NAMES"][owner]}).')
        for province,rebellion in list(system.rebellions.items()):
            army=registry.records.get(rebellion['army_id'])
            if e['territory_controller'].get(province)==neutral:
                if rebellion.get('occupation_since') is None:rebellion['occupation_since']=e['turn_number']
            else:rebellion['occupation_since']=None
            if army is None or army_men(army)==0:
                if e['territory_controller'].get(province)==neutral:e['territory_controller'][province]=e['territory_owner'][province]
                e['territory_economy'][province]['unrest']=max(0,e['territory_economy'][province].get('unrest',0)-30)
                e['log'](f'Rebellion defeated in {e["location_display_name"](province)}.')
                del system.rebellions[province]
            elif rebellion.get('occupation_since') is not None and e['turn_number']-rebellion['occupation_since']>=RULES['rebellion_secession_days']:
                e['territory_owner'][province]=neutral
                registry._retire(army)
                e['log'](f'{e["location_display_name"](province)} broke away after a year of rebel occupation.')
                del system.rebellions[province]
        registry.project(e['TERRITORIES'],e['armies'],e['army_composition'],e['territory_controller'])
        e['COMBAT_ENGINE'].leader_for=system.leader_for

    def project(self,kind):
        e=self.e;p=e['inspected_territory'];owner=e['PLAYER']
        if p not in e['TERRITORIES'] or not e['province_explored'](p):return
        if p in e.get('impassable_provinces',lambda:())() or p in e.get('_UNINHABITED_PROVINCES',()):
            e['log']('Impassable or uninhabited land cannot be claimed or cored.');return
        ok,message=e['NATION_SYSTEMS'].project(kind,owner,p,e['turn_number'],e['territory_owner'],
            e['territory_controller'],e['LOCATION_TITLES'],e['_nation_tag'](owner),e['player_treasury'],
            e['TERRITORIES'][p][2] in ('Ocean','Sea Zone'))
        e['log'](message);e['update_ui']()

    def declare(self,a,b,cb=None,goal=None,allies=None):
        from core.war_runtime import WarDiplomacy
        return WarDiplomacy(self.e).declare(a,b,cb,goal,allies)

    def offer_subject(self,kind):
        e=self.e;target=e['selected_diplomacy_target']();owner=e['PLAYER']
        if target is None:return
        strength=lambda player:sum(1+sum(e['territory_economy'][p]['development'].values()) for p in e['owned_by'](player))
        if e['opinion_between'](owner,target)<50 or strength(owner)<strength(target)*1.5:
            e['log']('Subject offer declined: needs opinion50 and at least1.5 times their developed power.');return
        system=e['NATION_SYSTEMS']
        if kind=='vassal' and any(e['at_war'](owner,n) and e['truce_active'](target,n) for n in range(e['ACTIVE_AI_COUNT']+1)):
            e['log']('Subject offer declined: a truce prevents joining the overlord war.');return
        ok,message=system.establish(owner,target,kind,e['turn_number'],e['at_war'])
        if ok and kind=='vassal':
            e['_SUBJECT_WAR_PROPAGATING']=True
            try:
                for other in range(e['ACTIVE_AI_COUNT']+1):
                    if e['at_war'](owner,other):e['set_relation'](target,other,'war')
            finally:e['_SUBJECT_WAR_PROPAGATING']=False
        e['log'](message);e['update_ui']()

    def build_tabs(self,notebook):
        e=self.e;tk=e['tk'];ttk=e['ttk'];bg=e['BG']
        military=tk.Frame(notebook,bg=bg);estates=tk.Frame(notebook,bg=bg)
        notebook.add(military,text='Military');notebook.add(estates,text='Estates')
        e['military_summary']=tk.Label(military,bg=bg,fg=e['TEXT'],anchor='w',justify='left')
        e['military_summary'].pack(fill='x',padx=10,pady=8)
        armies=ttk.Treeview(military,columns=('name','men','composition','leader'),show='headings',height=8)
        for col,width in (('name',170),('men',80),('composition',270),('leader',160)):
            armies.heading(col,text=col.title());armies.column(col,width=width)
        armies.pack(fill='both',expand=True,padx=10,pady=5);e['nation_army_roster']=armies
        leaders=ttk.Treeview(military,columns=('name','skills','service'),show='headings',height=5)
        for col,width in (('name',180),('skills',330),('service',100)):
            leaders.heading(col,text=col.title());leaders.column(col,width=width)
        leaders.pack(fill='both',expand=True,padx=10,pady=5);e['nation_leader_roster']=leaders
        def hire():
            ok,message=e['NATION_SYSTEMS'].hire(e['PLAYER'],e['turn_number'],e['player_treasury'],e['random'].randint)
            e['log'](message);e['update_ui']()
        def assign():
            if armies.selection() and leaders.selection():
                ok,message=e['NATION_SYSTEMS'].assign(e['PLAYER'],armies.selection()[0],leaders.selection()[0],e['ARMY_REGISTRY'])
                e['log'](message);e['update_ui']()
        buttons=tk.Frame(military,bg=bg);buttons.pack(fill='x',padx=10,pady=8)
        tk.Button(buttons,text='Hire general (50 gold;2/month)',command=hire).pack(side='left',padx=4)
        tk.Button(buttons,text='Assign selected general to selected army',command=assign).pack(side='left',padx=4)
        e['SOCIETY_UI'].build_estates(estates)
        self.refresh()

    def refresh(self):
        e=self.e;system=e.get('NATION_SYSTEMS');roster=e.get('nation_army_roster')
        if not system or roster is None or not roster.winfo_exists():return
        owner=e['PLAYER'];leaders=e['nation_leader_roster']
        for tree in (roster,leaders):
            selection=tree.selection();tree._saved_selection=selection
            tree.delete(*tree.get_children())
        for key,army in e['ARMY_REGISTRY'].records.items():
            if army.owner!=owner or army_men(army)<=0:continue
            counts=army.composition;general=system.leaders.get(system.assignments.get(key),{})
            roster.insert('','end',iid=key,values=(army.name,format_men(army_men(army)),
                f'I {counts["infantry"]} / C {counts["cavalry"]} / A {counts["artillery"]}',general.get('name','—')))
        for key,leader in system.leaders.items():
            if leader['owner']==owner and not leader['retired']:
                leaders.insert('','end',iid=key,values=(leader['name'],' / '.join(f'{stat} {n}' for stat,n in leader['skills'].items()),f'{max(0,leader["until_day"]-e["turn_number"])} days'))
        for tree in (roster,leaders):tree.selection_set([key for key in tree._saved_selection if tree.exists(key)])
        e['military_summary'].configure(text=f'Army tradition: {system.tradition.get(str(owner),0):.1f}%\n{len(roster.get_children())} armies; {len(leaders.get_children())} active generals')
        if e.get('TRADE_TYPE_1'):
            text=e['military_summary'].cget('text');e['military_summary'].configure(text=text+f"\nArmy support: {e['military_men'](owner)} / {e['TRADE_TYPE_1'].army_capacity(owner)} men (Armory levels)")
        if e.get('SOCIETY_UI'):e['SOCIETY_UI'].refresh_estates()

    def ai_month(self,owner):
        e=self.e;system=e['NATION_SYSTEMS'];key=str(owner)
        owned=sorted(e['owned_by'](owner),key=lambda p:(-e['territory_income'](p),p))
        if not owned:return
        if e['player_treasury'].get(key,0)>=150:
            for p in owned:
                if e['territory_controller'].get(p)==owner and e['_nation_tag'](owner) not in e['LOCATION_TITLES'].active(p,'cores',e['turn_number']):
                    system.project('core',owner,p,e['turn_number'],e['territory_owner'],e['territory_controller'],e['LOCATION_TITLES'],e['_nation_tag'](owner),e['player_treasury']);break
        if e['player_treasury'].get(key,0)>=150:
            rivals=sorted({n for p in owned for n in e['NEIGHBORS'].get(p,()) if n in e['TERRITORIES'] and n not in e.get('_UNINHABITED_PROVINCES',()) and e['territory_owner'][n]!=owner and e['TERRITORIES'][n][2] not in ('Sea Zone','Ocean')})
            if not any(j['owner']==owner and j['kind']=='claim' for j in system.projects.values()):
                for p in rivals:
                    if system.project('claim',owner,p,e['turn_number'],e['territory_owner'],e['territory_controller'],e['LOCATION_TITLES'],e['_nation_tag'](owner),e['player_treasury'])[0]:break
        from core.construction import Construction
        projects=e.get('BUILDING_PROJECTS')
        if projects is None:projects=e['BUILDING_PROJECTS']=Construction()
        for building,rule in (() if e.get('TRADE_TYPE_1') else RULES['production_buildings'].items()):
            if e['player_treasury'].get(key,0)>=rule['cost']+150 and not any(building in e['territory_economy'][p]['buildings'] or projects.pending(p,building) for p in owned):
                p=next((p for p in owned if e['territory_controller'].get(p)==owner),None)
                if p:
                    projects.start(p,building,owner,e['turn_number'],e['territory_owner'],e['territory_controller'],e['territory_economy'],e['player_treasury'],{building:rule['cost']})
        if e['player_treasury'].get(key,0)>=250 and not any(l['owner']==owner and not l['retired'] for l in system.leaders.values()):
            ok,leader=system.hire(owner,e['turn_number'],e['player_treasury'],e['random'].randint)
            army=next((a.army_id for a in e['ARMY_REGISTRY'].records.values() if a.owner==owner and a.status=='stationed' and army_men(a)>0),None)
            if ok and army:system.assign(owner,army,leader,e['ARMY_REGISTRY'])

    def peace_pairs(self,a,b):
        e=self.e; campaign=e.get('WAR_CAMPAIGN')
        war=campaign.wars.get(campaign.key(a,b),{}) if campaign else {}
        declaration=campaign.declaration_for(war) if campaign else {}
        if declaration and a in (declaration['attacker'],declaration['defender'],declaration['target']) and b in (declaration['attacker'],declaration['defender'],declaration['target']) and declaration['attacker'] in (a,b):
            return [tuple(w['sides']) for w in campaign.wars.values() if w.get('declaration_id')==declaration['id'] and e['relation_between'](*w['sides'])=='war']
        first=e['NATION_SYSTEMS'].war_participants(a);second=e['NATION_SYSTEMS'].war_participants(b)
        return [(x,y) for x in sorted(first) for y in sorted(second) if e['relation_between'](x,y)=='war']

    def end_subject_war(self,a,b):
        e=self.e; pairs=self.peace_pairs(a,b)
        e['_SUBJECT_WAR_PROPAGATING']=True
        try:
            for x,y in pairs:
                e['set_relation'](x,y,'neutral');e['treaty_record'](x,y)['truce_until']=e['turn_number']+730
            ended={frozenset(pair) for pair in pairs}
            for p,owner in e['territory_owner'].items():
                if frozenset((owner,e['territory_controller'].get(p,owner))) in ended:e['territory_controller'][p]=owner
        finally:e['_SUBJECT_WAR_PROPAGATING']=False
