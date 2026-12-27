"""Current Japan selector assets only; no unrelated campaign validation."""
import unittest
from tools import test_nation_picker_preview as previews

class JapanAtlasChecks(previews.NationPickerPreviewTests):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.scenarios = [entry for entry in cls.scenarios if entry[0] == "japan_1400"]
        if len(cls.scenarios) != 1:
            raise AssertionError("Expected the maintained Japan atlas")

if __name__ == "__main__":
    unittest.main()
