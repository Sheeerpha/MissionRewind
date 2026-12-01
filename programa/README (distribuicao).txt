==========================================================================
  Mission Rewind  -  version 1.0
  Reset and rewind missions per map  -  theHunter: Call of the Wild
  (formerly "ResetMissionsCOTW")
  Made by Sheeerpha  -  free and open source
==========================================================================

  Português: LEIA-ME_PRIMEIRO.txt   |   Español: LEEME_PRIMERO.txt


SUMMARY IN 30 SECONDS
---------------------
  In the game, resetting missions wipes the missions of EVERY map at once.
  Mission Rewind changes only the map YOU choose, in two ways:

    * RESET EVERYTHING: clears all missions of the map (like a new
      character).
    * GO BACK MISSIONS: rewinds only a few story missions and you replay
      from there (great for a mission that got stuck or bugged).

  What does NOT change: the other maps, level, XP, money, skills, weapons,
  animals, trophies and everything else in the save.

  In short:
    1. Install it (or extract the .zip)
    2. Close the game
    3. Open Mission Rewind
    4. Follow the steps bar at the top, from left to right
    5. Choose the map and what to do, and click the big button
    6. Open the game through the same platform as the save (Steam or Epic)

  The program is not official and may have bugs. That is why it makes a
  backup before anything and lets you undo.


==========================================================================
 PART 1 - DOWNLOAD AND OPEN
==========================================================================

The program comes in TWO VERSIONS. Both are the SAME program, with the
same features: pick the one you find easier.

Where to download: https://github.com/Sheeerpha/MissionRewind/releases/latest
On that page, scroll down to "Assets" and click the file you want.

  +-----------------------+------------------------------------------+
  | INSTALLER             | MissionRewind_Instalador_v1.0.0.exe      |
  | (recommended)         | Installs on the PC and creates shortcuts |
  |                       | in the Start menu and on the Desktop.    |
  +-----------------------+------------------------------------------+
  | PORTABLE (.zip)       | MissionRewind_v1.0.0.zip                 |
  |                       | Installs nothing: just extract and open. |
  |                       | Good if you prefer not to install.       |
  +-----------------------+------------------------------------------+

[A] INSTALLER VERSION
    1. Double-click MissionRewind_Instalador_v1.0.0.exe.
    2. If the blue Windows screen shows up, see item [C] below.
    3. Choose the language and click "Next" until "Install".
       - It does not ask for an administrator password: it installs only
         for your user, in %LOCALAPPDATA%\Programs\MissionRewind.
       - The Desktop shortcut comes ticked (you can untick it).
    4. At the end, leave "Launch Mission Rewind" ticked and click
       "Finish". Later, open it from the Start menu or the shortcut.

    Ran the installer with the program already installed? It asks what to
    do: Update, Repair (install again) or Uninstall.

    To UNINSTALL: Windows Settings > Apps > Mission Rewind > Uninstall
    (or run the installer again > Uninstall).
    Your saves, backups and settings are NOT deleted.

[B] PORTABLE VERSION (.zip)
    1. Right-click the .zip file and choose "Extract All...".
    2. Open the extracted folder and double-click MissionRewind.exe.
       Always use the program from the extracted folder, never from
       inside the .zip.
    3. Keep the folder in a fixed place (for example, on the Desktop or in
       Documents). If you move the folder, Windows Defender may ask you to
       allow it again (see PART 4).

    To REMOVE it: just delete the folder. Your saves and backups stay.

[C] THE BLUE SCREEN "WINDOWS PROTECTED YOUR PC"
    The first time (in both versions), Windows will probably show this
    blue screen.

    It is NORMAL. It shows up for every program without a "digital
    signature" (a paid certificate, renewed every year, that big companies
    buy). This program is free and made by a player, so it does not have
    one. The warning is just a precaution: it does not mean there is a
    virus.

    To continue:
      a) Click "More info" (the small text under the message).
      b) Click the "Run anyway" button.
      Done. Usually this happens only the first time.

    Want to check first? The code is open, anyone can see what the program
    does: https://github.com/Sheeerpha/MissionRewind
    The files on the "Releases" page are built by GitHub itself from that
    code. Always download from the official page.

