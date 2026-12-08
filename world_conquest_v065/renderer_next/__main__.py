"""Standalone or live experimental renderer; simulation stays in the game."""
import argparse,json,time
from dataclasses import replace
from pathlib import Path
from .contracts import Camera,InputEvent,SCALES
from .source import ROOT,MAINTAINED,load_map,load_snapshot,save_snapshot,capital_province,initial_observation
from .geometry import prepare
from .background import Background
from .diagnostics import memory,describe
from core.input_bindings import key_action,pointer_action
from .pointer_input import modifiers as pointer_modifiers,release_modifiers

def main():
    parser=argparse.ArgumentParser(description='Experimental map renderer: scenario sight or live game scene.')
    parser.add_argument('--map',choices=MAINTAINED,default=MAINTAINED[0])
    parser.add_argument('--backend',choices=('gl','cpu'),default='gl')
    parser.add_argument('--snapshot',type=Path);parser.add_argument('--export-snapshot',type=Path)
    parser.add_argument('--prepare-only',type=Path,metavar='REPORT_JSON')
    parser.add_argument('--render-cpu',type=Path,metavar='IMAGE_PNG')
    parser.add_argument('--render-gl',type=Path,metavar='IMAGE_PNG',help='Single offscreen frame; no desktop window')
    parser.add_argument('--benchmark',type=Path,metavar='REPORT_JSON')
    parser.add_argument('--samples',type=int,default=20)
    parser.add_argument('--size',default='1280x800');parser.add_argument('--center-province')
    parser.add_argument('--tag',help='Initial capital tag (defaults to SWED / JASH)')
    parser.add_argument('--all-revealed',action='store_true',help='Offline display-only debug; never enables live cheats')
    parser.add_argument('--live',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--parent-window',type=int,help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.samples<2:parser.error('--samples must be at least2')
    width,height=map(int,args.size.lower().split('x'))
    if not 64<=width<=4096 or not 64<=height<=4096:parser.error('Viewport range:64..4096')
    started=time.perf_counter();geometry,snapshot,background_path=load_map(args.map)
    load_ms=(time.perf_counter()-started)*1000
    if args.snapshot:snapshot=load_snapshot(args.snapshot,geometry)
    started=time.perf_counter();prepared=prepare(geometry);prepare_ms=(time.perf_counter()-started)*1000
    background=Background(background_path,geometry.size)
    tag=args.tag or ('JASH' if args.map=='japan_1400' else 'AZTE' if args.map=='north_america' else 'SWED')
    capital=args.center_province or capital_province(args.map,tag)
    province=next((p for p in geometry.provinces if p.id==capital),None)
    if province is None:parser.error('Center province absent from this map: '+capital)
    center=province.center
    if args.live:
        if args.backend!='gl':parser.error('Live experimental viewer requires the GL backend')
        snapshot=replace(snapshot,visibility={p.id:0 for p in geometry.provinces},overlays=())
    elif not args.snapshot and not args.all_revealed:snapshot=initial_observation(geometry,snapshot,tag)
    if args.export_snapshot:save_snapshot(args.export_snapshot,geometry,snapshot)
    camera=Camera().centered(center,(width,height));home=center
    report=dict(release='v230',map=args.map,geometry_revision=geometry.revision,
                backend=args.backend,viewport=[width,height],initial_tag=tag,initial_capital=capital,load_ms=load_ms,prepare_ms=prepare_ms,
                geometry=dict(prepared.stats),memory_after_prepare=memory(),
                scope='Baseline retained GPU renderer; CPU backend is a diagnostic reference. All maintained maps; natural-feature artwork.',
                baseline_release='v230',speedup_vs_legacy=None)
    if args.prepare_only:
        args.prepare_only.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2));return
    if args.render_cpu:
        from .cpu_backend import CPUReference
        renderer=CPUReference(prepared,snapshot,background)
        renderer.image(camera,(width,height)).save(args.render_cpu);print(args.render_cpu);return
    if args.render_gl:
        import moderngl
        from PIL import Image
        from .gl_backend import GLRenderer
        ctx=moderngl.create_standalone_context(require=330)
        target=ctx.simple_framebuffer((width,height),components=4)
        started=time.perf_counter()
        renderer=GLRenderer(ctx,prepared,snapshot,background,target=target)
        report['renderer_setup_ms']=(time.perf_counter()-started)*1000
        try:
            started=time.perf_counter();renderer.draw(camera,(width,height));ctx.finish()
            report['single_offscreen_frame_ms']=(time.perf_counter()-started)*1000
            Image.frombytes('RGB',(width,height),target.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(args.render_gl)
            report['device']=ctx.info.get('GL_RENDERER')
            report['desktop_gui_tested']=False
            args.render_gl.with_suffix('.json').write_text(json.dumps(report,indent=2))
            print(args.render_gl)
        finally:renderer.close();target.release();ctx.release()
        return
    import pyglet,moderngl
    from .gl_backend import GLRenderer
    from .cpu_backend import CPUPresented
    try:config=pyglet.gl.Config(major_version=3,minor_version=3,double_buffer=True,sample_buffers=0,samples=0)
    except Exception:raise RuntimeError('OpenGL3.3 configuration is unavailable')
    try:window=pyglet.window.Window(width,height,config=config,resizable=True,vsync=False,visible=not bool(args.parent_window))
    except pyglet.window.NoSuchConfigException:
        window=pyglet.window.Window(width,height,config=pyglet.gl.Config(major_version=3,minor_version=3,double_buffer=True),resizable=True,vsync=False,visible=not bool(args.parent_window))
    host=None
    if args.parent_window:
        from .native_host import NativeHost
        host=NativeHost(window,args.parent_window)
    ctx=moderngl.create_context(require=330)
    started=time.perf_counter()
    renderer=(GLRenderer if args.backend=='gl' else CPUPresented)(ctx,prepared,snapshot,background)
    if args.live:
        from .live import LiveInput,emit
        live=LiveInput(geometry)
    else:live=None
    closed=False
    def cleanup():
        nonlocal closed
        if not closed:
            window.switch_to();renderer.close();closed=True
    def close_window():
        cleanup();window.close()
    @window.event
    def on_close():
        # Release GPU resources while the window's context is still alive.
        cleanup()
    report['renderer_setup_ms']=(time.perf_counter()-started)*1000
    report['device']={k:ctx.info.get(k) for k in ('GL_VENDOR','GL_RENDERER','GL_VERSION','GL_MAX_TEXTURE_SIZE')}
    ready=False;applied=-1
    def frame():
        nonlocal ready,applied
        renderer.draw(camera,window.get_framebuffer_size())
        if live and applied!=snapshot.revision:
            emit(dict(type='applied',revision=snapshot.revision));applied=snapshot.revision
        if live and not ready and snapshot.revision>0:
            emit(dict(type='ready',geometry_revision=geometry.revision,embedded=bool(host),native_handle=int(window._hwnd) if host else None));ready=True
    def caption(message=''):
        window.set_caption(f'World Conquest v230 | {args.backend} | {camera.zoom:g}x | {"LIVE" if live else "Scenario preview"} | {message}')
    def camera_changed():
        if live:emit(dict(type='camera',zoom=camera.zoom,center=camera.unproject(tuple(v/2 for v in window.get_framebuffer_size()))))
    @window.event
    def on_draw():frame()
    @window.event
    def on_mouse_drag(x,y,dx,dy,buttons,modifiers):
        nonlocal camera
        if press and pointer_action('right' if press[2]==pyglet.window.mouse.RIGHT else 'left',*press[3],snapshot.bindings)=='diplomacy':return
        if buttons & (pyglet.window.mouse.RIGHT|pyglet.window.mouse.MIDDLE):
            sx,sy=window.get_framebuffer_size();camera=camera.moved(dx*sx/window.width,-dy*sy/window.height)
            window.invalid=True
    @window.event
    def on_mouse_scroll(x,y,scroll_x,scroll_y):
        nonlocal camera
        i=SCALES.index(camera.zoom);i=max(0,min(len(SCALES)-1,i+(1 if scroll_y>0 else -1)))
        w,h=window.get_framebuffer_size();camera=camera.zoomed(SCALES[i],(x*w/window.width,(window.height-y)*h/window.height))
        caption();window.invalid=True
        camera_changed()
    press=None
    @window.event
    def on_mouse_press(x,y,button,modifiers):
        nonlocal press
        press=(x,y,button,pointer_modifiers(modifiers,pyglet.window.key.MOD_SHIFT,pyglet.window.key.MOD_CTRL))
    @window.event
    def on_mouse_motion(x,y,dx,dy):
        if not hasattr(renderer,'hovered'):return
        w,h=window.get_framebuffer_size()
        world=camera.unproject((x*w/window.width,(window.height-y)*h/window.height))
        known={p for p in snapshot.appearances if snapshot.visibility.get(p,2)>0}
        province=prepared.pick(world,known)
        if province!=renderer.hovered:renderer.hovered=province;window.invalid=True
    @window.event
    def on_mouse_leave(x,y):
        if hasattr(renderer,'hovered'):renderer.hovered=None;window.invalid=True
    @window.event
    def on_mouse_release(x,y,button,modifiers):
        nonlocal snapshot,press
        origin=press;press=None
        if origin is None:return
        if abs(x-origin[0])>5 or abs(y-origin[1])>5 or button==pyglet.window.mouse.MIDDLE:
            camera_changed();return
        if button not in (pyglet.window.mouse.LEFT,pyglet.window.mouse.RIGHT):return
        shift,ctrl=release_modifiers(origin[3],pointer_modifiers(modifiers,pyglet.window.key.MOD_SHIFT,pyglet.window.key.MOD_CTRL))
        w,h=window.get_framebuffer_size();screen=(x*w/window.width,(window.height-y)*h/window.height)
        world=camera.unproject(screen);known={p for p in snapshot.appearances if snapshot.visibility.get(p,2)>0}
        province=prepared.pick(world,known)
        armies=renderer.overlay_layer.hit_armies(screen,camera) if getattr(renderer,'overlay_layer',None) else ()
        if live:emit(dict(type='action',button='left' if button==pyglet.window.mouse.LEFT else 'right',point=world,
                          armies=armies,shift=shift,ctrl=ctrl,revision=snapshot.revision))
        else:
            caption(province or 'Terra Incognita')
            snapshot=replace(snapshot,inspected=province);renderer.set_snapshot(snapshot);window.invalid=True
    @window.event
    def on_key_press(symbol,modifiers):
        nonlocal camera
        action=key_action(pyglet.window.key.symbol_string(symbol).lower(),snapshot.bindings)
        if action=='reset':
            camera=Camera().centered(home,window.get_framebuffer_size());camera_changed();caption()
        if action=='snapshot':
            save_snapshot(ROOT/'renderer_preview_snapshot.json',geometry,snapshot);caption('snapshot saved')
        if action=='stop' and live:emit(dict(type='action',action='stop'))
        if action=='clear':
            if live:emit(dict(type='action',action='clear'))
            else:close_window()
        window.invalid=True
    @window.event
    def on_resize(w,h):
        window.invalid=True
    caption()
    if args.benchmark:
        try:
            window.switch_to();window.dispatch_events();measurements=[]
            def measure(label):
                started=time.perf_counter();frame();ctx.finish();window.flip()
                measurements.append(dict(action=label,ms=(time.perf_counter()-started)*1000))
            measure('first_frame')
            base=Camera().centered(home,window.get_framebuffer_size())
            for _ in range(args.samples):
                camera=base.moved(64,24);measure('pan_out')
                camera=base;measure('pan_back')
            for zoom in SCALES:
                camera=base.zoomed(zoom,(width/2,height/2));measure(f'first_request_{zoom:g}')
            for _ in range(args.samples):
                camera=base.zoomed(3.75,(width/2,height/2));measure('warm3.75')
                camera=base;measure('warm3')
            report['frames']=measurements
            report['summary']={label:describe([r['ms'] for r in measurements if r['action']==label]) for label in dict.fromkeys(r['action'] for r in measurements)}
            report['memory_final']=memory();report['background_decoded_bytes']=background.decoded_bytes
            report['background_tile_reads']=background.reads
            report['gpu_background_bytes']=getattr(renderer,'texture_bytes',None)
            report['appearance_uploads']=getattr(renderer,'palette_uploads',None)
            args.benchmark.write_text(json.dumps(report,indent=2));print(args.benchmark)
        finally:cleanup();window.close()
    else:
        # Event-driven: do not continuously redraw an unchanged scene.
        last_present=0.
        def redraw(dt):
            nonlocal snapshot,camera,last_present
            if closed:return
            if host and not host.sync():close_window();return
            if getattr(renderer,"poll_labels",lambda:False)():window.invalid=True
            if live:
                scene,commands=live.take()
                if scene is not None:
                    window.switch_to()
                    snapshot=scene;renderer.set_snapshot(snapshot);window.invalid=True
                for command in commands:
                    if command.get('type')=='camera':
                        camera=Camera(command['zoom']).centered(command['center'],window.get_framebuffer_size());window.invalid=True;caption()
                    elif command.get('type')=='benchmark':
                        base=camera;values=[];zooms=[]
                        try:
                            for index in range(command.get('samples',10)):
                                for label,view in (('pan_out',base.moved(64,24)),('pan_back',base)):
                                    started=time.perf_counter();renderer.draw(view,window.get_framebuffer_size());ctx.finish();drawn=time.perf_counter();window.flip();swapped=time.perf_counter()
                                    try:
                                        import ctypes
                                        ctypes.windll.dwmapi.DwmFlush()
                                    except (AttributeError,OSError):pass
                                    values.append(dict(action=label,ms=(time.perf_counter()-started)*1000,draw_ms=(drawn-started)*1000,swap_ms=(swapped-drawn)*1000,present_wait_ms=(time.perf_counter()-swapped)*1000))
                            if command.get('zooms'):
                                for cycle in range(3):
                                    for zoom in SCALES:
                                        view=base.zoomed(zoom,tuple(v/2 for v in window.get_framebuffer_size()))
                                        started=time.perf_counter();renderer.draw(view,window.get_framebuffer_size());ctx.finish();window.flip()
                                        try:
                                            import ctypes
                                            ctypes.windll.dwmapi.DwmFlush()
                                        except (AttributeError,OSError):pass
                                        zooms.append(dict(cycle=cycle,zoom=zoom,ms=(time.perf_counter()-started)*1000))
                            # Sample the production submission path separately: the old
                            # comparison above deliberately serializes GPU completion.
                            pipelined=[]
                            if host:
                                for index in range(6):
                                    started=time.perf_counter();renderer.draw(base.moved(64,24) if index%2==0 else base,window.get_framebuffer_size());issued=time.perf_counter();window.flip()
                                    try:
                                        import ctypes
                                        ctypes.windll.dwmapi.DwmFlush()
                                    except (AttributeError,OSError):pass
                                    pipelined.append(dict(ms=(time.perf_counter()-started)*1000,submission_ms=(issued-started)*1000))
                            # Exercise actual registered mouse/keyboard handlers, then reset.
                            on_mouse_scroll(200,200,0,1);on_mouse_drag(210,210,10,10,pyglet.window.mouse.RIGHT,0)
                            assert camera.zoom==SCALES[min(len(SCALES)-1,SCALES.index(base.zoom)+1)]
                            on_key_press(pyglet.window.key.R,0)
                            assert camera.zoom==3.
                            renderer.draw(base,window.get_framebuffer_size());ctx.finish()
                            from PIL import Image
                            frame_size=window.get_framebuffer_size()
                            Image.frombytes('RGB',frame_size,ctx.screen.read(viewport=(0,0,*frame_size),components=3,alignment=1)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(ROOT/f'validation_current/live_gl_v177_{args.map}.png')
                            emit(dict(type='metrics',request=command['request'],frames=values,zooms=zooms,
                                      summary={label:describe([v['ms'] for v in values if v['action']==label]) for label in ('pan_out','pan_back')},
                                      production_submission_frames=pipelined,
                                      viewport=window.get_framebuffer_size(),memory=memory(),scene_revision=snapshot.revision,
                                      visible=sum(v==2 for v in snapshot.visibility.values()),overlays=len(snapshot.overlays),
                                      device=ctx.info.get('GL_RENDERER'),overlay_uploads=renderer.overlay_layer.buffer_uploads,
                                      palette_uploads=renderer.palette_uploads,input_handlers_passed=True))
                        finally:camera=base;window.invalid=True
                    elif command.get('type')=='close':
                        close_window();return
                    elif command.get('type')=='export_snapshot':save_snapshot(ROOT/'renderer_preview_snapshot.json',geometry,snapshot)
                if live.closed:
                    if live.error:raise RuntimeError(live.error)
                    close_window();return
            if window.invalid and time.perf_counter()-last_present>=1/renderer.profile['target_fps']:
                window.switch_to();window.dispatch_event('on_draw');window.flip();window.invalid=False;last_present=time.perf_counter()
        pyglet.clock.schedule_interval(redraw,1/60)
        try:pyglet.app.run(interval=None)
        finally:cleanup()

if __name__=='__main__':main()
