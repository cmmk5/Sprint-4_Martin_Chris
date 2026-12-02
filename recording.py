"""Text recordings and validated deterministic playback, independent of Tkinter."""
from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path

from solitaire import SolitaireGame


class RecordingError(ValueError):
    """The selected file is not a supported, consistent game recording."""


def positions(value: object) -> set[tuple[int, int]]:
    if not isinstance(value, list):
        raise RecordingError("Peg positions must be a list")
    result = set()
    for item in value:
        if (not isinstance(item, list) or len(item) != 2
                or any(type(coordinate) is not int for coordinate in item)):
            raise RecordingError("Each position must contain two integer coordinates")
        result.add(tuple(item))
    if len(result) != len(value):
        raise RecordingError("Duplicate peg positions")
    return result


def state(game: SolitaireGame) -> dict:
    return {
        "pegs": [list(position) for position in sorted(game.pegs)],
        "remaining": game.remaining,
        "rating": game.rating(),
        "complete": not bool(game.legal_moves()),
    }


class GameRecording:
    """Collect the current game's actions and write a readable JSON text file."""

    def __init__(self, game: SolitaireGame, mode: str) -> None:
        if mode not in ("Manual", "Automated"):
            raise ValueError("Mode must be Manual or Automated")
        self.data = {
            "format": "cs449-peg-solitaire", "version": 1,
            "board_type": game.board_type, "size": game.size, "mode": mode,
            "initial_pegs": state(game)["pegs"], "events": [],
        }

    def append(self, action: str, game: SolitaireGame, **details) -> None:
        self.data["events"].append({"action": action, **details, **state(game)})

    def save(self, path: str | Path, game: SolitaireGame) -> None:
        payload = {**self.data, "final": state(game)}
        text = json.dumps(payload, indent=2) + "\n"
        path = Path(path)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent,
                prefix=".solitaire-", suffix=".tmp", delete=False,
            ) as stream:
                temporary = Path(stream.name)
                stream.write(text)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()


class Replay:
    """Validate all actions before exposing an ordered sequence of frames."""

    def __init__(self, data: dict) -> None:
        try:
            self._validate(data)
        except (KeyError, TypeError, ValueError, IndexError) as error:
            raise RecordingError(f"Invalid recording: {error}") from error
        self.index = 0

    @classmethod
    def load(cls, path: str | Path) -> Replay:
        try:
            with open(path, encoding="utf-8") as stream:
                return cls(json.load(stream))
        except (json.JSONDecodeError, UnicodeError) as error:
            raise RecordingError("The file must contain valid UTF-8 JSON text") from error

    def _validate(self, data: dict) -> None:
        if (not isinstance(data, dict)
                or data.get("format") != "cs449-peg-solitaire"
                or type(data.get("version")) is not int or data["version"] != 1):
            raise RecordingError("Unsupported recording format or version")
        if data["mode"] not in ("Manual", "Automated"):
            raise RecordingError("Unknown game mode")
        if type(data["size"]) is not int:
            raise RecordingError("Board size must be an integer")
        game = SolitaireGame(data["board_type"], data["size"], positions(data["initial_pegs"]))
        if not isinstance(data["events"], list):
            raise RecordingError("Events must be a list")
        frames = [state(game)]
        actions = ["Initial board"]
        for event in data["events"]:
            if not isinstance(event, dict):
                raise RecordingError("Each event must be an object")
            action = event["action"]
            if action == "move":
                # The one-item lists reuse the strict coordinate parser.
                start = positions([event["start"]]).pop()
                end = positions([event["end"]]).pop()
                game.move(start, end)
            elif action == "randomize":
                game.apply_randomization(positions(event["pegs"]))
            elif action == "undo":
                if not game.undo():
                    raise RecordingError("Undo has no prior action")
            else:
                raise RecordingError("Unknown recorded action")
            self._check_state(event, game)
            frames.append(state(game))
            actions.append(action.capitalize())
        self._check_state(data["final"], game)
        self.data = copy.deepcopy(data)
        self.frames = frames
        self.actions = actions
        self.board_type, self.size, self.mode = game.board_type, game.size, data["mode"]

    @staticmethod
    def _check_state(recorded: dict, game: SolitaireGame) -> None:
        if not isinstance(recorded, dict):
            raise RecordingError("A recorded state must be an object")
        actual = state(game)
        if (positions(recorded["pegs"]) != game.pegs
                or type(recorded["remaining"]) is not int
                or type(recorded["complete"]) is not bool
                or recorded["remaining"] != actual["remaining"]
                or recorded["rating"] != actual["rating"]
                or recorded["complete"] != actual["complete"]):
            raise RecordingError("The recorded result does not match its actions")

    @property
    def finished(self) -> bool:
        return self.index == len(self.frames) - 1

    def game(self) -> SolitaireGame:
        return SolitaireGame(self.board_type, self.size, positions(self.frames[self.index]["pegs"]))

    def step(self) -> bool:
        if self.finished:
            return False
        self.index += 1
        return True

    def rewind(self) -> None:
        self.index = 0