[D] UPDATES (both versions update themselves)
    Every time it opens, the program checks whether a new version is out.
    If so, the "New version" window shows up with what changed:
      * "Update now": it downloads the new version (only from the
        project's GitHub), checks the file, swaps it in the same place and
        opens again.
      * "Keep this version": nothing changes. A green bar at the top
        reminds you there is a new version ("See and update").
    Your saves, backups and settings do not change when updating.


==========================================================================
 PART 2 - USING THE PROGRAM
==========================================================================

WHEN IT OPENS
    The "Before you start" notice shows up (what the program does and does
    not do). The first time it also:
      * lets you pick the LIGHT or DARK theme;
      * offers "Back up all": a full copy of every save on the PC, before
        anything else (recommended);
      * shows the "How to use" tutorial. It comes back anytime with the
        green "How to use" button at the top.

WHAT THE WINDOW LOOKS LIKE
    * TOP: "How to use", "Settings" (language, theme, accessibility and
      more) and "About".
    * STEPS BAR (right below): Check > Your save > Full backup. Each step
      unlocks the next one. When done, it gets a green ✓. Click a step to
      see its details.
    * LEFT: the MAPS box.
    * RIGHT: the map panel, with the map's photo and badge at the top.
    * BOTTOM: the "Need to undo?" box (always available) and the footer.

    A green frame that "breathes" shows where to click next.

STEP 1 - CHECK
    The program checks whether the game, Steam or another program is using
    the save files.
    * Something that BLOCKS (e.g. the game is open): click "See details",
      fix it (the buttons help) and then "Check again".
    * Just a WARNING (e.g. Steam is open): read it in "See details" and
      click "I read the warning, continue".

STEP 2 - YOUR SAVE
    The program finds your save on its own (Steam or Epic) and shows the
    character's LEVEL, XP, MONEY and missions, so you are sure it is
    yours. The "MOST RECENT" tag marks the save played last. If it is
    right, click "Yes, this is my save".
    * More than one save? Click "⇄ Switch save": there is a card for each
      save, with account, date and level. Click "Use this one".
    * It did not find the save? Click "Choose folder" and choose the
      "Avalanche Studios" folder, inside Documents. The program looks for
      the save in there and remembers that folder next time.

STEP 3 - FULL BACKUP (required)
    If you have none yet, click "Back up the full save": it keeps a copy
    of ALL the save files. You can give it a name (e.g. "before the DLC").
    If your last backup is more than 2 days old, the step turns yellow and
    suggests a new one. You can go on with the old one with "Continue with
    the X-day-old one".

CHOOSE WHAT TO DO: "RESET EVERYTHING" OR "GO BACK MISSIONS"
    In the right panel there are two buttons side by side. Not sure? Click
    "Which one? See the difference" (an illustrated tutorial).

CHOOSE THE MAP (MAPS box, on the left)
    Each map shows how much of its story you have done (e.g. "Story 5/8").
    * Use "Search map..." to find it fast, or the "With progress" filter.
    * "↺ reset" = map already reset (the game recreates its missions when
      you enter it).
    * ⚠ = a game update changed missions of that map after you played
      them (see PART 4).

    RESET EVERYTHING
      Clears ALL missions of the map (story and side), like a new
      character. You can tick several maps (or "Tick all"): the top banner
      shows the badges of all ticked maps.
      Click the green "Reset N maps" button and confirm.

    GO BACK MISSIONS (story)
      Click a map. At the top you see "You are on:" with the NAME of the
      story mission you are on.
      Choose how many missions to go back on the TIMELINE: click or drag,
      use the − and + buttons, the arrow keys or the mouse wheel. The
      program shows the NAME of the mission you will restart at and the
      "What goes back" list.
      * 0 = restarts only the mission you are on, from its beginning (for
        a stuck mission).
      * Side missions LINKED to the missions that go back also go back
        (their names are shown first). Other side missions do not change.
      * When you replay the missions, the game may give XP and money again.
      Click the orange "Go back N missions on ..." button and confirm.

      Mission names are read from the game installed on your PC (nothing
      from the game is shipped with the program). If the game is not
      found, you see "Story mission 5" and you can use "Choose the game
      folder".

    Before changing anything, the program makes a missions backup on its
    own. The other maps never change.

AFTERWARDS (the "Done!" screen reminds you)
    1. Open the game through the SAME platform as the save. The program
       always tells you which one: "Then open the game through STEAM" (or
       EPIC).
    2. If Steam Cloud or Epic Cloud asks which version to use, choose the
       LOCAL one (this computer).
       (If you choose the cloud one, the change is undone.)
    3. Enter the map: the missions will be ready for you to replay.


==========================================================================
 PART 3 - HOW TO UNDO
==========================================================================

At the bottom of the window there is the "Need to undo?" box, ALWAYS
available. The "How does it work?" link opens an illustrated tutorial.

  * "Restore missions"  ->  brings back ONLY the missions.
    1. Click "Restore missions".
    2. Choose the backup in the list (the newest is right below the 🔒).
    3. Check the table below: the YELLOW rows are the ones that will
       change.
    4. Click "Restore this backup" and confirm.

  * "Restore full save"  ->  brings back the WHOLE save.
    Choose a full backup (the name you gave it shows in the list).
    Warning: everything you played after that backup is lost.
    (The current save is kept first, for safety.)

  * "History": a list of everything the program did on this save
    (resets, missions gone back, backups and restores), by day.

  * "Backups folder": opens the folder with the copies. Inside
    Backups_SAVE there is a file explaining how to restore by hand.

YOUR ORIGINAL BACKUP 🔒 (ALWAYS KEPT)
    The first time you use the program, it keeps your missions as they
    were. That original backup is kept FOREVER.
    To get everything back as it was before using the program:
      "Restore missions" -> pick the green "🔒 Original backup" row,
      always at the top of the list -> "Restore this backup" -> confirm.

Where the backups are:
    Documents\BKP_Saves_COTW_Mission_Rewind  (hidden folder)
    -> Backups_MISSIONS : up to 50 missions backups. Past that, the oldest
       one is removed on its own, EXCEPT the original backup 🔒.
    -> Backups_SAVE     : up to 5 full save backups. The oldest stays
       protected for up to 2 days; after that, the protection moves to the
       next one. The newest backup is never deleted.


==========================================================================
 PART 4 - IF A WARNING SHOWS UP
==========================================================================

"Windows is preventing the program from saving files"
    This happens when Windows Defender's "Controlled folder access"
    protection is on (it protects the Documents folder, where the save
    is). Click "How to allow it (step by step)": the program shows 6
    illustrated steps and a button to copy its own path. It takes about a
    minute and only has to be done once.
    Note: if you move the program to another folder, allow it again.

Step 1 says "Something blocks it" or "N warning(s)"
    Something is using the save files (the game, Steam, OneDrive...).
    Click "See details". The window shows what it is and offers buttons
    like "Close Steam" or "Fix". The program NEVER closes anything on its
    own or by force: only when you click. Close the game through the
    game's own menu. This check happens only on your computer.

"I couldn't find the save on my own"
    Use "Choose folder" in step 2 (see PART 2).

"The game changed this map's missions" (⚠ in the maps list)
    A game update added steps to missions you had already done. For
    safety, the program does not rewind those missions. If you want to
    start the map over, use "Reset everything" on it: the game creates the
    missions again, already in the new version.

The game asked which save version to use (cloud)
    Choose LOCAL. If you choose the cloud one, the change is undone.


==========================================================================
 PART 5 - SETTINGS AND TIPS
==========================================================================

Click "Settings" (⚙) at the top of the window:
  * Language: Portuguese, English or Spanish (the first time, the program
    opens in the Windows language).
  * Theme: light or dark.
  * Appearance: "Default" or "Minimalist" (white, gray and a thin font).
  * Accessibility:
      - Text size: 100%, 125% or 150%.
      - Color blindness: Protan (red), Deutan (green), Tritan (blue) or
        Achromatopsia (gray). The program's colors change so they are easy
        to tell apart. Warnings always have an icon and text, never color
        alone.
      - High contrast, Reduce animations and Simple font (the Windows
        one).
  * Jokes: turns the funny messages on or off (when off, only the
    explaining ones stay).
  * Clear cache: deletes only what the program keeps to go faster and
    opens again, as on the first time. It does not delete saves, backups
    or your preferences.
  * Open the logs / Open the backups folder.

Other tips:
  * The program opens a single window: if you click the shortcut again, it
    brings the window that is already open.
  * The map photos were taken in the game by Sheeerpha.
    The map badges are © Expansive Worlds / Avalanche Studios.
  * Works on Windows 10 and 11.
  * Tested on the Steam version. The Epic version is also found and
    should work; reports from Epic players help a lot.


==========================================================================
 FOUND A PROBLEM? HAVE AN IDEA?
==========================================================================

The easiest way: click "💬 Send a suggestion" in the window footer.
Choose Idea, Bug, Praise or Other, write and click "Send". If you want an
answer, leave a contact (optional). You can also send the program's log,
which does not contain your name, the PC name or your account.
In an error window, the "📨 Send this error" button fills in everything.

You can also open an "Issue" on the project page:
    https://github.com/Sheeerpha/MissionRewind/issues
Send a screenshot, what you did before it happened and the log
(Settings > Open the logs, newest file).

The logs are in %LOCALAPPDATA%\MissionRewind\logs (the 5 newest are kept).
Your user name and personal data are masked.


==========================================================================
 LIKE IT?
==========================================================================

The program is free and always will be. If it helped you, you can support
it with the "Like it? Support the project" button in the window footer.
A star on GitHub and telling your friends also helps a lot. Thank you!

Project page (open source):
    https://github.com/Sheeerpha/MissionRewind
