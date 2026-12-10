"""Align CFF1 Type 2 advances to the existing hmtx, without redrawing glyphs."""
import argparse
from pathlib import Path

from fontTools.misc.psCharStrings import T2WidthExtractor, encodeIntT2
from fontTools.ttLib import TTFont
from fontTools.ttLib.sfnt import SFNTWriter


class WidthLocated(Exception):
    pass


class AdvanceProbe(T2WidthExtractor):
    def __init__(self, char):
        p = char.private
        super().__init__(getattr(p, "Subrs", []), char.globalSubrs,
                         p.nominalWidthX, p.defaultWidthX, p)
        self.calls = []
        self.peak = 0

    def number(self, value):
        self.operandStack.append(value)
        self.peak = max(self.peak, len(self.operandStack))

    def execute(self, charString, **unused):
        return super().execute(charString, pushToStack=self.number)

    def op_callsubr(self, index):
        self.calls.append(("local", self.operandStack[-1]))
        return super().op_callsubr(index)

    def op_callgsubr(self, index):
        self.calls.append(("global", self.operandStack[-1]))
        return super().op_callgsubr(index)

    def popallWidth(self, evenOdd=0):
        self.explicit = bool(evenOdd ^ (len(self.operandStack) % 2))
        self.operands = tuple(super().popallWidth(evenOdd))
        raise WidthLocated


def locate(char):
    if char.bytecode is None:
        raise ValueError("Expected binary CFF1 charstring")
    probe = AdvanceProbe(char)
    try:
        probe.execute(char)
    except WidthLocated:
        return probe
    raise ValueError("Glyph has no Type 2 width-bearing instruction")


def repair(char, before, expected):
    """Preserve the exact Type 2 stream, except the optional initial width."""
    original = char.bytecode
    cut = 0
    if before.explicit:
        # Safe only for a literal initial width. This never needs to edit shared subrs.
        token, is_operator, cut = char.getToken(0)
        if is_operator or token != before.width - char.private.nominalWidthX:
            raise ValueError("Initial width is not the first literal")
    delta = expected - char.private.nominalWidthX
    if not -32768 <= delta <= 32767:
        raise ValueError("Width delta exceeds the Type 2 signed integer range")
    prefix = b"" if expected == char.private.defaultWidthX else encodeIntT2(delta)
    char.setBytecode(prefix + original[cut:])
    after = locate(char)
    if (after.width != expected or after.operands != before.operands or
            after.calls != before.calls or after.peak > 48):
        raise ValueError("Unsafe width edit: changed path/operands or exceeded the Type 2 stack")


def face(source, dest):
    with TTFont(source, recalcBBoxes=False, recalcTimestamp=False) as font:
        if "CFF " not in font or "CFF2" in font or "DSIG" in font:
            raise ValueError("Expected unsigned CFF1 OpenType")
        table = font["CFF "]
        top = table.cff.topDictIndex[0]
        metrics = font["hmtx"].metrics
        changed = 0
        for name in font.getGlyphOrder():
            char = top.CharStrings[name]
            before = locate(char)
            expected = metrics[name][0]
            if before.width != expected:
                try:
                    repair(char, before, expected)
                except ValueError as error:
                    raise ValueError(f"{name}: {error}") from error
                changed += 1
        if dest is None:
            return len(metrics), changed
        if not changed:
            dest.write_bytes(source.read_bytes())
            return len(metrics), changed
        cff = table.compile(font)
        # Do not recompile hmtx, the cmap, names, layout, or other SFNT tables.
        # The writer necessarily recomputes head.checkSumAdjustment.
        handle = dest.open("xb")  # A pre-existing file is never overwritten or removed.
        try:
            with handle:
                writer = SFNTWriter(handle, len(font.reader.tables), font.reader.sfntVersion)
                for tag in font.reader.keys():
                    writer[tag] = cff if tag == "CFF " else font.reader[tag]
                writer.close()
        except Exception:
            dest.unlink(missing_ok=True)
            raise
        return len(metrics), changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path(__file__).resolve().parents[1])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="An empty separate directory for repaired files")
    mode.add_argument("--check", action="store_true", help="Fail if any advance is inconsistent")
    args = parser.parse_args()
    files = sorted(args.input.glob("SaltedFluttersPolaris-*.otf"))
    if len(files) != 18:
        parser.error("expected all 18 original Polaris styles")
    if args.output:
        if args.output.resolve() == args.input.resolve():
            parser.error("output must not replace the source directory")
        args.output.mkdir(parents=True, exist_ok=True)
        if any(args.output.iterdir()):
            parser.error("output directory must be empty")
    glyphs = mismatches = 0
    for source in files:
        total, changed = face(source, args.output / source.name if args.output else None)
        glyphs += total
        mismatches += changed
        print(f"{source.name}: {changed:,}/{total:,} mismatches", flush=True)
    print(f"{mismatches:,} mismatches across {glyphs:,} glyphs and {len(files)} styles")
    return int(args.check and mismatches != 0)


if __name__ == "__main__":
    raise SystemExit(main())
