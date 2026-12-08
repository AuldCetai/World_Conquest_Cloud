"""Focused country-name layout, invalidation and transport regressions."""
import unittest
from dataclasses import replace
from concurrent.futures import Future
from shapely.geometry import box,Polygon
from shapely import union_all
from renderer_next.contracts import Province,MapGeometry,Appearance,Snapshot
from renderer_next.country_labels import layout,CountryLayoutCache,advance
from renderer_next.stream import Encoder,Decoder
from math import cos,sin

def province(name,x):return Province(name,'Europe',(((x,0),(x+50,0),(x+50,50),(x,50)),),(x+25,25))
def geometry():return MapGeometry('fixture',(200,200),'g',(province('a',0),province('b',50),province('c',100)))
def snapshot():
 a=Appearance('A','A',(1,0,0,1),(1,0,0,1));b=replace(a,owner='B',controller='B')
 return Snapshot('g',1,{'a':a,'b':a,'c':b},{'a':2,'b':1,'c':0},options={'country_labels':True},country_names={'A':'Austria','B':'Bavaria'})
class ManualExecutor:
 def __init__(self):self.jobs=[]
 def submit(self,fn,*args):
  f=Future();self.jobs.append((f,fn,args));return f
 def finish(self):
  f,fn,args=self.jobs.pop(0);f.set_result(fn(*args))
