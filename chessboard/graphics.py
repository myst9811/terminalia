"""Real pictures of the pieces, through the kitty graphics protocol that Ghostty speaks.

Each piece is sent to the terminal once, as a PNG with an id of its own. It is then shown
by writing placeholder characters into the cells where it goes: U+10EEEE with two marks
for its row and column, in a colour that names the image. Placeholders are text, so tmux
keeps them in place like any other text; Yash's logo works the same way. RICE_CHESS_IMAGES=0
turns them off, and terminals without the protocol get the pieces drawn in half blocks.
"""
import base64
import os
import subprocess

PIECES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pieces")
WIDE, TALL = 8, 4  # cells a piece covers: one square of the large board
KINDS = "KQRBNPkqrbnp"
FIRST_ID = 0xC4E550  # an arbitrary range, away from the small ids other programs pick
MARKS = (0x0305, 0x030D, 0x030E, 0x0310, 0x0312, 0x033D, 0x033E, 0x033F)  # rows and columns 0 to 7
PLACEHOLDER = "\U0010EEEE"


def image_id(piece):
    return FIRST_ID + KINDS.index(piece)


def color(piece):
    """The text colour that names the piece's image."""
    return f"{image_id(piece):06x}"


def cell(row, col):
    return PLACEHOLDER + chr(MARKS[row]) + chr(MARKS[col])


def file_for(piece):
    return os.path.join(PIECES, piece.lower() + ("l" if piece.isupper() else "d") + ".png")


def wrap(sequence, tmux):
    """tmux passes an escape on to the terminal when it is wrapped, with every escape doubled."""
    return "\033Ptmux;" + sequence.replace("\033", "\033\033") + "\033\\" if tmux else sequence


def send(piece, data, tmux, chunk=4096):
    """The escapes that send one piece: a PNG, shown wherever its placeholders are written."""
    text = base64.standard_b64encode(data).decode()
    parts = [text[i:i + chunk] for i in range(0, len(text), chunk)] or [""]
    out = []
    for i, part in enumerate(parts):
        more = int(i < len(parts) - 1)
        head = f"a=T,U=1,f=100,t=d,q=2,i={image_id(piece)},c={WIDE},r={TALL},m={more}" if i == 0 else f"m={more}"
        out.append(wrap(f"\033_G{head};{part}\033\\", tmux))
    return "".join(out)


def send_all(tmux):
    out = []
    for piece in KINDS:
        with open(file_for(piece), "rb") as handle:
            out.append(send(piece, handle.read(), tmux))
    return "".join(out)


def forget(tmux):
    return "".join(wrap(f"\033_Ga=d,d=I,i={image_id(piece)},q=2\033\\", tmux) for piece in KINDS)


def supported(environ=None, ask=None):
    """Whether the terminal shows pictures: Ghostty or kitty, also with tmux in between."""
    environ = os.environ if environ is None else environ
    if environ.get("RICE_CHESS_IMAGES") == "0":
        return False
    if environ.get("TERM_PROGRAM") == "ghostty" or environ.get("TERM") in ("xterm-ghostty", "xterm-kitty"):
        return True
    if environ.get("TMUX"):
        name = (ask or _client_terminal)()
        return "ghostty" in name or "kitty" in name
    return False


def _client_terminal():
    try:
        return subprocess.run(["tmux", "display-message", "-p", "#{client_termname}"], capture_output=True,
                              text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
