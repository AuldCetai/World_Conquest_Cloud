"""One-off, checked relocation of Godot art and its current consumers.

Run from any directory. Historical reports/baseline hashes remain evidence.
Git mv records case-only renames correctly for Linux/cloud checkouts.
"""
from pathlib import Path
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "Assets"
SOURCES = {
    **{f"data/regions/frontier/{name}.png": f"Assets/terrain/frontier_sources/{name}.png"
       for name in ("glades", "larch", "north_relief", "philippines_relief", "taiwan_relief", "vietnam_relief")},
    **{f"data/regions/ryukyu/{name}.png": f"Assets/terrain/ryukyu_sources/{name}.png" for name in ("flora", "gusuku")},
    "data/scenarios/japan_1400/source_geography/japan_dem_z8.png": "Assets/source_geography/japan_dem_z8.png",
    "tools/art_sources/japanese_settlement_materials.jpg": "Assets/source_art/japanese_settlement_materials.jpg",
}
TEXT = {".gd", ".gdshader", ".tscn", ".tres", ".json", ".py", ".ps1", ".cmd", ".bat", ".sh", ".hpp", ".h", ".cpp", ".godot", ".import", ".txt", ".md", ".cfg", ".ini"}

def git(*args):
    subprocess.run(["git", *args], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)

def move(old, new):
    source, target = ROOT / old, ROOT / new
    # All recursive/case moves stay inside the explicitly named product root.
    for path in (source, target): path.resolve().relative_to(ROOT.resolve())
    if not source.exists():
        if target.exists(): return
        raise FileNotFoundError(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        # Some old import sidecars were already missing before this task.
        # Preserve that worktree state while renaming their indexed paths.
        repo = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=ROOT, text=True).strip())
        prefix = source.relative_to(repo).as_posix() + "/"
        replacement = target.relative_to(repo).as_posix() + "/"
        entries = subprocess.check_output(["git", "ls-files", "--stage", "--full-name", "-z", "--", old], cwd=ROOT)
        updates = bytearray()
        for entry in entries.split(b"\0"):
            if not entry: continue
            header, raw = entry.split(b"\t", 1)
            mode, blob, stage = header.split()
            name = raw.decode("utf-8")
            if stage != b"0" or not name.startswith(prefix): raise RuntimeError("Unexpected indexed art path")
            new_name = replacement + name[len(prefix):]
            updates.extend(b"0 " + b"0" * 40 + b"\t" + raw + b"\0")
            updates.extend(mode + b" " + blob + b"\t" + new_name.encode("utf-8") + b"\0")
        source.rename(target)
        subprocess.run(["git", "update-index", "-z", "--index-info"], cwd=repo, input=updates, check=True)
        return
    git("mv", "--", old, new)

def main():
    names = {p.name for p in ROOT.iterdir() if p.is_dir()}
    if "assets" in names:
        if "Assets" in names: raise RuntimeError("Both assets and Assets exist; inspect before merging")
        move("assets", "_art_case_move_v281")
        move("_art_case_move_v281", "Assets")
    for old, new in SOURCES.items():
        move(old, new)
        if (ROOT / (old + ".import")).exists(): move(old + ".import", new + ".import")
    changed = []
    for folder in ("ui", "map", "native", "editor", "data", "tools", "Assets"):
        for path in (ROOT / folder).rglob("*"):
            if not path.is_file() or path.suffix not in TEXT: continue
            if path.name == Path(__file__).name: continue
            original = path.read_text(encoding="utf-8-sig")
            text = original
            for old, new in SOURCES.items():
                text = text.replace(old, new).replace(old.replace("/", "\\"), new.replace("/", "\\"))
            text = text.replace("res://assets/", "res://Assets/")
            text = re.sub(r"(?<![\w/\\])assets/", "Assets/", text)
            # Runtime/tool expressions such as ROOT / 'assets'. Upstream Python
            # source-only references are handled separately by their callers.
            text = text.replace('"assets"', '"Assets"').replace("'assets'", "'Assets'")
            if text != original:
                path.write_text(text, encoding="utf-8", newline="\n")
                changed.append(path.relative_to(ROOT).as_posix())
    for name in ("README.txt", "MEMORY.md", "CHANGELOG.txt", "project.godot"):
        path = ROOT / name
        text = path.read_text(encoding="utf-8")
        text = text.replace("assets/", "Assets/")
        path.write_text(text, encoding="utf-8", newline="\n")
    output = ROOT / "reports/art_relocation_v281.json"
    output.write_text(json.dumps({"directory": "Assets", "source_moves": SOURCES, "updated_files": changed}, indent=2) + "\n", encoding="utf-8")
    print(f"Art relocated; {len(changed)} text consumers/import records updated")

if __name__ == "__main__": main()
