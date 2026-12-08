"""Relationship plaque fill, independent morale/selection and retained sprite cache."""
import sys,unittest
from pathlib import Path
from dataclasses import replace,asdict
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from renderer_next.contracts import Overlay
from renderer_next.adapter import army_background
from renderer_next.overlays import sprite,size,_OverlayBatch
class Tests(unittest.TestCase):
 def test_fills_preserve_flags_morale_and_bounds(self):
  base=Overlay('army:a','army','p',(0,0),text='0,6k',asset='SWED',color=(.2,.8,.2,1.))
  flag=None;dimensions=None
  for friend,hostile,expected in [(True,False,(209,242,209,255)),(False,True,(255,209,209,255)),(False,False,(255,255,255,255))]:
   item=replace(base,background=army_background(friend,hostile));im=sprite(item)
   self.assertEqual(im.getpixel((35,5)),expected)
   pixels=im.crop((0,0,30,42)).tobytes()
   if flag is not None:self.assertEqual(pixels,flag);self.assertEqual(size(item,im),dimensions)
   flag=pixels;dimensions=size(item,im)
   self.assertEqual(im.getpixel((im.width-3,21)),(51,204,51,255))
   self.assertEqual(Overlay(**asdict(item)),item)
 def test_selection_and_moving_plaque(self):
  item=Overlay('a','army','p',(0,0),text='??',asset='SWED',background=army_background(False,True))
  self.assertEqual(sprite(replace(item,moving=True)).tobytes(),sprite(item).tobytes())
  selection=replace(item,kind='selection',asset='stationary',color=(.95,.18,.16,1.))
  self.assertEqual(sprite(selection).getpixel((72,32))[3],0)
 def test_cache_distinguishes_background_without_replaying(self):
  batch=SimpleNamespace(shared=None,rects={},x=1,y=1,row=1,atlas_uploads=0,atlas=SimpleNamespace(write=lambda *a,**kw:None))
  base=Overlay('a','army','p',(0,0),text='??',asset='SWED')
  for f,h in [(True,False),(False,True),(False,False)]:_OverlayBatch._glyph(batch,replace(base,background=army_background(f,h)))
  self.assertEqual(batch.atlas_uploads,3)
  _OverlayBatch._glyph(batch,replace(base,background=army_background(True,False)));self.assertEqual(batch.atlas_uploads,3)
if __name__=='__main__':unittest.main()
