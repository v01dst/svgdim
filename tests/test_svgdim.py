import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import svgdim
from svgdim import SvgDimError, parse_length, svg_dimensions_from_text


class TestSvgdim(unittest.TestCase):
    def test_px_dimensions(self):
        info = svg_dimensions_from_text('<svg width="640" height="480"></svg>')
        self.assertEqual((info.width_px, info.height_px), (640.0, 480.0))
        self.assertEqual(str(info), "640x480px")

    def test_unit_conversion(self):
        self.assertEqual(parse_length("72pt"), (96.0, "pt"))
        self.assertEqual(parse_length("1in"), (96.0, "in"))
        self.assertAlmostEqual(parse_length("25.4mm")[0], 96.0)
        self.assertAlmostEqual(parse_length("2.54cm")[0], 96.0)
        info = svg_dimensions_from_text('<svg width="144pt" height="0.5in"></svg>')
        self.assertEqual((info.width_px, info.height_px), (192.0, 48.0))

    def test_viewbox_only(self):
        info = svg_dimensions_from_text('<svg viewBox="0 0 300 150"></svg>')
        self.assertEqual((info.width_px, info.height_px), (300.0, 150.0))
        self.assertEqual(info.view_box, (0.0, 0.0, 300.0, 150.0))

    def test_percent_falls_back_to_viewbox(self):
        info = svg_dimensions_from_text(
            '<svg width="100%" height="100%" viewBox="0 0 24 24"></svg>')
        self.assertEqual((info.width_px, info.height_px), (24.0, 24.0))

    def test_one_dimension_scales_from_viewbox(self):
        info = svg_dimensions_from_text(
            '<svg width="600" viewBox="0 0 300 150"></svg>')
        self.assertEqual((info.width_px, info.height_px), (600.0, 300.0))
        info2 = svg_dimensions_from_text(
            '<svg height="75" viewBox="10 20 300 150"></svg>')
        self.assertEqual((info2.width_px, info2.height_px), (150.0, 75.0))

    def test_namespaced_svg(self):
        info = svg_dimensions_from_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="20"/>')
        self.assertEqual(info.width_px, 10.0)

    def test_errors(self):
        with self.assertRaises(SvgDimError):
            svg_dimensions_from_text('<svg></svg>')
        with self.assertRaises(SvgDimError):
            svg_dimensions_from_text('<html width="1"></html>')
        with self.assertRaises(SvgDimError):
            svg_dimensions_from_text('<svg width="10"')  # malformed XML
        with self.assertRaises(SvgDimError):
            svg_dimensions_from_text('<svg viewBox="0 0 0 10" width="5" height="5"></svg>')
        with self.assertRaises(SvgDimError):
            svg_dimensions_from_text('<svg viewBox="0 0 10" width="5" height="5"></svg>')

    def test_unknown_unit_falls_back(self):
        self.assertEqual(parse_length("10furlongs"), (None, "furlongs"))
        self.assertEqual(parse_length("50%"), (None, "%"))

    def test_scale_to_width(self):
        from svgdim import scale_to_width
        info = svg_dimensions_from_text('<svg viewBox="0 0 300 150"></svg>')
        scaled = scale_to_width(info, 600)
        self.assertEqual((scaled.width_px, scaled.height_px), (600.0, 300.0))
        with self.assertRaises(SvgDimError):
            scale_to_width(info, 0)

    def test_cli_file_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "icon.svg"
            path.write_text('<svg width="32" height="32" viewBox="0 0 32 32"></svg>',
                            encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(svgdim.main([str(path)]), 0)
            self.assertIn("32x32px", out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(svgdim.main(["--json", str(path)]), 0)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload[0]["width"], 32.0)
            self.assertEqual(payload[0]["view_box"], [0.0, 0.0, 32.0, 32.0])
            bad = Path(tmp) / "bad.svg"
            bad.write_text("<svg></svg>", encoding="utf-8")
            self.assertEqual(svgdim.main([str(bad)]), 1)


if __name__ == "__main__":
    unittest.main()
