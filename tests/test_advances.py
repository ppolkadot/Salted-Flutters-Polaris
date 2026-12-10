"""Independent regression: the Type 2 renderer must agree with OpenType hmtx."""
from pathlib import Path
import os
import unittest

from fontTools.misc.psCharStrings import T2WidthExtractor
from fontTools.ttLib import TTFont

ROOT = Path(os.environ.get("POLARIS_FONT_DIR", Path(__file__).resolve().parents[1]))


class AdvanceTests(unittest.TestCase):
    def test_typical_letters_have_their_intended_advance_in_every_style(self):
        faces = sorted(ROOT.glob("SaltedFluttersPolaris-*.otf"))
        self.assertEqual(len(faces), 18)
        for path in faces:
            with self.subTest(face=path.stem), TTFont(path) as font:
                top = font["CFF "].cff.topDictIndex[0]
                cmap = font.getBestCmap()
                measured = {}
                for character in " inmMWá":
                    name = cmap.get(ord(character))
                    self.assertIsNotNone(name, f"{character!r} is absent")
                    char = top.CharStrings[name]
                    private = char.private
                    extract = T2WidthExtractor(
                        getattr(private, "Subrs", []), char.globalSubrs,
                        private.nominalWidthX, private.defaultWidthX, private,
                    )
                    extract.execute(char)
                    measured[character] = extract.width
                    self.assertEqual(extract.width, font["hmtx"].metrics[name][0], repr(character))
                self.assertLess(measured["i"], measured["W"])


if __name__ == "__main__":
    unittest.main()
