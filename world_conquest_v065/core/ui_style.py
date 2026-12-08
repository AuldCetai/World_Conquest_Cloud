"""Scoped atlas-style Finance prototype; commands and layout stay authoritative."""
PANEL='#192530'
INK='#eee5d1'
BRONZE='#c6ad77'


def style_finance_panel(panel):
    from tkinter import ttk
    style=ttk.Style(panel)
    style.configure('Atlas.Treeview',background=PANEL,fieldbackground=PANEL,foreground=INK,rowheight=25,font=('Arial',9))
    style.configure('Atlas.Treeview.Heading',font=('Arial',9,'bold'))
    def apply(widget):
        kind=widget.winfo_class()
        if kind in ('Frame','Labelframe'):widget.configure(bg=PANEL)
        elif kind=='Label':widget.configure(bg=PANEL,fg=INK,font=('Arial',9))
        elif kind=='Button':
            widget.configure(bg='#31424d',fg=INK,activebackground='#4a5c65',activeforeground='#ffffff',
                relief='flat',borderwidth=0,font=('Arial',9,'bold'),padx=10,pady=6,cursor='hand2',disabledforeground='#87908b')
        elif kind in ('Checkbutton','Scale'):widget.configure(bg=PANEL,fg=INK,activebackground=PANEL)
        elif kind=='Text':widget.configure(bg='#111c26',fg=INK,insertbackground=INK,highlightthickness=1,highlightbackground='#4b514b')
        elif kind=='Canvas':widget.configure(bg='#111c26',highlightbackground='#4b514b')
        elif kind=='Treeview':widget.configure(style='Atlas.Treeview')
        for child in widget.winfo_children():apply(child)
    apply(panel)
