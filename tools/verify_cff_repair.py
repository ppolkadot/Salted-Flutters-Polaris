"""Verify full coverage and a width-only change against original Polaris files."""
import argparse
from pathlib import Path

from fontTools.ttLib import TTFont
from fix_cff_advances import locate


def without_width(char, probe):
    return char.bytecode[char.getToken(0)[2]:] if probe.explicit else char.bytecode


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(original, repaired):
    with TTFont(original) as left, TTFont(repaired) as right:
        require(set(left.reader.keys()) == set(right.reader.keys()), "Table list changed")
        for tag in left.reader.keys():
            if tag == "CFF ":
                continue
            a, b = left.reader[tag], right.reader[tag]
            if tag == "head":
                a, b = a[:8] + a[12:], b[:8] + b[12:]
            require(a == b, f"{tag} changed")
        first = left["CFF "].cff.topDictIndex[0]
        second = right["CFF "].cff.topDictIndex[0]
        for a, b in ((first.GlobalSubrs, second.GlobalSubrs),
                     (getattr(first.Private,"Subrs",[]), getattr(second.Private,"Subrs",[]))):
            require(len(a) == len(b) and all(x.bytecode == y.bytecode for x,y in zip(a,b)),
                    "Shared outline subroutines changed")
        names = left.getGlyphOrder()
        require(names == right.getGlyphOrder(), "Glyph order changed")
        metrics = left["hmtx"].metrics
        updated = 0
        for name in names:
            a,b = first.CharStrings[name],second.CharStrings[name]
            before, after = locate(a),locate(b)
            width = metrics[name][0]
            require(after.width == width, f"{name}: has {after.width}, expected {width}")
            require(without_width(a,before) == without_width(b,after), f"{name}: outline, hint, or subr bytes changed")
            if before.width == width:
                require(a.bytecode == b.bytecode, f"{name}: already valid glyph changed")
            else:
                updated += 1
        return len(names), updated


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("original",type=Path)
    cli.add_argument("repaired",type=Path)
    args = cli.parse_args()
    files = sorted(args.original.glob("SaltedFluttersPolaris-*.otf"))
    require(len(files) == 18, "Expected 18 original styles")
    total = modified = 0
    for source in files:
        count, changed = verify(source,args.repaired/source.name)
        print(f"{source.name}: {count:,} verified, {changed:,} corrected",flush=True)
        total += count
        modified += changed
    print(f"PASS: {total:,} glyphs; {modified:,} widths corrected; all outlines and other tables preserved")


if __name__ == "__main__":
    main()
