LARA'S MAP AND JOURNAL
Tomb Raider I–III Remastered | Version 1.0
Every adventure deserves to be remembered.

An external, read-only exploration companion with a real-time minimap,
interactive survey, persistent discoveries, custom field notes, expedition
trails and a written journal. No game files or savegames are modified.

======================================================================
1. INSTALLATION
======================================================================

  1. Extract the entire download into a writable folder of your choice,
     preferably outside the game directory.
  2. Launch Tomb Raider I–III Remastered in windowed or borderless mode.
  3. Run Laras_Map_and_Journal.exe. Keep _internal beside the executable.
  4. Return to the game. Alt-Tab to the Controls window to change settings.

No Python installation or mod loader is required for the compiled release.
Run only one instance per folder. Use Exit or the control window's X to quit.
If updating, see section 7 before replacing files.

IMPORTANT: Pause the game manually before opening the interactive survey.
The application does not intercept game input or pause the game for you.
If survey focus fails, click the map to activate its controls.

======================================================================
2. QUICK START: GAMEPLAY
======================================================================

  KEY                         ACTION
  --------------------------  ----------------------------------------
  Scroll Lock                 Show / Hide Minimap
  Numpad +                    Zoom In
  Numpad -                    Zoom Out
  Numpad *                    Cycle Height Mode
  Insert                      Open / Close Survey Map

Insert opens the interactive survey by default, or the passive survey if
configured. The passive survey is a non-interactive overview.

Controller shortcut: optional, disabled by default. Configure it under
Controls > Journal (see section 4).

======================================================================
3. INTERACTIVE SURVEY: MAP AND FIELD NOTES
======================================================================

These controls apply while the interactive survey has focus.

  ACTION                      KEYBOARD / MOUSE       CONTROLLER
  --------------------------  ---------------------  -----------------
  Move Cursor                 Click / Arrow Keys     Left Stick
  Pan Map                     Left / Middle Drag    Left Stick (Edge)
  Zoom In                     Wheel Up               RB
  Zoom Out                    Wheel Down             LB
  Fit / Reset View            Home / Right Click     R3
  Browse Lower Floor          G                      D-pad Down
  Browse Higher Floor         H                      D-pad Up
  Select Marker Symbol        1–6 / Symbol Strip     D-pad Left / Right
  Place / Change Symbol       P                      A
  Write / Edit Field Note     Enter / Double Click   Y
  Delete Field Note           Delete                 X
  Open Field Journal          J                      View
  Close Survey                Esc / Insert           B

Mouse panning works at any zoom. With a controller, move the cursor to
an edge of the map and keep pushing the left stick to scroll further.
A simple click selects a location; dragging does not edit field notes.
Floor browsing includes an overview of all explored floors. Adjust Survey
floor grouping under Map > Map view to reduce excessive elevation layers.

FIELD NOTE SYMBOLS

  1  Pin        General Location
  2  Lock       Locked Doors
  3  Mystery    Puzzles / Unsolved Mysteries
  4  Enemy      Dangerous Encounters
  5  Item       Useful Objects
  6  Trap       Environmental Hazards

Select a location and a symbol, then press P (keyboard) or A (controller)
to place it. Add optional text using Enter / Double Click or Y.
Field note text is limited to 100 characters. Changing an existing symbol
preserves its text. Older field notes use the Pin symbol by default.

Symbols appear on both maps and respect floor filters. Symbols and field
note text scale with survey zoom. Text is displayed only on the large map
and may be shortened or hidden at the drawing boundaries.
To hide custom symbols on the minimap, disable Markers > Show field notes
on minimap. This is independent of automatically discovered game markers.

======================================================================
4. CONTROLLER SHORTCUT SETUP
======================================================================

Open Controls > Journal. Enable Controller in survey editor.
Choose a Controller survey shortcut mode:

  Disabled              No gameplay shortcut (default).
  Single button         Press and release the selected button.
  Hold button           Hold for at least 1 second, then release.
  Button combination    Hold two different buttons together, then
                        release both. Either press/release order works.

Available buttons: A, B, X, Y, LB, RB, LT, RT, L3, R3, View, Menu,
and all four D-pad directions. LT/RT activate at about half travel.
The shortcut triggers on release, not while held. It is inactive during
text entry and in the expedition book.

Choose a shortcut that does not conflict with your in-game controls.
L3 sprints in TR3; L3 + R3 and LB + RB may conflict with Photo Mode.
A completed shortcut takes priority over overlapping survey controls.
An incomplete hold or combination may delay a selected button's normal
survey action until release. Game inputs are never blocked.

Your selection is saved automatically. Old fixed L3 settings are not
carried over; select a new shortcut if needed. Insert remains available
with the default keyboard hotkeys.

======================================================================
5. FIELD JOURNAL AND VIRTUAL KEYBOARD
======================================================================

