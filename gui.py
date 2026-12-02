from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from recording import RecordingError, Replay
from session import GameSession
from solitaire import IllegalMoveError, Position, SolitaireGame


class SolitaireWindow(tk.Tk):
    BACKGROUND = "#102821"
    BOARD = "#1b4939"
    EMPTY = "#0a241c"
    PEG = "#edce84"
    SELECTED = "#f67d59"
    HINT = "#7bd4b0"
    STEP_DELAY = 250

    def __init__(self) -> None:
        super().__init__()
        self.title("Peg Solitaire — CS449 Sprint 4")
        self.configure(bg=self.BACKGROUND)
        self.resizable(False, False)
        self.board_type = tk.StringVar(value="English")
        self.board_size = tk.IntVar(value=7)
        self.mode = tk.StringVar(value="Manual")
        self.show_hints = tk.BooleanVar(value=True)
        self.status = tk.StringVar()
        self.record_status = tk.StringVar(value="Recording is off")
        self.session = GameSession()
        self.replay: Replay | None = None
        self.selected: Position | None = None
        self.activity: str | None = None
        self._job: str | None = None
        self._build_widgets()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.redraw()

    @property
    def game(self) -> SolitaireGame:
        return self.replay.game() if self.replay is not None else self.session.game

    def _build_widgets(self) -> None:
        main = tk.Frame(self, bg=self.BACKGROUND, padx=20, pady=16)
        main.pack()
        tk.Label(main, text="PEG SOLITAIRE", bg=self.BACKGROUND, fg=self.PEG,
                 font=("Segoe UI", 22, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(main, text="Jump over a peg into an empty hole.", bg=self.BACKGROUND,
                 fg="white", font=("Segoe UI", 10)).grid(row=1, column=0, sticky="w", pady=(0, 10))
        self.canvas = tk.Canvas(main, width=534, height=534, bg=self.BOARD,
                                highlightthickness=0, cursor="hand2")
        self.canvas.grid(row=2, column=0, padx=(0, 20), sticky="n")
        self.canvas.bind("<Button-1>", self.on_board_click)
        panel = tk.Frame(main, bg=self.BACKGROUND)
        panel.grid(row=0, column=1, rowspan=3, sticky="nw")
        for title, variable, values in (
            ("BOARD TYPE", self.board_type, SolitaireGame.BOARD_TYPES),
            ("BOARD SIZE", self.board_size, SolitaireGame.SIZES),
            ("GAME MODE", self.mode, ("Manual", "Automated")),
        ):
            self._heading(panel, title)
            control = ttk.Combobox(panel, textvariable=variable, values=values,
                                   state="readonly", width=24)
            control.pack(anchor="w", pady=(0, 4))
            control.bind("<<ComboboxSelected>>", lambda event: self.new_game())
        tk.Checkbutton(panel, text="Show legal destinations", variable=self.show_hints,
                       command=self.redraw, bg=self.BACKGROUND, fg="white",
                       selectcolor=self.BOARD, activebackground=self.BACKGROUND,
                       activeforeground="white").pack(anchor="w", pady=8)
        self._heading(panel, "PLAY")
        game_controls = tk.Frame(panel, bg=self.BACKGROUND)
        game_controls.pack(anchor="w")
        self.buttons = {}
        controls = (("New Game", self.new_game), ("Start / Pause", self.toggle_play),
                    ("Undo", self.undo), ("Random Move", self.random_move),
                    ("Randomize", self.randomize))
        for i, (label, command) in enumerate(controls):
            button = tk.Button(game_controls, text=label, command=command, width=13,
                               bg="#e8c87c", fg=self.BACKGROUND, pady=5)
            button.grid(row=i // 2, column=i % 2, padx=(0, 5), pady=3)
            self.buttons[label] = button
        self._heading(panel, "RECORD AND REPLAY")
        self.record_button = tk.Button(panel, text="Record Game", command=self.toggle_recording,
                                       width=28, pady=5)
        self.record_button.pack(anchor="w", pady=3)
        self.save_button = tk.Button(panel, text="Save Recording As", command=self.save_recording_as,
                                     width=28, pady=5)
        self.save_button.pack(anchor="w", pady=3)
        tk.Button(panel, text="Open Recording", command=self.open_recording,
                  width=28, pady=5).pack(anchor="w", pady=3)
        replay_controls = tk.Frame(panel, bg=self.BACKGROUND)
        replay_controls.pack(anchor="w", pady=3)
        self.step_button = tk.Button(replay_controls, text="Next Step", command=self.replay_step, width=13)
        self.step_button.pack(side="left", padx=(0, 5))
        tk.Button(replay_controls, text="Rewind", command=self.rewind_replay,
                  width=13).pack(side="left")
        tk.Label(panel, textvariable=self.record_status, bg=self.BACKGROUND, fg=self.HINT,
                 wraplength=245, justify="left").pack(anchor="w", pady=10)
        tk.Label(main, textvariable=self.status, bg=self.BACKGROUND, fg="white",
                 wraplength=810, justify="left", font=("Segoe UI", 11)).grid(
                     row=3, column=0, columnspan=2, sticky="w", pady=(14, 0))

    def _heading(self, parent: tk.Widget, title: str) -> None:
        tk.Label(parent, text=title, bg=self.BACKGROUND, fg=self.HINT,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(8, 5))

    def _geometry(self) -> tuple[float, float]:
        spacing = 51 if self.game.size == 9 else 61
        return (534 - (self.game.size - 1) * spacing) / 2, spacing

    def redraw(self, feedback: str | None = None) -> None:
        self.canvas.delete("all")
        game = self.game
        start, spacing = self._geometry()
        possible = {move.end for move in game.legal_moves() if move.start == self.selected}
        for row, col in sorted(game.holes):
            x, y = start + col * spacing, start + row * spacing
            position = (row, col)
            radius = 18 if game.size == 9 else 21
            color = self.EMPTY
            if position in game.pegs:
                color = self.SELECTED if position == self.selected else self.PEG
            elif self.show_hints.get() and position in possible:
                color = self.HINT
            self.canvas.create_oval(x-radius, y-radius, x+radius, y+radius,
                                    fill=color, outline="#609479", width=2)
            if position in game.pegs:
                self.canvas.create_oval(x-radius+6, y-radius+5, x-radius+13, y-radius+12,
                                        fill="#fff3cd", outline="")
        rating = game.rating()
        message = f"{game.remaining} pegs left. "
        if rating:
            message = f"Game over. {game.remaining} pegs. {rating}."
        elif feedback is None:
            message += "Select an empty hole." if self.selected else "Select a peg to move."
            if self.replay is None and self.session.mode == "Automated":
                message = f"{game.remaining} pegs left. Automated play is " + (
                    "running." if self.activity == "autoplay" else "paused. Press Start / Pause.")
        if feedback:
            message += " " + feedback
        replaying = self.replay is not None
        if replaying:
            message = f"Replay {self.replay.index}/{len(self.replay.frames)-1}. " + message
            if self.replay.finished:
                message += " Replay finished."
            self.record_status.set("Replay loaded. Press Start / Pause or Next Step.")
        elif self.session.recording_path:
            self.record_status.set(f"Recording to {self.session.recording_path.name}")
        else:
            self.record_status.set("Recording is off")
        self.status.set(message)
        self.record_button.configure(text="Stop Recording" if self.session.recording_path else "Record Game",
                                     state="disabled" if replaying else "normal")
        self.save_button.configure(state="disabled" if replaying else "normal")
        self.step_button.configure(state="normal" if replaying else "disabled")
        for label in ("Undo", "Random Move", "Randomize"):
            self.buttons[label].configure(state="disabled" if replaying else "normal")

    def on_board_click(self, event: tk.Event) -> None:
        if self.replay is not None or self.session.mode != "Manual":
            return
        start, spacing = self._geometry()
        col, row = round((event.x-start)/spacing), round((event.y-start)/spacing)
        position = (row, col)
        x, y = start+col*spacing, start+row*spacing
        if position not in self.game.holes or (event.x-x)**2+(event.y-y)**2 > 23**2:
            return
        if position in self.game.pegs:
            self.selected = None if position == self.selected else position
        elif self.selected is not None:
            try:
                self.session.move(self.selected, position)
            except IllegalMoveError:
                self.redraw("Illegal jump. Choose another destination.")
                return
            except OSError as error:
                self._file_error(error)
                return
            self.selected = None
        self.redraw()

    def _stop_activity(self) -> None:
        self.activity = None
        if self._job is not None:
            self.after_cancel(self._job)
            self._job = None

    def _file_error(self, error: OSError) -> None:
        self._stop_activity()
        self.redraw("Recording could not be saved. Use Save Recording As to retry.")
        messagebox.showerror("Recording could not be saved", str(error), parent=self)

    def new_game(self) -> None:
        try:
            session = GameSession(self.board_type.get(), self.board_size.get(), self.mode.get())
            self.session.save()
        except OSError as error:
            self._file_error(error)
            return
        self._stop_activity()
        self.session = session
        self.replay = None
        self.selected = None
        self.redraw()

    def undo(self) -> None:
        self._live_action(self.session.undo)

    def random_move(self) -> None:
        self._live_action(self.session.random_move)

    def randomize(self) -> None:
        self._live_action(self.session.randomize)

    def _live_action(self, action) -> None:
        if self.replay is not None:
            return
        self._stop_activity()
        try:
            action()
        except OSError as error:
            self._file_error(error)
            return
        self.selected = None
        self.redraw()

    def toggle_play(self) -> None:
        if self.activity is not None:
            self._stop_activity()
            self.redraw()
            return
        if self.replay is not None:
            if self.replay.finished:
                self.replay.rewind()
            self.activity = "replay"
        elif self.session.mode == "Automated":
            if not self.game.legal_moves():
                self.redraw()
                return
            self.activity = "autoplay"
        else:
            self.redraw("Choose Automated mode to start the computer.")
            return
        self._tick()

    def _tick(self) -> None:
        self._job = None
        if self.activity == "autoplay":
            try:
                self.session.random_move()
            except OSError as error:
                self._file_error(error)
                return
            if not self.game.legal_moves():
                self.activity = None
        elif self.activity == "replay":
            self.replay.step()
            if self.replay.finished:
                self.activity = None
        else:
            return
        self.selected = None
        self.redraw()
        if self.activity is not None:
            self._job = self.after(self.STEP_DELAY, self._tick)

    def toggle_recording(self) -> None:
        if self.replay is not None:
            return
        self._stop_activity()
        if self.session.recording_path is None:
            self.save_recording_as()
        else:
            try:
                self.session.stop_recording()
            except OSError as error:
                self._file_error(error)
                return
            self.redraw()

    def save_recording_as(self) -> None:
        if self.replay is not None:
            return
        self._stop_activity()
        path = filedialog.asksaveasfilename(parent=self, title="Save game recording",
                                           defaultextension=".json", initialfile="solitaire_game.json",
                                           filetypes=[("JSON text", "*.json"), ("Text files", "*.txt")])
        if path:
            try:
                self.session.record_to(path)
            except OSError as error:
                self._file_error(error)
                return
        self.redraw()

    def open_recording(self) -> None:
        self._stop_activity()
        path = filedialog.askopenfilename(parent=self, title="Open recorded game",
                                         filetypes=[("Game recordings", "*.json *.txt"), ("All files", "*.*")])
        if not path:
            self.redraw()
            return
        try:
            replay = Replay.load(path)
            self.session.stop_recording()
        except (OSError, RecordingError) as error:
            messagebox.showerror("Cannot open recording", str(error), parent=self)
            self.redraw()
            return
        self.replay = replay
        self.board_type.set(replay.board_type)
        self.board_size.set(replay.size)
        self.mode.set(replay.mode)
        self.selected = None
        self.redraw()

    def replay_step(self) -> None:
        self._stop_activity()
        if self.replay is not None:
            self.replay.step()
        self.redraw()

    def rewind_replay(self) -> None:
        self._stop_activity()
        if self.replay is not None:
            self.replay.rewind()
        self.redraw()

    def close(self) -> None:
        self._stop_activity()
        try:
            self.session.save()
        except OSError as error:
            self._file_error(error)
            return
        self.destroy()


if __name__ == "__main__":
    SolitaireWindow().mainloop()
