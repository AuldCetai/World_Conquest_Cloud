"""Native widget/actions and save roundtrip checks, called by startup harness."""
import json,tempfile
from pathlib import Path

def check(env,root,widgets):
    import tkinter as tk
    from tkinter import filedialog
    from PIL import ImageGrab
    from core.nation_systems import RULES
    from tkinter import ttk
    check_water_inspection(env,root)
    check_layout_recovery(env,root)
    assert (RULES['claim_days'],RULES['coring_days'])==(90,180)
    assert env['location_project_buttons'] is not None
    texts=[w.cget('text') for w in widgets(env['location_project_buttons']) if isinstance(w,tk.Button)]
    assert f"Fabricate claim ({RULES['claim_days']} days)" in texts and f"Core location ({RULES['coring_days']} days)" in texts
    assert env['CAMERA_FRAME'].padding==0 and env['CAMERA_FRAME'].safety==0
    blocked=env['impassable_provinces']()
    if 'Sahara Hub 01-01' in env['TERRITORIES']:
        from core.movement import entry_permission
        p='Sahara Hub 01-01'
        assert p in env['_UNINHABITED_PROVINCES'] and p not in blocked
        assert env['territory_income'](p)==0 and env['territory_supply_limit'](p)==0
        assert p not in env['MARKET_ENGINE'].assignment
        assert entry_permission(env['_movement_state'](),p,env['PLAYER'])
    if blocked:
        from core.movement import entry_permission
        state=env['_movement_state']()
        assert all(not entry_permission(state,p,env['PLAYER']) for p in blocked)
        assert all(not env['NEIGHBORS'][p] for p in blocked)
        assert all(p not in env['MARKET_ENGINE'].assignment for p in blocked)
        visible_blocked=next((p for p in blocked if env['province_explored'](p)),None)
        if visible_blocked:
            before=env['inspected_territory'];env['inspected_territory']=visible_blocked
            env['update_location_sidebar']();root.update()
            assert 'Impassable land' in env['location_details_label'].get('1.0','end')
            assert not env['canvas'].find_withtag('owner_ring_'+visible_blocked)
            env['inspected_territory']=before

    env['show_performance_diagnostics']();root.update()
    diagnostics=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel) and w.title().endswith('Performance Diagnostics'))
    tree=next(w for w in widgets(diagnostics) if isinstance(w,ttk.Treeview) and 'calls' in w.cget('columns'))
    assert 'tree' in tuple(str(v) for v in tree.cget('show'))
    assert any(tree.item(row,'text').startswith('Upload: ') for row in tree.get_children())
    diagnostics.destroy()
    env['open_management_window']();root.update()
    notebook=env['management_notebook'];tabs={notebook.tab(t,'text'):t for t in notebook.tabs()}
    assert {'Military','Estates'}<=tabs.keys()
    notebook.select(tabs['Diplomacy']);root.update()
    candidates=[p for p in env['TERRITORIES'] if env['province_explored'](p) and env['territory_owner'][p]!=env['PLAYER'] and 0<env['territory_owner'][p]<=env['ACTIVE_AI_COUNT']]
    target=next((p for p in candidates if env['territory_owner'][p]>1),candidates[0])
    owner=env['territory_owner'][target]
    env['open_territory_diplomacy'](target);root.update()
    popup=next(w for w in root.winfo_children() if getattr(w,'target_owner',None)==owner)
    assert popup.owner_flag_button.cget('image')
    popup.owner_flag_button.invoke();root.update()
    assert env['selected_diplomacy_target']()==owner
    assert notebook.tab(notebook.select(),'text')=='Diplomacy'
    panel=env['DIPLOMACY_DETAILS'];assert panel.target==owner and panel.buttons
    before_known=set(env['INTELLIGENCE'].known)
    button=next(b for b in panel.buttons if env['country_capital'](b.country)[1] in before_known)
    capital=env['country_capital'](button.country)[1];button.invoke();root.update()
    x,y=env['territory_center'](capital);canvas=env['canvas']
    assert abs(x*env['MAP_ZOOM']+env['MAP_PAN_X']-canvas.winfo_width()/2)<1
    assert abs(y*env['MAP_ZOOM']+env['MAP_PAN_Y']-canvas.winfo_height()/2)<1
    assert set(env['INTELLIGENCE'].known)==before_known
    env['management_window'].deiconify();env['reset_map_view']();root.update()

    buttons=[w for w in widgets(env['management_window']) if isinstance(w,tk.Button) and w.cget('text') in ('Offer Alliance','Offer Vassalization','Offer Tributary status','Declare War','Non-aggression pact (4 turns)','Access agreement (30 days)','Negotiate peace terms')]
    assert len(buttons)==7
    for option in ('font','padx','pady','relief','activebackground','activeforeground','cursor'):
        assert len({str(b.cget(option)) for b in buttons})==1,(option,[b.cget(option) for b in buttons])
    ImageGrab.grab(window=env['management_window'].winfo_id()).save(env['BASE_DIR']/('validation_current/diplomacy_v127_'+env['MAP_FILE'].parent.name+'.png'))
    notebook.select(tabs['Military']);root.update()
    player=env['PLAYER'];system=env['NATION_SYSTEMS'];env['player_treasury'][str(player)]=1000
    button=next(w for w in widgets(env['management_window']) if isinstance(w,tk.Button) and w.cget('text').startswith('Hire general'))
    button.invoke();root.update();assert system.leaders
    roster=env['nation_army_roster'];leaders=env['nation_leader_roster']
    army=roster.get_children()[0];leader=leaders.get_children()[0]
    roster.selection_set(army);leaders.selection_set(leader)
    next(w for w in widgets(env['management_window']) if isinstance(w,tk.Button) and w.cget('text').startswith('Assign selected general')).invoke()
    assert system.assignments[army]==leader
    root.update();assert roster.item(army,'values')[-1]==system.leaders[leader]['name']
    ImageGrab.grab(window=env['management_window'].winfo_id()).save(env['BASE_DIR']/('validation_current/military_v127_'+env['MAP_FILE'].parent.name+'.png'))
    notebook.select(tabs['Estates']);root.update()
    assert len(env['estate_value_labels'])==5
    ImageGrab.grab(window=env['management_window'].winfo_id()).save(env['BASE_DIR']/('validation_current/estates_v127_'+env['MAP_FILE'].parent.name+'.png'))
    # Exercise real culture rows and action buttons with a simulated acquired
    # minority in the capital. This is test setup, not authored scenario data.
    notebook.select(tabs['Society & Cultures']);root.update()
    ui=env['SOCIETY_UI'];home=env['country_capital'](player)[1]
    original_primary=system.culture_primary[str(player)]
    foreign_culture='French' if original_primary!='French' else 'Welsh'
    env['territory_economy'][home]['demographics']['cultures']={original_primary:60,foreign_culture:40}
    env['update_ui']();root.update()
    tree=ui.trees['cultures']
    row=next(row for row in tree.get_children() if tree.item(row,'values')[0]==foreign_culture)
    tree.selection_set(row);tree.event_generate('<<TreeviewSelect>>');root.update()
    ui.increase.invoke();root.update();assert system.culture_status(player,foreign_culture)=='Accepted'
    assert str(ui.increase.cget('state'))=='disabled'
    pie_ids=ui.pies['cultures'].find_all();env['turn_number']+=1;env['update_ui']();root.update()
    assert ui.pies['cultures'].find_all()==pie_ids,'A cooldown tick must not redraw unchanged pies'
    env['turn_number']+=2;env['update_ui']();root.update();assert str(ui.increase.cget('state'))=='normal'
    ui.estate_kind.set('nobility');ui.accept.invoke();root.update()
    estate=f'{foreign_culture} Nobility';assert estate in system.foreign_estates[str(player)]
    ImageGrab.grab(window=env['management_window'].winfo_id()).save(env['BASE_DIR']/('validation_current/cultures_v127_'+env['MAP_FILE'].parent.name+'.png'))
    notebook.select(tabs['Estates']);root.update();assert estate in env['estate_value_labels']
    frame=next(w for w in widgets(env['management_window']) if isinstance(w,tk.LabelFrame) and getattr(w,'estate_name',None)==estate)
    assert frame.master.cget('text')=='Foreign estates'
    assert len(ui.privilege_slots[estate])==4
    ui.privilege_slots[estate][0].invoke();root.update()
    assert 'Land rights' in ' '.join(str(w.cget('text')) for w in widgets(ui.privilege_window) if isinstance(w,tk.Label))
    ImageGrab.grab(window=ui.privilege_window.winfo_id()).save(env['BASE_DIR']/('validation_current/privileges_v127_'+env['MAP_FILE'].parent.name+'.png'))
    ui.privilege_actions['land_rights'].invoke();root.update()
    assert 'land_rights' in system.foreign_estates[str(player)][estate]['privileges']
    assert str(ui.privilege_slots[estate][0].cget('image'))==str(ui.privilege_image(RULES['estate_privileges']['nobility']['land_rights']))
    ui.privilege_window.destroy()
    assert len(env['build_row'].winfo_children())==20
    assert {(int(w.grid_info()['row']),int(w.grid_info()['column'])) for w in env['build_row'].winfo_children()}=={(r,c) for r in range(5) for c in range(4)}
    # A single positive category must be an oval, never an empty 360-degree arc.
    probe=tk.Canvas(root,width=100,height=100);env['_draw_demographic_pie'](probe,{'One':100})
    assert [probe.type(item) for item in probe.find_all()]==['oval'];probe.destroy()
    long_culture='Very long historical minority culture name for estate layout regression'
    env['territory_economy'][home]['demographics']['cultures']={original_primary:50,foreign_culture:25,long_culture:25}
    system.culture_acceptance.setdefault(str(player),{})[long_culture]='Accepted'
    for culture in (foreign_culture,long_culture):
        for kind in ('nobility','burghers','clergy','commoners'):
            identifier=f'{culture} {kind.title()}'
            if identifier not in system.foreign_estates[str(player)]:
                assert system.accept_foreign_estate(player,culture,kind,ui.shares())[0]
    env['update_ui']();root.update()
    sections={w.cget('text'):w for w in ui.estates_body.winfo_children() if isinstance(w,tk.LabelFrame)}
    assert abs(sections['Basic estates'].winfo_width()-sections['Foreign estates'].winfo_width())<=1
    cards=[w for section in sections.values() for w in section.winfo_children() if hasattr(w,'estate_name')]
    widths=[card.winfo_width() for card in cards]
    assert max(widths)-min(widths)<=1,(min(widths),max(widths))
    assert max(widths)*2<=sections['Foreign estates'].winfo_width()
    ui.estates_body.master.yview_moveto(1);root.update()
    assert ui.estates_body.master.yview()[1]>.99
    ImageGrab.grab(window=env['management_window'].winfo_id()).save(env['BASE_DIR']/('validation_current/multiple_estates_v127_'+env['MAP_FILE'].parent.name+'.png'))
    assert list(env['estate_value_labels'])[0]=='crown'
    notebook.select(tabs['Society & Cultures']);root.update()
    ui.increase.invoke();root.update();assert system.culture_status(player,foreign_culture)=='Integrated'
    env['turn_number']+=3;env['update_ui']();root.update();ui.increase.invoke();root.update()
    assert system.culture_status(player,foreign_culture)=='Primary'
    assert system.culture_status(player,original_primary)=='Integrated'
    assert env['PRIMARY_CULTURES'][str(player)]==foreign_culture
    ui.notebook.select(1);root.update()
    religions=ui.shares('religions');choice=next(iter(religions))
    ui.religion_var.set(choice)
    next(w for w in widgets(ui.parent) if isinstance(w,tk.Button) and w.cget('text')=='Set state religion').invoke()
    root.update();assert env['PRIMARY_RELIGIONS'][str(player)]==choice
    assert ui.pies['religions'].find_all()
    env['management_window'].withdraw()
    land=[p for p,r in env['TERRITORIES'].items() if r[2] not in ('Sea Zone','Ocean')]
    home=env['country_capital'](player)[1]
    target=next(p for p in land if env['territory_owner'][p]!=player and env['territory_owner'][p]!=env['PLAYER_NAMES'].index('Neutral'))
    env['INTELLIGENCE'].known.add(target);env['inspected_territory']=target
    env['NATION_RUNTIME'].project('claim');assert any(j['province']==target for j in system.projects.values())
    for job in system.projects.values():job['progress']=job['required_days']-1
    env['turn_number']+=1;env['NATION_RUNTIME'].advance();env['update_ui']();root.update()
    assert env['_nation_tag'](player) in env['LOCATION_TITLES'].active(target,'claims',env['turn_number'])
    env['LOCATION_TITLES'].records[home]['cores'].pop(env['_nation_tag'](player),None)
    env['inspected_territory']=home;env['NATION_RUNTIME'].project('core')
    job=next(j for j in system.projects.values() if j['province']==home)
    job['progress']=job['required_days']-1;env['turn_number']+=1;env['NATION_RUNTIME'].advance()
    assert env['_nation_tag'](player) in env['LOCATION_TITLES'].active(home,'cores',env['turn_number'])
    # A live occupied flag has a stable recorded start day.
    old=env['territory_controller'][target];env['territory_controller'][target]=player
    env['_record_location_control'](target,'territory_controller');env['inspected_territory']=target;env['update_ui']();root.update()
    assert env['LOCATION_TITLES'].occupations[target]['tag']==env['_nation_tag'](player)
    panel=env['location_sovereignty_frame']
    labels=[w.cget('text') for row in panel.winfo_children() for w in row.winfo_children() if w.winfo_class()=='Label']
    assert 'Owned / Occupied:' in labels and 'Controller:' not in labels and 'Owner:' not in labels
    tags=list(env['COUNTRY_BY_INDEX'].values())
    nation_tags=[entry['tag'] for entry in tags if entry.get('tag') and entry['tag']!='Neutral'][:8]
    for role in ('cores','claims'):
        for tag in nation_tags:env['LOCATION_TITLES'].add(target,role,tag,env['turn_number'])
    env['_refresh_location_flags'](target);root.update()
    for row in panel.winfo_children()[1:]:
        flags=row.winfo_children()[-1]
        assert len(flags.winfo_children())>=len(nation_tags)
        assert any(int(flag.grid_info()['row'])>=1 for flag in flags.winfo_children())
    env['territory_controller'][target]=old
    # Actual save/load callbacks, not just serializing the pure state object.
    old_save,old_open=filedialog.asksaveasfilename,filedialog.askopenfilename
    try:
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'nation.wcgame'
            filedialog.asksaveasfilename=lambda **k:str(path);filedialog.askopenfilename=lambda **k:str(path)
            env['save_game']();payload=json.loads(path.read_text());assert payload['format_version']==39
            expected=system.to_payload();expected_titles=env['LOCATION_TITLES'].to_payload()
            env['load_game']();root.update()
            assert env['NATION_SYSTEMS'].to_payload()==expected
            assert env['LOCATION_TITLES'].to_payload()==expected_titles
    finally:filedialog.asksaveasfilename,filedialog.askopenfilename=old_save,old_open
    border_pixels(env,root)
    return dict(zero_padding_and_impassable_land=True,diplomacy_owner_flag_target_and_capital_navigation=True,combined_flags_and_multiple_titles=True,water_inspection_pixels_and_real_rings=True,upload_roles_visible_in_diagnostics=True,multiple_estate_width_and_scrolling=True,border_fog_ti_pixels=True,building_grid_4_by_5=True,full_circle_sidebar_pie=True,privilege_icon_selector=True,foreign_estates_separated=True,military_estates_widgets=True,hired_and_assigned_general=True,
        culture_rows_weighted_pies=True,religion_chart_and_policy=True,cooldown_and_primary_switch=True,foreign_estate_shared_privilege=True,crown_first=True,
        viewport_line_recovery=True,claim_and_core_completion=True,occupation_flags=True,native_save_load_format39=True)


