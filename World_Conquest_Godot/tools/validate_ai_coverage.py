"""Fail when a new native command lacks an explicit AI integration decision."""
import json
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def validate(source=None, catalog=None):
    source = source if source is not None else (ROOT / 'native/simulation.hpp').read_text(encoding='utf-8')
    catalog = catalog if catalog is not None else json.loads((ROOT / 'data/content/ai_capabilities.json').read_text(encoding='utf-8'))
    commands = set(re.findall(r'command\s*==\s*"([a-z_]+)"', source))
    missing = commands - catalog['commands'].keys()
    if missing:
        raise ValueError('AI integration decisions missing for: ' + ', '.join(sorted(missing)))
    for name in commands:
        entry = catalog['commands'][name]
        if entry['kind'] not in ('planner', 'interface') or not entry['implementation'].strip():
            raise ValueError('Invalid AI integration entry: ' + name)
    return len(commands)

if __name__ == '__main__':
    print('PASS AI integration registry:', validate(), 'commands classified; behavior is verified separately by native fixtures.')
