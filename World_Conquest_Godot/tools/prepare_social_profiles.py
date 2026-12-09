"""Authored population setup only; never edits geography, IDs or ownership.

Run explicitly after changing data/content/social_status_1400.json. Not a runtime
save migrator. Culture fallback uses nearest known land in the same country
first, then nearest known land. Every fallback is recorded for review.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def prepare():
    rules = json.loads((ROOT / "data/content/social_status_1400.json").read_text(encoding="utf-8"))
    report = {}
    for campaign in ("world_1400", "north_america", "japan_1400"):
        path = ROOT / "data/scenarios" / campaign / "map.json"
        world = json.loads(path.read_text(encoding="utf-8"))
        provinces = world["provinces"]
        def land(p):
            return p.get("habitable", False) and not p.get("water", False) and p.get("terrain") not in ("Ocean", "Sea Zone")
        known = []
        changed = []
        for key, p in provinces.items():
            d = p.setdefault("demographics", {})
            cultures = d.get("cultures", {})
            removed = [name for name in cultures if name.startswith("Uninhabited")]
            for name in removed:
                del cultures[name]
            total = sum(cultures.values())
            if total > 0:
                if removed:
                    d["cultures"] = {name: share * 100 / total for name, share in cultures.items()}
                if land(p):
                    known.append((key, p))
            if removed:
                changed.append({"province": key, "removed": removed})
        for key, p in provinces.items():
            d = p["demographics"]
            if not land(p):
                continue
            if not d.get("cultures", {}):
                candidates = [(k, q) for k, q in known if q["owner"] == p["owner"]] or known
                source, nearby = min(candidates, key=lambda item: (item[1]["x"] - p["x"]) ** 2 + (item[1]["y"] - p["y"]) ** 2)
                d["cultures"] = dict(nearby["demographics"]["cultures"])
                changed.append({"province": key, "culture_source": source, "approximation": True})
            nomad = 0.0
            for culture, weight in d["cultures"].items():
                share = rules["nomad_culture_shares"].get(culture, 0)
                if p.get("terrain") == "Desert":
                    share = max(share, rules["desert_culture_shares"].get(culture, 0))
                nomad += weight * share / 100
            d["social_profile"] = {"elite_share": rules["elite_share"], "nomad_share": round(min(.9, nomad), 6)}
        path.write_text(json.dumps(world, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        report[campaign] = changed
    output = ROOT / "reports/social_setup_v241.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print({name: len(items) for name, items in report.items()})


if __name__ == "__main__":
    prepare()
