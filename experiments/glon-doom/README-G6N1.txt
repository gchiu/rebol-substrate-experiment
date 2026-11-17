Glon AvP — G6N.1 door proximity/audio build
===========================================

Launch from Windows:

  D:
  cd D:\repos\glon-worktrees\glon-avp-g6k-corridor\dist\g6n1\windows
  run-g6n1.bat

Controls: W/A/S/D move, arrow keys turn, E door, Space fire, Up jump,
Down look, M mute, [ / ] volume, Esc quit.

G6N.1 keeps the seven shared automatic blast doors but makes side-room
activation directional: walking down the central corridor no longer opens
COMMS, CREW QUARTERS, MED BAY or ENGINEERING CONTROL. Intentional approach,
room-side activation, main-Alien activation, obstruction protection and
independent state remain.

Opening and closing now use separate per-door audio voices. The door-open
asset is loaded and an opening hiss is dispatched once per opening transition;
starting a closing sound no longer erases the opening event. The close sound
still plays once per closing transition.

This is an experimental cross-build. Native Windows visual and gameplay
acceptance remains pending.
