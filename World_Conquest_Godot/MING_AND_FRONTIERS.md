# Ming and the frontiers

This update runs on the expanded East Asia campaign in the v301 Windows project. Start a new game to see the revised guards and barracks. Loading an existing save keeps its armies and ownership.

## Governing the empire

Open **Mandate of Heaven → Imperial reserves**. Compare the court's own treasury, residents, reserve manpower and troops with the combined totals. The opening campaign assigns 3,200 of 30,000 soldiers to the throne. Its territories contain 9,268,900 of the empire's 60,003,550 residents. These are scenario values.

The sixteen regional administrations retain their own accounts and armies. Five office types differentiate princes, military guards, native chieftaincies, civil districts and coastal commissions. The existing tributary treaty stores their relationship to the throne. Foreign tributaries keep their own rules. A district's office, distance, military position, imperial authority and orders influence its willingness to cooperate. A district over 50 Liberty Desire withholds dues. Occupied seats and resistance also reduce monthly Mandate.

Open **Council** beside a district to choose a charge for the next 365 days. The Emperor pays 2 Mandate. A local player can pay 25 gold for their own district. The imperial AI leaves a human governor's choice open.

| Charge | Dues | Liberty Desire | Unrest | Hiring |
| --- | ---: | ---: | ---: | ---: |
| Open granaries | −4 pp | −9 | −3 | — |
| Muster guards | −2 pp | +4 | +1 | −15% |
| Audit registers | +4 pp | +6 | +2 | — |

The throne can request **silver or manpower** once every 365 days for 4 Mandate. War, occupation or resistance can prevent deliveries. Each contributor protects at least 50 gold or three months of army upkeep, whichever is higher, and keeps at least 200 men or half its manpower capacity. The court can draw 5–15% of each eligible surplus before a distance penalty. Manpower is capped by the space left at court. Contributors lose exactly what arrives and gain 4 points of Liberty Desire for a year. A new emperor inherits the waiting period. The last reform unifies the registers, raising crown income by 5% and reducing internal Liberty Desire by 6 points. Local armies and land stay under local command.

The campaign represents administrative friction through playable regional commands. They are a game abstraction of the [military and administrative institutions of the Ming](https://www.cambridge.org/core/journals/journal-of-chinese-history/article/why-military-institutions-matter-for-ming-history/B3C345236C8588E708C661758D2DED51). The [Jingnan succession struggle](https://uw.manifoldapp.org/read/perpetual-happiness/section/c8345092-5fea-4075-98ae-d73d6cd832cd) increases pressure in Yan through 1402 under the opening throne. The outcome remains open.

## Northern frontier

In 1400, fourteen guarded passes carry a defensive grade. The other 81 surveyed sites serve as watch posts without a continuous curtain. The model introduces early stretches in the northeast from 1436, longer sections from 1465 and stronger works in 1522 and 1567. The dates compress construction into regional stages based on [research on the Ming frontier](https://www.nature.com/articles/s40494-024-01198-1). The site count and precise grading are scenario choices. Local control, a fort, residents, garrison status and sabotage determine whether a post works. Sight controls which posts appear.

## Roads, expeditions and shipping

A road requires inhabited, administered land along its surveyed connections. Neutral and abandoned provinces lose road benefits and cart traffic. Marching on open ground and established ferry crossings remain possible. **Penguinland** appears over Antarctica at a distance.

Choose **Send settlers** in a neutral province. An Adventurer needs a controlled land approach or a suitable coastal connection. The target starts at 120 plus five times the square root of the local population, rounded up. The quote includes terrain, sea travel and policy. Settlers move from an actual source population. Existing commitments count against available households. A new dispatch must leave half the rural population and at least 100 residents at home. Control and a core follow completion, then authority recovers. Historic compacts in old saves keep their original terms and can be withdrawn.

The AI reviews up to 32 source provinces and 12 candidate quotes per review. It can support one active colony and reserves 25 gold plus three months of projected losses. It limits each departure to one third of the donor's rural population.

In **Markets**, look for the gold and turquoise sea lanes. Review the diamond marker and hover over the destination in **Trade Routes** to see the passage, ports, risk and freight effects in the expected profit. The chart has 107 passages, including 59 inter-market sea connections and 48 local services. Eight more historical overland corridors use surveyed roads. The Beiping–Nanjing canal bonus begins in 1415. Seasonal wind, occupation, war and harbor availability change the offer. Shipping in unseen cells stays hidden. An active export uses one merchant under v301 Agent Corps rules. See the [maritime notes and sources](data/regions/frontier/MARITIME_HISTORY.md) for geography and historical limits.

## Maintenance

The launcher uses the bundled extension and baked map files. For data changes follow [the regional build order](REGIONAL_REBUILD_PIPELINE.txt). The road binder uses the Python standard library. The fleet compiler also needs NumPy, Shapely and SciPy plus the existing map build dependencies. Rebuild the extension after changing native tables. The [validation notes](reports/VALIDATION_V301_MING.txt) distinguish short probes, time jumps and continuous simulation.