def border_pixels(env,root):
    """Independent native pixels: a national stroke survives fog, never TI."""
    import tkinter as tk
    from PIL import ImageGrab
    from core.country_borders import CountryBorderLayer
    window=tk.Toplevel(root);window.geometry('220x140+50+50')
    canvas=tk.Canvas(window,width=200,height=120,highlightthickness=0,bg='#283849');canvas.pack()
    geometry={'A':[[[0,0],[100,0],[100,120],[0,120]]],'B':[[[100,0],[200,0],[200,120],[100,120]]]}
    layer=CountryBorderLayer();layer.refresh(canvas,geometry,{p:(0,0,'Europe') for p in geometry},{'A':1,'B':2},1,(0,0))
    canvas.create_rectangle(0,0,200,120,fill='#101820',outline='',tags=('fog_of_war',))
    canvas.create_rectangle(0,80,200,120,fill='#080f18',outline='',tags=('terra_incognita',))
    original=env['canvas']
    try:
        env['canvas']=canvas;env['_restore_map_overlay_order']()
    finally:env['canvas']=original
    root.update()
    window.lift();window.attributes('-topmost',True);root.update()
    import ctypes
    ctypes.windll.dwmapi.DwmFlush()
    image=ImageGrab.grab(window=canvas.winfo_id()).convert('RGB')
    image.save(env['BASE_DIR']/('validation_current/border_probe_v127_'+env['MAP_FILE'].parent.name+'.png'))
    assert (243,228,181) in [image.getpixel((x,30)) for x in range(97,104)],'Known national border is hidden by fog'
    assert image.getpixel((50,30))==(16,24,32)
    assert all(image.getpixel((x,100))==(8,15,24) for x in range(97,104)),'National border leaks through Terra Incognita'
    image.save(env['BASE_DIR']/('validation_current/border_visibility_v127_'+env['MAP_FILE'].parent.name+'.png'))
    window.destroy()


