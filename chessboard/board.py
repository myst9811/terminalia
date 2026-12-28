"""A chess board that replays the moves of a game.

Only what a viewer needs. Games from Lichess are legal already, so moves are trusted;
legality is only checked to tell two pieces apart when both could move. A move that
cannot be read ends the game there, so a wrong board is never shown. Squares are
(file, rank) from (0, 0) for a1 to (7, 7) for h8; white pieces are capitals.
"""
import re

FILES = "abcdefgh"
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
KNIGHT = ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2))
KING = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))
DIAGONAL, STRAIGHT = ((1, 1), (1, -1), (-1, 1), (-1, -1)), ((1, 0), (-1, 0), (0, 1), (0, -1))
SAN = re.compile(r"^(?:(O-O-O|O-O)|([NBRQK])?([a-h])?([1-8])?(x)?([a-h][1-8])(?:=?([NBRQ]))?)[+#]?[!?]*$")
RIGHTS = (((4, 0), "KQ"), ((7, 0), "K"), ((0, 0), "Q"), ((4, 7), "kq"), ((7, 7), "k"), ((0, 7), "q"))


def square(text):
    return FILES.index(text[0]), int(text[1]) - 1


def name(at):
    return FILES[at[0]] + str(at[1] + 1)


def uci_squares(text):
    """The two squares of a move written as Lichess sends the last one, such as d7b5."""
    return (square(text[:2]), square(text[2:4])) if re.fullmatch(r"[a-h][1-8][a-h][1-8].?", text or "") else ()


