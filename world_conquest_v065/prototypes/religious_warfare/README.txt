RELIGIOUS WARFARE p001 - ISOLATED PLAYABLE PROTOTYPE
2026-11-23. Main game baseline remains v164.

Launch Run_Religious_Warfare_Prototype.bat in the game directory, or run
python app.py in this folder with Python 3.10+ and Tk installed. No pip packages
are required. The prototype has no main-game imports, hooks, save migration,
network calls or persistence. Closing the window discards the session.

Two fictional movements compete at London, Paris and Toledo. Capital names,
province IDs and ownership are a read-only snapshot of the World1400 v164
country catalogue and map, verified when built. They are not live dependencies.
Starting shares, development weights, funding and religious movements are
experimental balance data, NOT historical demographics or real faith names.
Edit scenario.json while closed to change this three-centre scenario. Keep
exactly three centres and two sides; this is deliberately a small fixed slice.

PLAY
Choose either of your two envoys, then click a centre and Deploy to travel.
Other actions affect the envoy's current centre, not the selected destination.
Advance one/five days to run operations and the AI. Time never runs unattended.
Preach transfers religious share daily. Defend divides opposing preaching
pressure. Institutions permanently resist opposing influence with diminishing
returns; they do not convert people alone. Conviction falls during preaching
and defence, recovers while idle and receives +35 after withdrawal.
Debate compares conviction, institutions and local support; ties favour the
defender. The loser loses conviction and is sent home for three days. No deaths,
armies, occupations, sovereignty transfers or military war are involved.
Withdrawal cancels an operation without refund. Travel takes three days.
Both sides receive 18 funding every ten days, start with 80 and pay identical
costs/durations. AI decisions and completed operations appear in the log.
Most local support is needed to preach effectively, so early defence matters.
Highest development-weighted religious share at day90 wins. Reset to replay.

WHAT TO TEST
Can you dislodge the AI from Paris? Is defending preferable to constant attack?
Do debates and institutions create useful choices? Can withdrawal save an
overextended envoy? Is five-day advancement too coarse? Values are experimental.
This is not yet integrated with historical faith shares, clergy, access policy,
the real map renderer, trade warfare, diplomacy or the campaign calendar.
Influence resolves daily for rapid experimentation, not the proposed monthly
campaign cadence. There is no automatic performance or campaign acceptance.

REMOVE
Delete this entire prototypes/religious_warfare folder and the root
Run_Religious_Warfare_Prototype.bat launcher. The main game has no reference to
this code. Optional README/CHANGELOG pointers can be removed independently.

VALIDATION
8 focused rule tests passed; all four Python files compile. Native Tk automated
smoke passed launch, preach, advancing days, selecting second envoy, deploying,
reset and callback checks. This is not manual playtesting or visual acceptance.
No main-renderer benchmark: this package does not affect its execution path.
Main runtime/map/asset hashes checked against v164 before packaging.
Run: python -m unittest -v test_prototype
Run: python smoke_gui.py
