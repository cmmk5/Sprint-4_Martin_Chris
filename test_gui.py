"""Real Tkinter integration checks. Run with a graphical display available."""
import os
import random
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from gui import SolitaireWindow
from recording import Replay, state


@unittest.skipUnless(os.environ.get('DISPLAY') or os.name == 'nt', 'Graphical display required')
class GuiTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.window = SolitaireWindow()
        self.window.STEP_DELAY = 1
        self.window.update()
        self.addCleanup(self.window.destroy)

    def click(self, position):
        start, spacing = self.window._geometry()
        row, col = position
        self.window.canvas.event_generate('<Button-1>', x=round(start+col*spacing),
                                          y=round(start+row*spacing))
        self.window.update()

    def finish_activity(self):
        deadline = time.monotonic() + 10
        while self.window.activity and time.monotonic() < deadline:
            self.window.update()
            time.sleep(.002)
        self.assertIsNone(self.window.activity)
        self.assertIsNone(self.window._job)

    def test_all_play_and_record_controls_are_visible(self):
        w = self.window
        for widget in [*w.buttons.values(), w.record_button, w.save_button, w.step_button]:
            self.assertTrue(widget.winfo_ismapped())
            self.assertGreater(widget.winfo_height(), 15)
            self.assertLess(widget.winfo_rooty()+widget.winfo_height(),
                            w.winfo_rooty()+w.winfo_height())

    def test_manual_mouse_jump_and_illegal_feedback(self):
        self.click((1, 3)); self.click((3, 3))
        self.assertEqual(self.window.game.remaining, 31)
        before = self.window.game.pegs
        self.click((0, 3)); self.click((1, 3))
        self.assertEqual(self.window.game.pegs, before)
        self.assertIn('Illegal jump', self.window.status.get())

    def test_all_six_required_record_and_replay_demonstrations(self):
        w = self.window
        for name, size, randomized, automated in (
            ('manual', 5, False, False), ('randomized', 7, True, False),
            ('automated', 5, False, True),
        ):
            with self.subTest(scenario=name):
                random.seed(19)
                w.board_size.set(size)
                w.mode.set('Automated' if automated else 'Manual')
                w.new_game()
                path = Path(self.folder.name)/f'{name}.json'
                with patch('gui.filedialog.asksaveasfilename', return_value=str(path)):
                    w.record_button.invoke()
                if automated:
                    # Board clicks are ignored while in automated mode.
                    before = w.game.pegs
                    self.click((1, 2)); self.click((2, 2))
                    self.assertEqual(w.game.pegs, before)
                    w.buttons['Start / Pause'].invoke()
                    self.finish_activity()
                else:
                    turn = 0
                    while w.game.legal_moves():
                        move = w.game.legal_moves()[0]
                        self.click(move.start); self.click(move.end)
                        turn += 1
                        if randomized and turn in (2, 4):
                            w.buttons['Randomize'].invoke()
                expected = state(w.game)
                self.assertTrue(expected['complete'])
                self.assertIn('Game over', w.status.get())
                w.record_button.invoke()
                with patch('gui.filedialog.askopenfilename', return_value=str(path)):
                    w.open_recording()
                self.assertEqual(w.replay.index, 0)
                before = w.game.pegs
                self.click(next(iter(before)))
                self.assertEqual(w.game.pegs, before)
                w.buttons['Start / Pause'].invoke()
                self.finish_activity()
                self.assertEqual(state(w.game), expected)
                self.assertIn('Replay finished', w.status.get())
                w.rewind_replay()
                self.assertEqual(w.replay.index, 0)
                w.step_button.invoke()
                self.assertEqual(w.replay.index, 1)

    def test_new_game_cancels_timer_and_recording(self):
        w = self.window
        w.mode.set('Automated'); w.new_game()
        w.toggle_play()
        self.assertIsNotNone(w._job)
        w.new_game()
        self.assertIsNone(w._job)
        self.assertIsNone(w.activity)
        self.assertEqual(w.game.remaining, 32)

    def test_invalid_recording_does_not_replace_current_game(self):
        path = Path(self.folder.name)/'bad.json'
        path.write_text('{bad')
        before = self.window.game.pegs
        with patch('gui.filedialog.askopenfilename', return_value=str(path)), \
                patch('gui.messagebox.showerror') as show:
            self.window.open_recording()
        show.assert_called_once()
        self.assertIsNone(self.window.replay)
        self.assertEqual(self.window.game.pegs, before)

    def test_cancelled_dialogs_preserve_state(self):
        before = self.window.game.pegs
        with patch('gui.filedialog.asksaveasfilename', return_value=''):
            self.window.toggle_recording()
        with patch('gui.filedialog.askopenfilename', return_value=''):
            self.window.open_recording()
        self.assertEqual(self.window.game.pegs, before)
        self.assertIsNone(self.window.session.recording_path)
