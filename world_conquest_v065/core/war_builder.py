"""Paused declaration UI. Preview is read-only; confirmation revalidates live data."""
import tkinter as tk
from tkinter import ttk
from core.war_declaration import RULES
from core.war_runtime import WarDiplomacy


def open_builder(e, target):
    old=e.get('_war_window')
    if old is not None and old.winfo_exists(): old.lift(); return old
    e['set_game_speed']('Paused')
    a=e['PLAYER']; epoch=e['PLAYER_COMMANDS'].epoch; service=WarDiplomacy(e)
    window=tk.Toplevel(e['root']);window.title('Declare war');window.geometry('900x720');window.transient(e['root']);window.grab_set()
    e['_war_window']=window
    tk.Label(window,text=f"Declare war on {e['PLAYER_NAMES'][target]}",font=('Arial',15,'bold')).pack(pady=8)
    tk.Label(window,text='Campaign paused. Confirmation rechecks treaties, goals and every participant.').pack()
    controls=ttk.Frame(window);controls.pack(fill='x',padx=12,pady=8)
    cb=tk.StringVar(window);goal=tk.StringVar(window);status=tk.StringVar(window);calls={};goal_choices={}
    ttk.Label(controls,text='Casus belli').grid(row=0,column=0,sticky='w')
    cb_combo=ttk.Combobox(controls,textvariable=cb,state='readonly',width=36);cb_combo.grid(row=0,column=1,sticky='ew',padx=6)
    ttk.Label(controls,text='War goal').grid(row=1,column=0,sticky='w')
    goal_combo=ttk.Combobox(controls,textvariable=goal,state='readonly',width=62);goal_combo.grid(row=1,column=1,sticky='ew',padx=6,pady=6)
    columns=ttk.Frame(window);columns.pack(fill='both',expand=True,padx=12)
    def panel(title):
        frame=ttk.LabelFrame(columns,text=title);frame.pack(side='left',fill='both',expand=True,padx=3)
        canvas=tk.Canvas(frame,highlightthickness=0,width=410);scroll=ttk.Scrollbar(frame,orient='vertical',command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True)
        body=ttk.Frame(canvas);item=canvas.create_window(0,0,window=body,anchor='nw')
        body.bind('<Configure>',lambda event:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda event:canvas.itemconfigure(item,width=event.width))
        return body
    left=panel('Your side / potential allies');right=panel('Expected enemies / defensive calls')
    note=tk.StringVar(window);ttk.Label(window,textvariable=note,wraplength=860,justify='left').pack(fill='x',padx=12,pady=8)
    ttk.Label(window,textvariable=status,wraplength=860).pack(fill='x',padx=12)
    buttons=ttk.Frame(window);buttons.pack(fill='x',padx=12,pady=10)
    current=[None];labels={RULES['types'][key]['name']:key for key in RULES['types']}

    def nation(parent,owner,text):
        row=ttk.Frame(parent);row.pack(fill='x',padx=4,pady=2)
        photo=e['_location_flag_photo'](e['_nation_tag'](owner))
        button=ttk.Button(row,image=photo,command=lambda:e['_focus_diplomatic_country'](owner));button.image=photo;button.pack(side='left')
        e['bind_country_flag'](button,owner)
        ttk.Label(row,text=e['PLAYER_NAMES'][owner]+'\n'+text,wraplength=335,justify='left').pack(side='left',padx=4)
        return row

    def refresh(reset=False):
        planner=service.planner(); options=planner.options(a,target)
        options={key:dict(rule,goals=[g for g in rule['goals'] if g[0]!='province' or e['province_explored'](g[1])]) for key,rule in options.items()}
        options={key:rule for key,rule in options.items() if rule['goals']}
        values=[RULES['types'][key]['name'] for key in options];cb_combo.configure(values=values)
        if cb.get() not in values: cb.set(values[0] if values else '')
        key=labels.get(cb.get());allowed=options.get(key,{}).get('goals',[])
        goal_choices.clear()
        for kind,province in allowed:
            text='Win battles' if kind=='battles' else ('Take capital: ' if kind=='capital' else 'Occupy: ')+e['location_display_name'](province)
            if text in goal_choices:text+=' ['+province+']'
            goal_choices[text]=(kind,province)
        goal_combo.configure(values=list(goal_choices))
        if reset or goal.get() not in goal_choices:goal.set(next(iter(goal_choices),''))
        selected=[owner for owner,var in calls.items() if var.get()]
        plan=planner.preview(a,target,key,goal_choices.get(goal.get()),selected,e['STABILITY_WAR_PENALTY'])
        # Keep the base preview available so changed/declined calls can be corrected.
        if not plan['valid']:
            selected=[]
            for var in calls.values():var.set(False)
            plan=planner.preview(a,target,key,goal_choices.get(goal.get()),(),e['STABILITY_WAR_PENALTY'])
        current[0]=plan
        for parent in (left,right):
            for widget in parent.winfo_children():widget.destroy()
        for owner in plan['attackers']:
            if owner not in plan['calls']:nation(left,owner,'Committed: leader / selected ally / vassal')
        for owner,reason in plan['calls'].items():
            var=calls.setdefault(owner,tk.BooleanVar(window,value=False))
            row=nation(left,owner,reason or 'Willing to join if called (including callable vassals)')
            ttk.Checkbutton(row,variable=var,command=refresh,state='disabled' if reason else 'normal').pack(side='right')
        for owner in plan['defenders']:nation(right,owner,'Expected defender: leader / ally / vassal')
        for owner,reason in plan['defensive_calls'].items():
            if reason:nation(right,owner,'Not joining: '+reason)
        registry=e.get('ARMY_REGISTRY');observed={True:0,False:0}
        for army in registry.records.values() if registry else ():
            if army.status in ('merged','disbanded'):continue
            if army.owner in plan['attackers']:observed[True]+=sum(r['men'] for r in army.regiments)
            elif army.owner in plan['defenders'] and e['army_is_visible'](army.army_id):observed[False]+=sum(r['men'] for r in army.regiments)
        text=options.get(key,{}).get('description','')
        text+=f"\nFriendly men: {observed[True]:,}. Observed enemy men: at least {observed[False]:,}; hidden forces are not disclosed."
        if plan['valid']:
            text+=f"\nStability cost: {plan['cost']} (pact breaking: {plan['pact_cost']})."
            if plan['breaking_alliance']:text+=' Your alliance with the target will end.'
        text+='\nVassals follow their overlord; tributaries have no automatic military obligation. Defensive calls are deterministic at confirmation.'
        note.set(text);status.set(plan['reason']);confirm.configure(state='normal' if plan['valid'] else 'disabled')

    def commit():
        if epoch!=e['PLAYER_COMMANDS'].epoch:status.set('Session changed. Close and reopen this window.');return
        plan=current[0]
        if e.get('TURN_RESOLUTION_ACTIVE'):status.set('Wait for the current day to finish.');return
        selected=tuple(owner for owner,var in calls.items() if var.get())
        if service.declare(a,target,plan.get('cb'),goal_choices.get(goal.get()),selected):
            window.destroy();e['refresh_diplomacy_panel']();e['update_ui']()
        else:refresh()
    ttk.Button(buttons,text='Cancel',command=window.destroy).pack(side='right')
    confirm=ttk.Button(buttons,text='Declare war',command=commit);confirm.pack(side='right',padx=8)
    cb_combo.bind('<<ComboboxSelected>>',lambda event:refresh(True));goal_combo.bind('<<ComboboxSelected>>',lambda event:refresh())
    window._war_refresh=refresh;window._war_confirm=commit;window._war_state=current;window._war_cb=cb;window._war_goal=goal;window._war_calls=calls
    refresh();return window
