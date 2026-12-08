"""Retained, width-fitted terrain/vegetation art with bounded decoded assets."""
from collections import OrderedDict
import json
from pathlib import Path
import tkinter as tk
from PIL import Image,ImageTk
from core.image_uploads import upload_factory

class TerrainIllustration:
    def __init__(self,parent,path,background,tooltip_factory=None):
        path=Path(path)
        self.directory=path if path.is_dir() else path.parent
        self.sources=OrderedDict();self.source=None;self.key=None
        self.canvas=tk.Canvas(parent,width=1,height=1,bg=background,highlightthickness=0,bd=0)
        self.canvas.pack(fill='x',pady=(0,6))
        self.item=self.canvas.create_image(0,0,anchor='nw');self.photo=None;self.width=0;self.pending=None;self.uploads=0
        self.environment=('Unknown','Unknown')
        with (Path(__file__).resolve().parents[1]/'data/content/location_icon_tooltips.json').open(encoding='utf-8') as content:
            self.descriptions=json.load(content)
        self.icon_widgets={};self.icon_photos={};self.icon_items={}
        icons=Path(__file__).resolve().parents[1]/'assets/ui/location_icons'
        for index,role in enumerate(('terrain','vegetation','weather','climate')):
            with Image.open(icons/f'{role}.png') as asset:
                image=asset.convert('RGBA').resize((24,24),Image.Resampling.LANCZOS)
            photo=upload_factory('location_environment_icon',ImageTk.PhotoImage)(image,master=self.canvas)
            label=tk.Label(self.canvas,image=photo,bg=background,bd=0,highlightthickness=0)
            self.icon_photos[role]=photo;self.icon_widgets[role]=label
            self.icon_items[role]=self.canvas.create_window(6+index*28,6,window=label,anchor='nw')
            if tooltip_factory:label.tooltip=tooltip_factory(label,lambda role=role:self.icon_description(role))
        self.canvas.bind('<Configure>',self.resize)
        self.canvas.bind('<Destroy>',self.destroy)
        if path.suffix:self.set_path(path)
    def icon_description(self,role):
        value=self.environment[0] if role=='terrain' else self.environment[1] if role=='vegetation' else 'TODO'
        heading=f'{role.title()}: {value}'
        # Unknown locations must not inherit flavor from the previously inspected province.
        if value=='Unknown':return heading
        entry=self.descriptions.get(role,{})
        paragraphs=[entry.get('description',''),entry.get('values',{}).get(value,'')]
        return '\n\n'.join([heading]+[text for text in paragraphs if text])
    def set_terrain(self,terrain,vegetation):
        self.environment=(str(terrain),str(vegetation))
        # Data names use title case; asset names use lowercase, e.g. desert-sparse.png.
        parts=[str(value).strip().lower() for value in (terrain,vegetation)]
        if any('/' in value or '\\' in value or value in ('.','..') for value in parts):
            self.set_path(None)
        else:self.set_path(self.directory/('-'.join(parts)+'.png'))
    def set_path(self,path):
        if path is None:self.environment=('Unknown','Unknown')
        key=str(path) if path is not None else ''
        if self.key==key:return
        self.key=key
        if key not in self.sources:
            source=None
            if path is not None:
                try:
                    with Image.open(path) as image:source=image.convert('RGB')
                except FileNotFoundError:pass
            self.sources[key]=source
            if len(self.sources)>8:self.sources.popitem(last=False)
        else:self.sources.move_to_end(key)
        self.source=self.sources[key]
        width=max(1,self.canvas.winfo_width());self.width=0
        if self.pending is not None:self.canvas.after_cancel(self.pending)
        self.pending=self.canvas.after_idle(lambda:self.render(width))
    def resize(self,event):
        width=max(1,event.width)
        if width==self.width:return
        if self.pending is not None:self.canvas.after_cancel(self.pending)
        self.pending=self.canvas.after_idle(lambda:self.render(width))
    def render(self,width):
        self.pending=None
        if width==self.width or not self.canvas.winfo_exists():return
        self.width=width
        height=max(1,round(width*(self.source.height/self.source.width if self.source else 400/700)))
        if self.source is None:
            self.canvas.itemconfigure(self.item,image='');self.photo=None
        else:
            image=self.source.resize((width,height),Image.Resampling.LANCZOS)
            self.photo=upload_factory('location_terrain',ImageTk.PhotoImage)(image,master=self.canvas)
            self.uploads+=1;self.canvas.itemconfigure(self.item,image=self.photo)
        if int(self.canvas.cget('height'))!=height:self.canvas.configure(height=height)
    def destroy(self,event):
        if self.pending is not None:
            self.canvas.after_cancel(self.pending);self.pending=None
        for label in self.icon_widgets.values():
            tooltip=getattr(label,'tooltip',None)
            if tooltip:tooltip.hide()
        self.photo=None;self.sources.clear();self.icon_photos.clear()
