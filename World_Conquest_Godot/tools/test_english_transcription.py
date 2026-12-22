"""Focused authored-content coverage checks for English display transcription."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class EnglishTranscription(unittest.TestCase):
    def test_current_content_letters_have_transcriptions(self):
        table = json.loads((ROOT / 'data/localization/english_transcription.json').read_text(encoding='utf-8'))['characters']
        paths = [ROOT / 'data/scenarios/japan_1400/campaign_frontier.json']
        paths += sorted((ROOT / 'data/content').glob('*.json'))
        letters = set()
        def values(node):
            if isinstance(node, dict):
                for value in node.values():
                    values(value)
            elif isinstance(node, list):
                for value in node:
                    values(value)
            elif isinstance(node, str):
                letters.update(c for c in node if c.isalpha() and not c.isascii())
        for path in paths:
            values(json.loads(path.read_text(encoding='utf-8-sig')))
        missing = {c for c in letters if c not in table or not table[c].isascii()}
        self.assertEqual(missing, set(), 'Add authored transcription before releasing new names')
        print(f'Audited {len(paths)} content files; {len(letters)} non-ASCII letters covered')

    def test_table_outputs_only_ascii_letters(self):
        table = json.loads((ROOT / 'data/localization/english_transcription.json').read_text(encoding='utf-8'))['characters']
        self.assertTrue(all(value.isascii() for value in table.values()))
        self.assertEqual(table['Đ'], 'D')
        self.assertEqual(table['ō'], 'o')


if __name__ == '__main__':
    unittest.main(verbosity=2)
