"""Actual-game clock/queue/day integration, no user saves or manual play."""
import time

def exercise(g,root,bridge,report):
 def wait(predicate,timeout=90):
  deadline=time.perf_counter()+timeout
  while not predicate():
   assert time.perf_counter()<deadline,'Realtime probe timeout'
   root.update();time.sleep(.01)
 g['set_game_speed']('Paused');wait(lambda:not g['TURN_RESOLUTION_ACTIVE'])
 start=g['turn_number'];assert g['SIMULATION_CLOCK'].duration is None
 candidates=[]
 for key,record in g['ARMY_REGISTRY'].records.items():
  if record.owner!=g['PLAYER'] or record.status!='stationed':continue
  for target in g['NEIGHBORS'].get(record.province,()):
   if g['territory_owner'].get(target)==g['PLAYER'] and g['territory_controller'].get(target)==g['PLAYER']:
    candidates.append((key,target))
 assert candidates,'No own connected army for probe'
 key,target=candidates[0];g['ARMY_SELECTION'].ids=[key]
 assert g['request_end_turn']();assert g['TURN_RESOLUTION_ACTIVE']
 assert g['order_selected_army_to'](target);assert g['PLAYER_COMMANDS'].pending
 g['ARMY_SELECTION'].ids=[]
 wait(lambda:not g['TURN_RESOLUTION_ACTIVE']);assert not g['TURN_RESOLUTION_FAILED']
 assert g['turn_number']==start+1
 order=next(o for o in g['pending_movement_orders'] if o['army_id']==key);assert order['target']==target
 assert not g['PLAYER_COMMANDS'].pending
 source=order['source']
 from renderer_next.adapter import game_snapshot
 scene=game_snapshot(g,bridge.geometry_revision,10000)
 flag=next(o for o in scene.overlays if o.id=='flag:'+key)
 assert flag.province==source and flag.point==tuple(g['TERRITORIES'][source][:2])
 # Select/inspect and issue an order without auto-pausing a running clock.
 speed=next(k for k,v in g['GAME_SPEEDS'].items() if v==1000)
 g['set_game_speed'](speed);g['select_army'](key);assert g['_game_speed_name']==speed
 before=g['turn_number'];wait(lambda:g['turn_number']>before and not g['TURN_RESOLUTION_ACTIVE'])
 g['set_game_speed']('Paused');wait(lambda:not g['TURN_RESOLUTION_ACTIVE'])
 paused_day=g['turn_number'];fraction=g['SIMULATION_CLOCK'].fraction
 stop=time.perf_counter()+.15
 while time.perf_counter()<stop:root.update();time.sleep(.01)
 assert g['turn_number']==paused_day and g['SIMULATION_CLOCK'].fraction==fraction
 # Pause during the atomic day completes it once and stops the next day.
 assert g['request_end_turn']();g['set_game_speed']('Paused')
 wait(lambda:not g['TURN_RESOLUTION_ACTIVE']);assert g['turn_number']==paused_day+1
 assert g['SIMULATION_CLOCK'].duration is None and g['SIMULATION_CLOCK'].fraction==0.
 scene=game_snapshot(g,bridge.geometry_revision,10001)
 flag=next(o for o in scene.overlays if o.id=='flag:'+key)
 assert flag.province==source and flag.point==tuple(g['TERRITORIES'][source][:2])
 assert not g['TURN_RESOLUTION_FAILED']
 bridge.publish();wait(lambda:bridge.applied_revision>=bridge.scene.revision)
 report.update(realtime_checked=True,simulation_mutated=True,queued_order_bound_to_army=key,queued_target=target,
               days_resolved=g['turn_number']-start,paused_day_finishes_once=True,inspection_does_not_pause=True,
               queued_commands_drained=True,in_transit_flag_retained_at_origin=True,save_format=g['SAVE_FORMAT_VERSION'])

 # Isolated save/load roundtrip; never touches a user's campaign file.
 import json,tempfile
 from pathlib import Path
 with tempfile.NamedTemporaryFile(suffix='.wcgame',prefix='wc_realtime_v204_',dir=str(Path(g['__file__']).resolve().parent.parent),delete=False) as handle:save_path=Path(handle.name)
 dialogs=g['filedialog'];old_save,old_load=dialogs.asksaveasfilename,dialogs.askopenfilename
 try:
  dialogs.asksaveasfilename=lambda **kw:str(save_path)
  dialogs.askopenfilename=lambda **kw:str(save_path)
  g['SIMULATION_CLOCK'].reset(.375);saved_day=g['turn_number'];g['save_game']()
  payload=json.loads(save_path.read_text(encoding='utf-8'))
  assert payload['format_version']==78 and payload['combat_state']['schema_version']==2
  assert payload['simulation_fraction']==.375
  g['SIMULATION_CLOCK'].reset(.8);g['PLAYER_COMMANDS'].submit('stale_session_order')
  g['load_game']()
  assert g['turn_number']==saved_day and g['SIMULATION_CLOCK'].fraction==.375
  assert g['SIMULATION_CLOCK'].duration is None and not g['PLAYER_COMMANDS'].pending
  report['realtime_save_roundtrip_checked']=True
 finally:
  dialogs.asksaveasfilename,dialogs.askopenfilename=old_save,old_load
  save_path.unlink(missing_ok=True)
