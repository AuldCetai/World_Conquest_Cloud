"""Moddable geographic regions, persistent exploration and transient military sight.
This filters presentation; authoritative armies/combat remain complete.
"""
import re

class RegionCatalog:
 def __init__(self,payload,territories):
  if not isinstance(payload,dict):raise ValueError('Invalid region catalog')
  self.regions=payload.get('regions',{});self.initial=payload.get('initial_visibility',{});self.charts=payload.get('initial_known_water',{});self.assignment={}
  if not isinstance(self.regions,dict) or not isinstance(self.initial,dict):raise ValueError('Invalid region definitions')
  for key,region in self.regions.items():
   if not isinstance(key,str) or not isinstance(region,dict) or not isinstance(region.get('name'),str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',region.get('color','')) or not isinstance(region.get('provinces'),list):raise ValueError('Invalid region metadata')
   for province in region['provinces']:
    if not isinstance(province,str) or province not in territories or province in self.assignment:raise ValueError('Unknown or duplicate regional province: '+str(province))
    self.assignment[province]=key
  for key,visible in self.initial.items():
   if key not in self.regions or not isinstance(visible,list) or any(not isinstance(v,str) or v not in self.regions for v in visible):raise ValueError('Unknown initial visibility region')
  if not isinstance(self.charts,dict):raise ValueError('Invalid initial sea charts')
  for key,provinces in self.charts.items():
   if key not in self.regions or not isinstance(provinces,list) or any(p not in territories or territories[p][2]!='Sea Zone' for p in provinces):raise ValueError('Invalid charted sea location')
  missing={p for p,r in territories.items() if r[2] not in ('Sea Zone', 'Ocean')}-self.assignment.keys()
  if missing:raise ValueError('Land provinces missing region assignments: '+', '.join(sorted(missing)[:5]))
 def starting_provinces(self,capital):
  home=self.assignment.get(capital);regions={home,*self.initial.get(home,[])}
  return {p for p,r in self.assignment.items() if r in regions}|set(self.charts.get(home,()))
 def color(self,province):
  return self.regions.get(self.assignment.get(province),{}).get('color','#596579')
 def name(self,province):return self.regions.get(self.assignment.get(province),{}).get('name','Ocean')

def related(owner,observer,allied,subjects):
 if owner==observer or allied(observer,owner):return True
 def ancestors(n):
  found=set()
  while n in subjects and n not in found:found.add(n);n=subjects[n]
  found.add(n);return found
 return observer in ancestors(owner) or owner in ancestors(observer)

def army_location(record,orders):
 order=orders.get(record.army_id)
 if order:return order.get('target') if order.get('status') in ('engaged','sieging') else order.get('source',record.province)
 return record.province

class Intelligence:
 def __init__(self):
  self.known=set();self.visible=set();self.revision=0;self.initialized=False
  self.seen_owners={};self.seen_controllers={}
 def observe_ownership(self,owners,controllers):
  """Seed chart knowledge once; refresh political knowledge only in current sight."""
  changed=set()
  for p in self.known:
   if p not in owners:continue
   if p in self.visible or p not in self.seen_owners:
    owner=owners[p];controller=controllers.get(p,owner)
    if self.seen_owners.get(p)!=owner or self.seen_controllers.get(p)!=controller:changed.add(p)
    self.seen_owners[p]=owner;self.seen_controllers[p]=controller
  return changed
 def displayed_owner(self,province,owners):return self.seen_owners.get(province,owners.get(province))
 def displayed_controller(self,province,controllers,owners):
  return self.seen_controllers.get(province,controllers.get(province,owners.get(province)))
 def update(self,observer,territories,neighbors,controllers,records,orders,allied,subjects,catalog=None,capital=None,terra_incognita=False):
  before_known=set(self.known);before_visible=set(self.visible)
  oceans={p for p,r in territories.items() if isinstance(r,(tuple,list)) and len(r)>2 and r[2]=='Ocean'}
  friendly=lambda owner:related(owner,observer,allied,subjects)
  by_id={o['army_id']:o for o in orders}
  sources={p for p,c in controllers.items() if p in territories and friendly(c)}
  sources.update(army_location(a,by_id) for a in records.values() if a.status in ('stationed','visiting','moving') and friendly(a.owner) and any(r['men']>0 for r in a.regiments))
  sources.discard(None)
  self.visible=(sources|{n for p in sources for n in neighbors.get(p,())})&territories.keys()
  if not self.initialized:
   initial=catalog.starting_provinces(capital) if terra_incognita and catalog else territories
   self.known.update(set(initial)-oceans)
   self.initialized=True
  self.known.update(self.visible)
  if not terra_incognita:self.known.update(territories.keys()-oceans)
  changed=(before_known^self.known)|(before_visible^self.visible)
  if changed:self.revision+=1
  return changed
 def army_visible(self,record,observer,orders,allied,subjects):
  return related(record.owner,observer,allied,subjects) or army_location(record,orders) in self.visible
 def to_payload(self):return dict(schema=2,known=sorted(self.known),seen_owners=dict(self.seen_owners),seen_controllers=dict(self.seen_controllers))
 @classmethod
 def from_payload(cls,payload,territories,owner_count=None):
  state=cls()
  if payload is None:return state
  if not isinstance(payload,dict) or payload.get('schema') not in (1,2) or not isinstance(payload.get('known'),list) or any(not isinstance(p,str) or p not in territories for p in payload['known']) or len(set(payload['known']))!=len(payload['known']):raise ValueError('Invalid explored provinces')
  state.known=set(payload['known']);state.initialized=True
  if payload['schema']==2:
   for field in ('seen_owners','seen_controllers'):
    values=payload.get(field)
    if not isinstance(values,dict) or any(p not in state.known or type(o) is not int or o<0 or owner_count is not None and o>=owner_count for p,o in values.items()):raise ValueError('Invalid observed ownership')
    setattr(state,field,dict(values))
   if state.seen_owners.keys()!=state.seen_controllers.keys():raise ValueError('Incomplete observed ownership')
  return state

class IntelligenceCanvasLayer:
 def __init__(self,chunked=False):
  self.chunked=chunked
  if chunked:
   from .fog_chunks import FogChunks
   self.chunk_layer=FogChunks()
  self.reset()
 def reset(self):
  if getattr(self,'chunked',False):self.chunk_layer.reset()
  self.entries={};self.context=None;self.bounds=getattr(self,'bounds',{});self.geometry=getattr(self,'geometry',None)
  self.rings=getattr(self,'rings',{});self.ring_bounds=getattr(self,'ring_bounds',{})
  self.photos=getattr(self,'photos',{});self.photo_context=getattr(self,'photo_context',None)
  self.source_masks=getattr(self,'source_masks',{});self.mask_source=getattr(self,'mask_source',None)
 def refresh(self,canvas,geometry,known,visible,zoom,pan,view=None,photo_factory=None,masks=None):
  if self.chunked and photo_factory is not None:
   self.chunk_layer.refresh(canvas,geometry,known,visible,zoom,pan,view,photo_factory,masks)
   self.entries=self.chunk_layer.entries
   return
  if self.geometry is not geometry:
   self.source_masks={};self.mask_source=None
   self.geometry=geometry
   self.rings={p:[r for r in rings if len(r)>=3] for p,rings in geometry.items()}
   self.ring_bounds={p:[(min(x for x,y in r),min(y for x,y in r),max(x for x,y in r),max(y for x,y in r)) for r in rings] for p,rings in self.rings.items()}
   self.bounds={p:(min(b[0] for b in bs),min(b[1] for b in bs),max(b[2] for b in bs),max(b[3] for b in bs)) for p,bs in self.ring_bounds.items() if bs}
  def intersects(b):return not(b[2]<view[0] or b[0]>view[2] or b[3]<view[1] or b[1]>view[3])
  def onscreen(p):
   b=self.bounds.get(p)
   return view is None or b is not None and intersects(b) and any(intersects(rb) for rb in self.ring_bounds[p])
  image_context=(id(geometry),zoom,tuple(view) if view is not None else None)
  if image_context!=self.photo_context:
   self.photos={};self.photo_context=image_context
  if masks is not None and masks is not self.mask_source:
   self.source_masks.update(masks);self.mask_source=masks
  context=(*image_context,tuple(pan),bool(photo_factory));changed=False;desired={p:('unknown' if p not in known else 'fog') for p in geometry if p not in visible and onscreen(p)}
  if context!=self.context:
   changed=True
   for _,ids in self.entries.values():
    for item in ids:canvas.delete(item)
   self.entries={};self.context=context
  for p in self.entries.keys()-desired.keys():
   changed=True
   for item in self.entries[p][1]:canvas.delete(item)
  self.entries={p:v for p,v in self.entries.items() if p in desired}
  for p,kind in desired.items():
   if p in self.entries and self.entries[p][0]==kind:continue
   changed=True
   if p in self.entries:
    for item in self.entries[p][1]:canvas.delete(item)
   ids=[]
   tag='terra_incognita' if kind=='unknown' else 'fog_of_war'
   if photo_factory is not None:
    cached=self.photos.get((p,kind))
    if cached is None:
     from PIL import Image,ImageDraw,ImageOps,ImageFilter
     from math import floor,ceil
     if p not in self.source_masks:
      b=self.bounds[p];bounds=(floor(b[0]),floor(b[1]),ceil(b[2])+2,ceil(b[3])+2)
      mask=Image.new('1',(bounds[2]-bounds[0],bounds[3]-bounds[1]),0);draw=ImageDraw.Draw(mask)
      for ring in self.rings[p]:draw.polygon([(x-bounds[0],y-bounds[1]) for x,y in ring],fill=1)
      self.source_masks[p]=(mask,bounds)
     mask,bounds=self.source_masks[p];left,top,right,bottom=bounds
     if view is not None:
      left=max(left,floor(view[0]));top=max(top,floor(view[1]));right=min(right,ceil(view[2]));bottom=min(bottom,ceil(view[3]))
     if right<=left or bottom<=top:
      self.entries[p]=(kind,[]);continue
     from core.geometry_display import polygon_alpha
     alpha=polygon_alpha(self.rings[p],(left,top,right,bottom),zoom)
     origin=(round(left*zoom),round(top*zoom));size=(max(1,round(right*zoom)-origin[0]),max(1,round(bottom*zoom)-origin[1]))
     if alpha.size!=size:alpha=alpha.resize(size,Image.Resampling.NEAREST)
     if kind=='fog':alpha=alpha.point(lambda value:value*128//255)
     else:
      # Cover raster/vector edge rounding without modifying cached geometry masks.
      alpha=ImageOps.expand(alpha,border=1,fill=0).filter(ImageFilter.MaxFilter(3))
      origin=(origin[0]-1,origin[1]-1);size=alpha.size
     bitmap=Image.new('RGBA',size,'#080f18' if kind=='unknown' else '#39434a');bitmap.putalpha(alpha)
     cached=(photo_factory(bitmap),origin);self.photos[p,kind]=cached
    photo,origin=cached
    ids.append(canvas.create_image(origin[0]+pan[0],origin[1]+pan[1],image=photo,anchor='nw',tags=(tag,)))
   else:
    for ring,bounds in zip(self.rings[p],self.ring_bounds[p]):
     if view is not None and not intersects(bounds):continue
     coords=[v*zoom+pan[axis] for point in ring for axis,v in enumerate(point)]
     if len(coords)>=6:ids.append(canvas.create_polygon(*coords,fill='#080f18' if kind=='unknown' else '#39434a',outline='',stipple='' if kind=='unknown' else 'gray50',tags=(tag,)))
   self.entries[p]=(kind,ids)
  # Match full redraw ordering when adjacent masks overlap at pixel boundaries.
  for p in sorted(self.entries) if changed else ():
   for item in self.entries[p][1]:canvas.tag_raise(item)
