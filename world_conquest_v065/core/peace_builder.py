"""Native two-column peace editor. No campaign mutation before confirmation."""
import tkinter as tk
from tkinter import ttk,messagebox
from core.peace_deals import empty_offer
from core.goods_market import PRICES
from core.peace_nations import candidates

def open_builder(parent,a,b,names,owned,controlled,display,preview,commit,breakdown,unconditional=False,province_visible=lambda p:True,cores=None,core_peace=None):
    win=tk.Toplevel(parent);win.title('Unconditional surrender terms' if unconditional else 'Bilateral peace offer');win.geometry('920x700');win.transient(parent);win.grab_set()
    tk.Label(win,text=('Unconditional surrender - dictate terms' if unconditional else 'Peace negotiations - campaign paused'),font=('Arial',14,'bold')).pack(pady=8)
    tk.Label(win,text=breakdown,wraplength=880,justify='left').pack(fill='x',padx=12)
    footer=tk.Frame(win);footer.pack(side='bottom',fill='x')
    columns=tk.Frame(win);columns.pack(fill='both',expand=True,padx=10,pady=8);variables={};lists={};choices={};cost_labels={};nation_lists={};nation_choices={};bundle_variables={};notebooks={}
    for index,(payer,recipient,title) in enumerate(((a,b,'Your concessions'),(b,a,'Their concessions'))):
        frame=ttk.LabelFrame(columns,text=f'{title} — {names[payer]}');frame.grid(row=0,column=index,sticky='nsew',padx=5);columns.columnconfigure(index,weight=1)
        variables[payer]={}
        for field,label in (('gold','Gold now'),('reparations','Gold per month'),('months','Payment months (0–60)')):
            row=tk.Frame(frame);row.pack(fill='x',padx=5,pady=2);tk.Label(row,text=label,width=24,anchor='w').pack(side='left');v=tk.StringVar(win,value='0');variables[payer][field]=v;ttk.Spinbox(row,from_=0,to=10000,textvariable=v,width=8).pack(side='right')
        tabs=ttk.Notebook(frame);notebooks[payer]=tabs;tabs.pack(fill='both',expand=True,padx=5)
        goods=ttk.LabelFrame(tabs,text='Goods transferred');tabs.add(goods,text='Goods');variables[payer]['goods']={}
        for i,good in enumerate(PRICES):
            v=tk.StringVar(win,value='0');variables[payer]['goods'][good]=v;tk.Label(goods,text=good.title()).grid(row=i//3,column=(i%3)*2,sticky='w');ttk.Spinbox(goods,from_=0,to=10000,textvariable=v,width=5).grid(row=i//3,column=(i%3)*2+1)
        province_tab=ttk.Frame(tabs);tabs.insert(0,province_tab,text='Cede provinces');tabs.select(province_tab)
        tk.Label(province_tab,text=('Surrendered provinces to cede (multiple selection)' if unconditional and payer==b else 'Occupied provinces to cede (multiple selection)')).pack(anchor='w',padx=5)
        box=tk.Listbox(province_tab,selectmode='multiple',exportselection=False,height=6);box.pack(fill='both',expand=True,padx=5,pady=5);lists[payer]=box;choices[payer]=sorted(p for p in owned if province_visible(p) and owned[p]==payer and (controlled.get(p)==recipient or (unconditional and payer==b and controlled.get(p)==payer)))
        for province in choices[payer]:box.insert('end',display(province))
        dormant,existing=candidates(payer,owned,cores or {})
        nation_lists[payer]={};nation_choices[payer]={}
        settings=core_peace or {};bundle=settings.get('all_bundle',False)
        for field,title,options in (('liberate','Liberate nations',dormant),('return_cores','Return cores',existing)):
            tab=ttk.Frame(tabs);tabs.add(tab,text=title)
            cost=settings.get('liberation_cost',80) if field=='liberate' else settings.get('return_cost',50)
            tk.Label(tab,text=f'{cost} warscore'+(' for all eligible nations' if field=='liberate' and bundle else ' per nation')).pack(anchor='w')
            if field=='liberate' and bundle:
                variable=tk.BooleanVar(win,value=False);bundle_variables[payer]=variable
                ttk.Checkbutton(tab,text='Liberate all eligible dormant nations',variable=variable).pack(anchor='w')
            listing=tk.Listbox(tab,selectmode='multiple',exportselection=False,height=4);listing.pack(fill='both',expand=True)
            nation_lists[payer][field]=listing;nation_choices[payer][field]=list(options)
            for target,provinces in options.items():listing.insert('end',f'{names[target]} ({len(provinces)} core provinces)')
            if field=='liberate' and bundle:listing.configure(state='disabled')
        cost_labels[payer]=tk.StringVar(win,value='Term costs appear after Preview.')
        cost_frame=tk.Frame(frame);cost_frame.pack(fill='x',padx=5,pady=4)
        cost_text=tk.Text(cost_frame,height=4,wrap='word',width=38,state='disabled');cost_text.pack(side='left',fill='x',expand=True)
        scrollbar=ttk.Scrollbar(cost_frame,command=cost_text.yview);scrollbar.pack(side='right',fill='y');cost_text.configure(yscrollcommand=scrollbar.set)
        def show_costs(*args,variable=cost_labels[payer],widget=cost_text):
            widget.configure(state='normal');widget.delete('1.0','end');widget.insert('1.0',variable.get());widget.configure(state='disabled')
        cost_labels[payer].trace_add('write',show_costs);show_costs()
    columns.rowconfigure(0,weight=1)
    truce=tk.StringVar(win,value='730');tk.Label(footer,text='Every peace treaty includes a fixed 730-day (2-year) truce.').pack(fill='x',padx=14)
    status=tk.StringVar(win,value='Preview terms to see costs, occupation returns and AI acceptance.');tk.Label(footer,textvariable=status,wraplength=880,justify='left',height=4).pack(fill='x',padx=14)
    reviewed=[None]
    def offer():
        result=empty_offer(a,b);result['truce_days']=730
        for payer in (a,b):
            values=variables[payer];terms=result['concessions'][str(payer)]
            for field in ('gold','reparations','months'):terms[field]=int(values[field].get())
            terms['goods']={g:int(v.get()) for g,v in values['goods'].items() if int(v.get())}
            terms['provinces']=[choices[payer][i] for i in lists[payer].curselection()]
            for field in ('liberate','return_cores'):
                terms[field]=list(nation_choices[payer][field]) if field=='liberate' and payer in bundle_variables and bundle_variables[payer].get() else [nation_choices[payer][field][i] for i in nation_lists[payer][field].curselection()]
        return result
    def inspect():
        try:
            proposal=offer();result=preview(proposal);reviewed[0]=proposal if result['accepted'] else None
            for payer in (a,b):
                costs=result['costs'][payer];province_costs='; '.join(f'{display(p)}: {v:.1f}' for p,v in costs['provinces'].items());cost_labels[payer].set(f"Gold: {costs['gold']:.1f}; reparations: {costs['reparations']:.1f}\nGoods costs: {costs['goods']}\nProvince costs: {province_costs}")
                nations=result.get('nation_plans',{}).get(payer,{})
                details='; '.join(label+': '+(', '.join(names[t] for t in nations.get(field,[])) or 'none') for field,label in (('liberated','Liberated'),('returned','Core recipients'),('blocked','Blocked by overlapping cores')))
                cost_labels[payer].set(cost_labels[payer].get()+f"\nNation terms: {costs.get('nations',0)}. {details}")
            status.set(f"Your concessions: {result['values'][a]:.1f} | Their concessions: {result['values'][b]:.1f}\n{result['explanation']}\nAI: {'accepts' if result['accepted'] else 'rejects'} | {len(result['returns'])} unceded occupations return to legal owners. Confirm applies these terms only.")
            return result
        except (ValueError,TypeError) as exc:reviewed[0]=None;status.set(str(exc));return None
    def confirm():
        try:
            proposal=offer()
            if proposal!=reviewed[0]:inspect();status.set(status.get()+'\nReview the current terms, then press Confirm again.');return False
            result=preview(proposal)
            if not result['accepted']:reviewed[0]=None;status.set(result['explanation']);return False
            commit(proposal);win.destroy();return True
        except (ValueError,TypeError) as exc:status.set(str(exc));return False
    def white():
        for payer in (a,b):
            for field in ('gold','reparations','months'):variables[payer][field].set('0')
            for v in variables[payer]['goods'].values():v.set('0')
            lists[payer].selection_clear(0,'end')
            if payer in bundle_variables:bundle_variables[payer].set(False)
            for listing in nation_lists[payer].values():listing.selection_clear(0,'end')
        reviewed[0]=None;inspect()
    buttons=tk.Frame(footer);buttons.pack(fill='x',padx=12,pady=10)
    for label,command in (('White peace',white),('Preview offer',inspect),('Confirm settlement',confirm),('Cancel',win.destroy)):ttk.Button(buttons,text=label,command=command).pack(side='left',padx=5)
    win.term_notebooks=notebooks;win.nation_lists=nation_lists;win.nation_choices=nation_choices;win.liberation_bundles=bundle_variables;win.offer_variables=variables;win.province_lists=lists;win.truce_variable=truce;win.preview_offer=inspect;win.confirm_offer=confirm;win.offer_status=status
    return win

