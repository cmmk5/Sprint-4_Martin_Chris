"""Coordinate live play and recording without depending on the GUI."""
from __future__ import annotations

import random
from pathlib import Path

from recording import GameRecording
from solitaire import Move, SolitaireGame


class GameSession:
    def __init__(self, board_type: str = "English", size: int = 7,
                 mode: str = "Manual") -> None:
        self.game = SolitaireGame(board_type, size)
        self.mode = mode
        self.recording = GameRecording(self.game, mode)
        self.recording_path: Path | None = None

    def record_to(self, path: str | Path) -> None:
        """Include all actions since New Game, even if recording starts later."""
        self.recording.save(path, self.game)
        self.recording_path = Path(path)

    def save(self) -> None:
        if self.recording_path is not None:
            self.recording.save(self.recording_path, self.game)

    def stop_recording(self) -> None:
        self.save()
        self.recording_path = None

    def _record(self, action: str, **details) -> None:
        self.recording.append(action, self.game, **details)
        self.save()

    def move(self, start: tuple[int, int], end: tuple[int, int]) -> None:
        self.game.move(start, end)
        self._record("move", start=list(start), end=list(end))

    def random_move(self, rng: random.Random | None = None) -> Move | None:
        moves = self.game.legal_moves()
        if not moves:
            return None
        chosen = (rng or random).choice(moves)
        self.move(chosen.start, chosen.end)
        return chosen

    def randomize(self, rng: random.Random | None = None) -> None:
        self.game.randomize(rng)
        self._record("randomize")

    def undo(self) -> bool:
        if not self.game.undo():
            return False
        self._record("undo")
        return True
