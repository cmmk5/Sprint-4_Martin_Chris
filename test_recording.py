import copy
import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from recording import GameRecording, RecordingError, Replay, state
from session import GameSession
from solitaire import IllegalMoveError, SolitaireGame


class RecordingTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / 'game.json'

    def finish(self, session, automated=False):
        rng = random.Random(11)
        while session.game.legal_moves():
            if automated:
                session.random_move(rng)
            else:
                move = session.game.legal_moves()[0]
                session.move(move.start, move.end)

    def assert_replay_matches(self, session):
        replay = Replay.load(self.path)
        self.assertEqual(replay.frames[0]['pegs'], session.recording.data['initial_pegs'])
        for i, event in enumerate(session.recording.data['events'], 1):
            self.assertTrue(replay.step())
            self.assertEqual(state(replay.game()), replay.frames[i])
            self.assertEqual(replay.frames[i], {key: event[key] for key in state(session.game)})
        self.assertTrue(replay.finished)
        self.assertFalse(replay.step())
        self.assertEqual(state(replay.game()), state(session.game))
        self.assertIsNotNone(replay.game().rating())
        replay.rewind()
        self.assertEqual(replay.index, 0)
        return replay

    def test_complete_manual_game_records_and_replays_without_randomize(self):
        session = GameSession('English', 5)
        session.record_to(self.path)
        self.finish(session)
        replay = self.assert_replay_matches(session)
        self.assertEqual(len(replay.frames), 7)
        self.assertEqual(session.game.remaining, 2)
        self.assertEqual(session.game.rating(), 'Very Good')
        self.assertTrue(all(e['action'] == 'move' for e in session.recording.data['events']))

    def test_complete_manual_game_with_randomize_records_exact_states(self):
        session = GameSession('English', 7)
        session.record_to(self.path)
        rng = random.Random(19)
        for turn in range(4):
            move = session.game.legal_moves()[0]
            session.move(move.start, move.end)
            if turn in (1, 3):
                before, count = session.game.pegs, session.game.remaining
                session.randomize(rng)
                self.assertNotEqual(session.game.pegs, before)
                self.assertEqual(session.game.remaining, count)
        self.finish(session)
        self.assert_replay_matches(session)
        self.assertEqual(sum(e['action'] == 'randomize' for e in session.recording.data['events']), 2)

    def test_complete_automated_games_round_trip_on_all_nine_boards(self):
        for board in SolitaireGame.BOARD_TYPES:
            for size in SolitaireGame.SIZES:
                with self.subTest(board=board, size=size):
                    session = GameSession(board, size, 'Automated')
                    session.record_to(self.path)
                    self.finish(session, automated=True)
                    self.assertEqual(self.assert_replay_matches(session).mode, 'Automated')

    def test_undo_and_randomization_both_replay_in_order(self):
        session = GameSession()
        session.move((1, 3), (3, 3))
        after_move = session.game.pegs
        session.randomize(random.Random(4))
        self.assertTrue(session.undo())
        self.assertEqual(session.game.pegs, after_move)
        session.record_to(self.path)
        self.finish(session)
        self.assert_replay_matches(session)

    def test_late_recording_includes_actions_since_new_game(self):
        session = GameSession('English', 5)
        self.finish(session)
        session.record_to(self.path)
        self.assertEqual(len(self.assert_replay_matches(session).frames), 7)

    def test_illegal_move_is_not_recorded(self):
        session = GameSession()
        session.record_to(self.path)
        before = self.path.read_bytes()
        with self.assertRaises(IllegalMoveError):
            session.move((0, 0), (3, 3))
        self.assertEqual(session.recording.data['events'], [])
        self.assertEqual(self.path.read_bytes(), before)

    def test_failed_write_keeps_previous_file_and_can_be_retried(self):
        session = GameSession()
        session.record_to(self.path)
        before = self.path.read_bytes()
        with patch('recording.os.replace', side_effect=OSError('disk unavailable')):
            with self.assertRaises(OSError):
                session.move((1, 3), (3, 3))
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(session.game.remaining, 31)
        self.assertEqual(len(session.recording.data['events']), 1)
        self.assertFalse(list(self.path.parent.glob('.solitaire-*.tmp')))
        session.save()
        self.assertEqual(len(Replay.load(self.path).frames), 2)

    def test_stop_recording_leaves_existing_file_unchanged(self):
        session = GameSession()
        session.record_to(self.path)
        session.stop_recording()
        before = self.path.read_bytes()
        session.move((1, 3), (3, 3))
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(len(session.recording.data['events']), 1)

    def test_empty_and_partial_recordings_load(self):
        session = GameSession()
        session.record_to(self.path)
        self.assertTrue(Replay.load(self.path).finished)
        session.move((1, 3), (3, 3))
        replay = Replay.load(self.path)
        replay.step()
        self.assertIsNone(replay.game().rating())
        self.assertTrue(replay.finished)

    def test_malformed_and_inconsistent_files_are_rejected(self):
        session = GameSession()
        session.record_to(self.path)
        session.move((1, 3), (3, 3))
        valid = json.loads(self.path.read_text())
        changes = [lambda d: d.update(version=2),
                   lambda d: d.update(mode='Unknown'),
                   lambda d: d.update(initial_pegs=[[99, 99]]),
                   lambda d: d['events'][0].update(action='delete'),
                   lambda d: d['events'][0].update(start=[0, 0]),
                   lambda d: d['events'][0].update(pegs=[]),
                   lambda d: d['final'].update(remaining=100),
                   lambda d: d['final'].update(complete=True),
                   lambda d: d.update(initial_pegs=[[3, 3], [3, 3]]),
                   lambda d: d['events'][0].update(end=[True, 3])]
        for change in changes:
            with self.subTest(change=change):
                data = copy.deepcopy(valid)
                change(data)
                with self.assertRaises(RecordingError):
                    Replay(data)
        for text in ('not json', '[]', '{}'):
            self.path.write_text(text)
            with self.assertRaises(RecordingError):
                Replay.load(self.path)

    def test_randomize_preserves_count_and_can_be_undone(self):
        for board in SolitaireGame.BOARD_TYPES:
            game = SolitaireGame(board)
            before = game.pegs
            game.randomize(random.Random(3))
            self.assertNotEqual(game.pegs, before)
            self.assertEqual(game.remaining, len(before))
            self.assertLessEqual(game.pegs, game.holes)
            self.assertTrue(game.undo())
            self.assertEqual(game.pegs, before)

    def test_invalid_randomized_snapshot_is_rejected(self):
        game = SolitaireGame()
        before = game.pegs
        with self.assertRaises(ValueError):
            game.apply_randomization({(99, 99)})
        self.assertEqual(game.pegs, before)
