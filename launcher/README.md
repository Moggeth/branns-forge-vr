# Brann's Forge launcher

The pinned Windows launcher and the **Brann’s Forge** desktop shortcut open the same native Adventure. You can also double-click `Brann's Forge Launcher.cmd` in the game folder. Opening the shortcut a second time brings the existing launcher forward.

![Adventure home at 936 by 703 pixels](../docs/launcher/home.webp)

## Play

Choose **VR headset** or **Desktop**, then **Play**. VR brings up SteamVR when necessary and waits for its server and compositor. If the headset stays red, check Vive Console, the link box and `logs/steamvr-startup.log`. Desktop uses mouse and keyboard. The launcher remembers the last successful display choice in `logs/launcher-preferences.json`. New sessions start in Adventure with extras off.

Select the current mode to change it. **Director** gives a second player a tactical view. Choose the native window for a projector or the slower browser option under **Game options**. **Fairy co-op** includes Little Wing. **World Builder** opens a second Orchard Highlands window. **Little Orchard** opens the planet and world editing tools. See the [builder guide](../docs/WORLD-BUILDER.md).

**Game options** also controls the extra local player and experimental spreading fire. Use **Back** or **Esc** to return. **Labs & demos** opens the separate animation, lighting, weather, Bellworks and Ember Gallery stages. Each selection explains what it does. The optional Ember Gallery export is an older build. Missing demo files disable only that entry.

[Browse modes](../docs/launcher/modes.webp) · [Director options](../docs/launcher/options.webp)

## Sessions and recovery

Use **Return to game** to bring an existing session forward. Closing the launcher leaves the game running. **End session** asks before closing the game and helpers. Finish active conversations or crafting first because shutdown can cancel a commission and refund it. Close or end a session before switching modes.

**Logs** opens the local diagnostics folder. Check `launcher-events.log`, the newest `launcher-*.err.log` and `launcher-*.out.log`, and `launcher-ui-errors.log`. The game and service retain their own logs. When Windows briefly holds redirected logs open, wait for the status retry. If needed, close only the launcher and reopen its shortcut. Never stop the session just to refresh the launcher.

## Development

Windows PowerShell 5.1 loads `shell.xaml` and `launcher.ps1`. Use the installed version of Windows PowerShell with STA. Launch commands use fixed flags passed to the existing start and stop scripts. Earlier batch entry points and shortcuts are archived in `legacy/` and `legacy-shortcuts/`.

Run these commands from the repository root.

```powershell
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File launcher/launcher.ps1 -Validate
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File launcher/launcher.ps1 -SmokeTest
```

Validation drives the WPF selectors, flags, animation clocks and stale process checks. The smoke test writes the home, secondary screens, simulation and size previews to `outputs/launcher-*.png`. It redirects start and stop to temporary stand-ins, which exercise task locking, preferences, live session detection, confirmation and error recovery. Neither test needs a headset or starts the game. The separate `-SmokeLaunchDesktop` flag starts the real native Director desktop session and leaves it running. Only use that flag when no game is active.

Keep the existing launcher entry point and the window title stable so the pinned shortcut can find the window. The logo uses WPF text geometry and drawn paths. The backdrop was generated from the [Brann character sheet](../assets/smithy-source/brann/brann-concept.jpg). Ember animation respects Windows animation preferences and pauses when the window loses focus, while a task is starting and during play.
