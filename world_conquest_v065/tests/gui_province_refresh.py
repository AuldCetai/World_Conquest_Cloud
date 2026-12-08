"""Explicit GUI validation: actual renderer functions on a real Tk Canvas.
Run manually: python tests/gui_province_refresh.py
This does not launch the full game or exercise gameplay dialogs.
"""
import json
import statistics
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from renderer_fixture import renderer_fixture


def main():
    import tkinter as tk
    from PIL import ImageGrab, ImageChops
    release=sys.argv[sys.argv.index('--release')+1] if '--release' in sys.argv else 'v106'
    assert release.startswith('v') and release[1:].isdigit()
    output = Path(__file__).resolve().parents[1] / 'validation_current'
    output.mkdir(exist_ok=True)
    (output/'gui_results.json').unlink(missing_ok=True)
    root = tk.Tk()
    root.title(f'World Conquest {release} renderer validation')
    root.geometry('520x390+50+50')
    canvas = tk.Canvas(root, width=500, height=350, bg='#223344', highlightthickness=0)
    canvas.pack()
    root.update()
    env, temporary = renderer_fixture(canvas)
    checks = []
    def capture():
        # Refuse to treat another desktop window as renderer evidence.
        w,h=canvas.winfo_width(),canvas.winfo_height()
        sentinel=canvas.create_rectangle(w-3,h-3,w,h,fill='#123456',outline='')
        root.update_idletasks()
        root.update()
        box = (canvas.winfo_rootx(), canvas.winfo_rooty(),
               canvas.winfo_rootx()+canvas.winfo_width(), canvas.winfo_rooty()+canvas.winfo_height())
        if sys.platform == 'win32':
            import ctypes
            ctypes.windll.dwmapi.DwmFlush()
        captured=(ImageGrab.grab(window=canvas.winfo_id()) if sys.platform == 'win32'
                  else ImageGrab.grab(bbox=box)).convert('RGB')
        canvas.delete(sentinel)
        assert captured.getpixel((w-2,h-2)) == (18,52,86), 'Validation window was obscured; screenshot rejected'
        return captured
    def full(rebuild_tiles=False):
        if rebuild_tiles:
            # Independent oracle: release displayed tile refs before allocating
            # fresh photos, avoiding a second world of Windows bitmaps at once.
            canvas.delete('province_raster')
            active = env.pop('RASTER_MAP_LAYER_PHOTO', None)
            if isinstance(active,dict):
                active['tiles'].clear()
            env['PROVINCE_TILE_CACHE'].entries.clear()
            env.get('RASTER_MAP_PACKAGE_CACHE',{}).clear()
            env.get('RASTER_OCCUPATION_PACKAGE_CACHE',{}).clear()
            import gc
            gc.collect()
        env['_MAP_GLOBAL_RENDER_KEY'] = None
        env['_draw_map_impl']()
        root.update_idletasks()
    try:
        for mode in (() if '--world-only' in sys.argv else ('Political', 'Ownership (polygons)', 'Markets')):
            env['map_mode_var'].value = mode
            # Use the actual mode's owner colours for ownership fixture rendering.
            env['_polygon_owner_fill'] = lambda province, neutral: env['COLORS'][env['territory_owner'][province]]
            for zoom in (index / 4 for index in range(1, 17)):
                env['MAP_ZOOM'] = zoom
                env['territory_owner'].update(A=1,B=1)
                env['territory_controller'].update(A=1,B=1)
                env['armies'].update(A=3,B=2)
                env['turn_number']=10
                env['pending_movement_orders'] = [dict(army_id='gui-army',source='A',target='B',owner=2,amount=1,departure_turn=0,arrival_turn=20)]
                full()
                ids = tuple(canvas.find_withtag('province_raster'))
                borders = tuple(canvas.find_withtag('province_raster_borders'))
                env['territory_owner']['A'] = 2
                env['territory_controller']['A'] = 1
                env['armies']['A'] = 9
                before = env['_MAP_RENDER_STATS']['full_redraws']
                env['_draw_map_impl']()
                assert env['_MAP_RENDER_STATS']['full_redraws'] == before
                assert tuple(canvas.find_withtag('province_raster')) == ids
                assert tuple(canvas.find_withtag('province_raster_borders')) == borders
                moving_ids=tuple(canvas.find_withtag('moving_army_marker'))
                for tick in (11,12):
                    env['turn_number']=tick;env['_draw_map_impl']()
                    assert tuple(canvas.find_withtag('moving_army_marker'))==moving_ids
                    assert tuple(canvas.find_withtag('province_raster'))==ids
                partial = capture()
                army_coords = {canvas.type(item): canvas.coords(item) for item in canvas.find_withtag('army_A')}
                movement_coords = canvas.coords(canvas.find_withtag('movement_arrow')[0])
                full(rebuild_tiles=True)
                rebuilt = capture()
                difference = ImageChops.difference(partial,rebuilt)
                if difference.getbbox() is not None:
                    partial.save(output/'failed_partial.png')
                    rebuilt.save(output/'failed_full.png')
                    difference.save(output/'failed_difference.png')
                assert difference.getbbox() is None, (mode,zoom,'pixels differ',difference.getbbox())
                assert army_coords == {canvas.type(item): canvas.coords(item) for item in canvas.find_withtag('army_A')}
                assert movement_coords == canvas.coords(canvas.find_withtag('movement_arrow')[0])
                assert len(canvas.find_withtag('movement_arrow')) == 1
                assert not env['_DIRTY_PROVINCES']
                assert len(canvas.find_withtag('selected_province_highlight')) == 1
                checks.append(dict(mode=mode,zoom=zoom,pixels_equal=True,ids_retained=True))
                if mode == 'Political' and zoom == 2:
                    partial.save(output/'synthetic_partial.png')
                    rebuilt.save(output/'synthetic_full.png')
                if mode == 'Political' and zoom == 1:
                    for phase in ('returning','blocked'):
                        current_ids=tuple(canvas.find_withtag('moving_army_marker'))
                        env['pending_movement_orders'][0].update(status=phase,source='B',target='A',departure_turn=10,arrival_turn=30)
                        env['_draw_map_impl']()
                        assert tuple(canvas.find_withtag('moving_army_marker'))==current_ids
                        projected=capture();full(rebuild_tiles=True)
                        assert ImageChops.difference(projected,capture()).getbbox() is None
                        projected.save(output/f'movement_{phase}.png')

        # Timings include renderer submission + Tk idle painting on the same fixture.
        partial_ms, full_ms = [], []
        for index in range(20):
            env['territory_controller']['A'] = 1 if index % 2 else 2
            start = time.perf_counter(); env['_draw_map_impl'](); root.update_idletasks()
            partial_ms.append((time.perf_counter()-start)*1000)
            start = time.perf_counter(); full()
            full_ms.append((time.perf_counter()-start)*1000)
        # Real 1350-province geometry and background, controlled owner palette.
        from core.map_data import read_map_records
        base = Path(__file__).resolve().parents[1]
        map_file = base/'maps'/'world_1401_1350'/'wc_world_map.txt'
        width, height, records = read_map_records(map_file)
        env.update(MAP_FILE=map_file, WIDTH=width, HEIGHT=height,
            TERRITORIES={name:(x,y,continent) for name,continent,x,y,owner,neighbors in records},
            territory_owner={name: 1 for name,*rest in records},
            territory_controller={name: 1 for name,*rest in records},
            armies={name: 0 for name,*rest in records}, pending_movement_orders=[],
            MAP_ZOOM=0.5, MAP_PAN_X=0, MAP_PAN_Y=0, selected=None, inspected_territory=None,
            WORLD_BACKGROUND_FILE=base/'assets'/'backgrounds'/'world_1401_1350_background.png',
            FLAGS_DIR=base/'assets'/'flags'/'countries',
            COUNTRY_BY_INDEX={1:dict(tag='ENGR',name='England'),2:dict(tag='FRA',name='France')})
        env['map_mode_var'].value = 'Political'
        env['map_labels_var'].value = False
        env['_map_visible_bounds'] = lambda: (0, 0, width, height)
        env['_polygon_owner_fill'] = lambda province, neutral: env['COLORS'][env['territory_owner'][province]]
        full()
        focus = next(name for name,(x,y,_) in env['TERRITORIES'].items() if 50 < x < 900 and 50 < y < 600)
        assert env['WORLD_BACKGROUND_FILE'].is_file()
        env['armies'][focus] = 3
        full()
        static = tuple(canvas.find_withtag('map_background')) + tuple(canvas.find_withtag('province_raster_borders'))
        env['territory_owner'][focus] = 2
        env['territory_controller'][focus] = 1
        env['_draw_map_impl']()
        owner_partial = capture()
        assert static == tuple(canvas.find_withtag('map_background')) + tuple(canvas.find_withtag('province_raster_borders'))
        full(rebuild_tiles=True)
        independent = capture()
        difference = ImageChops.difference(owner_partial,independent)
        if difference.getbbox():
            owner_partial.save(output/'world_failed_partial.png')
            independent.save(output/'world_failed_full.png')
            difference.save(output/'world_failed_difference.png')
        assert difference.getbbox() is None, ('independent world reference',difference.getbbox(),focus)
        world_partial, world_full = [], []
        for index in range(6):
            env['territory_controller'][focus] = 3 - env['territory_controller'][focus]
            env['armies'][focus] += 1
            start=time.perf_counter(); env['_draw_map_impl'](); root.update_idletasks()
            world_partial.append((time.perf_counter()-start)*1000)
            partial_world = capture()
            start=time.perf_counter(); full()
            world_full.append((time.perf_counter()-start)*1000)
            rebuilt_world = capture()
            assert ImageChops.difference(partial_world,rebuilt_world).getbbox() is None
        full(rebuild_tiles=True)
        assert ImageChops.difference(partial_world,capture()).getbbox() is None
        partial_world.save(output/'world_partial.png')
        rebuilt_world.save(output/'world_full.png')
        world = dict(provinces=len(records), zoom=0.5, iterations=6,
            partial_median_ms=statistics.median(world_partial), full_median_ms=statistics.median(world_full),
            pixel_equal=True, independent_full_reference=True, scope='real geometry/background with controlled owner palette, renderer harness')
        # Resource/snapshot coverage on real map at three overview zooms.
        import gc,ctypes
        def resources():
            if sys.platform!='win32':return {}
            from ctypes import wintypes
            class Counters(ctypes.Structure):
                _fields_=[('cb',wintypes.DWORD),('faults',wintypes.DWORD)]+[(name,ctypes.c_size_t) for name in
                    ('peak_ws','ws','peak_paged','paged','peak_nonpaged','nonpaged','pagefile','peak_pagefile')]
            kernel=ctypes.windll.kernel32;kernel.GetCurrentProcess.restype=wintypes.HANDLE
            process=kernel.GetCurrentProcess();info=Counters();info.cb=ctypes.sizeof(info)
            ctypes.windll.psapi.GetProcessMemoryInfo.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
            assert ctypes.windll.psapi.GetProcessMemoryInfo(process,ctypes.byref(info),info.cb)
            ctypes.windll.user32.GetGuiResources.argtypes=[wintypes.HANDLE,wintypes.DWORD]
            return dict(working_set_mb=info.ws/(1024*1024),peak_working_set_mb=info.peak_ws/(1024*1024),
                        gdi_handles=int(ctypes.windll.user32.GetGuiResources(process,0)))
        memory=[]
        for level in (0.25,0.5,1.0):
            env['MAP_ZOOM']=level;full();gc.collect();memory.append(dict(zoom=level,**resources()))
        env['MAP_ZOOM']=0.5;full()
        neighbor=next(record[5][0] for record in records if record[0]==focus and record[5])
        env['pending_movement_orders']=[dict(army_id='world-moving',source=focus,target=neighbor,owner=2,
            amount=1,departure_turn=0,arrival_turn=100)]
        env['turn_number']=20;env['_draw_map_impl']();root.update_idletasks()
        feed=env['PROVINCE_CHANGE_FEED'];feed.calls=0
        snapshot_start=feed.stats['snapshots'];base_ids=tuple(canvas.find_withtag('province_raster'))
        marker_ids=tuple(canvas.find_withtag('moving_army_marker'));before_resources=resources()
        before_full=env['_MAP_RENDER_STATS']['full_redraws']
        for tick in range(21,31):
            env['turn_number']=tick;env['_draw_map_impl']();root.update_idletasks()
            assert tuple(canvas.find_withtag('province_raster'))==base_ids
            assert tuple(canvas.find_withtag('moving_army_marker'))==marker_ids
        assert feed.stats['snapshots']==snapshot_start
        assert env['_MAP_RENDER_STATS']['full_redraws']==before_full
        after_resources=resources()
        assert after_resources.get('gdi_handles',0)-before_resources.get('gdi_handles',0)<=64
        env['armies'][focus]+=1;env['_draw_map_impl']()
        notified_snapshots=feed.stats['snapshots']-snapshot_start
        assert notified_snapshots==1
        movement_partial=capture();full(rebuild_tiles=True)
        assert ImageChops.difference(movement_partial,capture()).getbbox() is None
        movement_partial.save(output/'movement_world.png')
        scan=dict(progress_ticks=10,progress_snapshots=0,one_province_update_snapshots=notified_snapshots,
                  comparison_audit_interval=feed.audit_interval)
        result = dict(resources=memory,movement_resources_before=before_resources,movement_resources_after=after_resources,
            snapshot_checks=scan,world=world, scope='real Tk renderer harness, synthetic two-province map; not full gameplay',
            checks=checks, partial_median_ms=statistics.median(partial_ms),
            full_median_ms=statistics.median(full_ms), iterations=20)
        (output/'gui_results.json').write_text(json.dumps(result,indent=2))
        print(json.dumps(result,indent=2))
    finally:
        root.destroy()
        temporary.cleanup()


if __name__ == '__main__':
    main()
