"""Focused central-art, exact-case reference and unchanged research-model checks."""
import ast
import json
from pathlib import Path
import re
import subprocess
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ART = {".png", ".jpg", ".jpeg", ".svg", ".webp", ".ttf", ".otf", ".ico"}

def main():
    checks = 0
    def check(ok, label):
        nonlocal checks
        if not ok: raise AssertionError(label)
        checks += 1
    actual = set()
    for folder in ("Assets", "ui", "map", "native", "data", "editor", "tools"):
        actual.update(p.relative_to(ROOT).as_posix() for p in (ROOT / folder).rglob("*") if p.is_file())
    check("Assets" in {p.name for p in ROOT.iterdir()} and "assets" not in {p.name for p in ROOT.iterdir()}, "Canonical directory case")
    outside = [p for p in actual if Path(p).suffix.lower() in ART and not p.startswith("Assets/")]
    check(not outside, f"Art still outside Assets: {outside}")
    refs = 0
    missing = []
    for name in actual:
        p = ROOT / name
        if p.suffix not in {".gd", ".gdshader", ".tscn", ".tres", ".json", ".hpp", ".cpp"}: continue
        text = p.read_text(encoding="utf-8-sig")
        check(name == "ui/asset_paths.gd" or "res://assets/" not in text, f"Old art directory in {name}")
        if name.startswith("tools/"): continue  # These also name screenshots and deliberate missing-asset fixtures.
        for value in re.findall(r'''res://([^"'\n]+)''', text):
            if Path(value).suffix.lower() not in ART or any(x in value for x in ('+', '<', '>', '%')): continue
            if value.startswith("reports/") or (value.startswith("map/") and value.endswith("_preview.png")): continue
            refs += 1
            if value not in actual: missing.append((name, value))
    # Explicit future/custom filename examples may be missing; authored current
    # art references must resolve with Linux-safe case.
    allowed = {"Assets/ui/terrain/<terrain>-<vegetation>.png"}
    missing = sorted(set((f, v) for f, v in missing if v not in allowed))
    (ROOT / "reports/v281_art_reference_audit.json").write_text(json.dumps({"static_references": refs, "missing": missing}, indent=2) + "\n", encoding="utf-8")
    check(not missing, f"Missing static art references (see report): {missing[:8]}")
    for name in actual:
        if name.startswith("tools/") and name.endswith(".py"): ast.parse((ROOT / name).read_text(encoding="utf-8-sig"), filename=name)
    check(True, "Offline Python tools compile after relocation")
    original = json.loads(subprocess.check_output(["git", "show", "HEAD:World_Conquest_Godot/data/content/japan_technologies.json"], cwd=ROOT, text=True, encoding="utf-8"))
    current = json.loads((ROOT / "data/content/japan_technologies.json").read_text(encoding="utf-8"))
    def model(d): return [{k: v for k, v in row.items() if not k.startswith(("name_", "description_", "effects_"))} for row in d["entries"]]
    check(model(original) == model(current), "Research IDs, costs, effects and prerequisites unchanged")
    check({k: v for k, v in original.items() if k != "entries"} == {k: v for k, v in current.items() if k != "entries"}, "Research companion geography unchanged")
    words = re.compile(r"\b(japan(?:ese)?|ashigaru|yari|koku|taiko|clan)\b", re.I)
    check(not [(e["id"], k) for e in current["entries"] for k in ("name_en", "description_en") if words.search(e.get(k, ""))], "Global English research wording")
    for name in ("global_research_1_v281.png", "global_research_2_v281.png"):
        with Image.open(ROOT / "Assets/backgrounds" / name) as image: check(image.size == (1536, 1024), "Research atlas dimensions")
    with Image.open(ROOT / "Assets/ui/location_icons/capital.png") as icon: check(icon.mode == "RGBA" and icon.size == (96, 96), "Capital badge is an antialiased PNG")
    print(f"v281 art: {checks} checks passed; {refs} exact-case static art references")

if __name__ == "__main__": main()
