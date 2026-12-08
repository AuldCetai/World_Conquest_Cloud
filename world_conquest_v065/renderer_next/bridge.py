"""Tk-thread live adapter plus bounded pipe workers. No graphics dependencies."""
from collections import deque
from hashlib import sha256
from pathlib import Path
from queue import Queue,Empty,Full
import json,subprocess,threading,time
from .adapter import game_snapshot
from .stream import Encoder

ROOT=Path(__file__).resolve().parents[1]

def dispatch_action(g,event):
    """Revalidate against current game state, then call existing gameplay handlers."""
    if g.get('TURN_RESOLUTION_FAILED',False):return
    if g.get('TURN_RESOLUTION_ACTIVE',False):
        g.get('queue_map_action',lambda event:None)(event);return
    if event.get('action')=='clear':g['clear_army_selection']();g['update_ui'](selection_only=True);return
    if event.get('action')=='stop':g['stop_selected_movement']();return
    if g.get('game_over'):return
    point=event.get('point')
    if not isinstance(point,list) or len(point)!=2:return
    from core.input_bindings import pointer_action
    action=pointer_action(event.get('button',''),event.get('shift',False),event.get('ctrl',False),g.get('get_key_bindings',lambda:None)())
    if action=='inspect':
        ids=[key for key in event.get('armies',()) if key in g['ARMY_REGISTRY'].records and g['army_is_visible'](key)]
        if len(ids)>1:g['open_army_picker'](ids,add=bool(event.get('ctrl')));return
        if ids:
            record=g['ARMY_REGISTRY'].records[ids[0]]
            if record.owner==g['PLAYER']:g['select_army'](ids[0],add=bool(event.get('ctrl')))
            else:g['open_army_details'](ids[0])
            return
    province=g['territory_at_map_point'](*point)
    if province not in g['TERRITORIES'] or not g['province_explored'](province):return
    if action=='diplomacy':g['open_territory_diplomacy'](province)
    elif action=='move':
        if g['ARMY_SELECTION'].ids:g['order_selected_army_to'](province)
    elif action=='inspect':
        g['inspect_map_province'](province)