class Position:
    def __init__(self, cells, turn="w", castling="", passant=None, halfmove=0, fullmove=1):
        self.cells, self.turn, self.castling, self.passant = cells, turn, castling, passant
        self.halfmove, self.fullmove = halfmove, fullmove

    @classmethod
    def from_fen(cls, fen):
        parts = fen.split()
        rows = parts[0].split("/")
        if len(rows) != 8:
            raise ValueError(f"not a position: {fen!r}")
        cells = {}
        for i, row in enumerate(rows):
            f = 0
            for char in row:
                if char.isdigit():
                    f += int(char)
                else:
                    cells[(f, 7 - i)] = char
                    f += 1
        field = lambda n, default: parts[n] if len(parts) > n else default  # noqa: E731
        return cls(cells, field(1, "w"), field(2, "-").replace("-", ""),
                   square(field(3, "-")) if field(3, "-") != "-" else None, int(field(4, "0")), int(field(5, "1")))

    def fen(self):
        rows = []
        for r in range(7, -1, -1):
            row, empty = "", 0
            for f in range(8):
                piece = self.cells.get((f, r))
                if piece:
                    row += (str(empty) if empty else "") + piece
                    empty = 0
                else:
                    empty += 1
            rows.append(row + (str(empty) if empty else ""))
        passant = name(self.passant) if self.passant else "-"
        return f"{'/'.join(rows)} {self.turn} {self.castling or '-'} {passant} {self.halfmove} {self.fullmove}"

    # ---- Seeing the board ----
    def attacked(self, at, by_white):
        """Whether a piece of that side attacks the square."""
        f, r = at

        def is_(piece, kinds):
            return piece is not None and piece.upper() in kinds and piece.isupper() == by_white
        if any(is_(self.cells.get((f + df, r + dr)), "N") for df, dr in KNIGHT):
            return True
        if any(is_(self.cells.get((f + df, r + dr)), "K") for df, dr in KING):
            return True
        below = -1 if by_white else 1  # a white pawn attacks upwards, so it stands below
        if any(is_(self.cells.get((f + df, r + below)), "P") for df in (-1, 1)):
            return True
        for kinds, steps in (("BQ", DIAGONAL), ("RQ", STRAIGHT)):
            for df, dr in steps:
                x, y = f + df, r + dr
                while 0 <= x < 8 and 0 <= y < 8:
                    piece = self.cells.get((x, y))
                    if piece:
                        if is_(piece, kinds):
                            return True
                        break
                    x, y = x + df, y + dr
        return False

    def reaches(self, at, kind, target):
        """Whether a piece of that kind could go from at to target on this board, pins aside."""
        df, dr = target[0] - at[0], target[1] - at[1]
        if (df, dr) == (0, 0):
            return False
        if kind == "N":
            return (abs(df), abs(dr)) in ((1, 2), (2, 1))
        if kind == "K":
            return max(abs(df), abs(dr)) == 1
        straight, diagonal = df == 0 or dr == 0, abs(df) == abs(dr)
        if not ((kind == "R" and straight) or (kind == "B" and diagonal) or (kind == "Q" and (straight or diagonal))):
            return False
        sf, sr = (df > 0) - (df < 0), (dr > 0) - (dr < 0)
        x, y = at[0] + sf, at[1] + sr
        while (x, y) != target:
            if (x, y) in self.cells:
                return False
            x, y = x + sf, y + sr
        return True

    # ---- Playing ----
    def play(self, san):
        """The next position and the move's two squares. ValueError when the move cannot be read."""
        found = SAN.match(san.strip())
        if not found:
            raise ValueError(f"cannot read {san!r}")
        castle, kind, from_file, from_rank, capture, to, promote = found.groups()
        white = self.turn == "w"
        if castle:
            rank = 0 if white else 7
            king, rook, king_to, rook_to = ((4, rank), (7, rank), (6, rank), (5, rank)) if castle == "O-O" else \
                ((4, rank), (0, rank), (2, rank), (3, rank))
            if (self.cells.get(king) or "").upper() != "K" or (self.cells.get(rook) or "").upper() != "R":
                raise ValueError(f"cannot castle: {san!r}")
            cells = dict(self.cells)
            cells[king_to], cells[rook_to] = cells.pop(king), cells.pop(rook)
            return self._next(cells, king, king_to, reset=False), (king, king_to)
        target = square(to)
        if not kind:
            step = 1 if white else -1
            if capture:
                start = (FILES.index(from_file), target[1] - step)
            else:
                start = (target[0], target[1] - step)
                if start not in self.cells:
                    start = (target[0], target[1] - 2 * step)
            if self.cells.get(start) != ("P" if white else "p"):
                raise ValueError(f"no pawn for {san!r}")
            cells = dict(self.cells)
            pawn = cells.pop(start)
            if capture and target == self.passant and target not in cells:
                cells.pop((target[0], start[1]), None)  # en passant takes the pawn beside
            cells[target] = (promote if white else promote.lower()) if promote else pawn
            return self._next(cells, start, target, reset=True, double=abs(target[1] - start[1]) == 2), (start, target)
        piece = kind if white else kind.lower()
        found = [at for at, p in self.cells.items() if p == piece and self.reaches(at, kind, target)
                 and (not from_file or at[0] == FILES.index(from_file)) and (not from_rank or at[1] == int(from_rank) - 1)]
        if len(found) > 1:
            found = [at for at in found if not self._exposes(at, target)]
        if len(found) != 1:
            raise ValueError(f"no single piece for {san!r}")
        start, cells = found[0], dict(self.cells)
        took = target in cells
        cells[target] = cells.pop(start)
        return self._next(cells, start, target, reset=took), (start, target)

    def _exposes(self, start, target):
        """Whether the move would leave the own king attacked."""
        cells = dict(self.cells)
        cells[target] = cells.pop(start)
        white = self.turn == "w"
        king = next((at for at, p in cells.items() if p == ("K" if white else "k")), None)
        return king is not None and Position(cells, self.turn).attacked(king, not white)

    def _next(self, cells, start, target, reset, double=False):
        castling = self.castling
        for at, rights in RIGHTS:
            if at in (start, target):
                castling = "".join(c for c in castling if c not in rights)
        passant = None
        if double:  # written down only when a pawn could take it, as Lichess does
            enemy = "p" if self.turn == "w" else "P"
            if any(cells.get((target[0] + d, target[1])) == enemy for d in (-1, 1)):
                passant = (target[0], (start[1] + target[1]) // 2)
        return Position(cells, "b" if self.turn == "w" else "w", castling, passant,
                        0 if reset else self.halfmove + 1, self.fullmove + (self.turn == "b"))


def replay(moves, start=START):
    """Every position of a game as [(position, squares of the move that led to it)].
    The first has no move. It stops before the first move it cannot read."""
    position = Position.from_fen(start)
    out = [(position, None)]
    for san in moves:
        try:
            position, squares = position.play(san)
        except (ValueError, KeyError):
            break
        out.append((position, squares))
    return out
