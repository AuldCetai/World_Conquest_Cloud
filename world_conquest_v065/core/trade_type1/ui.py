"""Finance controls for centre-to-centre value trade, using live campaign owners."""
from copy import deepcopy


def build_controls(parent,runtime):
    e=runtime.e;tk=e['tk'];ttk=e['ttk']
    e['finance_text']=next((w for w in parent.winfo_children() if isinstance(w,tk.Text)),None)
    frame=tk.LabelFrame(parent,text='trade_type_1 - Regional ducat trade',bg=e['BG'],fg=e['TEXT']);frame.pack(fill='x',padx=8,pady=8)
    parent.market_frame=frame
    status=tk.StringVar(frame);tk.Label(frame,textvariable=status,bg=e['BG'],fg=e['TEXT'],justify='left',wraplength=740).pack(fill='x',padx=6,pady=5)
    source=ttk.Combobox(frame,state='readonly',width=52);source.pack(fill='x',padx=6)
    manual=tk.BooleanVar(frame)
    tree=ttk.Treeview(frame,columns=('target','offered','sold','return','profit'),show='headings',height=6)
    for key,label in (('target','Destination'),('offered','Offered'),('sold','Accepted'),('return','Return %'),('profit','Trade delta')):
        tree.heading(key,text=label);tree.column(key,width=180 if key=='target' else 100)
    tree.pack(fill='x',padx=6,pady=5)
    target=ttk.Combobox(frame,state='readonly',width=40);target.pack(fill='x',padx=6)
    row=tk.Frame(frame,bg=e['BG']);row.pack(fill='x',padx=6,pady=5)
    ttk.Checkbutton(row,text='Manual allocation (centre owner)',variable=manual).pack(side='left')
    share=tk.DoubleVar(frame,value=0);ttk.Spinbox(row,from_=0,to=100,textvariable=share,increment=10,width=7).pack(side='left',padx=5)
    labels={};targets={};busy=[False]
    def refresh(*args):
        if busy[0]:return
        busy[0]=True
        try:
            view=runtime.view();old=labels.get(source.get());labels.clear();targets.clear()
            for key,centre in view['centres'].items():
                label=view['model'].data['regions'][key]['name']+' ['+key+']'
                targets[label]=key
                if e['territory_owner'].get(centre)==e['PLAYER']:labels[label]=key
            source['values']=list(labels);target['values']=list(targets)
            source.set(next((label for label,key in labels.items() if key==old),next(iter(labels),'')))
            if target.get() not in targets:target.set(next(iter(targets),''))
            key=labels.get(source.get());tree.delete(*tree.get_children())
            choices=[label for label,value in targets.items() if value!=key]
            target['values']=choices
            if target.get() not in choices:target.set(next(iter(choices),''))
            if key:
                region=view['forecast']['regions'][key];manual.set(bool(runtime.preferences.get(key,{}).get('manual')))
                status.set(f"Monthly local net {region['net']:.2f}; exportable {region['pool']:.2f}; capacity {region['export_capacity']:.2f}; destination demand {region['demand']:.2f}. Crafts {region['craft_bonus']:.0%}.\nArmy support {e['military_men'](e['PLAYER'])}/{runtime.army_capacity(e['PLAYER'])} men. Routes at war or with occupied centres are blocked.")
                for rid,r in view['forecast']['routes'].items():
                    if r['source']==key:tree.insert('','end',iid=rid,values=(view['model'].data['regions'][r['target']]['name'],f"{r['offered']:.2f}",f"{r['accepted']:.2f}",f"{r['factor']:.1%}",f"{r['profit']:+.2f}"))
            else:status.set('You do not control a market centre. Your provinces still participate in their regional market under its centre policy.')
            widget=e.get('finance_text')
            if widget and widget.winfo_exists():
                income,cost,net=runtime.totals(e['PLAYER']);r=runtime.summary(e['PLAYER'])
                e['_write_text_widget'](widget,[f"Treasury: {e['player_treasury'].get(str(e['PLAYER']),0):.2f} ducats",f'Monthly projected income {income:.2f}; total upkeep {cost:.2f}; net {net:+.2f}',f"Production {r['gross']:.2f}; household/building upkeep {r['upkeep']:.2f}; trade delta {r['trade']:+.2f}", 'Population and building levels are shown in Location Details. New levels require workforce and construction time.'])
        finally:busy[0]=False
    def apply():
        key=labels.get(source.get());destination=targets.get(target.get())
        if not key or not destination or key==destination:return
        if e['territory_owner'].get(runtime.view()['centres'][key])!=e['PLAYER']:return
        value=share.get();pref=deepcopy(runtime.preferences.get(key,dict(shares={})))
        if not 0<=value<=100:return e['log']('Allocation must be 0..100%.')
        pref.update(owner=e['PLAYER'],manual=manual.get());pref.setdefault('shares',{})[destination]=value
        if sum(pref['shares'].values())>100:return e['log']('Source allocations may total at most 100%.')
        runtime.preferences[key]=pref;runtime.invalidate();refresh()
    ttk.Button(row,text='Apply destination share %',command=apply).pack(side='left',padx=5)
    source.bind('<<ComboboxSelected>>',refresh)
    def select(event=None):
        key=labels.get(source.get())
        if tree.selection() and key:
            destination=runtime.view()['forecast']['routes'][tree.selection()[0]]['target']
            target.set(next(label for label,k in targets.items() if k==destination));share.set(runtime.preferences.get(key,{}).get('shares',{}).get(destination,0))
    tree.bind('<<TreeviewSelect>>',select)
    tk.Label(frame,text='Shares total at most 100%. Unsold value remains local. Receipts freeze once monthly; current projections update after construction or territorial changes. Coefficients are experimental, not historical measurements.',bg=e['BG'],fg=e['MUTED'],wraplength=740,justify='left').pack(fill='x',padx=6,pady=5)
    frame.refresh_market=refresh;refresh()
