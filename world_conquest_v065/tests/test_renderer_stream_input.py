import unittest
from dataclasses import replace
from renderer_next.contracts import Overlay
from renderer_next.stream import Encoder,Decoder
from renderer_next.bridge import dispatch_action,GameBridge
from test_renderer_next import fixture
from test_renderer_visibility import game_fixture

class StreamInputTests(unittest.TestCase):
    def test_geometry_or_map_change_falls_back_before_publishing_old_geometry(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)/'japan_1400';folder.mkdir()
            paths=tuple(folder/name for name in ('map.txt','polygons.json','background.png'))
            for path in paths:path.write_bytes(b'initial')
            calls=[]
            bridge=SimpleNamespace(closed=False,g={'MAP_FILE':paths[0]},map_id='japan_1400',geometry_paths=paths,
                                   asset_revision=tuple((p.stat().st_mtime_ns,p.stat().st_size) for p in paths),
                                   close=lambda:calls.append('close'),on_exit=lambda message:calls.append(message))
            paths[1].write_bytes(b'new polygon revision')
            GameBridge.publish(bridge)
            self.assertEqual(calls[0],'close');self.assertIn('data changed',calls[1])
            calls.clear();bridge.g={'MAP_FILE':Path('world_1401_1350/map.txt')}
            GameBridge.publish(bridge);self.assertEqual(calls[0],'close');self.assertIn('Map changed',calls[1])

    def test_full_and_delta_roundtrip_and_overlay_removal(self):
        geometry,scene=fixture();encoder=Encoder();decoder=Decoder(geometry)
        one=replace(scene,visibility={'A':2,'B':1,'Sea':0},overlays=(Overlay('army','army','A',(5,5)),))
        self.assertEqual(decoder.apply(encoder.encode(one)),one)
        two=replace(one.updated({'B':one.appearances['A']}),visibility={'A':1,'B':2,'Sea':0},overlays=())
        message=encoder.encode(two)
        self.assertEqual(set(message['appearances']),{'B'});self.assertEqual(message['remove'],['army'])
        self.assertEqual(decoder.apply(message),two)
        with self.assertRaises(ValueError):decoder.apply(message)

    def test_mismatched_revision_or_incomplete_full_fails_closed(self):
        geometry,scene=fixture();message=Encoder().encode(scene)
        with self.assertRaises(ValueError):Decoder(geometry).apply(dict(message,geometry_revision='wrong'))
        with self.assertRaises(ValueError):Decoder(geometry).apply(dict(message,appearances={}))
        decoder=Decoder(geometry);decoder.apply(message)
        with self.assertRaises(ValueError):decoder.apply(dict(message,full=False,base_revision=12,revision=13))

    def test_explicit_visibility_reset_and_border_toggle_roundtrip(self):
        geometry,scene=fixture();encoder=Encoder();decoder=Decoder(geometry)
        fog=replace(scene,visibility={'A':2,'B':1,'Sea':0})
        decoder.apply(encoder.encode(fog))
        debug=replace(fog,revision=1,visibility={},options={'borders':False})
        message=encoder.encode(debug)
        self.assertTrue(message['full']);self.assertEqual(decoder.apply(message),debug)

    def test_existing_inspect_move_and_shift_diplomacy_callbacks(self):
        geometry,g,own,hostile=game_fixture();calls=[]
        g['game_over']=False;g['territory_at_map_point']=lambda x,y:'A' if x<10 else 'B'
        g['province_explored']=lambda p:p in g['INTELLIGENCE'].known
        for name in ('inspect_map_province','order_selected_army_to','open_territory_diplomacy'):
            g[name]=lambda p,name=name:calls.append((name,p))
        dispatch_action(g,dict(button='left',point=[5,5]));dispatch_action(g,dict(button='right',point=[15,5]))
        dispatch_action(g,dict(button='right',point=[15,5],shift=True))
        self.assertEqual(calls,[('inspect_map_province','A'),('order_selected_army_to','B'),('open_territory_diplomacy','B')])
        g['province_explored']=lambda p:False
        dispatch_action(g,dict(button='right',point=[15,5]));self.assertEqual(len(calls),3)

    def test_army_selection_detail_visibility_and_ctrl(self):
        geometry,g,own,hostile=game_fixture();calls=[]
        g['game_over']=False;g['territory_at_map_point']=lambda x,y:None
        g['select_army']=lambda key,add:calls.append(('select',key,add))
        g['open_army_details']=lambda key:calls.append(('detail',key))
        g['TERRITORIES']=g['TERRITORIES'];g['province_explored']=lambda p:True
        dispatch_action(g,dict(button='left',point=[5,5],armies=[own.army_id],ctrl=True))
        self.assertEqual(calls,[('select',own.army_id,True)])
        dispatch_action(g,dict(button='left',point=[15,5],armies=[hostile.army_id]))
        self.assertEqual(len(calls),1)
        g['INTELLIGENCE'].visible.add('B')
        dispatch_action(g,dict(button='left',point=[15,5],armies=[hostile.army_id]))
        self.assertEqual(calls[-1],('detail',hostile.army_id))
