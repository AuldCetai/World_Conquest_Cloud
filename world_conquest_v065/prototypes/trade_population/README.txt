POPULATION & DUCAT TRADE p001 - ISOLATED TEST VERSION
2026-12-08. Main game remains v231 / save format 79, with its existing economy.

Start: Run_Trade_Population_Prototype.bat in the product directory.
Direct: python prototypes/trade_population/app.py (Python 3.10+ and native Tk).
Portable: Run_Prototype.bat inside this prototype folder uses your installed
Python. The product-level launcher uses the existing renderer virtual environment.
The model/UI use only the standard library, no game-runtime or map imports.
No main map/data/assets/save files are read or written. No economic replacement
is installed. Closing discards unsaved work. The other religious prototype stays
separate. Scenario.json is the sole initial balance/scenario source.

Read ANALYSIS.txt for interpretation, formulas, trade-offs and limitations.
This is a three-market laboratory, not a fork of the full playable grand strategy
campaign. Sweden/Denmark/England and market names are illustrative examples.

Try these experiments
1. Select the Baltic example: gross 5, upkeep 3, net 2. Compare another ten urban
   workshop levels against one armory. They compete for the same 1,000 free jobs.
2. Add merchant offices after freeing/increasing urban workforce. Their upkeep
   raises export capacity but is worthwhile only if trade profit covers it.
3. In Markets & trade, compare Baltic -> Straits with Baltic -> England. The
   more distant route has a larger direction bonus but higher transport/risk.
   Manual allocations for a source total at most 100%. Change one down before
   increasing the other. AI ignores manual shares and avoids expected losses.
4. Lower Demand / 1,000 people (e.g. .001). Observe competing routes' accepted
   amounts fall. Unsold offers remain local; they do not disappear or pay twice.
5. Advance months and inspect the ledger. Only monthly trade PROFIT/LOSS adjusts
   the underlying net production. Saved treasury does not increase trade pools.
6. Urban/rural population fields use increments of 1,000 but accept whole-person
   values. Remove staffed buildings before reducing population below employment.
7. Reset at any time. Save/load optional .wctrade sessions, a separate format.
   Never select a .wcgame file: it is rejected and cannot be overwritten by Save.

Data modding
Buildings define workforce, workers/level, ducat output/upkeep/build cost, army
capacity, export capacity and craft modifiers. Province building levels must fit
shared staffing pools. Regions hold centres and AI/manual allocation settings.
Routes explicitly connect centres and define shares, direction bonus, transport
cost and risk. Rules tune population upkeep, demand and craft caps. All output,
upkeep, trade volumes and risk periods are MONTHLY. Construction is immediate;
AI chooses routes only, not buildings. No demographics, real goods/needs, price
discovery, warfare, transport-path simulation or main-game integration yet.

Focused checks
  python -m unittest discover -s tests -p test_trade_population.py -v
  python prototypes/trade_population/smoke_gui.py
Native Tk checks use the renderer venv on Windows; no GL test is relevant here.
See VALIDATION_P001.json / VALIDATION_GUI_P001.json for actual evidence.
Snapshot: World_Conquest_Trade_Prototype_p001.zip contains this complete prototype,
scenario, analysis, launchers and focused tests, without the main game's assets.
Balance/fun acceptance needs player testing; no whole-game speed claim.

Removal
Remove prototypes/trade_population/, Run_Trade_Population_Prototype.bat and
tests/test_trade_population.py; remove its documentation pointers if desired.
No runtime hook or main save conversion needs to be undone.
