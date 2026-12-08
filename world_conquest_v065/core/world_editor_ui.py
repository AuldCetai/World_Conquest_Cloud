"""Multi-select configuration editor. All mutations are undoable and exported."""
import json,os,subprocess,sys,tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
from core.map_editor_document import MapDocument
from core.editor_map_modes import MODES,province_colors,province_good,connection_pairs,good_icon
ROOT=Path(__file__).resolve().parents[1]
LABELS=['ID','Area type','X','Y','Owner tag','Connections (; separated)','Primary good','Terrain','Vegetation','Cores JSON','Controller JSON','Claims JSON','Properties JSON']
class MapEditor:
    def __init__(self,root,path=None):
        self.root=root;root.title('World Conquest — Map Editor');root.geometry('1400x940')
        self.document=None;self.selected=None;self.selection=set();self.scale=1.;self.items={};self.variables=[];self.history=[];self.dirty=False;self.configuration_path=None
        self.cut_points=None;self.cut_province=None
        menu=tk.Menu(root);tags=tk.Menu(menu,tearoff=False);tags.add_command(label='Add new tag...',command=self.add_tag);menu.add_cascade(label='Tags',menu=tags);root.configure(menu=menu);self.tags_menu=tags
        provinces=tk.Menu(menu,tearoff=False);provinces.add_command(label='Divide inspected province automatically',command=self.divide);provinces.add_command(label='Draw division border...',command=self.start_cut);provinces.add_command(label='Finish division (Enter)',command=self.finish_cut);provinces.add_command(label='Cancel division (Escape)',command=self.cancel_cut);menu.add_cascade(label='Provinces',menu=provinces);self.provinces_menu=provinces;provinces.add_command(label='Rename displayed province...',command=self.rename_display)
        root.bind('<Return>',self.finish_cut);root.bind('<Escape>',self.cancel_cut)
        self.maps={m['id']:ROOT/m['map_file'] for m in json.loads((ROOT/'data/content/wc_map_registry.json').read_text())['maps']}
        for configuration in sorted((ROOT/'configurations').glob('*/world_configuration.json')):
            self.maps['Experiment: '+configuration.parent.name]=configuration
        bar=ttk.Frame(root);bar.pack(fill='x');self.campaign=tk.StringVar(value='world_1400')
        ttk.Combobox(bar,textvariable=self.campaign,values=list(self.maps),state='readonly',width=43).pack(side='left')
        for text,fn in [('Load campaign',self.load_campaign),('Open configuration / map',self.open),('Save configuration as',self.export),('Play saved configuration',self.play),('Undo',self.undo)]:ttk.Button(bar,text=text,command=fn).pack(side='left',padx=2)
        modes=ttk.Frame(root);modes.pack(fill='x');ttk.Label(modes,text='Map mode:').pack(side='left')
        self.mode=tk.StringVar(value='Political');self.mode_combo=ttk.Combobox(modes,textvariable=self.mode,values=MODES,state='readonly',width=16)
        self.mode_combo.pack(side='left',padx=5);self.mode_combo.bind('<<ComboboxSelected>>',lambda e:self.refresh_mode())
        self.mode_hint=tk.StringVar();ttk.Label(modes,textvariable=self.mode_hint).pack(side='left')
        ttk.Button(modes,text='Fit height',command=lambda:self.fit_view(True)).pack(side='right')
        ttk.Button(modes,text='Fit map',command=self.fit_view).pack(side='right')
        ttk.Button(modes,text='Zoom in (+)',command=lambda:self.zoom_by(1.2)).pack(side='right')
        ttk.Button(modes,text='Zoom out (-)',command=lambda:self.zoom_by(1/1.2)).pack(side='right')
        self.good_items={};self.icon_provinces={};self.connections=None;self.mode_colors={};self.selection_paths={}
        ttk.Label(root,text='Click: inspect | Ctrl-click: add/remove | Shift-drag: select area | Wheel: zoom | Right-drag: pan. Source campaigns are protected.').pack(anchor='w')
        pane=ttk.Panedwindow(root,orient='horizontal');pane.pack(fill='both',expand=True);left=ttk.Frame(pane,width=390);pane.add(left,weight=0)
        self.search=tk.StringVar();ttk.Entry(left,textvariable=self.search).pack(fill='x');self.search.trace_add('write',lambda *a:self.filter())
        self.list=tk.Listbox(left,height=7,exportselection=False,selectmode='extended');self.list.pack(fill='x');self.list.bind('<<ListboxSelect>>',self.pick_list)
        tabs=ttk.Notebook(left);tabs.pack(fill='both',expand=True)
        form=ttk.Frame(tabs);tabs.add(form,text='Location')
        society=ttk.Frame(tabs);tabs.add(society,text='Culture / Religion')
        memberships=ttk.Frame(tabs);tabs.add(memberships,text='Area / Market')
        self.area_choice=tk.StringVar();self.market_choice=tk.StringVar();self.market_centre=tk.BooleanVar();self.membership_many=tk.BooleanVar();self.market_info=tk.StringVar()
        ttk.Label(memberships,text='Area (within the same Region)').pack(anchor='w',padx=8,pady=(12,2))
        self.area_combo=ttk.Combobox(memberships,textvariable=self.area_choice,state='readonly',width=42);self.area_combo.pack(fill='x',padx=8)
        ttk.Label(memberships,text='Market membership').pack(anchor='w',padx=8,pady=(12,2))
        self.market_combo=ttk.Combobox(memberships,textvariable=self.market_choice,state='readonly',width=42);self.market_combo.pack(fill='x',padx=8)
        ttk.Label(memberships,textvariable=self.market_info,wraplength=350).pack(fill='x',padx=8,pady=8)
        ttk.Checkbutton(memberships,text='Market centre (moves the existing centre)',variable=self.market_centre).pack(anchor='w',padx=8)
        ttk.Checkbutton(memberships,text='Apply memberships to all selected provinces',variable=self.membership_many).pack(anchor='w',padx=8,pady=8)
        ttk.Button(memberships,text='Apply Area / Market',command=self.apply_memberships).pack(fill='x',padx=8,pady=5)
        ttk.Label(memberships,text='Automatic: use the historical catchment. Unassigned: remove market membership. Each Market has one centre; move it by checking a new province. Area changes must preserve adjacency and the5-province maximum.',wraplength=350).pack(fill='x',padx=8,pady=12)
        quick=ttk.LabelFrame(society,text='Set province culture (100%)');quick.pack(fill='x',pady=4)
        self.quick_culture=tk.StringVar();self.quick_culture_combo=ttk.Combobox(quick,textvariable=self.quick_culture)
        self.quick_culture_combo.pack(fill='x',padx=4,pady=3)
        ttk.Button(quick,text='Set culture for selected land provinces',command=self.apply_quick_culture).pack(fill='x',padx=4,pady=3)
        ttk.Label(quick,text='Keeps religion unchanged; Undo restores the previous percentages.',wraplength=350).pack(fill='x',padx=4)
        self.demographic_drafts={};self.demographic_controls={}
        for group,title in (('cultures','Culture percentages'),('religions','Religion percentages')):
            frame=ttk.LabelFrame(society,text=title);frame.pack(fill='both',expand=True,pady=4)
            tree=ttk.Treeview(frame,columns=('name','percent'),show='headings',height=5,selectmode='browse')
            tree.heading('name',text='Name');tree.heading('percent',text='%');tree.column('name',width=240);tree.column('percent',width=65);tree.pack(fill='both',expand=True)
            name=tk.StringVar();percent=tk.StringVar(value='100');total=tk.StringVar()
            combo=ttk.Combobox(frame,textvariable=name,width=33);combo.pack(fill='x')
            row=ttk.Frame(frame);row.pack(fill='x');ttk.Spinbox(row,from_=0,to=100,increment=.1,textvariable=percent,width=8).pack(side='left')
            ttk.Button(row,text='Add / update',command=lambda g=group:self.set_percentage(g)).pack(side='left')
            ttk.Button(row,text='Remove',command=lambda g=group:self.remove_percentage(g)).pack(side='left')
            ttk.Label(frame,textvariable=total).pack(anchor='w')
            self.demographic_controls[group]=(tree,name,percent,total,combo)
            tree.bind('<<TreeviewSelect>>',lambda e,g=group:self.pick_percentage(g))
        ttk.Label(society,text='Each list must total100%. Changes apply to the inspected land province.',wraplength=350).pack(fill='x')
        ttk.Button(society,text='Apply culture / religion percentages',command=self.apply_demographics).pack(fill='x',pady=5)
        for i,label in enumerate(LABELS):
            ttk.Label(form,text=label).grid(row=i*2,column=0,sticky='w');var=tk.StringVar();self.variables.append(var)
            ttk.Entry(form,textvariable=var,width=48,state='readonly' if i==0 else 'normal').grid(row=i*2+1,column=0,sticky='ew')
        for text,fn in [('Apply details to inspected province',self.apply),('Make selected uncolonized (Neutral)',self.uncolonized),('Make selected impassable',self.impassable),('Make selected passable (reconnect manually)',lambda:self.impassable(False)),('Merge selected into inspected ID',self.merge)]:ttk.Button(left,text=text,command=fn).pack(fill='x',pady=1)
        self.canvas=tk.Canvas(pane,bg='#102b3c',highlightthickness=0);pane.add(self.canvas,weight=1)
        for event,fn in [('<Button-1>',self.pick),('<Shift-Button-1>',self.box_start),('<Shift-B1-Motion>',self.box_drag),('<Shift-ButtonRelease-1>',self.box_end),('<MouseWheel>',self.zoom)]:self.canvas.bind(event,fn)
        self.canvas.bind('<Button-3>',lambda e:self.canvas.scan_mark(e.x,e.y));self.canvas.bind('<B3-Motion>',lambda e:self.canvas.scan_dragto(e.x,e.y,gain=1))
        self.status=tk.StringVar();ttk.Label(root,textvariable=self.status).pack(fill='x');root.protocol('WM_DELETE_WINDOW',self.close)
        root.after_idle(lambda:self.load(path) if path else self.load_campaign())
    def discard(self):return not self.dirty or messagebox.askyesno('Unsaved edits','Discard unsaved editor changes?',parent=self.root)
    def close(self):
        if self.discard():self.root.destroy()
    def load_campaign(self):
        if self.discard():self.load(self.maps[self.campaign.get()])
    def open(self):
        if not self.discard():return
        path=filedialog.askopenfilename(parent=self.root,filetypes=[('Configuration or map','*.json *.txt')])
        if path:self.load(path)
    def load(self,path):
        self.cancel_cut()
        try:document=MapDocument(path)
        except Exception as e:messagebox.showerror('Invalid configuration',str(e),parent=self.root);return
        self.document=document;self.selected=None;self.selection=set();self.history=[];self.dirty=False;self.configuration_path=document.configuration_path
        loaded=(document.configuration_path or document.path).resolve()
        for label,candidate in self.maps.items():
            if candidate.resolve()==loaded:self.campaign.set(label);break
        self.filter();self.draw();self.status.set(f'{path} | {len(document.rows)} locations | source protected')
        self.root.after_idle(lambda:self.fit_view() if self.document is document else None)
    def filter(self):
        self.list.delete(0,'end')
        if self.document:
            self.list_ids=[]
            for p in sorted(self.document.rows,key=lambda p:(self.document.display_name(p),p)):
                label=self.document.display_name(p)+' ['+p+']'
                if self.search.get().casefold() in label.casefold():self.list_ids.append(p);self.list.insert('end',label)
    def draw(self,reset=True):
        if not self.document:return
        self.canvas.delete('all');self.geographic_text=[];self.geographic_text_key=None;self.items={};self.good_items={};self.icon_provinces={};self.connections=None;self.selection_paths={};d=self.document
        colors=province_colors(d,self.mode.get())
        self.mode_colors=colors
        if reset:
            self.canvas.update_idletasks()
            self.scale=max(.05,min(12.,max(1,self.canvas.winfo_width()-20)/d.width,max(1,self.canvas.winfo_height()-20)/d.height))
        for water in (True,False):
            for p,row in d.rows.items():
                if (row[1] in ('Sea Zone','Ocean'))!=water:continue
                color=colors[p]
                for ring in d.geometry['polygons'][p]:
                    item=self.canvas.create_polygon(*[v*self.scale for xy in ring for v in xy],fill=color,outline='',tags='location');self.items[item]=p
        from core.geometry_display import land_outline_segments
        territories={p:(float(r[2]),float(r[3]),r[1]) for p,r in d.rows.items()}
        from core.country_borders import joined_land_paths
        from core.editor_boundaries import cached_segments
        self.border_segments=cached_segments(d)
        if self.border_segments is None:
            outlines=d.geometry.get('render_outlines',d.geometry['polygons'])
            self.border_segments={edge:tuple(sorted(members)) for edge,members in land_outline_segments(outlines,territories,include_water=True).items() if (edge[0][0]-edge[1][0])**2+(edge[0][1]-edge[1][1])**2>=.01**2 and (len(members)>1 or any(d.rows[p][1] not in ('Sea Zone','Ocean') for p in members))}
        for path in joined_land_paths(self.border_segments):self.canvas.create_line(*[v*self.scale for xy in path for v in xy],fill='#416172',width=.6)
        self.canvas.configure(scrollregion=self.canvas.bbox('all'));self.refresh_mode()
    def refresh_mode(self):
        if not self.document:return
        mode=self.mode.get();d=self.document;colors=province_colors(d,mode)
        for item,p in self.items.items():
            if self.mode_colors.get(p)!=colors[p]:self.canvas.itemconfigure(item,fill=colors[p])
        self.mode_colors=colors
        if mode=='Connections' and self.connections is None:
            self.connections=[]
            for a,b in connection_pairs(d):
                ra,rb=d.rows[a],d.rows[b];water=any(r[1] in ('Sea Zone','Ocean') for r in (ra,rb))
                self.connections.append(self.canvas.create_line(float(ra[2])*self.scale,float(ra[3])*self.scale,float(rb[2])*self.scale,float(rb[3])*self.scale,fill='#78c9f0' if water else '#ffe08a',width=1.4,dash=(3,3) if water else (),tags='connections'))
        for item in self.connections or ():self.canvas.itemconfigure(item,state='normal' if mode=='Connections' else 'hidden')
        if mode=='Trade':
            for p in d.rows:
                good=province_good(d,p);old=self.good_items.get(p)
                if old and old[0]!=good:
                    for item,_ in old[1]:self.canvas.delete(item);self.icon_provinces.pop(item,None)
                    del self.good_items[p];old=None
                if good and old is None:
                    row=d.rows[p];parts=good_icon(self.canvas,good,float(row[2])*self.scale,float(row[3])*self.scale,tags=('trade_good',))
                    self.good_items[p]=(good,parts)
                    for item,_ in parts:self.icon_provinces[item]=p
        self.position_goods()
        for good,parts in self.good_items.values():
            for item,_ in parts:self.canvas.itemconfigure(item,state='normal' if mode=='Trade' else 'hidden')
        self.refresh_geographic_text()
        self.mode_hint.set({'Terrain':'Plains / Hills / Highlands / Mountains / Desert / Marshland / Savanna', 'Vegetation':'Grassland / Sparse / Shrubland / Forest / Jungle / Wetland / Tundra / None / Farmlands', 'Areas':'Groups of3-5 adjacent provinces within Regions; inspect for area name', 'Markets':'Shared historical market catchments, across national borders', 'Political':'Province owners (country colors)','Religious':'Dominant local religion (working configuration)','Connections':'Gold: land links | Blue dashed: water links','Trade':'Primary commodity colors and pictograms (including precious metals, fibers and minerals)'}.get(mode,''))
        self.highlight()
    def refresh_geographic_text(self):
        mode=self.mode.get();d=self.document
        if mode=='Provinces':groups=[(d.display_name(p),tuple((p,))) for p in d.rows]
        elif mode=='Areas':groups=[(a['name'],tuple(a['provinces'])) for a in d.catalogs.get('areas.json',{}).get('maps',{}).get(d.map_id,{}).get('areas',{}).values()]
        else:groups=[]
        key=tuple(groups)
        if key!=getattr(self,'geographic_text_key',None):
            for item,*_ in getattr(self,'geographic_text',()):self.canvas.delete(item)
            self.geographic_text=[];self.geographic_text_key=key
            for text,ids in groups:
                rows=[d.rows[p] for p in ids];x=sum(float(r[2]) for r in rows)/len(rows);y=sum(float(r[3]) for r in rows)/len(rows)
                # Editor text stays a retained Canvas item, scaled to group extent.
                rings=[ring for p in ids for ring in d.geometry['polygons'][p]]
                width=max(xy[0] for r in rings for xy in r)-min(xy[0] for r in rings for xy in r)
                size=min(6.,width*.9/max(1,len(text)*.6))
                item=self.canvas.create_text(x*self.scale,y*self.scale,text=text,fill='#f0ede0',tags='geographic-name')
                self.geographic_text.append((item,x,y,size))
        self.position_geographic_text()
    def position_geographic_text(self):
        for item,x,y,size in getattr(self,'geographic_text',()):
            pixels=size*self.scale
            self.canvas.coords(item,x*self.scale,y*self.scale)
            self.canvas.itemconfigure(item,font=('Arial',max(5,round(pixels)),'bold'),state='normal' if pixels>=5 else 'hidden')
    def position_goods(self):
        for p,(_,parts) in self.good_items.items():
            row=self.document.rows[p];x,y=float(row[2])*self.scale,float(row[3])*self.scale
            for item,local in parts:self.canvas.coords(item,*[v+(x if i%2==0 else y) for i,v in enumerate(local)])
    def pick(self,e):
        x,y=self.canvas.canvasx(e.x),self.canvas.canvasy(e.y)
        if self.cut_points is not None:
            self.cut_points.append((x/self.scale,y/self.scale));self.canvas.delete('division')
            if len(self.cut_points)>1:self.canvas.create_line(*[v*self.scale for p in self.cut_points for v in p],fill='#ff8a44',width=3,tags='division')
            return 'break'
        hits=self.canvas.find_overlapping(x,y,x,y)
        icons={self.icon_provinces[i] for i in hits if i in self.icon_provinces}
        if icons:
            p=min(icons,key=lambda p:((float(self.document.rows[p][2])*self.scale-x)**2+(float(self.document.rows[p][3])*self.scale-y)**2,p))
        else:p=next((self.items[i] for i in reversed(hits) if i in self.items),None)
        if p:
            if e.state&4:self.selection.symmetric_difference_update({p})
            else:self.selection={p}
            self.select(p)
    def pick_list(self,e):
        self.selection={self.list_ids[i] for i in self.list.curselection()}
        if self.selection:self.select(sorted(self.selection)[0])
        else:self.highlight()
    def select(self,name):
        self.selected=name
        self.refresh_memberships(name)
        for var,value in zip(self.variables,self.document.full_row(name)):var.set(value)
        profile=self.document.demographics(name)
        for group,controls in self.demographic_controls.items():
            self.demographic_drafts[group]=dict(profile.get(group,{}));self.refresh_percentages(group)
            profiles=self.document.catalogs.get('historical_demographics_1400.json',{}).get('maps',{}).get(self.document.map_id,{})
            controls[4].configure(values=sorted({k for p in profiles.values() for k in p.get(group,{})}))
            controls[1].set('');controls[2].set('100')
        area=next((a['name'] for a in self.document.catalogs.get('areas.json',{}).get('maps',{}).get(self.document.map_id,{}).get('areas',{}).values() if name in a['provinces']), 'Unassigned')
        self.status.set(f'{self.document.display_name(name)} [{name}] | Area: {area}')
        self.highlight()
    def refresh_memberships(self,name):
        from core.editor_memberships import area_id,membership,definitions
        d=self.document
        self.area_labels={};self.market_labels={'Automatic':'automatic','Unassigned':'unassigned'}
        if d.rows[name][1] in ('Sea Zone','Ocean') or not d.catalogs.get('areas.json') or not d.catalogs.get('historical_markets.json'):
            self.area_combo.configure(values=());self.market_combo.configure(values=());self.area_choice.set('');self.market_choice.set('');self.market_centre.set(False);self.market_info.set('Select a land province with Area and Market catalogs.');return
        areas=d.catalogs['areas.json']['maps'][d.map_id]['areas'];current=area_id(d,name);region=areas[current]['region']
        self.area_labels={f"{a['name']} [{key}]":key for key,a in areas.items() if a['region']==region}
        self.area_combo.configure(values=tuple(self.area_labels));self.area_choice.set(next(label for label,key in self.area_labels.items() if key==current))
        hubs=definitions(d);self.market_labels.update({f"{h['name']} [{h['id']}]":h['id'] for h in hubs});self.market_combo.configure(values=tuple(self.market_labels))
        override=d.catalogs['historical_markets.json'].get('assignments',{}).get(d.map_id,{})
        value=('unassigned' if override[name] is None else override[name]) if name in override else 'automatic'
        self.market_choice.set(next(label for label,key in self.market_labels.items() if key==value))
        effective=membership(d,name);hub=next((h for h in hubs if h['id']==effective),None)
        self.market_info.set('Effective Market: '+(hub['name']+' | Centre: '+hub['province'] if hub else 'Unassigned'))
        self.market_centre.set(any(h['province']==name for h in hubs))
    def apply_memberships(self):
        if not self.selected:return
        from core.editor_memberships import set_memberships
        selected=set(self.selection) if self.membership_many.get() else {self.selected}
        self.edit(lambda:set_memberships(self.document,selected,self.area_labels.get(self.area_choice.get()),self.market_labels.get(self.market_choice.get(),'automatic'),self.market_centre.get()))
    def refresh_percentages(self,group):
        if group=="cultures":
            self.quick_culture_combo["values"]=sorted({c for p in self.document.catalogs["historical_demographics_1400.json"]["maps"][self.document.map_id].values() for c in p.get("cultures",{})})
            if self.demographic_drafts.get(group):self.quick_culture.set(max(self.demographic_drafts[group],key=self.demographic_drafts[group].get))
        tree,_,_,total,_=self.demographic_controls[group];tree.delete(*tree.get_children())
        for i,(name,value) in enumerate(sorted(self.demographic_drafts[group].items())):tree.insert('','end',iid=str(i),values=(name,f'{value:g}'))
        total.set(f'Total: {sum(self.demographic_drafts[group].values()):g}%')
    def pick_percentage(self,group):
        tree,name,percent,_,_=self.demographic_controls[group]
        if tree.selection():
            key,value=tree.item(tree.selection()[0],'values');name.set(key);percent.set(value)
    def set_percentage(self,group):
        import math
        _,name,percent,_,_=self.demographic_controls[group]
        try:
            key=name.get().strip();value=float(percent.get())
            if not key or not math.isfinite(value) or not 0<value<=100:raise ValueError('Enter a name and a percentage greater than0 and at most100')
            self.demographic_drafts[group][key]=value;self.refresh_percentages(group)
        except ValueError as e:messagebox.showerror('Invalid percentage',str(e),parent=self.root)
    def remove_percentage(self,group):
        _,name,_,_,_=self.demographic_controls[group];self.demographic_drafts[group].pop(name.get().strip(),None);self.refresh_percentages(group)
    def apply_quick_culture(self):
        names=self.selection or ({self.selected} if self.selected else set())
        self.edit(lambda:self.document.set_culture(names,self.quick_culture.get()))
    def apply_demographics(self):
        if self.selected:self.edit(lambda:self.document.set_demographics(self.selected,self.demographic_drafts['cultures'],self.demographic_drafts['religions']))
    def highlight(self):
        self.canvas.delete('selection')
        for name in self.selection:
            if name not in self.selection_paths:
                from core.geometry_display import land_outline_segments
                from core.country_borders import joined_land_paths
                row=self.document.rows[name]
                if self.document.geometry.get('render_borders'):
                    edges={edge:(name,) for edge,members in self.border_segments.items() if name in members}
                else:
                    rings=self.document.geometry.get('render_outlines',self.document.geometry['polygons'])[name]
                    edges=land_outline_segments({name:rings},{name:(float(row[2]),float(row[3]),row[1])},include_water=True)
                self.selection_paths[name]=tuple(joined_land_paths({edge:(name,) for edge in edges}))
            for path in self.selection_paths[name]:self.canvas.create_line(*[v*self.scale for xy in path for v in xy],fill='#ffe15a' if name==self.selected else '#84dcff',width=2,tags='selection')
        self.status.set(f'{len(self.selection)} selected | inspected: {self.selected or "none"} | '+('unsaved edits' if self.dirty else 'source protected'))
    def box_start(self,e):self.box=(self.canvas.canvasx(e.x),self.canvas.canvasy(e.y));return 'break'
    def box_drag(self,e):
        self.canvas.delete('box');self.canvas.create_rectangle(*self.box,self.canvas.canvasx(e.x),self.canvas.canvasy(e.y),outline='#84dcff',tags='box');return 'break'
    def box_end(self,e):
        x,y=self.canvas.canvasx(e.x),self.canvas.canvasy(e.y);x0,y0=self.box
        self.selection={self.items[i] for i in self.canvas.find_overlapping(min(x,x0),min(y,y0),max(x,x0),max(y,y0)) if i in self.items};self.canvas.delete('box')
        if self.selection:self.select(sorted(self.selection)[0])
        else:self.highlight()
        return 'break'
    def zoom(self,e):
        if e.delta:self.zoom_by(1.2 if e.delta>0 else 1/1.2)
    def zoom_by(self,factor):
        if not self.document:return
        if .05<=self.scale*factor<=12:
            self.canvas.scale('all',0,0,factor,factor);self.scale*=factor;self.position_goods();self.position_geographic_text();self.canvas.configure(scrollregion=self.canvas.bbox('all'))
    def fit_view(self,height_only=False):
        if not self.document:return
        scale=max(1,self.canvas.winfo_height()-20)/self.document.height
        if not height_only:scale=min(scale,max(1,self.canvas.winfo_width()-20)/self.document.width)
        scale=max(.05,min(12.,scale))
        self.canvas.scale('all',0,0,scale/self.scale,scale/self.scale);self.scale=scale;self.position_goods();self.position_geographic_text()
        self.canvas.configure(scrollregion=self.canvas.bbox('all'));self.canvas.xview_moveto(0);self.canvas.yview_moveto(0)
    def edit(self,operation):
        if not self.document:return
        state=self.document.snapshot()
        try:operation()
        except Exception as e:messagebox.showerror('Invalid edit',str(e),parent=self.root);return
        self.history.append(state);self.history=self.history[-10:];self.dirty=True;self.configuration_path=None
        self.selection.intersection_update(self.document.rows);self.filter()
        if state[1]!=self.document.geometry:self.draw(False)
        else:
            changed={p for p,row in self.document.rows.items() if row!=state[0].get(p)}
            graph_changed=any(self.document.rows[p][1:4]!=state[0][p][1:4] or self.document.rows[p][5]!=state[0][p][5] for p in changed)
            if graph_changed and self.connections is not None:
                for item in self.connections:self.canvas.delete(item)
                self.connections=None
            self.refresh_mode()
        if self.selected in self.document.rows:self.select(self.selected)
    def apply(self):
        if self.selected:self.edit(lambda:self.document.update(self.selected,[v.get() for v in self.variables]))
    def impassable(self,value=True):
        if self.selection:self.edit(lambda:self.document.set_impassable(self.selection,value))
    def uncolonized(self):
        if self.selection:self.edit(lambda:self.document.set_uncolonized(self.selection))
    def merge(self):
        if len(self.selection)<2:return
        if messagebox.askyesno('Merge provinces',f'Merge {len(self.selection)} provinces into {self.selected}?\nRetain its coordinate, goods, terrain, region and properties. Combine cores/claims. Area-weight demographics. Undo available.',parent=self.root):self.edit(lambda:self.document.merge(self.selection,self.selected))
    def rename_display(self):
        if not self.selected:return
        value=simpledialog.askstring('Province display name','Geographic display name (ID stays unchanged):',initialvalue=self.document.display_name(self.selected),parent=self.root)
        if value is not None:self.edit(lambda:self.document.set_display_name(self.selected,value))
    def divide(self,points=None):
        if not self.selected:return
        from core.province_names import next_id
        name=self.selected;new_id=simpledialog.askstring('Divide province','New province ID (original ID and capital stay):',parent=self.root,initialvalue=next_id(self.document.rows,self.document.map_id))
        if new_id:
            from core.editor_division import divide
            self.edit(lambda:divide(self.document,name,new_id,points))
    def start_cut(self):
        if not self.selected:return
        self.cut_points=[];self.cut_province=self.selected;self.canvas.focus_set()
        self.status.set('Click a border from outside the province, through it, to outside. Enter: divide; Escape: cancel. Right-drag pans.')
    def finish_cut(self,event=None):
        if self.cut_points is None:return
        points=self.cut_points[:];name=self.cut_province;self.cancel_cut();self.selected=name;self.divide(points);return 'break'
    def cancel_cut(self,event=None):
        self.cut_points=None;self.cut_province=None
        if hasattr(self,'canvas'):self.canvas.delete('division')
    def add_tag(self):
        if not self.document:return
        self.cancel_cut()
        window=tk.Toplevel(self.root);window.title('Add new tag');window.transient(self.root)
        fields={}
        defaults={'Tag ID':'','Country name':'','Color (#RRGGBB)':'#8a7454','Capital province':self.selected or '', 'Primary culture':'Unknown'}
        for label,value in defaults.items():
            ttk.Label(window,text=label).pack(anchor='w',padx=10);var=tk.StringVar(value=value);ttk.Entry(window,textvariable=var,width=45).pack(fill='x',padx=10,pady=3);fields[label]=var
        ttk.Label(window,text='Assigns the capital to the new country. Export saves the tag.\nCustom flags use UNKN until an asset is installed.').pack(padx=10,pady=8)
        def apply():
            from core.editor_division import add_tag
            before=self.document.snapshot();self.edit(lambda:add_tag(self.document,*[v.get().strip() for v in fields.values()]))
            if self.document.snapshot()!=before:window.destroy()
        ttk.Button(window,text='Create tag and assign capital',command=apply).pack(pady=10)
    def undo(self):
        if not self.history:return
        state=self.history.pop();profile_only=state[0]==self.document.rows and state[1]==self.document.geometry
        self.document.restore(state);self.dirty=True;self.configuration_path=None
        if profile_only:
            self.refresh_mode()
            if self.selected in self.document.rows:self.select(self.selected)
        else:self.selection=set();self.selected=None;self.filter();self.draw(False)
    def export(self):
        if not self.document:return
        path=filedialog.askdirectory(parent=self.root,title='Choose an empty world configuration directory')
        if not path:return
        try:self.configuration_path=self.document.export_configuration(path);self.dirty=False;self.status.set('Saved '+str(self.configuration_path))
        except Exception as e:messagebox.showerror('Export failed',str(e),parent=self.root)
    def play(self):
        if not self.configuration_path or self.dirty:messagebox.showinfo('Save first','Save a world configuration before playing it.',parent=self.root);return
        env=os.environ.copy();env['WC_WORLD_CONFIGURATION']=str(self.configuration_path)
        subprocess.Popen([sys.executable,str(ROOT/'world_conquest_v065_game.py')],cwd=ROOT,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
