"""Own Tk window only. Automated interaction smoke; not manual acceptance."""
import tkinter as tk
from app import App

root = tk.Tk()
errors = []
root.report_callback_exception = lambda *args: errors.append(str(args))
try:
    app = App(root)
    root.update()
    app.buttons['preach'].invoke()
    app.advance(5)
    root.update()
    assert app.game.day == 5 and app.game.centres[0].share > 70
    app.envoy.current(1)
    app.envoy.event_generate('<<ComboboxSelected>>')
    app.destination = 1
    app.buttons['move'].invoke()
    app.advance(5)
    root.update()
    assert app.game.envoys[1].centre == 1
    app.reset()
    root.update()
    assert app.game.day == 0 and len(app.board.find_all()) > 15
    assert not errors, errors
    print('PASS: native Tk launch, preach, time, envoy selection, move, reset; no callback errors')
finally:
    root.destroy()
