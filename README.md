# Salted-Flutters-Polaris

ppolkadot main font family, currently under development.

## Glyph advance repair

The original files declared proportional widths in the OpenType `hmtx` table while many Type 2 charstrings fell back to one CFF default width. Windows Edge reproduced this as the same advance for `i` and `W`. The repair makes the charstring widths agree with the existing `hmtx` values; it does not change the glyph outlines, hint commands, subroutines, font names, license, or layout tables.

Verified all 259,830 glyphs across 18 styles; 246,760 widths required repair. In Edge at 20 px, Regular `i` and `W` went from 23.42 px each to 4.12 and 18.48 px. Edge also verified proportional advances in Semibold, Bold and Bold Italic, including an accented glyph.

With Python and the pinned developer dependencies installed, run the regression and full width audit:

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests
python tools/fix_cff_advances.py --check
```

To reproduce the repair from the original checkout at `e4d7c2f`, use a separate, empty output directory:

```sh
python tools/fix_cff_advances.py --input path/to/original --output path/to/repaired
python tools/verify_cff_repair.py path/to/original path/to/repaired
```
