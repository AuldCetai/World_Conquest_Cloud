"""Read-only diplomatic overview; no hidden unit disclosure or simulation writes."""
from core.regiments import army_men

def overview(target,players,relation,treaties,subjects,day,records,visible,full_strength=False):
    groups={name:[] for name in ('Allies','War enemies','Rivals','Overlord','Vassals','Tributaries','Non-aggression pacts','Military access')}
    for other in players:
        if other==target:continue
        status=relation(target,other)
        if status=='alliance':groups['Allies'].append(other)
        elif status=='war':groups['War enemies'].append(other)
        pair=f'{min(target,other)}:{max(target,other)}';treaty=treaties.get(pair,{})
        if treaty.get('non_aggression_until',0)>day:groups['Non-aggression pacts'].append(other)
        if treaty.get('access_until',0)>day:groups['Military access'].append(other)
    contract=subjects.get(str(target))
    if contract:groups['Overlord'].append(contract['overlord'])
    for subject,contract in subjects.items():
        if contract['overlord']==target:
            groups['Vassals' if contract['kind']=='vassal' else 'Tributaries'].append(int(subject))
    armies=[record for record in records.values() if record.owner==target
            and record.status not in ('merged','disbanded') and army_men(record)>0
            and (full_strength or visible(record.army_id))]
    return dict(groups={key:tuple(sorted(values)) for key,values in groups.items()},
        army_count=len(armies),men=sum(army_men(record) for record in armies),
        regiments=sum(sum(r['men']>0 for r in record.regiments) for record in armies),
        full_strength=full_strength,subject_kind=subjects.get(str(target),{}).get('kind'))

class DiplomacyDetails:
    def __init__(self,parent,env):
        import tkinter as tk
        from tkinter import ttk
        self.env=env;self.signature=None;self.buttons=[]
        self.frame=tk.LabelFrame(parent,text='Selected nation',bg=env['BG'],fg=env['ACCENT'])
        self.frame.pack(fill='both',expand=True,padx=12,pady=5)
        self.canvas=tk.Canvas(self.frame,height=165,bg=env['BG'],highlightthickness=0)
        scroll=ttk.Scrollbar(self.frame,orient='vertical',command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');self.canvas.pack(side='left',fill='both',expand=True)
        self.body=tk.Frame(self.canvas,bg=env['BG']);item=self.canvas.create_window(0,0,window=self.body,anchor='nw')
        self.body.bind('<Configure>',lambda event:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',lambda event:self.canvas.itemconfigure(item,width=event.width))
    def refresh(self,target,data):
        import tkinter as tk
        env=self.env
        countries={target}|{owner for owners in data['groups'].values() for owner in owners}
        capitals=tuple((owner,env['country_capital'](owner),env['province_explored'](env['country_capital'](owner)[1])) for owner in sorted(countries))
        signature=(target,repr(data),tuple(env['PLAYER_NAMES']),capitals)
        if signature==self.signature:return
        for button in self.buttons:
            if getattr(button,'tooltip',None):button.tooltip.hide()
        for child in self.body.winfo_children():child.destroy()
        self.buttons=[];self.signature=signature;self.target=target;self.data=data
        bg=env['BG']
        def country(parent,owner,row,column):
            photo=env['_location_flag_photo'](env['_nation_tag'](owner))
            button=tk.Button(parent,image=photo,bg=bg,relief='flat',cursor='hand2',command=lambda:env['_focus_diplomatic_country'](owner))
            env['bind_country_flag'](button,owner)
            button.image=photo;button.country=owner;button.grid(row=row,column=column,padx=3,pady=2,sticky='w')
            capital=env['country_capital'](owner)[1]
            capital_text=env['country_capital'](owner)[0] if capital and env['province_explored'](capital) else 'Unknown'
            button.tooltip=env['HoverTooltip'](button,f"{env['PLAYER_NAMES'][owner]} [{env['_nation_tag'](owner)}]\nCapital: {capital_text}\nClick to center on known capital")
            self.buttons.append(button)
        heading=tk.Frame(self.body,bg=bg);heading.pack(fill='x')
        country(heading,target,0,0)
        tk.Label(heading,text=env['PLAYER_NAMES'][target]+' ['+env['_nation_tag'](target)+']',bg=bg,fg=env['TEXT'],anchor='w').grid(row=0,column=1,sticky='w')
        strength='Army size' if data['full_strength'] else 'Observed army size (full strength unknown)'
        tk.Label(self.body,text=f"{strength}: {data['men']:,} men | {data['regiments']} regiments | {data['army_count']} armies",bg=bg,fg=env['TEXT'],anchor='w',wraplength=650).pack(fill='x',pady=4)
        if data['subject_kind']:
            tk.Label(self.body,text='Status: '+data['subject_kind'].title(),bg=bg,fg=env['TEXT'],anchor='w').pack(fill='x')
        for name,owners in data['groups'].items():
            row=tk.Frame(self.body,bg=bg);row.pack(fill='x')
            tk.Label(row,text=name+':',bg=bg,fg=env['TEXT'],width=20,anchor='w').pack(side='left',anchor='n')
            flags=tk.Frame(row,bg=bg);flags.pack(side='left',fill='x')
            if not owners:tk.Label(flags,text='No declared rivals' if name=='Rivals' else 'None',bg=bg,fg=env['MUTED']).pack(anchor='w')
            for index,owner in enumerate(owners):country(flags,owner,index//10,index%10)
