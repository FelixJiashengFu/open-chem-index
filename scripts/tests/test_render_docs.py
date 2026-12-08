import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import render_docs  # noqa: E402


class RenderDocsTests(unittest.TestCase):
    def test_number_formats(self):
        self.assertEqual(render_docs.fmt_int(36683), "36,683")
        self.assertEqual(render_docs.tex_int(36683), "36{,}683")
        self.assertEqual(render_docs.url_int(1234567), "1%2C234%2C567")
        self.assertEqual(render_docs.key_id("biotools-rsd"), "biotools_rsd")

    def test_unknown_placeholder_is_an_error(self):
        with self.assertRaises(KeyError):
            render_docs.render_template("total {{total}} and {{nope}}", {"total": "1"}, "t")

    def test_placeholders_render(self):
        out = render_docs.render_template("**{{ total }}** · $`{{total_tex}}`$", {"total": "9,000", "total_tex": "9{,}000"}, "t")
        self.assertEqual(out, "**9,000** · $`9{,}000`$")

    def test_sort_rows_orders_and_renumbers(self):
        tpl = "\n".join(
            [
                "<!-- oci:sort-rows col=3 -->",
                "",
                "| # | id | n |",
                "|---:|---|---:|",
                "| 0 | `a` | **{{a}}** |",
                "| 1 | `b` | **{{b}}** |",
                "| 2 | `c` | **{{c}}** |",
                "",
                "<!-- /oci:sort-rows -->",
            ]
        )
        out = render_docs.render_template(tpl, {"a": "5", "b": "1,200", "c": "40"}, "t")
        rows = [line for line in out.split("\n") if line.startswith("| ") and "`" in line]
        self.assertEqual(rows, ["| 0 | `b` | **1,200** |", "| 1 | `c` | **40** |", "| 2 | `a` | **5** |"])

    def test_unterminated_sort_block_is_an_error(self):
        with self.assertRaises(ValueError):
            render_docs.apply_sort_blocks("<!-- oci:sort-rows col=2 -->\n| a | b |", "t")


if __name__ == "__main__":
    unittest.main()
