"""Standalone Tk board. Run directly; never imports the World Conquest runtime."""
import tkinter as tk
from tkinter import ttk
from model import Game


class App:
    def __init__(self, root):
        self.root = root
        root.title("World Conquest - Religious Warfare p001 (isolated prototype)")
        root.geometry("1080x740")
        self.game = Game()
        self.selected = 0
        self.destination = 0
        self.status = tk.StringVar()
        ttk.Label(root, textvariable=self.status, font=("Arial", 12)).pack(pady=10)
        ttk.Label(root, text="Fictional movements at military peace. Highest development-weighted influence on day 90 wins.").pack()
        self.board = tk.Canvas(root, height=245, background="#182b38", highlightthickness=0)
        self.board.pack(fill="x", padx=12, pady=10)
        self.board.bind("<Button-1>", self.pick_centre)
        self.envoy = ttk.Combobox(root, state="readonly", width=100)
        self.envoy.pack(pady=5)
        self.envoy.bind("<<ComboboxSelected>>", lambda event: self.select_envoy())
        self.description = tk.StringVar()
        ttk.Label(root, textvariable=self.description, wraplength=1020).pack(pady=5)
        controls = ttk.Frame(root)
        controls.pack(pady=8)
        self.buttons = {}
        for action, label in [("move", "Deploy (3d, free)"), ("preach", "Preach (5d, 8)"), ("defend", "Defend (5d, 6)"), ("debate", "Debate (3d, 10)"), ("invest", "Invest (8d, 25)"), ("withdraw", "Withdraw (3d, free)")]:
            button = ttk.Button(controls, text=label, command=lambda a=action: self.order(a))
            button.pack(side="left", padx=3)
            self.buttons[action] = button
        ttk.Label(root, text="Click a centre to set destination; select an envoy above. Other actions affect its current centre.\nPreaching changes shares daily. Defence and institutions resist opponents. Debates expel the weaker envoy; ties favour defender.\nWithdrawal cancels work without refund and recovers conviction. Funding: +18 every 10 days, for both sides.").pack()
        timing = ttk.Frame(root)
        timing.pack(pady=10)
        ttk.Button(timing, text="Advance 1 day", command=lambda: self.advance(1)).pack(side="left", padx=5)
        ttk.Button(timing, text="Advance 5 days", command=lambda: self.advance(5)).pack(side="left", padx=5)
        ttk.Button(timing, text="Reset scenario", command=self.reset).pack(side="left", padx=5)
        self.message = tk.StringVar(value="Choose an envoy and operation. AI acts when you advance time.")
        ttk.Label(root, textvariable=self.message, foreground="#945020").pack()
        self.history = tk.Text(root, height=10, state="disabled", wrap="word")
        self.history.pack(fill="both", expand=True, padx=12, pady=8)
        self.render()

    def select_envoy(self):
        self.selected = self.envoy.current()
        self.render()

    def pick_centre(self, event):
        self.destination = min(2, max(0, int(event.x / max(1, self.board.winfo_width()) * 3)))
        self.render()

    def order(self, action):
        try:
            self.game.order(self.selected, action, self.destination)
            self.message.set("Order accepted. Advance time to resolve; AI uses the same costs and durations.")
        except ValueError as exc:
            self.message.set(str(exc))
        self.render()

    def advance(self, days):
        for _ in range(days):
            self.game.tick()
        self.render()

    def reset(self):
        self.game = Game()
        self.message.set("Scenario reset; no game files or saves were changed.")
        self.render()

    def render(self):
        g = self.game
        self.status.set(f"Day {g.day}/{g.config['duration']} | Dawn funds {g.money[0]} - influence {g.score(0):.1f} | Evening funds {g.money[1]} - influence {g.score(1):.1f}" + (f" | Result: {g.winner}" if g.winner else ""))
        self.envoy["values"] = [f"Envoy {i+1}: {g.centres[e.centre].name} | conviction {e.conviction:.0f} | {e.action} {e.remaining or ''}" for i,e in enumerate(g.envoys[:2])]
        self.envoy.current(self.selected)
        e = g.envoys[self.selected]
        self.description.set(f"Selected envoy {self.selected+1} at {g.centres[e.centre].name}. Destination: {g.centres[self.destination].name}. Authority: 1 (equal for all). Local support follows community share.")
        b = self.board
        b.delete("all")
        width = max(1050, b.winfo_width()) / 3
        for i,c in enumerate(g.centres):
            x = i*width+12
            b.create_rectangle(x, 8, x+width-24, 232, outline="#f4d57c" if i == self.destination else "#597183", width=3)
            b.create_text(x+12, 24, text=f"{c.name.split(' (')[0]} ({c.owner}) - weight {c.development}", anchor="w", fill="white", font=("Arial", 12, "bold"))
            b.create_text(x+12, 48, text=c.province, anchor="w", fill="#b4c4cd")
            b.create_rectangle(x+12, 65, x+width-36, 90, fill="#c181ca", outline="")
            b.create_rectangle(x+12, 65, x+12+(width-48)*c.share/100, 90, fill="#61c4bd", outline="")
            b.create_text(x+12, 108, text=f"Dawn {c.share:.1f}% / Evening {100-c.share:.1f}%", anchor="w", fill="white")
            b.create_text(x+12, 132, text=f"Institutions: {c.institutions[0]} / {c.institutions[1]}", anchor="w", fill="white")
            lines = [f"{'You' if e.side == 0 else 'AI'} {j+1}: {e.action} {e.remaining or ''} / {e.conviction:.0f} conviction" for j,e in enumerate(g.envoys) if e.centre == i]
            b.create_text(x+12, 150, text="\n".join(lines), anchor="nw", fill="#d5e5eb")
        self.history.configure(state="normal")
        self.history.delete("1.0", "end")
        self.history.insert("end", "\n".join(g.log[-60:]))
        self.history.see("end")
        self.history.configure(state="disabled")


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
