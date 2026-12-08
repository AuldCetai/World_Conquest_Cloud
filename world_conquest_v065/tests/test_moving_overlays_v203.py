"""Focused native regression checks for retained moving overlays."""
import sys,unittest
from pathlib import Path
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import moderngl
from renderer_next.overlays import OverlayLayer,_OverlayBatch,size
from renderer_next.contracts import Overlay,Camera
class MovingOverlayTests(unittest.TestCase):
 def setUp(self):
  self.ctx=moderngl.create_standalone_context(require=330);self.frame=self.ctx.simple_framebuffer((300,200),components=4);self.frame.use();self.ctx.viewport=(0,0,300,200);self.layer=OverlayLayer(self.ctx)
  self.static=Overlay('loc','location','P',(30.,30.),layer=10)
  self.army=Overlay('army:A','army','P',(40.,40.),asset='UNKN',army_ids=('A',),layer=40)
  self.flag=replace(self.army,id='flag:A',kind='flag',layer=41)
 def tearDown(self):self.layer.close();self.frame.release();self.ctx.release()
 def test_movement_retains_static_and_atlas(self):
  self.layer.sync((self.static,self.army,self.flag),{});b=self.layer.batches[(10,False)];data=b.buffer.read();uploads=b.buffer_uploads;atlas=self.layer.atlas_uploads
  self.layer.sync((self.static,replace(self.army,point=(50.,50.)),replace(self.flag,point=(50.,50.))),{})
  self.assertEqual((b.buffer.read(),b.buffer_uploads),(data,uploads));self.assertEqual(atlas,self.layer.atlas_uploads)
  before=self.layer.buffer_uploads;self.layer.sync(tuple(self.layer.items.values()),{});self.assertEqual(before,self.layer.buffer_uploads)
 def test_visibility_removal_and_stationary_transition(self):
  self.layer.sync((self.static,self.army,self.flag),{'P':1});self.assertEqual(self.layer.count,0)
  self.layer.sync((self.static,self.army,self.flag),{'P':2});self.assertEqual(self.layer.count,3)
  self.layer.sync((self.static,replace(self.army,text='0,6k')),{});self.assertNotIn((41,True),self.layer.batches);self.assertIn((40,False),self.layer.batches)
  self.layer.sync((),{});self.assertEqual(self.layer.count,0)
 def test_pixels_match_monolithic_with_same_layer_order(self):
  old=_OverlayBatch(self.ctx);scene=(self.static,self.army,self.flag,Overlay('r','route','P',(10.,10.),end=(65.,65.),layer=25))
  try:
   old.sync(scene,{});self.layer.sync(scene,{})
   def pixels(layer,zoom=3.):
    self.frame.clear();layer.draw(Camera(zoom),(300,200));self.ctx.finish();return self.frame.read()
   self.assertEqual(pixels(old),pixels(self.layer))
   self.assertEqual(pixels(old,12.),pixels(self.layer,12.))
  finally:old.close()
 def test_repack_refreshes_static_uvs(self):
  self.layer.sync((self.static,),{});b=self.layer.batches[(10,False)];n=b.buffer_uploads;glyph=self.layer.owner._glyph;once=[True]
  def overflow(o):
   if o.kind=='flag' and once[0]:once[0]=False;raise OverflowError('test repack')
   return glyph(o)
  self.layer.owner._glyph=overflow;self.layer.sync((self.static,self.flag),{})
  self.assertGreater(b.buffer_uploads,n);self.assertEqual(self.layer.rebuilds,1)
 def test_zoom_hit_and_marker_size(self):
  camera=Camera(12.);self.layer.sync((self.army,self.flag),{})
  self.assertEqual(self.layer.hit_armies(camera.project(self.army.point),camera),('A',))
  self.assertGreater(size(Overlay('r','route','P',(0.,0.)),None)[1],2)
if __name__=='__main__':unittest.main()
