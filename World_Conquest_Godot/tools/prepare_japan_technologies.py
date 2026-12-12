"""Compile the Japanese research catalogue and actual shared land borders.
Run with: python tools/prepare_japan_technologies.py [--check]
"""
import csv
from pathlib import Path
import json
import sys
from prepare_campaign_previews import border_edges, is_water

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/content/japan_technologies.json"
SOURCE = ROOT / "tools/source/japan_1400_1600_technologies.csv"
INTS = {"schema_version","tier","research_cost_points","available_from_year","optional_capstone"}
NUMBERS = {"innovation_monthly_chance_pct","neighbor_innovation_bonus_pp",
           "technology_diffusion_monthly_chance_pct","effect_1_value","effect_2_value"}


def compile_catalog():
    with SOURCE.open(encoding="utf-8-sig",newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        for field in ("mechanics_hu","historical_note_hu","source_urls"):
            row.pop(field)
        for field in INTS:
            row[field] = int(row[field])
        for field in NUMBERS:
            row[field] = float(row[field] or 0)
        row["prerequisites_all"] = [s.strip() for s in row["prerequisites_all"].split(";") if s.strip()]
    ids = {row["id"] for row in rows}
    assert len(rows) == len(ids) == 120
    techs = {r["id"] for r in rows if r["type"]=="technology"}
    assert len(techs)==40 and sum(r["research_cost_points"] for r in rows)==501500
    for row in rows:
        assert set(row["prerequisites_all"]) <= techs
        if row["type"]=="innovation":
            assert row["parent_technology_id"] in techs and row["research_cost_points"]==0
    world = json.loads((ROOT/"data/scenarios/japan_1400/map.json").read_text(encoding="utf-8-sig"))
    provinces = world["provinces"]
    borders = {tuple(sorted((a,b))) for coords,a,b in border_edges(world)
               if a and b and a!=b and coords[:2] != coords[2:]
               and not is_water(provinces[a]) and not is_water(provinces[b])}
    return {"entries":rows, "land_borders":sorted(borders)}


if __name__=="__main__":
    data = compile_catalog()
    output = json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n"
    if "--check" in sys.argv:
        assert OUT.read_text(encoding="utf-8") == output
    else:
        OUT.write_bytes(output.encode("utf-8"))
    print(len(data["entries"]),"entries,",len(data["land_borders"]),"land connections")
