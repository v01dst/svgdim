"""svgdim — read SVG canvas size from width/height/viewBox (96dpi CSS px)."""

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

__version__ = "0.2.0"
__all__ = [
    "SvgInfo", "SvgDimError", "svg_dimensions", "svg_dimensions_from_text",
    "parse_length", "main", "__version__",
]

# CSS absolute units -> px at 96dpi. em/rem use the 16px default font size.
UNIT_FACTORS = {
    "": 1.0, "px": 1.0,
    "in": 96.0, "cm": 96.0 / 2.54, "mm": 96.0 / 25.4,
    "pt": 96.0 / 72.0, "pc": 16.0,
    "em": 16.0, "rem": 16.0,
}
_LENGTH_RE = re.compile(r"^\s*([0-9]*\.?[0-9]+(?:[eE][+-]?[0-9]+)?)\s*([a-zA-Z%]*)\s*$")


class SvgDimError(ValueError):
    pass


@dataclass
class SvgInfo:
    width_px: float
    height_px: float
    view_box: object = None        # (min_x, min_y, w, h) or None
    width_raw: object = None
    height_raw: object = None
    path: str = ""

    def to_dict(self):
        return {"path": self.path, "width": self.width_px, "height": self.height_px,
                "view_box": list(self.view_box) if self.view_box else None}

    def __str__(self):
        def fmt(v):
            return str(int(v)) if float(v).is_integer() else str(round(v, 2))
        return f"{fmt(self.width_px)}x{fmt(self.height_px)}px"


def parse_length(value):
    """Return (px_value, unit) or (None, unit) for percentages/unknowns."""
    if value is None:
        return None, ""
    m = _LENGTH_RE.match(str(value))
    if not m:
        return None, str(value)
    number = float(m.group(1))
    unit = m.group(2).lower()
    if unit == "%":
        return None, unit
    factor = UNIT_FACTORS.get(unit)
    if factor is None:
        return None, unit
    return number * factor, unit


def _view_box(raw):
    parts = re.split(r"[\s,]+", raw.strip())
    if len(parts) != 4:
        raise SvgDimError(f"viewBox needs 4 numbers, got {raw!r}")
    try:
        values = tuple(float(p) for p in parts)
    except ValueError:
        raise SvgDimError(f"viewBox has non-numeric values: {raw!r}") from None
    if values[2] <= 0 or values[3] <= 0:
        raise SvgDimError(f"viewBox width/height must be positive: {raw!r}")
    return values


def _localname(tag):
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _info_from_root(root):
    if _localname(root.tag) != "svg":
        raise SvgDimError(f"root element is <{_localname(root.tag)}>, not <svg>")
    width_raw = root.get("width")
    height_raw = root.get("height")
    view_box = _view_box(root.get("viewBox")) if root.get("viewBox") else None
    width_px, _ = parse_length(width_raw)
    height_px, _ = parse_length(height_raw)
    vb_w = view_box[2] if view_box else None
    vb_h = view_box[3] if view_box else None
    if width_px is None and height_px is not None and vb_w and vb_h:
        width_px = vb_w * (height_px / vb_h)
    if height_px is None and width_px is not None and vb_w and vb_h:
        height_px = vb_h * (width_px / vb_w)
    if width_px is None and vb_w is not None:
        width_px = vb_w
    if height_px is None and vb_h is not None:
        height_px = vb_h
    if width_px is None or height_px is None:
        raise SvgDimError("SVG has no usable width/height or viewBox dimensions")
    return SvgInfo(width_px, height_px, view_box, width_raw, height_raw)


def svg_dimensions_from_text(text):
    try:
        root = ET.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    except ET.ParseError as exc:
        raise SvgDimError(f"invalid XML: {exc}") from exc
    return _info_from_root(root)


def scale_to_width(info, target_width):
    """Return a copy of `info` scaled so its width is `target_width` px."""
    if target_width is None or float(target_width) <= 0:
        raise SvgDimError("target width must be positive")
    factor = float(target_width) / info.width_px
    return SvgInfo(float(target_width), info.height_px * factor,
                   info.view_box, info.width_raw, info.height_raw, info.path)


def svg_dimensions(path):
    path = Path(path)
    info = svg_dimensions_from_text(path.read_bytes())
    info.path = str(path)
    return info


def _collect(paths):
    files = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            files += sorted(f for f in p.rglob("*.svg") if f.is_file()
                            and ".git" not in f.parts)
        else:
            files.append(p)
    return files


def main(argv=None):
    p = argparse.ArgumentParser(prog="svgdim", description=__doc__)
    p.add_argument("paths", nargs="+", help="SVG files or directories")
    p.add_argument("--json", action="store_true", help="JSON output")
    p.add_argument("--target-width", type=float, default=None,
                   help="scale heights to this target width in px")
    args = p.parse_args(argv)
    files = _collect(args.paths)
    if not files:
        print("error: no SVG files found", file=sys.stderr)
        return 2
    infos, errors = [], 0
    for f in files:
        try:
            info = svg_dimensions(f)
            if args.target_width is not None:
                info = scale_to_width(info, args.target_width)
        except (OSError, SvgDimError) as exc:
            errors += 1
            print(f"{f}: error: {exc}", file=sys.stderr)
            continue
        infos.append(info)
        if not args.json:
            extra = f" viewBox={info.view_box}" if info.view_box else ""
            print(f"{f}: {info}{extra}")
    if args.json:
        print(json.dumps([i.to_dict() for i in infos], indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