class LabelsTests(unittest.TestCase):
 def test_omitted_style_does_not_erase_drawn_anchor(self):
  e=ManualExecutor();c=CountryLayoutCache(geometry(),e);s=snapshot();c.sync(s);e.finish();c.poll();anchor=c.labels['A'][0].anchor
  c.sync(replace(s,country_names={'A':'W'*80},label_scale=.75));e.finish();c.poll();self.assertEqual(c.labels['A'],())
  self.assertEqual(c.anchors['A'],(anchor,));c.sync(s);e.finish();c.poll();self.assertEqual(c.labels['A'][0].anchor,anchor)
 def test_discovery_fog_and_capital_changes_keep_drawn_position(self):
  e=ManualExecutor();c=CountryLayoutCache(geometry(),e);s=snapshot();c.sync(s);e.finish();c.poll()
  original=c.labels['A'];builds=c.builds
  from renderer_next.contracts import Overlay
  c.sync(replace(s,revision=2,overlays=(Overlay('capital:A','capital','a',(25,25)),)))
  self.assertEqual(c.labels['A'],original);self.assertEqual(c.builds,builds)
  c.sync(replace(s,revision=3,visibility={'a':1,'b':2,'c':0}))
  self.assertEqual(c.labels['A'],original);self.assertEqual(c.builds,builds)
  # Newly discovered unchanged territory may enlarge the union, never recenter.
  c.sync(replace(s,appearances={**s.appearances,'c':s.appearances['a']},visibility={'a':2,'b':2,'c':1}))
  # This fixture previously observed B, so this IS an observed ownership change.
  self.assertIn('A',c.ownership_dirty)
 def test_unknown_discovery_keeps_position_but_colonisation_reflows(self):
  e=ManualExecutor();c=CountryLayoutCache(geometry(),e);s=snapshot()
  s=replace(s,appearances={**s.appearances,'c':replace(s.appearances['c'],owner='Unknown')})
  c.sync(s);e.finish();c.poll();original=c.labels['A'];builds=c.builds
  revealed=replace(s,appearances={**s.appearances,'c':s.appearances['a']},visibility={'a':2,'b':2,'c':2})
  c.sync(revealed);self.assertEqual(c.labels['A'],original);self.assertEqual(c.builds,builds)
  neutral=replace(revealed,appearances={**revealed.appearances,'c':replace(s.appearances['a'],owner='Neutral')})
  c.sync(neutral);e.finish();c.poll()
  c.sync(revealed);self.assertIn('A',c.ownership_dirty);self.assertEqual(c.builds,builds+2)
 def test_curved_quads_fit_territory_and_holes(self):
  shape=box(0,0,100,65).difference(box(40,5,60,20));ls=layout('A','Austria',shape)
  self.assertTrue(ls);self.assertTrue(any(abs(g[3])>.001 for g in ls[0].glyphs))
  for l in ls:
   for ch,x,y,a in l.glyphs:
    gx,gy=l.anchor[0]+x,l.anchor[1]+y;w=(advance(ch)+.26)*l.font_size/2;h=.76*l.font_size
    q=Polygon([(gx+cos(a)*dx-sin(a)*dy,gy+sin(a)*dx+cos(a)*dy) for dx,dy in ((-w,-h),(w,-h),(w,h),(-w,h))]);self.assertTrue(shape.covers(q))
 def test_disconnected_components_and_small_region_omission(self):
  ls=layout('A','Austria',union_all([box(0,0,90,50),box(150,0,210,50)]));self.assertEqual(len(ls),2)
  self.assertEqual(layout('A','Austria',box(0,0,1,1)),())
 def test_owner_visibility_revisions_and_toggle(self):
  e=ManualExecutor();c=CountryLayoutCache(geometry(),e);s=snapshot();c.sync(s);self.assertEqual(list(c.desired),['A'])
  self.assertEqual(c.desired['A'][0],('a','b'));e.finish();c.poll();self.assertTrue(c.labels['A']);builds=c.builds
  c.sync(replace(s,revision=2,appearances={**s.appearances,'b':replace(s.appearances['b'],controller='B')}));self.assertEqual(c.builds,builds)
  c.sync(replace(s,options={'country_labels':False}));self.assertFalse(c.labels)
  c.sync(s);self.assertTrue(c.labels['A']);self.assertFalse(c.future);self.assertEqual(c.builds,builds)
  # Hidden current ownership never enters observed appearances: unchanged data = no job.
  builds=c.builds;c.sync(replace(s,revision=3));self.assertEqual(c.builds,builds)
  c.sync(replace(s,appearances={**s.appearances,'b':s.appearances['c']}));self.assertNotIn('A',c.labels);self.assertEqual(c.desired['A'][0],('a',))
 def test_stale_job_discarded_and_elimination_immediate(self):
  e=ManualExecutor();c=CountryLayoutCache(geometry(),e);s=snapshot();c.sync(s)
  new=replace(s,appearances={p:replace(a,owner='Neutral') for p,a in s.appearances.items()});c.sync(new);e.finish();c.poll()
  self.assertFalse(c.labels);self.assertEqual(c.discarded,1);self.assertFalse(c.future)
 def test_mode_settings_names_and_stream_roundtrip(self):
  s=replace(snapshot(),label_scale=1.25);enc=Encoder();dec=Decoder(geometry());self.assertEqual(dec.apply(enc.encode(s)),s)
  s=replace(s,revision=2,country_names={'A':'Renamed'},options={'country_labels':False});self.assertEqual(dec.apply(enc.encode(s)),s)
  with self.assertRaises(ValueError):replace(s,label_scale=5.)
  with self.assertRaises(ValueError):replace(s,country_names={'A':''})
 def test_changed_owner_only_rename_size_and_no_duplicate_job(self):
  e=ManualExecutor();c=CountryLayoutCache(geometry(),e);s=replace(snapshot(),visibility={'a':2,'b':2,'c':2});c.sync(s)
  # An unrelated scene edit while A is running must not queue A twice.
  c.sync(replace(s,country_names={**s.country_names,'B':'Bavaria renamed'}));self.assertNotIn('A',c.pending)
  e.finish();c.poll();e.finish();c.poll();self.assertFalse(c.pending);self.assertFalse(c.future)
  builds=c.builds;unions=c.union_builds
  s=replace(s,country_names={**s.country_names,'B':'Bavaria renamed'})
  c.sync(replace(s,country_names={**s.country_names,'A':'New Austria'}));self.assertIn('B',c.labels);self.assertNotIn('A',c.labels);self.assertEqual(c.builds,builds+1)
  e.finish();c.poll();self.assertEqual(c.labels['A'][0].text,'New Austria');self.assertEqual(c.union_builds,unions)
  c.sync(replace(s,label_scale=.75));self.assertFalse(c.labels)
 def test_snapshot_file_reload_preserves_names_settings(self):
  import tempfile
  from pathlib import Path
  from renderer_next.source import save_snapshot,load_snapshot
  s=replace(snapshot(),label_scale=.75)
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'scene.json';save_snapshot(p,geometry(),s);self.assertEqual(load_snapshot(p,geometry()),s)
 def test_impassable_and_unknown_excluded(self):
  g=geometry();g=replace(g,provinces=(replace(g.provinces[0],label_eligible=False),*g.provinces[1:]))
  e=ManualExecutor();c=CountryLayoutCache(g,e);s=snapshot();c.sync(s);self.assertEqual(c.desired['A'][0],('b',))
  e.finish();c.poll();c.sync(replace(s,visibility={p:0 for p in s.appearances}));self.assertFalse(c.labels)
if __name__=='__main__':unittest.main()
