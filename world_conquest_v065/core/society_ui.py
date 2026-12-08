"""Nation society/culture statistics and common native/foreign estate controls."""
from pathlib import Path
from core.culture_policy import development_shares,effective_loyalty,active_foreign
from core.nation_systems import RULES
from core.pie_chart import draw_pie,PALETTE

class SocietyUI:
    def __init__(self,env):self.e=env;self.signature=None;self.estate_signature=None;self.privilege_images={}

    def build(self,parent):
        self.signature=None
        e=self.e;tk=e['tk'];ttk=e['ttk'];bg=e['BG']
        self.parent=parent
        self.summary=tk.Label(parent,bg=bg,fg=e['TEXT'],justify='left',anchor='w');self.summary.pack(fill='x',padx=10,pady=8)
        self.notebook=ttk.Notebook(parent);self.notebook.pack(fill='both',expand=True,padx=10,pady=5)
        culture=tk.Frame(self.notebook,bg=bg);religion=tk.Frame(self.notebook,bg=bg)
        self.notebook.add(culture,text='Cultures');self.notebook.add(religion,text='Religions')
        policy=tk.Frame(religion,bg=bg);policy.pack(fill='x',padx=5,pady=5)
        self.religion_var=tk.StringVar(value=e['PRIMARY_RELIGIONS'].get(str(e['PLAYER']),''))
        self.religion_combo=ttk.Combobox(policy,textvariable=self.religion_var,state='readonly',width=36)
        self.religion_combo.pack(side='left',padx=3)
        tk.Button(policy,text='Set state religion',command=self.religion).pack(side='left',padx=3)
        self.trees={};self.pies={}
        for group,frame in (('cultures',culture),('religions',religion)):
            chart=tk.Frame(frame,bg=bg);chart.pack(fill='x')
            pie=tk.Canvas(chart,width=240,height=160,bg=bg,highlightthickness=0);pie.pack(side='left')
            tk.Label(chart,text='Share of owned land development\nMinority weights are scenario approximations.\nOccupation does not change cultural identity.',bg=bg,fg=e['MUTED'],justify='left').pack(side='left',padx=10)
            columns=('culture','development','percent','status') if group=='cultures' else ('religion','development','percent')
            tree=ttk.Treeview(frame,columns=columns,show='headings',height=9)
            for col in columns:tree.heading(col,text=col.title());tree.column(col,width=220 if col in ('culture','religion') else 110)
            scroll=ttk.Scrollbar(frame,orient='vertical',command=tree.yview);tree.configure(yscrollcommand=scroll.set)
            scroll.pack(side='right',fill='y');tree.pack(fill='both',expand=True,pady=6)
            self.trees[group]=tree;self.pies[group]=pie
        controls=tk.Frame(culture,bg=bg);controls.pack(fill='x',pady=5)
        self.increase=tk.Button(controls,text='Increase acceptance',command=lambda:self.change(1));self.increase.pack(side='left',padx=3)
        self.decrease=tk.Button(controls,text='Decrease acceptance',command=lambda:self.change(-1));self.decrease.pack(side='left',padx=3)
        self.estate_kind=tk.StringVar(value='nobility')
        ttk.Combobox(controls,textvariable=self.estate_kind,values=[k for k in RULES['estates'] if k not in ('crown','clansmen')],state='readonly',width=12).pack(side='left',padx=3)
        self.accept=tk.Button(controls,text='Accept foreign estate',command=self.foreign);self.accept.pack(side='left',padx=3)
        self.notice=tk.Label(culture,bg=bg,fg=e['MUTED'],anchor='w',justify='left');self.notice.pack(fill='x',padx=5,pady=5)
        self.trees['cultures'].bind('<<TreeviewSelect>>',lambda event:self.buttons())
        self.refresh()

    def shares(self,group='cultures'):
        e=self.e;return development_shares(e['PLAYER'],e['territory_owner'],e['territory_economy'],group)

    def religion(self):
        e=self.e;choice=self.religion_var.get()
        if choice not in self.shares('religions'):return
        e['PRIMARY_RELIGIONS'][str(e['PLAYER'])]=choice
        e['log'](f'State religion set to {choice}.');e['update_ui']()

    def selected(self):
        selection=self.trees['cultures'].selection()
        return self.trees['cultures'].item(selection[0],'values')[0] if selection else None

    def change(self,direction):
        e=self.e;culture=self.selected()
        ok,message=e['NATION_SYSTEMS'].change_acceptance(e['PLAYER'],culture,direction,e['turn_number'],self.shares())
        if ok:e['PRIMARY_CULTURES'][str(e['PLAYER'])]=e['NATION_SYSTEMS'].culture_primary[str(e['PLAYER'])]
        e['log'](message);e['update_ui']()

    def foreign(self):
        e=self.e;ok,message=e['NATION_SYSTEMS'].accept_foreign_estate(e['PLAYER'],self.selected(),self.estate_kind.get(),self.shares())
        e['log'](message);e['update_ui']()

    def buttons(self):
        e=self.e;system=e['NATION_SYSTEMS'];culture=self.selected();owner=e['PLAYER']
        remaining=max(0,system.culture_changes.get(str(owner),-RULES['culture_status_cooldown_days'])+RULES['culture_status_cooldown_days']-e['turn_number'])
        status=system.culture_status(owner,culture) if culture else None
        self.increase.configure(state='normal' if culture and not remaining and status!='Primary' else 'disabled')
        self.decrease.configure(state='normal' if culture and not remaining and status not in ('Primary','Hostile') else 'disabled')
        self.accept.configure(state='normal' if str(owner) not in system.nomadic and status in ('Accepted','Integrated') else 'disabled')
        self.notice.configure(text=f'Status change cooldown: {remaining} days remaining (testing:3 days; future:10 years).\nPrimary > Integrated > Accepted > Neutral > Discriminated > Hostile. Promote an Integrated culture to replace Primary.')

    def refresh(self):
        if not hasattr(self,'parent') or not self.parent.winfo_exists():return
        e=self.e;system=e['NATION_SYSTEMS'];owner=e['PLAYER'];key=str(owner)
        groups={g:self.shares(g) for g in self.trees}
        signature=(owner,str(groups),system.culture_primary.get(key),str(system.culture_acceptance.get(key,{})),e['PRIMARY_RELIGIONS'].get(key),e['player_stability'].get(key,75))
        if signature==self.signature:self.buttons();return
        self.signature=signature
        self.summary.configure(text=f"Primary culture: {system.culture_primary.get(key,'None')} | State religion: {e['PRIMARY_RELIGIONS'].get(key,'None')}\nOwned land development: {sum(v['development'] for v in groups['cultures'].values()):.1f} | Stability: {e['player_stability'].get(key,75)}%")
        self.religion_combo.configure(values=list(groups['religions']))
        self.religion_var.set(e['PRIMARY_RELIGIONS'].get(key,''))
        palette=PALETTE
        for group,values in groups.items():
            tree=self.trees[group];selected=tree.selection();selected_name=tree.item(selected[0],'values')[0] if selected else None
            tree.delete(*tree.get_children());pie=self.pies[group]
            for i,(name,record) in enumerate(values.items()):
                text=(name,f"{record['development']:.2f}",f"{record['percentage']:.2f}%")
                if group=='cultures':text+= (system.culture_status(owner,name),)
                tag=f'share{i}';tree.tag_configure(tag,foreground=palette[i%len(palette)])
                item=tree.insert('','end',values=text,tags=(tag,))
                if name==selected_name:tree.selection_set(item)
            draw_pie(pie,{n:r['percentage'] for n,r in values.items()},(12,8,152,148),e['BG'],e['MUTED'],'No developed land')
        self.buttons()

    def build_estates(self,parent):
        self.estate_signature=None
        e=self.e;tk=e['tk'];ttk=e['ttk'];bg=e['BG']
        self.estates_parent=parent
        canvas=tk.Canvas(parent,bg=bg,highlightthickness=0);scroll=ttk.Scrollbar(parent,orient='vertical',command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True)
        self.estates_body=tk.Frame(canvas,bg=bg);window=canvas.create_window(0,0,window=self.estates_body,anchor='nw')
        canvas.bind('<Configure>',lambda event:canvas.itemconfigure(window,width=event.width))
        self.estates_body.bind('<Configure>',lambda event:canvas.configure(scrollregion=canvas.bbox('all')))
        self.refresh_estates()

    def refresh_estates(self):
        if not hasattr(self,'estates_parent') or not self.estates_parent.winfo_exists():return
        e=self.e;system=e['NATION_SYSTEMS'];owner=e['PLAYER'];key=str(owner)
        signature=(owner,tuple(system.nomadic),str(e.get('player_resources',{}).get(key)),str(system.estates.get(key)),str(system.foreign_estates.get(key)),str(system.culture_acceptance.get(key)),system.culture_primary.get(key))
        if signature==self.estate_signature:return
        self.estate_signature=signature;tk=e['tk'];bg=e['BG']
        for widget in self.estates_body.winfo_children():widget.destroy()
        e['estate_value_labels']={}
        basic=system.estates[key]
        from core.estate_goods import active_kinds
        active_estates=active_kinds(system,owner,RULES)
        development=sum(sum(e['territory_economy'][p].get('development',{}).values()) for p in e['owned_by'](owner))
        ordered=sorted(basic,key=lambda kind:(kind!='crown',list(basic).index(kind)))
        groups=[('Basic estates',[(kind,basic[kind],kind,False) for kind in ordered if kind in active_estates]),
                ('Foreign estates',[(name,estate,estate['type'],True) for name,estate in system.foreign_estates.get(key,{}).items() if str(owner) not in system.nomadic])]
        self.privilege_slots={}
        for heading,entries in groups:
            section=tk.LabelFrame(self.estates_body,text=heading,bg=bg,fg=e['TEXT'])
            section.pack(fill='x',padx=8,pady=8)
            if not entries:tk.Label(section,text='No accepted foreign estates',bg=bg,fg=e['MUTED']).pack(pady=8)
            for index,(name,estate,kind,foreign) in enumerate(entries):
                active=not foreign or active_foreign(system,owner,estate)
                box=tk.LabelFrame(section,text='',bg=bg,fg=e['ACCENT'],padx=10,pady=8)
                box.grid(row=index//2,column=index%2,sticky='nsew',padx=8,pady=8)
                title=tk.Label(box,text=name if foreign else name.title(),bg=bg,fg=e['ACCENT'],anchor='w',justify='left',wraplength=240)
                title.pack(fill='x')
                box.bind('<Configure>',lambda event,label=title:label.configure(wraplength=max(60,event.width-24)))
                box.estate_name=name
                label=tk.Label(box,text=f"Power {estate['power']:.1f}% | Loyalty {effective_loyalty(estate,kind,RULES):.1f}%"+(' (suspended)' if not active else ''),bg=bg,fg=e['TEXT'],wraplength=240,justify='left')
                label.pack(anchor='w');e['estate_value_labels'][name]=label
                if kind=='crown':e['HoverTooltip'](label,'Household loyalty to the ruler. Household relationships will be expanded later.')
                from core.estate_goods import shortage as goods_shortage
                from core.goods_visuals import photo as goods_photo,label as goods_label
                value=e.get('TRADE_TYPE_1')
                shortage=value.estate_availability(owner,kind) if value else goods_shortage(kind,e['player_resources'].get(key,{}),development,RULES)
                if kind in RULES['estate_goods'] and not value:
                    goods_row=tk.Frame(box,bg=bg);goods_row.pack(anchor='w',pady=3)
                    for good in RULES['estate_goods'][kind]['goods']:
                        badge=tk.Label(goods_row,image=goods_photo(goods_row,good,24),bg=bg);badge.pack(side='left',padx=2)
                        e['HoverTooltip'](badge,f"{goods_label(good)}: {e['player_resources'].get(key,{}).get(good,0)} / {shortage['required']} required. National stock; availability only, not consumed.")
                if shortage.get('missing'):
                    warning=tk.Label(box,text=f"{'Provisioning deficit' if value else 'Goods shortage'}: -{shortage['penalty']:g} loyalty/month"+(' (suspended)' if not active else ''),bg=bg,fg='#ed9c72');warning.pack(anchor='w')
                    e['HoverTooltip'](warning,'Household upkeep exceeds local production.' if value else f"Require {shortage['required']} each in national inventory: "+', '.join(shortage['missing'])+'. Availability only; not consumed.')
                slots=tk.Frame(box,bg=bg);slots.pack(fill='x',pady=(12,4))
                catalog=RULES['estate_privileges'].get(kind,{})
                granted=estate.get('privileges',[])
                self.privilege_slots[name]=[]
                for slot in range(4):
                    privilege=granted[slot] if slot<len(granted) else None
                    rule=catalog.get(privilege,{})
                    photo=self.privilege_image(rule)
                    button=tk.Button(slots,image=photo,compound='center',text='' if privilege and photo else rule.get('icon','+'),width=34,height=34,bg='#386c57' if privilege else '#253142',fg=e['TEXT'],
                        command=lambda n=name:self.open_privileges(n))
                    button.pack(side='left',padx=3);self.privilege_slots[name].append(button)
                    e['HoverTooltip'](button,(rule.get('name','Select privilege')+' — open privilege selection') if catalog else 'No privileges available for this estate yet.')
            for column in (0,1):section.columnconfigure(column,weight=1,uniform='estate',minsize=0)

    def privilege_image(self,rule):
        tk=self.e['tk'];path=rule.get('icon_asset')
        if path not in self.privilege_images:
            if path:
                try:self.privilege_images[path]=tk.PhotoImage(master=self.estates_parent,file=str(Path(__file__).resolve().parents[1]/path))
                except tk.TclError:return None
            else:self.privilege_images[path]=tk.PhotoImage(master=self.estates_parent,width=32,height=32)
        return self.privilege_images[path]

    def open_privileges(self,name):
        e=self.e;tk=e['tk'];system=e['NATION_SYSTEMS'];owner=e['PLAYER'];key=str(owner)
        foreign=system.foreign_estates.get(key,{}).get(name)
        estate=foreign or system.estates.get(key,{}).get(name)
        if estate is None:return
        kind=foreign['type'] if foreign else name
        old=getattr(self,'privilege_window',None)
        if old is not None and old.winfo_exists():old.destroy()
        window=tk.Toplevel(self.estates_parent);self.privilege_window=window
        window.title((name if foreign else name.title())+' — Privileges');window.configure(bg=e['BG'])
        window.transient(self.estates_parent.winfo_toplevel())
        catalog=RULES['estate_privileges'].get(kind,{})
        self.privilege_actions={}
        tk.Label(window,text='Privileges and effective estate changes',bg=e['BG'],fg=e['TEXT']).pack(padx=15,pady=12)
        if not catalog:tk.Label(window,text='No privileges available yet.',bg=e['BG'],fg=e['MUTED']).pack(padx=20,pady=20)
        for privilege,rule in catalog.items():
            selected=privilege in estate.get('privileges',[])
            preview=dict(estate,privileges=[p for p in estate.get('privileges',[]) if p!=privilege])
            if not selected:preview['privileges'].append(privilege)
            before=effective_loyalty(estate,kind,RULES);after=effective_loyalty(preview,kind,RULES)
            row=tk.Frame(window,bg=e['BG']);row.pack(fill='x',padx=12,pady=8)
            tk.Label(row,image=self.privilege_image(rule),text='',bg='#253142',fg=e['TEXT']).pack(side='left',padx=8)
            text=f"{rule['name']}"+(' (granted)' if selected else '')+f"\nEffect: effective loyalty +{rule.get('loyalty',0):g} percentage points while granted.\nThis action: loyalty {before:.1f}% → {after:.1f}% ({after-before:+.1f}); power {estate['power']:.1f}% → {estate['power']:.1f}% (+0.0)."
            tk.Label(row,text=text,justify='left',bg=e['BG'],fg=e['TEXT']).pack(side='left',padx=8)
            button=tk.Button(row,text='Revoke' if selected else 'Grant',command=lambda p=privilege:self.privilege(name,p),
                state='normal' if selected or not foreign or active_foreign(system,owner,estate) else 'disabled')
            button.pack(side='right',padx=8);self.privilege_actions[privilege]=button
        if foreign and not active_foreign(system,owner,estate):
            tk.Label(window,text='Foreign estate suspended: restore acceptance to grant privileges.',bg=e['BG'],fg=e['MUTED']).pack(padx=12,pady=8)
        tk.Button(window,text='Close',command=window.destroy).pack(pady=10)

    def privilege(self,name,privilege):
        e=self.e;ok,message=e['NATION_SYSTEMS'].toggle_privilege(e['PLAYER'],name,privilege)
        e['log'](message);e['update_ui']()
        self.open_privileges(name)