class GameBridge:
    def __init__(self,g,on_exit):
        self.g=g;self.on_exit=on_exit;self.root=g['root'];self.closed=False;self.ready=False
        self.queue=Queue(maxsize=1);self.actions=deque(maxlen=256);self.action_lock=threading.Lock()
        self.commands=Queue(maxsize=32);self.benchmarks={}
        self.encoder=Encoder();self.revision=0;self.scene=None;self.camera=None;self.capture_ms=0.;self.sent=0;self.applied_revision=0
        self.map_id=g['MAP_FILE'].parent.name
        from .source import MAINTAINED
        if self.map_id not in MAINTAINED:raise ValueError('Unsupported campaign map')
        python=ROOT.parent/'.venv-renderer/Scripts/python.exe'
        if not python.is_file():raise RuntimeError('Run Setup_New_Renderer.bat first')
        polygon=g['MAP_FILE'].with_name('province_polygons.json')
        self.geometry_paths=(g['MAP_FILE'],polygon,g['WORLD_BACKGROUND_FILE'])
        self.asset_revision=tuple((p.stat().st_mtime_ns,p.stat().st_size) for p in self.geometry_paths)
        self.geometry_revision=sha256(polygon.read_bytes()+g['MAP_FILE'].read_bytes()).hexdigest()
        capital=g['country_capital'](g['PLAYER'])[1]
        tag=g.get('COUNTRY_BY_INDEX',{}).get(g['PLAYER'],{}).get('tag','SWED')
        command=[str(python),'-m','renderer_next','--live','--map',self.map_id,'--tag',tag,'--center-province',capital,
                 '--size',f"{max(64,g['canvas'].winfo_width())}x{max(64,g['canvas'].winfo_height())}"]
        command+=['--parent-window',str(g['canvas'].winfo_id())]
        self.log=(ROOT/'world_conquest_renderer.log').open('a',encoding='utf-8')
        self.process=subprocess.Popen(command,cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log,
                                      text=True,encoding='utf-8',bufsize=1,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        threading.Thread(target=self._write,daemon=True,name='map-scene-writer').start()
        threading.Thread(target=self._read,daemon=True,name='map-action-reader').start()
        self.after=self.root.after(40,self.poll)
    def _write(self):
        try:
            while not self.closed:
                try:scene,camera=self.queue.get(timeout=.2)
                except Empty:scene=camera=None
                if scene is not None:
                    if self.encoder.previous is None or scene.revision!=self.encoder.previous.revision:
                        self.process.stdin.write(json.dumps(self.encoder.encode(scene),separators=(',',':'))+'\n');self.sent+=1
                    if camera is not None:self.process.stdin.write(json.dumps(dict(type='camera',**camera))+'\n')
                while not self.commands.empty():self.process.stdin.write(json.dumps(self.commands.get_nowait())+'\n')
                self.process.stdin.flush()
        except (OSError,ValueError):pass
    def command(self,message):self.commands.put_nowait(message)
    def _read(self):
        try:
            for line in self.process.stdout:
                try:message=json.loads(line)
                except ValueError:continue
                with self.action_lock:self.actions.append(message)
        except (OSError,ValueError):pass
    def publish(self):
        if self.closed:return
        if self.g['MAP_FILE'].parent.name!=self.map_id:
            self.close();self.on_exit('Map changed: reopen the map.');return
        if self.asset_revision!=tuple((p.stat().st_mtime_ns,p.stat().st_size) for p in self.geometry_paths):
            self.close();self.on_exit('Map/background data changed: reopen the map. Reopen GL to prepare updated geometry.');return
        started=time.perf_counter();self.revision+=1
        self.g['ensure_military_state']();self.g['ensure_intelligence']()
        if self.g.get('map_mode_var') is not None and self.g['map_mode_var'].get()=='Markets':self.g['ensure_market_state']()
        scene=game_snapshot(self.g,self.geometry_revision,self.revision)
        # Navigation from existing flags/browser/zoom controls is explicit camera state.
        state=(self.g['MAP_ZOOM'],self.g['MAP_PAN_X'],self.g['MAP_PAN_Y'])
        camera=None
        if self.camera is not None and state!=self.camera:
            camera=dict(zoom=state[0],center=[(self.g['canvas'].winfo_width()/2-state[1])/state[0],
                                           (self.g['canvas'].winfo_height()/2-state[2])/state[0]])
        self.camera=state
        if self.scene is not None and scene.appearances==self.scene.appearances and scene.visibility==self.scene.visibility and scene.overlays==self.scene.overlays and scene.options==self.scene.options and scene.bindings==self.scene.bindings and scene.inspected==self.scene.inspected and scene.country_names==self.scene.country_names and scene.label_scale==self.scene.label_scale and scene.geographic_labels==self.scene.geographic_labels:
            scene=self.scene
            if camera is None:return
        self.scene=scene
        self.capture_ms=(time.perf_counter()-started)*1000
        try:self.queue.put_nowait((scene,camera))
        except Full:
            try:old_scene,old_camera=self.queue.get_nowait()
            except Empty:old_camera=None
            self.queue.put_nowait((scene,camera or old_camera))
    def poll(self):
        if self.closed:return
        try:
            if self.process.poll() is not None:
                code=self.process.returncode;self.close();self.on_exit(f'GL window closed (code {code}); management remains available.');return
            with self.action_lock:events=list(self.actions);self.actions.clear()
            for event in events:
                if event.get('type')=='ready':self.ready=True;self.embedded=event.get('embedded',False);self.native_handle=event.get('native_handle')
                elif event.get('type')=='action':dispatch_action(self.g,event)
                elif event.get('type')=='metrics':self.benchmarks[event['request']]=event
                elif event.get('type')=='applied':self.applied_revision=event['revision']
                elif event.get('type')=='camera':
                    zoom=event['zoom'];x,y=event['center'];canvas=self.g['canvas']
                    self.g.update(MAP_ZOOM=zoom,MAP_PAN_X=canvas.winfo_width()/2-x*zoom,MAP_PAN_Y=canvas.winfo_height()/2-y*zoom)
                    self.camera=(self.g['MAP_ZOOM'],self.g['MAP_PAN_X'],self.g['MAP_PAN_Y'])
                    self.g['_update_map_zoom_counter']()
            self.after=self.root.after(40,self.poll)
        except Exception:
            import logging
            logging.exception('Live map callback failed')
            self.close();self.on_exit('GL adapter failed; management remains available.')
    def close(self):
        if self.closed:return
        self.closed=True
        try:self.root.after_cancel(self.after)
        except Exception:pass
        if self.process.poll() is None:self.process.terminate()
        try:self.process.wait(timeout=1)
        except subprocess.TimeoutExpired:pass
        self.log.close()
