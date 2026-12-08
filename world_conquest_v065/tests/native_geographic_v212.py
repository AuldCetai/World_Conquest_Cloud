"""Exercise province/Area modes through the real embedded game's scene pipe."""
import time
from renderer_next.adapter import game_snapshot
def exercise(env,root,bridge,report):
    combo=env['map_mode_combo'];assert 'Provinces' in combo.cget('values')
    modes={}
    for mode in ('Provinces','Areas','Political'):
        env['map_mode_var'].set(mode);env['on_map_mode_change']()
        scene=game_snapshot(env,bridge.geometry_revision,20000)
        if mode=='Political':assert not scene.geographic_labels
        else:
            assert scene.geographic_labels
            assert all(scene.visibility[p]>0 for _,ids in scene.geographic_labels.values() for p in ids)
            assert not any(o.id.startswith('label:') for o in scene.overlays)
        bridge.publish();revision=bridge.scene.revision;deadline=time.perf_counter()+30
        while bridge.applied_revision<revision:
            assert time.perf_counter()<deadline,'Scene pipe did not apply geographic labels'
            root.update();time.sleep(.01)
        modes[mode]=dict(groups=len(scene.geographic_labels),applied_revision=bridge.applied_revision)
    report['geographic_label_modes']=modes
