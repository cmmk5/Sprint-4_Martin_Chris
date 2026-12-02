# CS449 Sprint 4 Peg Solitaire

Chris Martin

## Run in Visual Studio 2022 or a terminal

Extract the ZIP. Open the Sprint4 folder as a Python project or folder in
Visual Studio 2022. Use Python 3.10 or later with Tkinter. Set gui.py as
the startup file, or open a terminal inside Sprint4 and run:

```powershell
python gui.py
```

Run all tests from that same folder:

```powershell
python -m unittest discover -s tests -v
```

All 28 tests passed during preparation, including six real Tkinter tests.
On a Linux machine without a graphical display, the six GUI tests skip.
The remaining 22 tests can run without a display. No pip packages are needed.

## Play and record

1. Choose a board type, size, and Manual or Automated mode. Changing any
   selector starts a new game. New Game restarts the selected configuration.
2. Click Record Game and choose a .json or .txt filename. Both are readable
   JSON text. Every action is automatically saved. Recording includes all
   actions since New Game, even if Record Game is selected after play starts.
3. In Manual mode, click a peg and then an empty hole two positions away.
   In Automated mode, press Start / Pause. The computer chooses legal moves.
4. Randomize shuffles the current pegs onto playable holes while preserving
   their count. It pauses automated play. Press Start / Pause to resume.
   Random Move makes one randomly chosen legal jump. Undo restores the prior
   position, including a prior position before a shuffle.
5. Play until the status says Game over. The file contains the final board,
   count, and rating. Click Stop Recording if desired. New Game closes the
   prior recording and starts with recording off. Enable recording for each
   new game you want saved.
6. Save Recording As can export the current game or retry to a different
   filename after a storage error. Keep the window open until the retry
   succeeds so that the in-memory action history remains available.

## Replay a text file

Click Open Recording and select a recording. The entire file is validated
before the current game is replaced. Start / Pause plays or pauses the
recorded actions. Next Step advances once. Rewind returns to the initial
board. Board clicks, Randomize, Undo, and recording are disabled during
replay. New Game leaves replay and starts fresh play.

Playback restores the actual saved randomizations and automated moves.
Partial recordings can also be viewed. “Replay finished” means the last
saved action was reached. “Game over” appears only for a terminal board.

## Sample recordings and demonstration

The examples folder contains three complete games generated through the GUI:

- manual.json has 6 manual moves on English size 5 and ends with 2 pegs.
- manual_randomized.json has 25 manual moves and 2 randomizations on
  English size 7 and ends with 7 pegs.
- automated.json has 24 computer-selected moves on English size 7 and
  ends with 8 pegs.

The supplied five-minute MP4 demonstrates all six required record/replay
cases using actual Tkinter frames and computer-generated narration.
Upload it to YouTube or Panopto, verify instructor access, and paste its
link into the report. Add your actual GitHub repository link as well.
The report, source, and video cover the supplied Sprint 4 handout, including
its record/replay requirement, and the overview's Autoplay/design items.

## Design

solitaire.py contains the board hierarchy and shared rules. session.py
coordinates live actions and recording. recording.py saves atomic JSON
snapshots and validates deterministic replay. gui.py handles Tkinter widgets,
file dialogs, clicks, and scheduled playback. Tests cover the model, text
recording, replay, file errors, and real GUI interaction.
