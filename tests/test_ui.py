import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from cricket.canvas import BLUE, DARK, DIM, INK, LINE, PINK, SOFT, TEXT, VIOLET, YELLOW, Canvas
from rice import ui


def row_text(canvas, y):
    return "".join(cell[0] for cell in canvas.rows[y])


class PiecesTest(unittest.TestCase):
    def test_tabs_like_cricket(self):
        canvas, spots = Canvas(60, 2), []
        ui.tabs(canvas, 0, ("Boards", "Standings", "Rounds"), 1, spots)
        self.assertIn("Boards", row_text(canvas, 0))
        self.assertEqual([s[3] for s in spots], [("tab", 0), ("tab", 1), ("tab", 2)])
        active = [cell for cell in canvas.rows[0] if cell[0] == "S"][0]
        self.assertEqual((active[1], active[2]), (INK, PINK))

    def test_badges(self):
        self.assertEqual(ui.badge("LIVE", "live")[1][1:], (INK, True, PINK))
        self.assertEqual(ui.badge("HALF TIME", "break")[1][1:], (INK, True, YELLOW))
        self.assertEqual(ui.badge("FULL TIME", "done")[1][1:], (TEXT, True, LINE))
        self.assertEqual(ui.badge("KICK-OFF", "soon")[1][1:], (INK, True, BLUE))
        self.assertEqual(ui.badge("X", "live")[1][0], " X ")

    def test_headline_pins_the_badge_right(self):
        canvas = Canvas(50, 1)
        ui.headline(canvas, 0, "Carlsen v Xiong", "Board 1", ui.badge("LIVE", "live"))
        text = row_text(canvas, 0)
        self.assertTrue(text.startswith("  Carlsen v Xiong  Board 1"))
        self.assertEqual(text.rstrip()[-6:-2], "LIVE")  # the last character is the pill's rounded end

    def test_rule_and_section(self):
        canvas = Canvas(20, 1)
        ui.rule(canvas, 0)
        self.assertEqual(row_text(canvas, 0), "─" * 20)
        parts = ui.section("La Liga", 30, "4 matches")
        self.assertEqual(sum(len(p[0]) for p in parts), 30)
        self.assertEqual((parts[0], parts[0][1]), (("La Liga", VIOLET, True), VIOLET))
        self.assertIn(" 4 matches ", "".join(p[0] for p in parts))

    def test_scrollbar(self):
        canvas = Canvas(10, 12)
        ui.scrollbar(canvas, 0, 10, 40, 0)
        self.assertEqual([canvas.rows[y][9][0] for y in range(3)], ["▐", "▐", " "])
        canvas = Canvas(10, 12)
        ui.scrollbar(canvas, 0, 10, 40, 30)
        self.assertEqual(canvas.rows[9][9][0], "▐")
        canvas = Canvas(10, 12)
        ui.scrollbar(canvas, 0, 10, 8, 0)  # everything fits: no bar
        self.assertTrue(all(canvas.rows[y][9][0] == " " for y in range(10)))

    def test_footer(self):
        canvas = Canvas(60, 2)
        ui.footer(canvas, (("↑↓", "move"), ("esc", "back")), "offline, 3 min old")
        text = row_text(canvas, 1)
        self.assertTrue(text.startswith(" ↑↓ move   esc back"))
        self.assertTrue(text.rstrip().endswith("offline, 3 min old"))
        self.assertEqual(canvas.rows[1][1][1], PINK)
        self.assertEqual(canvas.rows[1][4][1], DIM)

    def test_pointer(self):
        canvas = Canvas(20, 2)
        canvas.put(3, 0, "Carlsen", TEXT)
        canvas.put(12, 0, "1–0", PINK, True, bg=YELLOW)
        ui.pointer(canvas, 0)
        self.assertEqual(row_text(canvas, 0)[:2], "▌❯")
        self.assertEqual((canvas.rows[0][0][1], canvas.rows[0][1][1]), (PINK, PINK))
        self.assertEqual((canvas.rows[0][3][2], canvas.rows[0][3][3]), (DARK, True))  # band and bold
        self.assertEqual(canvas.rows[0][12][2], YELLOW)  # cells with their own colour keep it
        self.assertEqual(canvas.rows[0][19][2], None)  # the scrollbar column stays free

    def test_pointer_block(self):
        canvas = Canvas(30, 6)
        ui.pointer_block(canvas, 5, 1, 3, 10)
        self.assertEqual([canvas.rows[y][5][0] for y in range(5)], [" ", "▌", "▌", "▌", " "])
        self.assertEqual(canvas.rows[1][6][0], "❯")
        self.assertEqual(canvas.rows[2][6][0], " ")
        self.assertEqual((canvas.rows[2][10][2], canvas.rows[2][15][2]), (DARK, None))

    def test_pulse_only_recolours_live_cells(self):
        canvas = Canvas(10, 1)
        canvas.put(0, 0, "●", ui.LIVE)
        canvas.put(2, 0, "●", PINK)
        self.assertTrue(ui.pulsing(canvas))
        early, late = Canvas(10, 1), Canvas(10, 1)  # the screen pulses a fresh copy of its drawing each time
        early.rows, late.rows = [list(r) for r in canvas.rows], [list(r) for r in canvas.rows]
        ui.pulse(early, 0.0)
        ui.pulse(late, ui.PULSE / 2)
        self.assertNotEqual(early.rows[0][0][1], late.rows[0][0][1])
        self.assertEqual(late.rows[0][2][1], PINK)
        self.assertFalse(ui.pulsing(Canvas(5, 1)))

    def test_empty_is_centred(self):
        canvas = Canvas(40, 11)
        ui.empty(canvas, 1, 11, "No matches today", "Next: Barça at Espanyol")
        rows = [y for y in range(11) if row_text(canvas, y).strip()]
        self.assertEqual(rows, [5, 6])
        self.assertEqual(row_text(canvas, 5).index("No"), (40 - 16) // 2)
        self.assertEqual(canvas.rows[5][12][1:4:2], (TEXT, True))
        self.assertEqual(canvas.rows[6][9][1], SOFT)


class KeysTest(unittest.TestCase):
    def test_keys_clicks_wheel_and_movement(self):
        data = b"q\r\x1b[A\x1b[<0;10;5M\x1b[<64;1;1M\x1b[<35;20;7M\x1b"
        self.assertEqual(ui.parse_keys(data), ["q", "enter", "up", (0, 9, 4, True), (64, 0, 0, True), (35, 19, 6, True), "esc"])
        self.assertEqual(ui.parse_keys(b"\x7f\t\x03\x1b[6~"), ["back", "tab", "ctrl-c", "pagedown"])


if __name__ == "__main__":
    unittest.main()