Open the written journal with J (keyboard) or View (controller) while the
interactive survey is focused. You can also use the expedition controls
to revisit recorded levels and surveys.

  JOURNAL ACTION             KEYBOARD / MOUSE       CONTROLLER
  -------------------------  ---------------------  ------------------
  Select Recorded Page       Click Page List        D-pad Up / Down
  Write Journal Entry        Type in Text Area      Y
  Save                       Save / Ctrl+S           See Text Entry Below
  Export Page                Export Page Button     Use Mouse Button
  Close Journal              Esc / Close Journal    B

VIRTUAL KEYBOARD (CONTROLLER)

  BUTTON                     ACTION
  -------------------------  -----------------------------------------
  D-pad                      Select Character
  A                          Type Character
  X                          Backspace
  LB                         Toggle Letter Case
  RB                         Insert Space
  View                       New Line (Written Journal Only)
  Y                          Save Field Note / Append Journal Text
  B                          Cancel Text Entry

The virtual keyboard size is adjustable under Appearance > Virtual
keyboard size (70–160%). Available map space limits its maximum size.

======================================================================
6. CUSTOMIZATION AND EXPEDITION TOOLS
======================================================================

  Map             Map size, zoom, height display, orientation and position.
  Appearance      Shape, theme, border, labels and text / keyboard sizes.
  Journal         Survey controls, controller shortcut, forget level.
  Markers         Discovered game markers and minimap field note visibility.
  Audio           Physical sounds, optional voice, volume and rarity.
  Expedition      Trails, reset trail, recorded levels and expedition book.

CONTROL PANEL NAVIGATION
Use the left-hand settings sidebar to switch between Map, Appearance, Journal,
Markers, Audio and Expedition. The Journal page contains the survey and keyboard controls.
Scroll the settings page if controls extend beyond the window. Resize the
control panel in either direction as needed.

SURVEY FLOOR GROUPING
Under Map > Map view > Survey floor grouping, choose:

  MODE          MAX. FLOORS   RECOMMENDED FOR
  ------------  ------------  ----------------------------------------
  Detailed      10            Complex buildings and stacked rooms
  Balanced       6            General exploration (default)
  Broad          3            Outdoor levels and sloping terrain

These are maximums, not fixed floor counts. Nearby elevation bands
are combined when needed. Smaller levels may have fewer floors. As new
rooms are discovered, floor groups may adjust.
Use Detailed if separate overlapping storeys become hidden by grouping.
This setting affects individual survey floors, not the minimap height modes
or the all-floors overview. Actual elevations and recorded data are unchanged.
The preference is saved automatically; changing it resets the floor selection.

MINIMAP POSITION
Under Map, adjust Horizontal and Vertical position independently (0–100%).
Reset position (Top Right) restores the default. Position follows the game
client and is saved automatically. The large survey remains centered.

RESET EXPLORATION TRAIL
Under Expedition, choose Reset exploration trail and confirm. Only the
current level's recorded route is cleared. Rooms, markers, field notes,
written journal pages and previous exports remain intact. Recording resumes
from Lara's current position.

AUDIO
Physical sounds are procedurally generated. The optional original TR2 voice
cue is extracted locally. If automatic lookup fails, choose the game folder
or the folder containing TR2_MAIN.SFX in Audio. A matching SHA-256 is required;
missing or mismatched samples are silent. No recordings are bundled and no
TR4–6 dependency is required.

======================================================================
7. UPDATING, BACKUP AND UNINSTALLATION
======================================================================

Close the application before copying or removing any files.
To retain your settings and discoveries, back up these files if present:

  settings.json       Preferences and Controls
  exploration.json    Discovered Rooms
  markers.json        Discovered Game Objects
  annotations.json    Custom Symbols and Field Notes
  expedition.json     Recorded Geometry and Routes
  field_journal.json  Written Journal Pages
  surveys/            Exported Surveys

Also keep manually exported pages you wish to preserve. When updating,
copy these files from your old folder to the new one. Do not overwrite
existing journal data with empty files. Built-in defaults are used if
settings.json is absent. Existing journal data needs no migration.

To uninstall, close the application and delete its folder. Back up your
journal first if you wish to keep it. No game files need restoring.

======================================================================
8. COMPATIBILITY, LICENSE AND SOURCE
======================================================================

Target: Windows x64, Tomb Raider I–III Remastered, Steam Challenge Mode
Update 4 (Build 25209630). Legacy profiles are included for Gold Edition.
See COMPATIBILITY.txt for evidence, limitations and unverified items.
Intended for offline single-player only. Read-only access does not guarantee
anti-cheat compatibility. Collision geometry, visibility, doors, floors and
markers are approximations. Different level variants sharing game, level
and room count may share history; use separate folders if necessary.

GPL-3.0; see LICENSE and NOTICE.txt. Corresponding source and build scripts
are included in the _internal/source_code RAR. Third-party runtime notices are in licenses/.
No game binaries, Gold Edition files or original game audio are distributed.
This is an unofficial fan project, not affiliated with the game publisher.

See LEVEL_THEMES.txt for theme details.


Happy raiding!
