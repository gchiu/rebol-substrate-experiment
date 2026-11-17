Glon AvP — G6N automatic doors build
====================================

Launch from Windows:

  D:
  cd D:\repos\glon-worktrees\glon-avp-g6k-corridor\dist\g6n\windows
  run-g6n.bat

Controls: W/A/S/D move, arrow keys turn, E door, Space fire, Up jump,
Down look, M mute, [ / ] volume, Esc quit.

G6N installs seven automatic blast doors: ENGINEERING, MAIN ACCESS, BRIDGE,
COMMS, CREW QUARTERS, MED BAY and ENGINEERING CONTROL. They open on approach,
stay open while an actor is near, close after a delay, reverse if obstructed,
and block movement and line of sight through their actual leaf spans. The
existing G6M deck, G6L rooms, door audio, cocoon and alien gameplay are
retained.

The supplied space imagery and audio retain their source/licence notes under
experiments/glon-doom/assets/. SDL2 is under its zlib licence
(SDL2-LICENSE.txt).

This is an experimental cross-build. Native Windows visual and gameplay
acceptance remains pending.
