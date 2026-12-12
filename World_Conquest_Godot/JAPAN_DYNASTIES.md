# Japan Dynasties

Start a Japan campaign and press **F9** or select **Clan**. The same pages are under **Country → Household**. The game adds the household register to existing Japanese campaigns when they load. Older saves keep their original people and family records. Generated relatives, ratings and painted portraits are game interpretations. The family tree distinguishes scenario entries from simulated relatives.

## Succession

A confirmed heir takes priority. Otherwise the oldest eligible child comes first, then an eligible relative from another branch. Adoption is shown separately from biological parentage. Open **Family tree** to search by name or role and follow marriages, children and branches.

- Confirm an heir for 15 gold. The council normally waits a year before changing a living nominee.
- A ruler aged 26 or older can adopt one ten-year-old for 90 gold. The ward becomes the confirmed heir.
- A ruler under 16 has a regent. Replace that regent with an eligible adult for 15 gold. The regency ends at the monthly review when the ruler has turned 16.
- From age 50, voluntary retirement costs 50 gold and passes the seal to an heir aged 18 or older without a legitimacy loss.
- On death, succession costs 4 legitimacy for a direct child or adopted ward, 7 for a confirmed branch heir, or 13 and 3 stability for an unconfirmed branch heir. With no suitable survivor the council finds a new relative at a cost of 24 legitimacy and 8 stability.
- **Education** takes one year and costs 30 gold per course. A young ruler or heir can start before turning 16 and complete two courses. Each adds one point to a chosen skill, up to 6.

## Marriage and legacy

A single adult ruler or heir aged 18 or older may marry a simulated relative from another house at peace with the clan and with nonnegative opinion. The ceremony costs 35 gold. The partner's house receives 10 gold. The marriage adds 3 legitimacy and 20 opinion. A ten-year pact adds 2 opinion each January. Going to war ends the pact immediately and costs both sides 5 legitimacy. When there is no other dynasty a local match can continue the family without a pact.

Under **Legacy**, inspect the founding tradition and January benefits. Each house starts with 10 renown. At 30 renown it can permanently choose 20 gold, 2 prestige or up to 300 manpower every year. After that, convene the elders for 20 renown to gain up to 3 stability once every five years. A shrine festival costs 60 gold and adds up to 12 legitimacy and 2 prestige every three years. At the January review, legitimacy of 80 or more brings 1 stability. Below 40 it costs 3 stability. **Chronicle** keeps the last 48 household entries.

## Character effects

**Council** explains each active contribution and shows the sum used by the game. Skill 3 is neutral for family duties. Each point above it adds the values below. Each point below it reverses them.

| Skill | At full influence |
| --- | --- |
| ADM | +1.5% income |
| DIP | +1% trade income modifier and 0.05 extra infamy removed per month |
| MIL | −1.5% army upkeep |

The ruler or regent has full influence. A consort counts at 40% and an heir aged 16 or older at 20%. A person filling two family roles contributes only once. An employed advisor serving as regent sets aside the specialist bonus until leaving office. Manage up to three advisors in **Overview**. A steward adds (1 + ADM)% income, a negotiator removes 0.05 × (1 + DIP) additional infamy per month and a quartermaster reduces army upkeep by (1 + MIL)%. These modify the relevant parts of the budget. The difference in monthly net gold also depends on taxation, eligible trade, maintenance and other modifiers.

Every January the reigning officeholder also contributes 2 gold per ADM and up to 25 manpower per MIL. DIP of 4 grants 1 prestige, and DIP of 5 adds 1 renown. The starting tradition and any permanent legacy are included in the annual projection. The country picker shows the founding tradition before play.

## Commanders and ports

Generals advance through five ranks at 0, 18, 50, 100 and 180 experience. Surviving a battle day, leading a phase and winning a battle contribute experience. The second rank activates a personal trait. Higher ranks improve resilience and command preference. Nearby scouts, forts and friendly information affect estimates. Unseen battle participants stay hidden.

**Court → Maritime Command** handles Harbor construction, appointments and port orders. Patrols use MIL, escorts use DIP and fishing uses ADM. See [Maritime Command](JAPAN_MARITIME.md) for commissions, monthly costs and effects. Port orders simulate local operations without independent fleet movement.

## Presentation

The Japanese map retains its political palette and picking geometry. Roads, bridges, harbors, academy buildings, tree crowns and wave highlights use filtered edges. The river renderer rounds bends between surveyed points and preserves crossing segments, flow stations, lake outlets and confluences. The nation picker filters only displayed imagery. Selection still reads the original province IDs.

All new portraits and illustrations were made with the built-in OpenAI ImageGen tool. The six sheets contain 48 court portraits, eight commander illustrations, eight household scenes and four port scenes. Portrait variants may be reused and change with role and age.
