"""Stockfish on this Mac, for evaluations of live games, which the broadcast does not have.

It runs only while a game is open, a fraction of a second per position, and nothing is
sent anywhere. Without Stockfish (brew install stockfish) the loader asks Lichess's cloud.
"""
import os
import re
import shutil
import subprocess

PLACES = ("/opt/homebrew/bin/stockfish", "/usr/local/bin/stockfish")
SCORE = re.compile(r"\bscore (cp|mate) (-?\d+)")


def find():
    return next((path for path in PLACES if os.access(path, os.X_OK)), None) or shutil.which("stockfish")


def score(line, turn):
    """(pawns, None) or (None, mate in n) from a Stockfish info line, from white's side."""
    found = SCORE.search(line)
    if not found:
        return None
    sign = 1 if turn == "w" else -1  # Stockfish speaks for the side to move
    kind, value = found.group(1), int(found.group(2)) * sign
    return (value / 100, None) if kind == "cp" else (None, value)


class Engine:
    def __init__(self, movetime=300, threads=2):
        self.movetime = movetime
        self.process = subprocess.Popen([find()], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self._say("uci")
        self._until("uciok")
        self._say(f"setoption name Threads value {threads}")
        self._say("isready")
        self._until("readyok")

    def _say(self, text):
        self.process.stdin.write(text + "\n")
        self.process.stdin.flush()

    def _until(self, word):
        lines = []
        while True:
            line = self.process.stdout.readline()
            if not line:
                raise OSError("Stockfish stopped")
            lines.append(line)
            if line.startswith(word):
                return lines

    def evaluate(self, fen):
        self._say("position fen " + fen)
        self._say(f"go movetime {self.movetime}")
        found = None
        for line in self._until("bestmove"):
            found = score(line, fen.split()[1]) or found
        return found

    def close(self):
        try:
            self._say("quit")
            self.process.wait(timeout=2)
        except (OSError, subprocess.SubprocessError):
            self.process.kill()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