def check_water_inspection(env,root):
    """Real callback + native pixels: a tiny island must not expose fill cuts."""
    import tkinter as tk
    import ctypes
    from PIL import ImageGrab,ImageChops
    from core.province_canvas_items import ProvinceCanvasItems
    scenario=env['MAP_FILE'].parent.name
    fields=('canvas','PROVINCE_CANVAS_ITEMS','MAP_FILE','TERRITORIES','PROVINCE_GEOMETRY_CACHE',
            'PROVINCE_WATER_BOUNDARY_CACHE','inspected_territory','selected','province_explored',
            'MAP_ZOOM','MAP_PAN_X','MAP_PAN_Y')
    old={k:env[k] for k in fields if k in env}
    window=tk.Toplevel(root);window.geometry('600x220+40+40')
    left=tk.Canvas(window,width=300,height=220,bg='#26495d',highlightthickness=0);left.pack(side='left')
    right=tk.Canvas(window,width=300,height=220,bg='#26495d',highlightthickness=0);right.pack(side='left')
    outer=((20,20),(220,20),(220,180),(20,180))
    island=((119.8,79.8),(120.2,79.8),(120.2,80.2),(119.8,80.2))
    reference=[right.create_polygon(*[v for p in ring for v in p],fill='',outline='#fff2a8',width=2.8) for ring in (outer,island)]
    def capture(canvas):
        window.deiconify();window.lift();root.update();ctypes.windll.dwmapi.DwmFlush()
        assert canvas.winfo_width()>=300 and canvas.winfo_height()>=220
        shot=ImageGrab.grab(window=canvas.winfo_id()).convert('RGB')
        assert shot.width>=300 and shot.height>=220,shot.size
        return shot
    try:
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);file=folder/'province_polygons.json';file.write_text('{}')
            key=(str(file.resolve()),file.stat().st_mtime_ns,file.stat().st_size)
            env.update(canvas=left,PROVINCE_CANVAS_ITEMS=ProvinceCanvasItems(),MAP_FILE=folder/'map.txt',
                TERRITORIES={'water':(120,100,'Sea Zone')},inspected_territory='water',selected=None,
                province_explored=lambda p:True,MAP_ZOOM=1.,MAP_PAN_X=0.,MAP_PAN_Y=0.,
                PROVINCE_GEOMETRY_CACHE={key:({}, {'water':((20,20,120,20,120,180,20,180),(120,20,220,20,220,180,120,180))},[],{},[])},
                PROVINCE_WATER_BOUNDARY_CACHE={key:{'water':(outer,island)}})
            env['refresh_province_highlights']();actual=capture(left);expected=capture(right)
            assert ImageChops.difference(actual,expected).getbbox() is None
            assert actual.getpixel((120,50))==(38,73,93),'Artificial vertical fill cut is highlighted'
            actual.save(env['BASE_DIR']/('validation_current/water_highlight_v127_'+scenario+'.png'))
            ids=left.find_withtag('selected_province_highlight')
            for zoom,pan in ((1.5,10),(3,-100)):
                env.update(MAP_ZOOM=zoom,MAP_PAN_X=pan);env['refresh_province_highlights']()
                for item,ring in zip(reference,(outer,island)):
                    right.coords(item,*[v*zoom+(pan if i%2==0 else 0) for i,v in enumerate([v for p in ring for v in p])])
                assert left.find_withtag('selected_province_highlight')==ids
                assert ImageChops.difference(capture(left),capture(right)).getbbox() is None
    finally:
        for k in fields:
            if k in old:env[k]=old[k]
            else:env.pop(k,None)
        window.destroy()
    # Also inspect an authored multi-ring water location through the actual map cache.
    boundary_cache=env['PROVINCE_WATER_BOUNDARY_CACHE'];boundaries=next(iter(boundary_cache.values()))
    water=next(p for p,rings in boundaries.items() if len(rings)>1 and p in env['TERRITORIES'])
    previous=env['inspected_territory'];explored=env['province_explored']
    try:
        env['inspected_territory']=water;env['province_explored']=lambda p:True
        env['refresh_province_highlights']()
        ids=env['PROVINCE_CANVAS_ITEMS'].items[water]['inspection']
        assert len(ids)==len([ring for ring in boundaries[water] if len(ring)>=3])
        for item,ring in zip(ids,boundaries[water]):
            expected=[v*env['MAP_ZOOM']+(env['MAP_PAN_X'] if i%2==0 else env['MAP_PAN_Y']) for i,v in enumerate([v for p in ring for v in p])]
            assert all(abs(a-b)<1e-8 for a,b in zip(env['canvas'].coords(item),expected))
    finally:
        env['inspected_territory']=previous;env['province_explored']=explored
        env['refresh_province_highlights']()


