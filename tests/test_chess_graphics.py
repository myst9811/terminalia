import base64
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chessboard import graphics


class GraphicsTest(unittest.TestCase):
    def test_every_piece_is_a_png(self):
        for piece in graphics.KINDS:
            with open(graphics.file_for(piece), "rb") as handle:
                self.assertEqual(handle.read(8), b"\x89PNG\r\n\x1a\n", piece)

    def test_files_and_ids(self):
        self.assertEqual(os.path.basename(graphics.file_for("N")), "nl.png")
        self.assertEqual(os.path.basename(graphics.file_for("n")), "nd.png")
        self.assertEqual(len({graphics.image_id(p) for p in graphics.KINDS}), 12)
        self.assertEqual(graphics.color("K"), f"{graphics.image_id('K'):06x}")

    def test_placeholder_cell(self):
        self.assertEqual(graphics.cell(0, 0), "\U0010EEEE\u0305\u0305")
        self.assertEqual(graphics.cell(3, 7), "\U0010EEEE\u0310\u033f")

    def test_send_in_chunks(self):
        data = bytes(range(256)) * 40  # 10 kB, so several chunks
        sent = graphics.send("Q", data, tmux=False, chunk=4096)
        chunks = sent.split("\033\\")[:-1]
        self.assertGreater(len(chunks), 2)
        self.assertTrue(chunks[0].startswith(f"\033_Ga=T,U=1,f=100,t=d,q=2,i={graphics.image_id('Q')},c=8,r=4,m=1;"))
        self.assertTrue(chunks[1].startswith("\033_Gm=1;"))
        self.assertTrue(chunks[-1].startswith("\033_Gm=0;"))
        payload = "".join(c.split(";", 1)[1] for c in chunks)
        self.assertEqual(base64.standard_b64decode(payload), data)

    def test_tmux_wraps_and_doubles_escapes(self):
        self.assertEqual(graphics.wrap("\033_Gx\033\\", tmux=True), "\033Ptmux;\033\033_Gx\033\033\\\033\\")
        self.assertEqual(graphics.wrap("\033_Gx\033\\", tmux=False), "\033_Gx\033\\")

    def test_forget_removes_all_twelve(self):
        self.assertEqual(graphics.forget(tmux=False).count("a=d,d=I"), 12)

    def test_supported(self):
        self.assertTrue(graphics.supported({"TERM_PROGRAM": "ghostty"}))
        self.assertTrue(graphics.supported({"TMUX": "/tmp/t,1,0", "TERM_PROGRAM": "tmux"}, ask=lambda: "xterm-ghostty\n"))
        self.assertFalse(graphics.supported({"TMUX": "/tmp/t,1,0"}, ask=lambda: "xterm-256color\n"))
        self.assertFalse(graphics.supported({"TERM_PROGRAM": "Apple_Terminal"}))
        self.assertFalse(graphics.supported({"TERM_PROGRAM": "ghostty", "RICE_CHESS_IMAGES": "0"}))


if __name__ == "__main__":
    unittest.main()
