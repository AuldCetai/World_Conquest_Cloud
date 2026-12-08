"""Standalone economic laboratory; never imports or starts the main game."""
from copy import deepcopy
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
if __package__:
    from .model import Economy
else:
    from model import Economy


class App:
    def __init__(self, root):
        self.root = root; self.game = Economy.scenario(); self.history = []
        root.title('World Conquest - Population & Trade p001 (isolated prototype)')
        root.geometry('1250x870'); root.minsize(1100, 760)
        bar = ttk.Frame(root); bar.pack(fill='x', padx=12, pady=8)
        self.month_button = ttk.Button(bar, text='Advance 1 month', command=self.advance); self.month_button.pack(side='left')
        ttk.Button(bar, text='Advance 12 months', command=lambda:self.advance(12)).pack(side='left', padx=5)
        ttk.Button(bar, text='Reset scenario', command=self.reset).pack(side='left')
        ttk.Button(bar, text='Save prototype', command=self.save).pack(side='right')
        ttk.Button(bar, text='Load prototype', command=self.load).pack(side='right', padx=5)
        ttk.Label(root, text='Standalone balance lab. Monthly ducat values; no physical goods or pop-needs simulation. All scenario numbers are illustrative.').pack(anchor='w', padx=12)
        self.summary = tk.StringVar(); ttk.Label(root, textvariable=self.summary, wraplength=1200).pack(fill='x', padx=12, pady=8)
        book = ttk.Notebook(root); book.pack(fill='both', expand=True, padx=12, pady=(0,12))
        province_tab=ttk.Frame(book); trade_tab=ttk.Frame(book); log_tab=ttk.Frame(book)
        book.add(province_tab,text='Population & buildings');book.add(trade_tab,text='Markets & trade');book.add(log_tab,text='Rules & monthly ledger')
        self.provinces=self.table(province_tab, ('Province','Nation','Urban','Rural','Output','Upkeep','Net','Army limit'), 4)
        self.provinces.bind('<<TreeviewSelect>>',lambda event:self.select_province())
        row=ttk.Frame(province_tab);row.pack(fill='x',padx=8,pady=8)
        self.urban=tk.IntVar();self.rural=tk.IntVar()
        for label,var in [('Urban population',self.urban),('Rural population',self.rural)]:
            ttk.Label(row,text=label).pack(side='left',padx=5)
            ttk.Spinbox(row,from_=0,to=10000000,increment=1000,textvariable=var,width=11).pack(side='left')
        ttk.Button(row,text='Apply population',command=self.population).pack(side='left',padx=8)
        self.details=tk.StringVar();ttk.Label(province_tab,textvariable=self.details,wraplength=1180).pack(fill='x',padx=8,pady=5)
        self.buildings=self.table(province_tab,('Building','Levels','Workforce','Workers / level','Output / level','Upkeep / level','Build cost','Benefit'),7)
        row=ttk.Frame(province_tab);row.pack(fill='x',padx=8,pady=8)
        self.build_button=ttk.Button(row,text='Build +1 level',command=lambda:self.build(1));self.build_button.pack(side='left')
        ttk.Button(row,text='Remove -1 level (no refund)',command=lambda:self.build(-1)).pack(side='left',padx=8)
        ttk.Label(province_tab,text='Buildings share the province workforce. Armories add supported soldiers, not recruits. Construction is immediate in this prototype.',wraplength=1180).pack(anchor='w',padx=8)
        self.markets=self.table(trade_tab,('Market','Centre','Population','Net output','Craft bonus','Export cap','Import demand','Accepted imports'),4)
        row=ttk.Frame(trade_tab);row.pack(fill='x',padx=8,pady=8)
        ttk.Label(row,text='Source market').pack(side='left')
        self.source=ttk.Combobox(row,state='readonly',width=32);self.source.pack(side='left',padx=8);self.source.bind('<<ComboboxSelected>>',lambda e:self.refresh_routes())
        self.auto=tk.BooleanVar();ttk.Checkbutton(row,text='AI route allocation',variable=self.auto,command=self.change_auto).pack(side='left')
        self.demand=tk.DoubleVar(value=self.game.data['rules']['demand_per_1000'])
        ttk.Label(row,text='Demand / 1,000 people').pack(side='left',padx=8)
        ttk.Spinbox(row,from_=0,to=10,increment=.05,textvariable=self.demand,width=7).pack(side='left')
        ttk.Button(row,text='Apply demand',command=self.change_demand).pack(side='left',padx=8)
        self.routes=self.table(trade_tab,('Destination','Share %','Direction %','Transport %','Risk %','Expected return','Offered','Accepted','Profit / month'),4)
        self.routes.bind('<<TreeviewSelect>>',lambda e:self.select_route())
        row=ttk.Frame(trade_tab);row.pack(fill='x',padx=8,pady=8)
        self.route_vars={key:tk.DoubleVar() for key in ('share','direction_bonus','transport_cost','risk')}
        for key,label in [('share','Allocation %'),('direction_bonus','Direction bonus %'),('transport_cost','Transport %'),('risk','Risk %')]:
            ttk.Label(row,text=label).pack(side='left',padx=4)
            ttk.Spinbox(row,from_=0,to=100,increment=1,textvariable=self.route_vars[key],width=7).pack(side='left')
        ttk.Button(row,text='Apply route',command=self.change_route).pack(side='left',padx=8)
        ttk.Label(trade_tab,text='Manual shares total at most 100% per source. Capacity and competing import offers are scaled proportionally. Unsold value stays local. AI exports only when expected return exceeds 100%.',wraplength=1180).pack(fill='x',padx=8,pady=8)
        self.ledger=tk.Text(log_tab,wrap='word',font=('Consolas',11));self.ledger.pack(fill='both',expand=True,padx=8,pady=8)
        self.refresh()

    def table(self, parent, columns, height):
        frame=ttk.Frame(parent);frame.pack(fill='x',padx=8,pady=5)
        table=ttk.Treeview(frame,columns=columns,show='headings',height=height,selectmode='browse')
        for index,column in enumerate(columns):
            table.heading(column,text=column);table.column(column,width=170 if index==0 else 115,minwidth=60,anchor='w' if index==0 else 'e')
        table.pack(fill='x');return table

    def selected_province(self):
        selection=self.provinces.selection()
        return selection[0] if selection else next(iter(self.game.data['provinces']))

    def source_id(self):
        return list(self.game.data['regions'])[max(0,self.source.current())]

    def fill(self, table, rows):
        selected=table.selection()
        table.delete(*table.get_children())
        for key,values in rows:table.insert('', 'end',iid=key,values=values)
        if selected and table.exists(selected[0]):table.selection_set(selected[0])
        elif table.get_children():table.selection_set(table.get_children()[0])

    def refresh(self):
        report=self.game.forecast()
        self.summary.set(f'Month {self.game.data["month"]}  |  '+'  |  '.join(f'{v["name"]}: {v["treasury"]:.3f} ducats; next month {report["income"][k]:+.3f}' for k,v in self.game.data['nations'].items()))
        rows=[]
        for key,p in self.game.data['provinces'].items():
            r=self.game.province_result(p)
            rows.append((key,(p['name'],p['owner'],f'{p["urban"]:,}',f'{p["rural"]:,}',f'{r["gross"]:.3f}',f'{r["upkeep"]:.3f}',f'{r["net"]:.3f}',int(r['army_capacity']))))
        self.fill(self.provinces,rows);self.select_province()
        rows=[]
        for key,r in report['regions'].items():
            spec=self.game.data['regions'][key];incoming=sum(v['accepted'] for v in report['routes'].values() if v['target']==key)
            rows.append((key,(spec['name'],spec['centre'],f'{r["population"]:,}',f'{r["net"]:.3f}',f'{r["craft_bonus"]:.0%}',f'{r["export_capacity"]:.3f}',f'{r["demand"]:.3f}',f'{incoming:.3f}')))
        self.fill(self.markets,rows)
        old=self.source.current();self.source['values']=[v['name'] for v in self.game.data['regions'].values()];self.source.current(max(0,min(old,len(rows)-1)))
        self.refresh_routes();self.render_ledger()

    def select_province(self):
        p=self.game.data['provinces'][self.selected_province()];r=self.game.province_result(p)
        self.urban.set(p['urban']);self.rural.set(p['rural'])
        self.details.set(f'Workforce used: urban {r["labor"]["urban"]:,} / {p["urban"]:,}; rural {r["labor"]["rural"]:,} / {p["rural"]:,}. Monthly output {r["gross"]:.3f} - household upkeep {r["households"]:.3f} - building upkeep {r["operating"]:.3f} = {r["net"]:.3f} ducats before trade.')
        rows=[]
        for key,s in self.game.data['buildings'].items():
            benefits=[]
            if s['army_capacity']:benefits.append(f'{s["army_capacity"]} soldiers')
            if s['export_capacity']:benefits.append(f'{s["export_capacity"]} export')
            if s['craft_levels']:benefits.append('Craft modifier')
            rows.append((key,(s['name'],p['buildings'].get(key,0),s['workforce'],s['workers'],s['output'],s['upkeep'],s['cost'],', '.join(benefits))))
        self.fill(self.buildings,rows)

    def refresh_routes(self):
        source=self.source_id();self.auto.set(not self.game.data['regions'][source]['player_controlled']);report=self.game.forecast();rows=[]
        for key,r in self.game.data['routes'].items():
            if r['source']!=source:continue
            v=report['routes'][key]
            rows.append((key,(self.game.data['regions'][r['target']]['name'],r['share'],r['direction_bonus']*100,r['transport_cost']*100,r['risk']*100,f'{v["factor"]:.2%}',f'{v["offered"]:.3f}',f'{v["accepted"]:.3f}',f'{v["profit"]:+.3f}')))
        self.fill(self.routes,rows);self.select_route()

    def select_route(self):
        if not self.routes.selection():return
        r=self.game.data['routes'][self.routes.selection()[0]]
        for key,var in self.route_vars.items():var.set(r[key] if key=='share' else r[key]*100)

    def action(self, fn):
        try:fn();self.refresh()
        except (ValueError,KeyError,OSError,tk.TclError) as error:messagebox.showerror('Prototype action',str(error),parent=self.root)

    def build(self, delta):
        if self.buildings.selection():self.action(lambda:self.game.build(self.selected_province(),self.buildings.selection()[0],delta))

    def population(self):
        self.action(lambda:self.game.set_population(self.selected_province(),self.urban.get(),self.rural.get()))

    def change_auto(self):
        self.game.data['regions'][self.source_id()]['player_controlled']=not self.auto.get();self.refresh()

    def change_route(self):
        if not self.routes.selection():return
        def apply():
            data=deepcopy(self.game.data);r=data['routes'][self.routes.selection()[0]]
            for key,var in self.route_vars.items():r[key]=var.get() if key=='share' else var.get()/100
            self.game=Economy(data)
        self.action(apply)

    def change_demand(self):
        def apply():
            data=deepcopy(self.game.data);data['rules']['demand_per_1000']=self.demand.get();self.game=Economy(data)
        self.action(apply)

    def advance(self, count=1):
        for _ in range(count):
            report=self.game.advance();line=f'Month {self.game.data["month"]}: '+', '.join(f'{k} {v:+.4f}' for k,v in report['income'].items())
            self.history.append(line)
            for key,row in report['routes'].items():
                if row['accepted']:self.history.append(f'  {key}: exported {row["accepted"]:.4f}, returned {row["returned"]:.4f}, delta {row["profit"]:+.4f}')
        self.history=self.history[-120:];self.refresh()

    def render_ledger(self):
        text=('RULES\nPopulation = simplified employable population; no age structure or individual pop needs.\n'
              'Net output = buildings output - population upkeep - building upkeep.\n'
              'Trade factor = max(0, 1 + source craft bonus - destination craft bonus\n'
              '                   + direction bonus - transport cost) * (1 - risk).\n'
              'Treasury change = net output + accepted exports * (factor - 1).\n'
              'Export principal is already in net output and is NEVER credited twice.\n'
              'Demand and export capacity apply to base ducat value, not physical goods.\n'
              'Incoming trade cannot fund another export in the same or following month.\n'
              'Risk uses expected loss, not random incidents. Route coefficients are illustrative.\n\n'
              'Try: build armories versus workshops; add merchant offices; lower demand;\n'
              'compare a safer nearby route with a longer route offering a bigger premium.\n\nLEDGER\n')
        self.ledger.configure(state='normal');self.ledger.delete('1.0','end');self.ledger.insert('end',text+'\n'.join(self.history));self.ledger.configure(state='disabled')

    def reset(self):
        self.game=Economy.scenario();self.history=[];self.demand.set(self.game.data['rules']['demand_per_1000']);self.refresh()

    def save(self):
        path=filedialog.asksaveasfilename(parent=self.root,defaultextension='.wctrade',filetypes=[('Trade prototype','*.wctrade')])
        if path:self.action(lambda:self.game.save(path))

    def load(self):
        path=filedialog.askopenfilename(parent=self.root,filetypes=[('Trade prototype','*.wctrade')])
        if path:
            def apply():
                self.game=Economy.load(path);self.history=[];self.demand.set(self.game.data['rules']['demand_per_1000'])
            self.action(apply)


if __name__=='__main__':
    root=tk.Tk();App(root);root.mainloop()