def check_layout_recovery(env,root):
    """Force the unsafe one-pixel state, then compare the recovered frame to full."""
    import ctypes
    from PIL import ImageGrab,ImageChops
    canvas=env['canvas'];layout=env['_MAP_VIEWPORT_LAYOUT']
    root.update();ids=tuple(canvas.find_all());key=env['_MAP_GLOBAL_RENDER_KEY']
    p=env['country_capital'](env['PLAYER'])[1];env['_DIRTY_PROVINCES'].add(p)
    canvas.pack_forget();canvas.place(x=0,y=0,width=400,height=1);root.update()
    assert canvas.winfo_height()==1
    env['draw_map']()
    assert tuple(canvas.find_all())==ids and env['_MAP_GLOBAL_RENDER_KEY']==key
    assert p in env['_DIRTY_PROVINCES'] and layout.deferred
    canvas.place_forget();canvas.pack(fill='both',expand=True);root.update()
    assert min(layout.painted_size)>1 and not layout.deferred and p not in env['_DIRTY_PROVINCES']
    root.update_idletasks();ctypes.windll.dwmapi.DwmFlush();recovered=ImageGrab.grab(window=canvas.winfo_id()).convert('RGB')
    env['_MAP_GLOBAL_RENDER_KEY']=None;env['draw_map']();root.update_idletasks();ctypes.windll.dwmapi.DwmFlush()
    reference=ImageGrab.grab(window=canvas.winfo_id()).convert('RGB')
    assert ImageChops.difference(recovered,reference).getbbox() is None
    recovered.save(env['BASE_DIR']/('validation_current/viewport_recovery_v127_'+env['MAP_FILE'].parent.name+'.png'))
