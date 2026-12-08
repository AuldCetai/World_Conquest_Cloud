"""Launch the current World Conquest configuration editor."""
import sys,tkinter as tk
from core.world_editor_ui import MapEditor
if __name__=='__main__':
    root=tk.Tk();__import__("core.graphics_lab_ui",fromlist=["apply_theme"]).apply_theme(root);MapEditor(root,sys.argv[1] if len(sys.argv)>1 else None);root.mainloop()
