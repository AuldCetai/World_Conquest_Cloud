"""Repeatable native camera/turn benchmark and incremental/full pixel reference.

Use --source <extracted release directory> --label v111 for the same baseline.
Set PYTHONHASHSEED=0 for cross-process saved-state comparisons.
"""
import argparse,ctypes,hashlib,json,random,statistics,sys,tempfile,time,traceback
from pathlib import Path


def memory():
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD),('PeakWorkingSetSize',ctypes.c_size_t),('WorkingSetSize',ctypes.c_size_t),('QuotaPeakPagedPoolUsage',ctypes.c_size_t),('QuotaPagedPoolUsage',ctypes.c_size_t),('QuotaPeakNonPagedPoolUsage',ctypes.c_size_t),('QuotaNonPagedPoolUsage',ctypes.c_size_t),('PagefileUsage',ctypes.c_size_t),('PeakPagefileUsage',ctypes.c_size_t),('PrivateUsage',ctypes.c_size_t)]
    data=Counters();data.cb=ctypes.sizeof(data)
    kernel=ctypes.windll.kernel32;kernel.GetCurrentProcess.restype=ctypes.c_void_p
    api=ctypes.windll.psapi.GetProcessMemoryInfo;api.argtypes=[ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD]
    if not api(kernel.GetCurrentProcess(),ctypes.byref(data),data.cb):raise ctypes.WinError()
    return dict(working_set_mb=data.WorkingSetSize/1048576,peak_working_set_mb=data.PeakWorkingSetSize/1048576,private_mb=data.PrivateUsage/1048576)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path);parser.add_argument('--label',default='v115');parser.add_argument('--japan',action='store_true');parser.add_argument('--ui-order-only',action='store_true');parser.add_argument('--reference-camera',action='store_true');parser.add_argument('--explored-only',action='store_true');args=parser.parse_args()
    current=Path(__file__).resolve().parents[1];source=args.source.resolve() if args.source else current
    sys.path.insert(0,str(source))
    import tkinter as tk
    from tkinter import ttk,messagebox,filedialog
    from PIL import ImageGrab,ImageChops,ImageTk
    import core.image_uploads as upload_profile
    from core.frame_timing import measure_frame
    upload_profile.ALPHA_PROFILE=True
    uploads=dict(calls=0,pixels=0,ms=0.)
    original_photo=ImageTk.PhotoImage
    def measured_photo(image=None,*a,**k):
        started=time.perf_counter()
        try:return original_photo(image,*a,**k)
        finally:
            uploads["calls"]+=1;uploads["ms"]+=(time.perf_counter()-started)*1000
            if image is not None:uploads["pixels"]+=image.width*image.height
    ImageTk.PhotoImage=measured_photo
    scenario='japan_1400' if args.japan else 'world_1401_1350'
    game=source/'world_conquest_v065_game.py';folder=current/'validation_current'
    result=dict(release=args.label,scenario=scenario,seed=11200);errors=[];env={'__file__':str(game),'__name__':'__main__'}
    temp=tempfile.TemporaryDirectory();save=Path(temp.name)/'probe.wcgame'
    originals={(messagebox,n):getattr(messagebox,n) for n in ('showinfo','showwarning','showerror')}
    originals[filedialog,'asksaveasfilename']=filedialog.asksaveasfilename
    messagebox.showinfo=lambda *a,**k:None
    messagebox.showwarning=messagebox.showerror=lambda *a,**k:errors.append(str(a))
    filedialog.asksaveasfilename=lambda **k:str(save)
    def widgets(parent):
        for w in parent.winfo_children():yield w;yield from widgets(w)
    def drive():
        root=env['root'];root.report_callback_exception=lambda *e:errors.append(str(e))
        try:
            def events():
                for w in root.winfo_children():
                    if isinstance(w,tk.Toplevel) and w.title() in ('World Event','National Event'):
                        button=next((b for b in widgets(w) if isinstance(b,tk.Button)),None)
                        if button:button.invoke()
                root.after(100,events)
            root.after(100,events)
            name=env['MAP_DEFINITIONS'][scenario]['name']
            combo=next(w for w in widgets(root) if isinstance(w,ttk.Combobox) and name in w.cget('values'))
            combo.set(name);combo.event_generate('<<ComboboxSelected>>');root.update()
            next(w for w in widgets(root) if isinstance(w,tk.Button) and w.cget('text')=='Developer: skip map cache').invoke()
            root.after(400,root.quit);root.mainloop();env['set_game_speed']('Paused');root.update_idletasks()
            assert not errors,errors
            if args.reference_camera:
                from core.camera_frame import CameraFrame,ProvinceRetention
                env['CAMERA_FRAME']=CameraFrame(padding=192,safety=32)
                def replay_all(*a,**kw):
                    scene=ProvinceRetention(*a,**kw)
                    scene.provinces=set();scene.ids=set();scene.roles={};scene.tiles={};scene.capitals={}
                    return scene
                env['ProvinceRetention']=replay_all
                result['reference_controls']='Same v115 game/data:192px/32px padding,512px/24 border chunks, all province emitters replayed.'
            def flush():root.update_idletasks();ctypes.windll.dwmapi.DwmFlush()
            def full():env['_MAP_GLOBAL_RENDER_KEY']=None;env['draw_map']();flush()
            def screenshot():flush();return ImageGrab.grab(window=env['canvas'].winfo_id()).convert('RGB')
            if '--explored-only' in sys.argv:
                if args.label in ('v130','v131','v132','v133','v134'):
                    env['map_labels_var'].set(True);full()
                    assert env['canvas'].find_withtag('province_label'),'Labels not exercised'
                    result['label_layout_count']=len(env['_MAP_LABEL_LAYOUT'])
                    result['label_zooms']=[]
                    for zoom in ((*env['MAP_ZOOM_LEVELS'],3.) if args.label in ('v133','v134') else (1.5,4.5,3.)):
                        env['set_map_zoom'](zoom);flush()
                        specs=env['_MAP_LABEL_LAYOUT'];boxes=[row[3] for row in specs.values()]
                        for i,a in enumerate(boxes):
                            assert not any(a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1] for b in boxes[i+1:]),'Label collision'
                        if zoom<2.75:assert not env['canvas'].find_withtag('province_label'),'Settlement labels at overview'
                        else:assert env['canvas'].find_withtag('province_label'),'Missing close labels'
                        actual=screenshot();full()
                        assert ImageChops.difference(actual,screenshot()).getbbox() is None,'Zoom/full pixels differ'
                        result['label_zooms'].append(dict(zoom=zoom,labels=len(specs),pixels_equal=True))
                    if args.label=='v134':
                        photos=env['PROVINCE_TILE_CACHE'].zoom_photos
                        samples=[]
                        for zoom in (3.75,3.,3.75,3.):
                            before_hits=photos.hits;before_uploads=uploads['calls'];started=time.perf_counter()
                            env['set_map_zoom'](zoom);flush()
                            elapsed=(time.perf_counter()-started)*1000
                            actual=screenshot();full()
                            assert ImageChops.difference(actual,screenshot()).getbbox() is None,'Adjacent zoom/full pixels differ'
                            assert photos.bytes<=photos.limit and len(photos.entries)<=photos.count
                            samples.append(dict(zoom=zoom,ms=elapsed,photo_hits=photos.hits-before_hits,total_upload_calls=uploads['calls']-before_uploads,retained_bytes=photos.bytes))
                        assert any(row['photo_hits']>0 for row in samples),'No native adjacent-zoom photo reuse'
                        result['adjacent_zoom_photos']=samples
                    screenshot().save(current/'validation_current'/('map_'+args.label+'_'+('japan' if args.japan else 'world')+'.png'))
                if args.label in ('v131','v132','v133','v134'):
                    assert env['_province_relief']() is not None,'Atlas accents missing'
                    assert hasattr(env['WORLD_BACKGROUND_BASE'],'relief'),'Background accents missing'
                    def capital_order():
                        names=[i for i in env['canvas'].find_withtag('capital_name') if env['canvas'].itemcget(i,'state')!='hidden']
                        assert names,'No visible capital text'
                        order=env['canvas'].find_all()
                        assert set(order[-len(names):])==set(names),'Capital names are not foremost'
                        assert all(int(env['canvas'].itemcget(i,'font').split()[1])<=9 for i in names),'Oversized capital names'
                    capital_order()
                    env['open_management_window']();flush()
                    notebook=env['management_notebook']
                    finance=next(t for t in notebook.tabs() if notebook.tab(t,'text')=='Finance')
                    notebook.select(finance);flush()
                    finance_body=notebook.nametowidget(finance).finance_body
                    assert finance_body.cget('bg')=='#192530'
                    env['management_window'].withdraw();flush()
                    result['finance_panel_opened']=True;result['capital_names_foremost']=True;result['atlas_accents_enabled']=True
                known={p for p in env['RASTER_MAP_LAYER_PHOTO']['rings'] if env['province_explored'](p)}
                assert set(env['RASTER_MAP_LAYER_PHOTO']['tiles'])==known
                assert known-env['INTELLIGENCE'].visible,'Need fogged explored provinces'
                result['explored_tiles']=len(known);result['pans']=[]
                pan_x,pan_y=env['MAP_PAN_X'],env['MAP_PAN_Y']
                for dx,dy in ((-320,0),(0,-513.5),(480,260),(0,0)):
                    ids=set(env['canvas'].find_withtag('province_raster'));misses=env['PROVINCE_TILE_CACHE'].misses
                    retained_tags=('province_raster_borders','country_border','territory','owner_ring','province_label','capital_marker')
                    retained_before={tag:set(env['canvas'].find_withtag(tag)) for tag in retained_tags}
                    role_before=upload_profile.snapshot()
                    env['MAP_PAN_X']=pan_x+dx;env['MAP_PAN_Y']=pan_y+dy;started=time.perf_counter();env['draw_map']();flush()
                    assert ids==set(env['canvas'].find_withtag('province_raster')),'Province IDs changed on pan'
                    assert env['PROVINCE_TILE_CACHE'].misses==misses,'Province images generated on pan'
                    role_delta=upload_profile.difference(role_before,upload_profile.snapshot())
                    province_uploads=sum(role_delta.get(role,{}).get('calls',0) for role in ('province','occupation'))
                    assert province_uploads==0,'Province images uploaded on pan'
                    if args.label in ('v129','v130','v131','v132','v133','v134'):
                        assert role_delta.get('border',{}).get('calls',0)==0,'Province borders uploaded on pan'
                        assert all(retained_before[tag]==set(env['canvas'].find_withtag(tag)) for tag in retained_tags),'Border/location IDs changed on pan'
                    if args.label in ('v131','v132','v133','v134'):capital_order()
                    actual=screenshot();elapsed=(time.perf_counter()-started)*1000;full()
                    assert ImageChops.difference(actual,screenshot()).getbbox() is None,'Pan/full pixels differ'
                    result['pans'].append(dict(dx=dx,dy=dy,ms=elapsed,province_uploads=province_uploads,pixels_equal=True))
                    if args.label in ('v129','v130','v131','v132','v133','v134'):result['pans'][-1].update(border_uploads=role_delta.get('border',{}).get('calls',0),static_ids_retained=True)
                if args.label in ('v129','v130','v131','v132','v133','v134'):
                    state=env['INTELLIGENCE'];neutral=env['PLAYER_NAMES'].index('Neutral')
                    target=next(p for p in known-state.visible if env['TERRITORIES'][p][2] not in ('Sea Zone','Ocean') and p not in env['impassable_provinces']() and env['territory_owner'][p]!=neutral)
                    owner=env['territory_owner'][target];controller=env['territory_controller'][target]
                    seen=state.seen_owners[target];old_photo=env['RASTER_MAP_LAYER_PHOTO']['tiles'][target][1]
                    env['territory_owner'][target]=neutral;env['territory_controller'][target]=neutral;env['draw_map']();flush()
                    assert target not in state.visible and state.seen_owners[target]==seen
                    assert env['RASTER_MAP_LAYER_PHOTO']['tiles'][target][1] is old_photo,'Hidden ownership repainted'
                    full();assert state.seen_owners[target]==seen
                    env['territory_controller'][target]=env['PLAYER'];env['draw_map']();flush()
                    assert target in state.visible and state.seen_owners[target]==neutral,'Reveal did not update ownership'
                    actual=screenshot();full();assert ImageChops.difference(actual,screenshot()).getbbox() is None,'Revealed map/full mismatch'
                    for p,roles in env['PROVINCE_CANVAS_ITEMS'].items.items():
                        for item in (*roles.get('marker',()),*roles.get('label',())):assert env['canvas'].itemcget(item,'state')==('normal' if p in state.visible else 'hidden')
                    result['last_seen_hidden_then_revealed']=True
                    env['territory_owner'][target]=owner;env['territory_controller'][target]=controller;env['draw_map']();flush()
                if args.label in ('v133','v134'):
                    cpu=env['PROVINCE_TILE_CACHE'].cpu
                    assert len(env['MAP_ZOOM_LEVELS'])==6 and not cpu.errors
                    result['zoom_cpu']=dict(hits=cpu.hits,builds=cpu.builds,bytes=cpu.bytes,invalidated=cpu.invalidated,completed=cpu.completed,pending=len(cpu.pending))
                # A complete day still processes the complete model, including TI.
                turn=env['turn_number'];provinces=set(env['territory_economy']);assert set(env['TERRITORIES'])<=provinces
                env['end_turn']();flush()
                assert env['turn_number']==turn+1 and set(env['territory_economy'])==provinces
                result['complete_day']=True;result['memory']=memory();result['scope']='Focused native explored/fog coverage, no TI tiles, zero province uploads/ID churn on four pans, exact full-reference pixels and complete day.'
                return
            if args.ui_order_only:
                state=env['INTELLIGENCE']
                target=next(p for p,r in env['TERRITORIES'].items() if p not in state.visible and r[2] not in ('Sea Zone','Ocean'))
                owner=env['territory_controller'][target];inspection=env['inspected_territory']
                env['inspected_territory']=target;env['territory_controller'][target]=env['PLAYER'];env['update_ui']();flush()
                assert target in env['location_details_label'].get('1.0','end')
                assert 'Military intelligence unavailable' not in env['location_recruitment_label'].get('1.0','end')
                env['territory_controller'][target]=owner;env['update_ui']();flush()
                assert 'Military intelligence unavailable' in env['location_recruitment_label'].get('1.0','end')
                env['inspected_territory']=inspection
                result['sidebar_sight_matches_deferred_map']=True
                result['scope']='Actual native full program: occupied province details immediately reveal, and army information immediately hides after sight is lost. Map painting remains coalesced.'
                return
            result['camera']=[]
            result['measured_map_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (env['MAP_FILE'],env['MAP_FILE'].with_name('province_polygons.json'))}
            result['measured_main_sha256']=hashlib.sha256(game.read_bytes()).hexdigest()
            result['measured_render_core_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (source/'core').glob('*.py')}
            for zoom in (1.5,3.,4.5,3.):
                before=time.perf_counter();env['set_map_zoom'](zoom);flush()
                result['camera'].append(dict(zoom=zoom,ms=(time.perf_counter()-before)*1000,items=len(env['canvas'].find_all()),**memory()))
            result['warm_full_samples_ms']=[]
            for _ in range(4):
                before=time.perf_counter();full();result['warm_full_samples_ms'].append((time.perf_counter()-before)*1000)
            result['warm_full_median_ms']=statistics.median(result['warm_full_samples_ms'][1:])
            result['pan_samples_ms']=[]
            pan=env['MAP_PAN_X'];pan_y=env['MAP_PAN_Y']
            result['pan_details']=[]
            for dx,dy in ((-64,0),(-128,0),(-320,0),(-384,0),(0,0),(0,-.5),(0,-64),(0,-128.5),(0,-513.5),(137.5,-255.5)):
                ids=set(env['canvas'].find_withtag('province_raster'));clears=env['_MAP_RENDER_STATS']['canvas_clear_all_calls']
                from core.image_uploads import snapshot,difference
                border_ids=set(env['canvas'].find_withtag('province_raster_borders'))
                background_ids=set(env['canvas'].find_withtag('map_background'))
                roles_before=snapshot()
                upload_before=dict(uploads);reconciliations=env['_MAP_RENDER_STATS'].get('camera_reconciliations',0)
                env['MAP_PAN_X']=pan+dx;env['MAP_PAN_Y']=pan_y+dy
                stage_uploads={};stage_prefetch={}
                prefetch_before=env['_MAP_RENDER_STATS'].get('prefetch_total_ms',0)
                def draw_stage():
                    env['draw_map']();stage_uploads['draw']=snapshot()
                    stage_prefetch['draw_ms']=env['_MAP_RENDER_STATS'].get('prefetch_total_ms',0)-prefetch_before
                def idle_stage():
                    root.update_idletasks();stage_uploads['idle']=snapshot()
                    stage_prefetch['idle_ms']=env['_MAP_RENDER_STATS'].get('prefetch_total_ms',0)-prefetch_before-stage_prefetch['draw_ms']
                frame_costs=measure_frame(draw_stage,idle_stage,lambda:ctypes.windll.dwmapi.DwmFlush())
                result['pan_samples_ms'].append(frame_costs['total_ms'])
                stats=env['_MAP_RENDER_STATS']
                detail=dict(dx=dx,dy=dy,retained_province_items=len(ids&set(env['canvas'].find_withtag('province_raster'))),
                    canvas_clears=stats['canvas_clear_all_calls']-clears,
                    replay_ms=stats.get('canonical_replay_ms_last'),replay_kinds=stats.get('canonical_replay_by_kind_last'),camera_ms=stats.get('camera_last_ms'),reused=stats.get('camera_items_reused_last'),
                    province_emitters_skipped=stats.get('province_emitters_skipped_last',0),
                    created=stats.get('camera_items_created_last'),removed=stats.get('camera_items_removed_last'),
                    border_uploads=stats.get('border_uploads'),background_uploads=stats.get('background_uploads'))
                detail['retained_border_items']=len(border_ids & set(env['canvas'].find_withtag('province_raster_borders')))
                detail['retained_background_items']=len(background_ids & set(env['canvas'].find_withtag('map_background')))
                assert detail['retained_border_items']>0 and detail['retained_background_items']>0
                detail['presentation_stages']=frame_costs
                detail['prefetch_stages']=stage_prefetch
                detail['draw_upload_roles']=difference(roles_before,stage_uploads['draw'])
                detail['idle_upload_roles']=difference(stage_uploads['draw'],stage_uploads['idle'])
                detail['canvas_items']=len(env['canvas'].find_all())
                detail['upload_roles']=difference(roles_before,snapshot())
                detail['tk_uploads']={k:uploads[k]-upload_before[k] for k in uploads}
                if stats.get('camera_reconciliations',0)==reconciliations:detail.update(replay_ms=0,replay_kinds={})
                assert all(all(abs(v-round(v))<1e-8 for v in env['canvas'].coords(i)) for tag in ('map_background','province_raster','province_raster_borders','intelligence_chunk') for i in env['canvas'].find_withtag(tag))
                partial_pan=screenshot();full();reference_pan=screenshot()
                diff_pan=ImageChops.difference(partial_pan,reference_pan)
                if diff_pan.getbbox():
                    partial_pan.save(folder/f'{args.label}_{scenario}_pan_{dx}_partial.png')
                    reference_pan.save(folder/f'{args.label}_{scenario}_pan_{dx}_full.png')
                assert diff_pan.getbbox() is None,('pan',dx,diff_pan.getbbox())
                detail['full_pixels_equal']=True;result['pan_details'].append(detail)
                if env.get('CAMERA_FRAME'):
                    assert detail['canvas_clears']==0
                    assert detail['retained_province_items']>0
                    assert len(env['_BACKGROUND_CHUNKS'].cache)<=env['_BACKGROUND_CHUNKS'].limit
                    assert len(env['INTELLIGENCE_CANVAS_LAYER'].chunk_layer.cache)<=48
            result['pan_render_stats']={k:v for k,v in env['_MAP_RENDER_STATS'].items() if k.startswith(('camera_','border_','prefetch_'))}
            # Exact current incremental/full comparison at an actual occupied
            # remote location; discovery changes sight but not authoritative armies.
            state=env['INTELLIGENCE'];candidates=[p for p,r in env['TERRITORIES'].items() if p not in state.visible and r[2] not in ('Sea Zone','Ocean') and p not in env['impassable_provinces']() and p not in env.get('_UNINHABITED_PROVINCES',()) and env['territory_owner'][p]!=env['PLAYER_NAMES'].index('Neutral')]
            unknown=next((p for p in candidates if p not in state.known),candidates[0])
            x,y=env['territory_center'](unknown);env['MAP_PAN_X']=env['canvas'].winfo_width()/2-x*3;env['MAP_PAN_Y']=env['canvas'].winfo_height()/2-y*3;full()
            old=env['territory_controller'][unknown];base=set(env['canvas'].find_withtag('province_raster'));fulls=env['_MAP_RENDER_STATS']['full_redraws'];armies=env['ARMY_REGISTRY'].to_payload()
            env['territory_controller'][unknown]=env['PLAYER'];env['draw_map']();partial=screenshot()
            assert env['_MAP_RENDER_STATS']['full_redraws']==fulls
            assert base<=set(env['canvas'].find_withtag('province_raster')) and env['ARMY_REGISTRY'].to_payload()==armies
            full();reference=screenshot();diff=ImageChops.difference(partial,reference)
            partial.save(folder/f'{args.label}_{scenario}_partial.png');reference.save(folder/f'{args.label}_{scenario}_full.png');diff.save(folder/f'{args.label}_{scenario}_diff.png')
            assert diff.getbbox() is None,diff.getbbox()
            result['incremental_full_pixels_equal']=True
            env['territory_controller'][unknown]=old;env['draw_map']();flush()
            # Independent native region reference: pan, local state, catalog edit.
            env['map_mode_var'].set('Regions');env['_start_at_player_capital']();full()
            region_checks=[]
            for dx in (-64,-320,0):
                env['MAP_PAN_X']+=dx;env['draw_map']();partial=screenshot();full()
                assert ImageChops.difference(partial,screenshot()).getbbox() is None,('Regions pan',dx)
                region_checks.append(dx)
            province=env['country_capital'](env['PLAYER'])[1]
            old_controller=env['territory_controller'][province]
            env['territory_controller'][province]=next(i for i in range(len(env['PLAYER_NAMES'])) if i!=old_controller)
            env['draw_map']();partial=screenshot();full()
            assert ImageChops.difference(partial,screenshot()).getbbox() is None,'Regions occupation'
            env['territory_controller'][province]=old_controller
            catalog=env['REGION_CATALOG'];region=catalog.assignment[province];color=catalog.regions[region]['color']
            before_key=env['_MAP_GLOBAL_RENDER_KEY'];catalog.regions[region]['color']='#f000ff'
            env['draw_map']();partial=screenshot()
            assert before_key!=env['_MAP_GLOBAL_RENDER_KEY'],'Region catalog invalidation'
            full();assert ImageChops.difference(partial,screenshot()).getbbox() is None,'Regions catalog'
            catalog.regions[region]['color']=color
            result['regions_full_pixels_equal']=dict(pans=region_checks,occupation=True,catalog_change=True)
            # The same code path tests vector LOD and its cached repeat draw.
            env['map_mode_var'].set('Relations');before=time.perf_counter();full();result['relations_cold_ms']=(time.perf_counter()-before)*1000
            before=time.perf_counter();full();result['relations_warm_ms']=(time.perf_counter()-before)*1000
            env['map_detail_var'].set('Low');before=time.perf_counter();full();result['low_detail_cold_ms']=(time.perf_counter()-before)*1000
            before=time.perf_counter();full();result['low_detail_warm_ms']=(time.perf_counter()-before)*1000
            env['map_detail_var'].set('Standard')
            env['map_mode_var'].set('Political');env['_start_at_player_capital']();full()
            def model_hash(name):
                env['save_game']();payload=json.loads(save.read_text(encoding='utf-8'))
                for key in ('game','battle_log','turn_history','map_mode','map_presentation'):payload.pop(key,None)
                payload['setup'].pop('map_file',None)
                data=json.dumps(payload,sort_keys=True,separators=(',',':')).encode()
                result[name]=hashlib.sha256(data).hexdigest()
                (folder/f'{args.label}_{scenario}_{name}.json').write_text(json.dumps(payload,sort_keys=True),encoding='utf-8')
            model_hash('model_before_turn')
            turn=env['turn_number'];draws=env['_MAP_RENDER_STATS']['calls'];before=time.perf_counter();env['end_turn']();flush()
            result['turn_ms']=(time.perf_counter()-before)*1000;result['turn_draw_calls']=env['_MAP_RENDER_STATS']['calls']-draws
            assert env['turn_number']==turn+1
            model_hash('model_after_turn')
            if env.get('PAINT_COALESCER'):result['coalescer']=env['PAINT_COALESCER'].stats
            if env.get('_BACKGROUND_CHUNKS'):result['background_chunk_cache_bytes']=env['_BACKGROUND_CHUNKS'].bytes
            if getattr(env['INTELLIGENCE_CANVAS_LAYER'],'chunked',False):result['fog_chunks']=len(env['INTELLIGENCE_CANVAS_LAYER'].entries)
            result['memory_final']=memory()
            source_image=env['WORLD_BACKGROUND_BASE']
            result['background_storage']=dict(kind=type(source_image).__name__,decoded_bytes=getattr(source_image,'decoded_bytes',0),tile_reads=getattr(source_image,'tile_reads',0))
            result['province_cache']=dict(photo_bytes=env['PROVINCE_TILE_CACHE'].photo_bytes,mask_bytes=env['PROVINCE_TILE_CACHE'].mask_bytes,entries=len(env['PROVINCE_TILE_CACHE'].entries))
            result['simulation_profile']=env.get('SIMULATION_PROFILE',{})
            result['callback_profile']=env.get('PERFORMANCE_STATS',{})
            result['tk_uploads']=dict(uploads)
            from core.image_uploads import snapshot
            result['upload_roles']=snapshot()
            result['unclassified_uploads']=uploads['calls']-sum(r['calls'] for r in result['upload_roles'].values())
            result['background_active_frame']=dict(entries=len(env['_BACKGROUND_CHUNKS'].active),cache_limit=env['_BACKGROUND_CHUNKS'].limit,active_hits=env['_BACKGROUND_CHUNKS'].active_hits)
            fog=env['INTELLIGENCE_CANVAS_LAYER'].chunk_layer
            result['fog_regions']=dict(builds=fog.region_builds,peak_pixels=fog.region_peak_pixels,upload_ms=fog.upload_ms,upload_pixels=fog.upload_pixels)
            result['fog_retention']=dict(active_items=len(fog.entries),unique_active_photos=len({id(v[2]) for v in fog.entries.values()}),estimated_active_rgba_bytes=len({id(v[2]) for v in fog.entries.values()})*fog.size**2*4,cache_limit=fog.limit,entry_hits=fog.entry_hits,solid_hits=fog.solid_hits,shared_solid_photos=len(fog.solid_photos))
            result['fog_bitmaps']=dict(bytes=fog.bitmap_bytes,limit=fog.bitmap_limit,entries=len(fog.bitmaps),hits=fog.bitmap_hits,builds=fog.bitmap_builds,evictions=fog.bitmap_evictions)
            prep=env.get('_FOG_PREPARATION')
            result['fog_preparation']=dict(completed=prep.completed,skipped=prep.skipped,total_ms=prep.total_ms,max_ms=prep.max_ms,cancelled=prep.scheduler.cancelled) if prep else {}
            result['ownership_group_builds']=getattr(env['territory_owner'],'group_builds',0)
            result['national_border_paths']=len(env['COUNTRY_BORDER_LAYER'].segments)
            assert not errors,errors
            # Isolate static painting with no uploads or simulation changes.
            diagnostic_reference=screenshot()
            diagnostic_ids=tuple(env['canvas'].find_all())
            experiments={}
            groups={'all_layers':(), 'without_background':('map_background',),
                    'without_borders':('province_raster_borders',),
                    'without_fog':('intelligence_chunk',),
                    'without_static':('map_background','province_raster_borders','intelligence_chunk','province_raster')}
            for name,tags in groups.items():
                hidden={item for tag in tags for item in env['canvas'].find_withtag(tag)}
                states={item:env['canvas'].itemcget(item,'state') for item in hidden}
                try:
                    for item in hidden:env['canvas'].itemconfigure(item,state='hidden')
                    root.update_idletasks();ctypes.windll.dwmapi.DwmFlush()
                    times=[]
                    for _ in range(3):
                        started=time.perf_counter()
                        env['canvas'].move('all',1,0);root.update_idletasks();ctypes.windll.dwmapi.DwmFlush()
                        env['canvas'].move('all',-1,0);root.update_idletasks();ctypes.windll.dwmapi.DwmFlush()
                        times.append((time.perf_counter()-started)*1000)
                    experiments[name]=dict(hidden_items=len(hidden),samples_ms=times,median_ms=statistics.median(times))
                finally:
                    for item,state in states.items():env['canvas'].itemconfigure(item,state=state)
                    root.update_idletasks();ctypes.windll.dwmapi.DwmFlush()
                assert tuple(env['canvas'].find_all())==diagnostic_ids
                assert ImageChops.difference(diagnostic_reference,screenshot()).getbbox() is None,'Static diagnostic restore'
            result['static_paint_experiment']=experiments
            result['scope']='Actual native application; fixed seed/hash seed, first event options and native info/save dialogs automated. Four zooms, warm full draws, pans, occupation pixel comparison, Relations cold/warm, one complete simulated day. Not manual balance play.'
        except Exception:errors.append(traceback.format_exc())
        finally:
            result['errors']=errors
            name=f'ui_order_{args.label}_{scenario}.json' if args.ui_order_only else f'render_benchmark_{args.label}_{scenario}.json'
            (folder/name).write_text(json.dumps(result,indent=2),encoding='utf-8');root.destroy()
    random.seed(result['seed']);env['_render_benchmark']=drive
    program=game.read_text(encoding='utf-8').replace('root.mainloop()','_render_benchmark()')
    if args.reference_camera:program=program.replace('BackgroundChunks(size=256,limit=48)','BackgroundChunks(size=512,limit=24)')
    result['executed_source_sha256']=hashlib.sha256(program.encode()).hexdigest()
    try:exec(compile(program,str(game),'exec'),env)
    finally:
        for (module,name),value in originals.items():setattr(module,name,value)
        ImageTk.PhotoImage=original_photo
        temp.cleanup()
    print(json.dumps(result,indent=2))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()
