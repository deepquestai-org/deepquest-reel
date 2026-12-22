import json
import unittest
from pathlib import Path

from scripts.remix import timeline


class RemixTest(unittest.TestCase):
    def test_coffee(self):
        for filename, duration in [('reference.json', 67), ('cuts.json', 301)]:
            shots = json.loads((Path('examples/coffee') / filename).read_text())
            beats = timeline(shots, duration)
            self.assertEqual([beat['start'] for beat in beats], [0, 1.5, 3.5, 5.5])
            self.assertEqual([beat['end'] for beat in beats], [1.5, 3.5, 5.5, 8])

    def test_invalid_edits(self):
        base = {'start': 0, 'end': 5, 'caption': 'Fill the cup'}
        for change in [dict(start=6), dict(end=3), dict(end=16), dict(focus=1.1),
                       dict(end=False), dict(start=float('nan')), dict(caption='{text}')]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                timeline({'shots': [base | change]}, 10)
        with self.assertRaises(ValueError):
            timeline({'shots': [base, base]}, 10)
