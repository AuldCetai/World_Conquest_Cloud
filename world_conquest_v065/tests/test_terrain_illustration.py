"""Native UI-only scaling/cache test; no game renderer performance probe."""
import sys,tkinter as tk,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.terrain_illustration import TerrainIllustration
class Tests(unittest.TestCase):
 def test_width_fit_aspect_and_retention(self):
  root=tk.Tk();root.geometry('280x500')
  try:
   art=TerrainIllustration(root,ROOT/'assets/ui/terrain/desert-none.png','#ded6c9');root.update()
   self.assertEqual(art.photo.width(),art.canvas.winfo_width());self.assertEqual(art.photo.height(),round(art.photo.width()*400/700))
   count=art.uploads
   for _ in range(5):root.update()
   self.assertEqual(art.uploads,count)
   root.geometry('420x500');root.update()
   self.assertEqual(art.photo.width(),420);self.assertEqual(art.photo.height(),240)
   self.assertEqual(art.uploads,count+1)
  finally:root.destroy()
 def test_environment_badges_retained_above_image(self):
  from types import SimpleNamespace
  root=tk.Tk();root.geometry('350x500')
  try:
   art=TerrainIllustration(root,ROOT/'assets/ui/terrain','white',
       tooltip_factory=lambda widget,text:SimpleNamespace(text=text,hide=lambda:None))
   art.set_terrain('Desert','Sparse');root.update()
   roles=('terrain','vegetation','weather','climate')
   self.assertEqual(tuple(art.icon_widgets),roles)
   identities=tuple(str(w) for w in art.icon_widgets.values())
   for index,role in enumerate(roles):
    self.assertEqual(art.canvas.coords(art.icon_items[role]),[6+index*28,6])
    self.assertEqual(art.icon_photos[role].width(),24)
    self.assertGreater(art.canvas.find_all().index(art.icon_items[role]),art.canvas.find_all().index(art.item))
   self.assertTrue(art.icon_widgets['terrain'].tooltip.text().startswith('Terrain: Desert\n\n'))
   self.assertTrue(art.icon_widgets['weather'].tooltip.text().startswith('Weather: TODO\n\n'))
   for _ in range(10):art.set_terrain('Desert','Sparse');root.update()
   art.set_terrain('Plains','Grassland');root.update()
   self.assertIsNone(art.photo)
   self.assertEqual(identities,tuple(str(w) for w in art.icon_widgets.values()))
   self.assertTrue(art.icon_widgets['vegetation'].tooltip.text().startswith('Vegetation: Grassland\n\n'))
   art.set_path(None);self.assertEqual(art.icon_description('terrain'),'Terrain: Unknown')
  finally:root.destroy()
 def test_expanded_flavor_and_no_duplicate_details(self):
  import ast
  art=object.__new__(TerrainIllustration)
  art.environment=('Plains','Grassland')
  art.descriptions={'climate':{'description':'Seasonal winds and rainfall.','values':{}},
                    'terrain':{'description':'Relief.','values':{'Plains':'An open horizon.'}}}
  self.assertEqual(art.icon_description('terrain'),'Terrain: Plains\n\nRelief.\n\nAn open horizon.')
  self.assertIn('Seasonal winds',art.icon_description('climate'))
  art.environment=('Unknown','Unknown');self.assertEqual(art.icon_description('terrain'),'Terrain: Unknown')
  tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8-sig'))
  node=next(n for n in tree.body if getattr(n,'name',None)=='update_location_sidebar')
  strings=[n.value for n in ast.walk(node) if isinstance(n,ast.Constant) and isinstance(n.value,str)]
  self.assertFalse(any('Terrain:' in text or 'Vegetation:' in text for text in strings))
 def test_sidebar_selection_hook(self):
  import ast
  from types import SimpleNamespace
  from unittest.mock import Mock
  tree=ast.parse((ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8-sig'))
  node=next(n for n in tree.body if getattr(n,'name',None)=='update_location_sidebar')
  art=Mock();stop=RuntimeError('past image selection')
  env=dict(inspected_territory='p',TERRITORIES={'p':1},location_details_label=SimpleNamespace(terrain_art=art),
   province_explored=lambda p:True,territory_terrain=lambda p:'Desert',territory_vegetation=lambda p:'Sparse',
   ensure_economy_state=Mock(side_effect=stop),_write_text_widget=Mock())
  exec(compile(ast.Module(body=[node],type_ignores=[]),'sidebar','exec'),env)
  with self.assertRaises(RuntimeError):env['update_location_sidebar']()
  art.set_terrain.assert_called_once_with('Desert','Sparse')
  env['province_explored']=lambda p:False;env['update_location_sidebar']();art.set_path.assert_called_with(None)
  env['inspected_territory']=None;env['update_location_sidebar']();art.set_path.assert_called_with(None)
 def test_combination_switch_missing_and_daily_retention(self):
  from tempfile import TemporaryDirectory
  from unittest.mock import patch
  from PIL import Image
  root=tk.Tk();root.geometry('350x500')
  try:
   with TemporaryDirectory() as folder:
    directory=Path(folder)
    Image.new('RGB',(700,400),'red').save(directory/'desert-none.png')
    Image.new('RGB',(700,400),'green').save(directory/'desert-sparse.png')
    art=TerrainIllustration(root,directory,'white');root.update()
    with patch('core.terrain_illustration.Image.open',wraps=Image.open) as opened:
     art.set_terrain('Desert','None');root.update();self.assertIsNotNone(art.photo)
     first=art.photo;item=art.item;count=art.uploads
     for _ in range(10):art.set_terrain('Desert','None');root.update()
     self.assertIs(art.photo,first);self.assertEqual(art.uploads,count);self.assertEqual(opened.call_count,1)
     art.set_terrain('Desert','Sparse');root.update();self.assertIsNot(art.photo,first)
     height=art.canvas.winfo_height()
     art.set_terrain('Plains','Grassland');root.update()
     self.assertIsNone(art.photo);self.assertEqual(art.canvas.itemcget(item,'image'),'')
     self.assertEqual(art.canvas.winfo_height(),height)
     missing_calls=opened.call_count
     for _ in range(10):art.set_terrain('Plains','Grassland');root.update()
     self.assertEqual(opened.call_count,missing_calls)
     art.set_terrain('Desert','None');root.update();self.assertEqual(opened.call_count,missing_calls)
     self.assertEqual(art.item,item)
     for index in range(12):art.set_terrain('Missing',str(index))
     root.update();self.assertLessEqual(len(art.sources),8)
  finally:root.destroy()
if __name__=='__main__':unittest.main()
