"""Consistent nation-flag shortcut; ordinary clicks keep their existing action."""
def bind_diplomacy(widget,owner,open_diplomacy):
    widget.country=owner
    def activate(event):
        # Declaration/other modal menus must not keep a grab over management.
        top=widget.winfo_toplevel()
        if top.grab_current() is top:top.grab_release()
        open_diplomacy(owner)
        return 'break'
    widget.bind('<Shift-Button-3>',activate)
