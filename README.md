# svgdim

Read the canvas size of SVG files from their `width`/`height` attributes
(with CSS unit conversion at 96dpi) or fall back to the `viewBox`. Pure
Python stdlib (`xml.etree`), zero dependencies.

```bash
svgdim logo.svg icons/
svgdim logo.svg --json
```

```text
logo.svg: 600x300px viewBox=(0.0, 0.0, 300.0, 150.0)
```

Behavior:

- Absolute units convert to CSS px: `pt` (×96/72), `pc` (×16), `in` (×96),
  `cm`/`mm` (via 2.54cm/in), `em`/`rem` (×16 default font size).
- Percentage or missing dimensions fall back to the `viewBox`; a single
  known dimension scales the other from the viewBox aspect ratio.
- Directories are scanned recursively for `*.svg` (`.git` skipped).
- Exit codes: `0` all ok, `1` any file error, `2` no files.

```python
from svgdim import svg_dimensions

info = svg_dimensions("logo.svg")
info.width_px, info.height_px, info.view_box
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT — see `LICENSE`.
