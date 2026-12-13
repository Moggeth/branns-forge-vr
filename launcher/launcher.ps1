[CmdletBinding()]
param([switch]$Validate,[switch]$SmokeTest,[switch]$SmokeLaunchDesktop)

$ErrorActionPreference = 'Stop'
$script:root = Split-Path $PSScriptRoot -Parent
$script:logs = Join-Path $script:root 'logs'
$script:engine = Join-Path $script:root 'tools/godot/Godot_v4.7.2-stable_win64.exe'
$script:powerShell = Join-Path $PSHOME 'powershell.exe'
$script:task = $null
$script:taskOut = ''
$script:taskErr = ''
$script:taskLabel = ''

# These are deliberately explicit. Nothing typed into the UI becomes a shell command.
$script:experimentCatalog = @(
  [pscustomobject]@{id='animation'; title='Animation Lab'; summary='Inspect characters and motion in an offline desktop stage.'; detail='Inspect movement on a desktop stage. Finish any conversation or commission first. Opening this lab closes an active game.'; kind='script'; file='Start Animation Lab.ps1'; arguments=@(); vr=$false},
  [pscustomobject]@{id='animation-vr'; title='Animation Lab - VR'; summary='Inspect animation at headset scale.'; detail='Study movement in VR. Finish any conversation or commission first. Opening this lab closes an active game.'; kind='script'; file='Start Animation Lab.ps1'; arguments=@('-VR'); vr=$true},
  [pscustomobject]@{id='visual'; title='Visual Lab'; summary='Compare workshop lighting and visual styles on desktop.'; detail='Compare workshop lighting and visual styles on desktop. Your Adventure save stays separate.'; kind='script'; file='Visual Lab.ps1'; arguments=@(); vr=$false},
  [pscustomobject]@{id='weather'; title='Weather Lab'; summary='Try day, night, snow, rain, and spreading fire on desktop.'; detail='Experiment with weather, daylight and fire in a separate desktop playground.'; kind='script'; file='Weather Lab.ps1'; arguments=@(); vr=$false},
  [pscustomobject]@{id='bellworks'; title='Bellworks'; summary='Practice Sunskipper and the bells in an offline desktop demo.'; detail='Try Sunskipper and ring the bells. This demo resets when you close it.'; kind='godot'; file=''; arguments=@('--playful-demo'); vr=$false},
  [pscustomobject]@{id='bellworks-persistent'; title='Bellworks - Persistent'; summary='Play the Bellworks demo with its own saved progress.'; detail='Practice the bells and save your progress separately from Adventure.'; kind='godot'; file=''; arguments=@('--playful-demo','--demo-persistent'); vr=$false},
  [pscustomobject]@{id='ember-desktop'; title='Ember Gallery - Desktop'; summary='Play the exported fire-and-Bellworks gallery on the monitor.'; detail='An older, standalone version of the fire and Bellworks gallery for desktop.'; kind='export'; file='outputs/ember-gallery-build/EmberGallery.exe'; arguments=@('--xr-mode','off'); vr=$false},
  [pscustomobject]@{id='ember-vr'; title='Ember Gallery - VR'; summary='Play the exported gallery through SteamVR.'; detail='Explore an earlier version of the gallery with a SteamVR headset.'; kind='export'; file='outputs/ember-gallery-build/EmberGallery.exe'; arguments=@('--xr-mode','on'); vr=$true}
)

$script:modes = @(
  @{title='Adventure'; icon='Mountains'; tag='Single player'; help='Explore the world and craft at the forge.'},
  @{title='Director'; icon='Director'; tag='Hero and game master'; help='Direct encounters for a second player from a tactical view.'},
  @{title='Fairy co-op'; icon='Wing'; tag='Hero and Little Wing'; help='A second local player flies alongside you as Little Wing.'},
  @{title='World Builder'; icon='Tree'; tag='Orchard Highlands'; help='Shape forests, bridges and paths in a second window.'},
  @{title='Little Orchard'; icon='Planet'; tag='Whole planet'; help='Explore a tiny planet on foot or shape it from above.'}
)
$script:role = 0
$script:lab = 0
$script:page = 'Home'
$script:running = $false
$script:lastState = ''
$script:tick = 0
$script:smokeError = $null
$script:testMode = [bool]($Validate -or $SmokeTest)
$script:ui = @{}
$script:modeButtons = @()
$script:labButtons = @()
$script:settingsPath = Join-Path $script:logs 'launcher-preferences.json'

function Get-LabProblem($item) {
  if ($script:running -and $item.id -in 'animation','animation-vr') {
    return 'End your current session before opening the animation stage.'
  }
  $files = switch ($item.kind) {
    'export' {
      $item.file
      'outputs/ember-gallery-build/EmberGallery.pck'
      if ($item.vr) { 'scripts/Start-EmberGalleryVR.ps1' }
    }
    'script' { $item.file }
    'godot' { 'tools/godot/Godot_v4.7.2-stable_win64.exe' }
  }
  foreach ($file in $files) {
    if (!(Test-Path -LiteralPath (Join-Path $script:root $file) -PathType Leaf)) {
      return "Missing $file. Restore this demo to open it."
    }
  }
}

function Assert-LauncherConfiguration {
  $ids = @{}
  foreach ($item in $script:experimentCatalog) {
    if ($ids.ContainsKey($item.id)) { throw "Duplicate experiment id $($item.id)" }
    $ids[$item.id] = $true
    if ($item.kind -notin @('script','godot','export')) { throw "Unknown experiment kind $($item.kind)" }
  }
  foreach ($file in @('start.ps1','stop.ps1','launcher/shell.xaml','launcher/assets/forge-at-dusk.png')) {
    if (!(Test-Path -LiteralPath (Join-Path $script:root $file))) { throw "Restore the missing file $file and reopen the launcher." }
  }
}

function Get-GameArguments {
  if ($ui.Desktop.IsChecked) { '-Desktop' }
  if ($script:role -eq 1) {
    if ($ui.Native.IsChecked) { '-DirectorLocal' } else { '-DirectorMode' }
  }
  if ($script:role -eq 2 -or $ui.Fairy.IsChecked) { '-FairyCoop' }
  if ($script:role -in @(3,4)) { '-WorldBuilder' }
  if ($script:role -eq 4) { '-OrchardPlanet' }
  if ($ui.Fuel.IsChecked) { '-ExperimentalFuelCombat' }
}

function Set-LauncherStatus([string]$message, [bool]$failed = $false) {
  $ui.Status.Text = $message
  $ui.Status.ToolTip = $message
  $ui.Indicator.Fill = if ($failed) { '#FF9279' } elseif ($script:task) { '#FFC364' } else { '#7DD9AF' }
}

function Set-LauncherPage([string]$page) {
  $prior = $script:page
  $script:page = $page
  $ui.Layout.MaxWidth = if ($page -eq 'Home') { 398 } else { 440 }
  $ui.Layout.Margin = if ($page -eq 'Home') { '41,27,34,14' } else { '32,61,21,20' }
  foreach ($name in 'Home','Modes','Settings','Labs','Notice') {
    $ui[$name].Visibility = if ($name -eq $page) { 'Visible' } else { 'Collapsed' }
  }
  $ui.Veil.Visibility = if ($page -eq 'Home') { 'Collapsed' } else { 'Visible' }
  $ui.GoBack.Visibility = if ($page -in 'Modes','Labs','Settings') { 'Visible' } else { 'Collapsed' }
  $ui.OpenLabs.Visibility = if ($page -eq 'Labs') { 'Collapsed' } else { 'Visible' }
  $ui.OpenLabs.IsEnabled = $page -ne 'Notice'
  $ui.StopGame.IsEnabled = $page -ne 'Notice' -and !$script:task
  $ui.LaunchGame.IsDefault = $page -eq 'Home'
  if ($page -eq 'Home' -and !$script:task) { Update-GameSummary }
  $ui.Done.IsDefault = $page -eq 'Settings'
  $target = switch ($page) {
    'Modes' { $script:modeButtons[$script:role] }
    'Labs' { $script:labButtons[$script:lab] }
    'Settings' { if ($ui.Fairy.IsEnabled) { $ui.Fairy } else { $ui.Fuel } }
    'Notice' { $ui.Cancel }
    default { if ($prior -eq 'Settings') { $ui.Options } elseif ($prior -eq 'Modes') { $ui.Mode } else { $ui.LaunchGame } }
  }
  [void]$target.Focus()
  Update-Hearth
}

function Show-Notice([string]$title,[string]$body,[bool]$confirmStop=$false) {
  $script:previousPage = $script:page
  $ui.NoticeTitle.Text = $title
  $ui.Details.Text = $body
  $ui.Confirm.Visibility = if ($confirmStop) { 'Visible' } else { 'Collapsed' }
  $ui.Cancel.Content = if ($confirmStop) { 'Keep playing' } else { 'Go back' }
  $ui.Cancel.Style = if ($confirmStop) { $window.FindResource([Windows.Controls.Button]) } else { $window.FindResource('Action') }
  Set-LauncherPage Notice
}

function Exit-LauncherPage {
  if ($script:page -eq 'Notice') { Set-LauncherPage $script:previousPage; Update-Session -Refresh }
  else { Set-LauncherPage Home }
}

function Set-ButtonSelection($buttons,[int]$chosen) {
  for ($i=0; $i -lt $buttons.Count; $i++) {
    $active = $i -eq $chosen
    $buttons[$i].BorderBrush = if ($active) { '#E2B264' } else { '#425761' }
    $buttons[$i].Background = if ($active) { '#F5333029' } else { '#F115262F' }
    $buttons[$i].Content.Children[0].Visibility = if ($active) { 'Visible' } else { 'Hidden' }
  }
}

function Update-GameSummary {
  $role = $script:role
  $mode = $script:modes[$role]
  $ui.ModeTitle.Text = $mode.title
  $ui.ModeTag.Text = if ($role -eq 0 -and $ui.Fairy.IsChecked) { 'With Little Wing' } else { $mode.tag }
  $ui.ModeIcon.Data = $window.FindResource($mode.icon)
  $ui.Mode.ToolTip = $mode.help
  [Windows.Automation.AutomationProperties]::SetHelpText($ui.Mode,$mode.help)
  [Windows.Automation.AutomationProperties]::SetName($ui.Mode,"Change game mode, $($mode.title)")
  $ui.DirectorOptions.Visibility = if ($role -eq 1) { 'Visible' } else { 'Collapsed' }
  $ui.Fairy.IsEnabled = $role -ne 2
  $ui.FairyNote.Text = if ($role -eq 2) { 'Included in Fairy co-op.' } else { 'Invite a second local player to fly alongside you.' }
  $total = [int]$ui.Fuel.IsChecked + [int]($role -ne 2 -and $ui.Fairy.IsChecked) + [int]($role -eq 1 -and $ui.Browser.IsChecked)
  $ui.OptionsLabel.Text = if ($total) { "Game options ($total)" } else { 'Game options' }
  Set-ButtonSelection $script:modeButtons $role
}

function Select-GameMode([int]$index) {
  if ($index -eq 2 -and $script:role -ne 2) {
    $script:wasFairy = $ui.Fairy.IsChecked
    $ui.Fairy.IsChecked = $true
  } elseif ($index -ne 2 -and $script:role -eq 2) { $ui.Fairy.IsChecked = $script:wasFairy }
  $script:role = $index
  Update-GameSummary
}

function Select-Experiment([int]$index) {
  $script:lab = $index
  $item = $script:experimentCatalog[$index]
  $problem = Get-LabProblem $item
  $ui.ExperimentDetail.Text = if ($problem) { $problem } else { $item.detail }
  $ui.ExperimentDetail.Foreground = if ($problem) { '#FFBD9C' } else { '#D4DFDE' }
  $ui.LaunchExperiment.IsEnabled = !$problem -and !$script:task
  $ui.LaunchExperiment.Content = if ($problem) { 'Unavailable' } else { "Open $($item.title)" }
  Set-ButtonSelection $script:labButtons $index
}

function New-Choice([int]$index,$entry,[bool]$isMode) {
  $button = [Windows.Controls.Button]::new()
  $button.Tag = $index
  $button.HorizontalContentAlignment = 'Stretch'
  $button.Padding = if ($isMode) { '14,12' } else { '14,7' }
  $button.Margin = if ($isMode) { '0,0,0,9' } else { '0,0,0,5' }
  [Windows.Automation.AutomationProperties]::SetName($button,$entry.title)
  $row = [Windows.Controls.Grid]::new()
  $button.Content = $row
  $check = [Windows.Shapes.Path]::new()
  $check.Data = [Windows.Media.Geometry]::Parse('M0,6 L5,11 14,1')
  $check.Stroke = '#FECB77'
  $check.StrokeThickness = 2
  $check.HorizontalAlignment = 'Right'
  $check.VerticalAlignment = 'Center'
  [void]$row.Children.Add($check)
  $words = [Windows.Controls.StackPanel]::new()
  $words.Margin = if ($isMode) { '46,0,20,0' } else { '0,0,23,0' }
  [void]$row.Children.Add($words)
  $name = [Windows.Controls.TextBlock]::new()
  $name.Text = $entry.title
  $name.FontSize = if ($isMode) { 17 } else { 15 }
  [void]$words.Children.Add($name)
  if ($isMode) {
    $icon = [Windows.Shapes.Path]::new()
    $icon.Data = $window.FindResource($entry.icon)
    $icon.Style = $window.FindResource('Glyph')
    $icon.Stroke = '#F7C97B'
    $icon.Width = $icon.Height = 29
    $icon.HorizontalAlignment = 'Left'
    [void]$row.Children.Add($icon)
    $note = [Windows.Controls.TextBlock]::new()
    $note.Text = $entry.help
    $note.Margin = '0,3,0,0'
    $note.FontSize = 13.5
    $note.FontWeight = 'Normal'
    $note.TextWrapping = 'Wrap'
    $note.Foreground = '#BFCDD0'
    [void]$words.Children.Add($note)
    [Windows.Automation.AutomationProperties]::SetHelpText($button,$entry.help)
    $button.Add_Click({ Select-GameMode $this.Tag; Set-LauncherPage Home })
    [void]$ui.Choices.Children.Add($button)
  } else {
    [Windows.Automation.AutomationProperties]::SetHelpText($button,$entry.summary)
    $button.ToolTip = $entry.summary
    $button.Add_Click({ Select-Experiment $this.Tag })
    [void]$ui.Experiments.Children.Add($button)
  }
  return $button
}

function Get-RecordedProcess($entry) {
  if (!$entry -or !$entry.pid) { return }
  $p = Get-Process -Id $entry.pid -ErrorAction SilentlyContinue
  if ($p -and $p.Path -eq $entry.path -and $p.StartTime.ToUniversalTime().Ticks -eq ([datetime]$entry.started).ToUniversalTime().Ticks) { return $p }
}

function Get-SessionState {
  $record = Join-Path $script:logs 'runtime.json'
  if (!(Test-Path -LiteralPath $record)) { return 'Ready to play' }
  $runtime = Get-Content -LiteralPath $record -Raw | ConvertFrom-Json
  $game = $runtime.game
  if (Get-RecordedProcess $game) {
    if ($null -eq $game.desktopMode) { return 'Playing Animation Lab' }
    $label = if ($game.orchardPlanet) { 'Little Orchard' } elseif ($game.worldBuilder) { 'World Builder' } elseif ($game.directorMode -or $game.directorLocal) { 'Director' } elseif ($game.fairyCoop) { 'Fairy co-op' } else { 'Adventure' }
    $screen = if ($game.desktopMode) { 'Desktop' } else { 'VR' }
    return "Playing $label on $screen"
  }
  if ((Get-RecordedProcess $runtime.audio) -or (Get-RecordedProcess $runtime.service)) { return 'Ready to play with helpers running' }
  return 'Ready to play'
}

function Update-Session([switch]$Refresh) {
  if ($script:task) { return }
  try { $state = Get-SessionState } catch {
    $script:lastState = ''
    Set-LauncherStatus 'Cannot read session state. Check runtime.json in Logs.' $true
    return
  }
  if (!$Refresh -and $state -eq $script:lastState) { return }
  $script:lastState = $state
  $script:running = $state.StartsWith('Playing ')
  $ui.StopGame.Visibility = if ($state -eq 'Ready to play') { 'Collapsed' } else { 'Visible' }
  $ui.PlayLabel.Text = if ($script:running) { 'Return to game' } else { 'Play' }
  $ui.Setup.Visibility = $ui.Options.Visibility = if ($script:running) { 'Collapsed' } else { 'Visible' }
  $ui.Playing.Visibility = if ($script:running) { 'Visible' } else { 'Collapsed' }
  $ui.ActiveTitle.Text = $state
  if ($script:running -and $script:page -in 'Modes','Settings') { Set-LauncherPage Home }
  if ($script:page -eq 'Labs') { Select-Experiment $script:lab }
  Update-Hearth
  if ($script:running) { Set-LauncherStatus 'Game running' }
  else { Set-LauncherStatus $state }
}

function Set-TaskBusy([bool]$busy) {
  Update-Hearth
  $ui.LaunchGame.IsEnabled = !$busy
  $ui.StopGame.IsEnabled = !$busy
  $ui.Book.IsEnabled = !$busy
  $ui.OpenLabs.IsEnabled = !$busy
  $ui.GoBack.IsEnabled = !$busy
  if ($busy) { $ui.LaunchExperiment.IsEnabled = $false }
  else {
    Select-Experiment $script:lab
    Update-Session -Refresh
  }
}

function Show-LauncherError([string]$message) {
  Set-LauncherStatus 'Check Logs for details.' $true
  Write-LauncherEvent $message
  $title = 'Launch paused'
  $detail = switch -Regex ($message) {
    'SteamVR|headset' {
      $title = 'VR is not ready'
      'Check your headset connection and start SteamVR from Steam. Try again when it is ready, or choose Desktop to play on your monitor.'
      break
    }
    'active Brann conversation|crafting job' { 'Finish your conversation or crafting job with Brann before opening the animation lab.'; break }
    'already running|predates the live' { 'Another mode is running. Finish your current session before switching modes.'; break }
    'Port 8787' { 'Another app is using the game service port (8787). Close that app before trying again.'; break }
    'Node is missing' { 'Install Node.js 22.6 or later, then reopen the launcher.'; break }
    'Setup Tools|dependencies are missing' { 'Some game components are missing. Run Setup Tools.ps1 in the game folder, then reopen the launcher.'; break }
    'Audio helper' { 'The audio helper could not connect. End the current session and try again. The audio-host logs have more detail.'; break }
    'Forge service' { 'The local game service did not start. Open Logs to check the service errors and try again.'; break }
    'Shutdown' { $title = 'Still running'; 'Close the game window, then try ending the session again.'; break }
    'Restore this demo' { 'This demo is missing. Restore its files, then reopen Labs & demos.'; break }
    default { 'The requested window did not open. Check the latest launcher error in Logs, then try again.' }
  }
  Show-Notice $title $detail
}

function Invoke-GameLaunch {
  if ($script:task) { return }
  if ($script:running) {
    try {
      $record = Get-Content -LiteralPath (Join-Path $script:logs 'runtime.json') -Raw | ConvertFrom-Json
      $p = Get-RecordedProcess $record.game
      if (!$p) { Update-Session -Refresh; return }
      if (!$p.MainWindowHandle) { Set-LauncherStatus 'Waiting for the game window to open.'; return }
      Show-ExistingWindow $p
    } catch { Show-LauncherError 'Could not find the running game.' }
    return
  }
  $flags = @(Get-GameArguments)
  Start-LauncherTask 'Adventure' (Join-Path $script:root 'start.ps1') $flags
  if ($script:task) {
    $ui.PlayLabel.Text = 'Starting...'
    if (!$ui.Desktop.IsChecked) { Set-LauncherStatus 'Starting SteamVR. This can take about a minute.' }
  }
}

function Complete-LauncherTask {
  if (!$script:task -or !$script:task.HasExited) { return }
  $script:task.WaitForExit()
  $code = $script:task.ExitCode
  $result = Read-LauncherLog $script:taskOut
  $problem = Read-LauncherLog $script:taskErr
  if ($null -eq $result -or $null -eq $problem) { return }
  if ([string]::IsNullOrWhiteSpace([string]$code)) { $code = if ($problem) { 1 } else { 0 } }
  ("{0:o} finish label={1} exit={2}" -f (Get-Date),$script:taskLabel,$code) | Add-Content (Join-Path $script:logs 'launcher-events.log')
  $script:task.Dispose()
  $script:task = $null
  Set-TaskBusy $false
  if ($code -ne 0) {
    Show-LauncherError "$($script:taskLabel) exited with code $code. $problem"
  } elseif ($script:taskLabel -eq 'Adventure') {
    $script:launchSucceeded = $result -match 'Brann is ready'
    if ($script:launchSucceeded) {
      try { @{ desktop = [bool]$ui.Desktop.IsChecked } | ConvertTo-Json | Set-Content -LiteralPath $script:settingsPath }
      catch { Write-LauncherEvent "Cannot save display preference. $_" }
    }
  } elseif ($script:taskLabel -ne 'Shutdown') { Set-LauncherStatus "$($script:taskLabel) opened." }
}
function Read-LauncherLog([string]$path) {
  if (!(Test-Path -LiteralPath $path)) { return '' }
  try {
    $stream = [IO.File]::Open($path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::ReadWrite)
    try {
      $reader = New-Object IO.StreamReader($stream)
      try { return $reader.ReadToEnd().Trim() } finally { $reader.Dispose() }
    } finally { $stream.Dispose() }
  } catch [IO.IOException] { return $null }
}

function Start-LauncherTask([string]$label,[string]$file,[string[]]$arguments) {
  if ($script:task) { Set-LauncherStatus 'A launch or shutdown is already in progress.' $true; return }
  New-Item -ItemType Directory -Force -Path $script:logs | Out-Null
  $stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
  $script:taskOut = Join-Path $script:logs "launcher-$stamp.out.log"
  $script:taskErr = Join-Path $script:logs "launcher-$stamp.err.log"
  $script:taskLabel = $label
  $argLine = @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"'+$file+'"')) + $arguments
  try {
    $script:task = Start-Process -FilePath $script:powerShell -ArgumentList $argLine -WorkingDirectory $script:root -WindowStyle Hidden -RedirectStandardOutput $script:taskOut -RedirectStandardError $script:taskErr -PassThru
    Set-TaskBusy $true
    if ($label -eq 'Shutdown') { Set-LauncherStatus 'Ending your session...' }
    else { Set-LauncherStatus "Starting $label..." }
    ("{0:o} start label={1} pid={2}" -f (Get-Date),$label,$script:task.Id) | Add-Content (Join-Path $script:logs 'launcher-events.log')
  } catch { Show-LauncherError "Could not start $label. $_" }
}

function Start-Experiment {
  if ($script:task) { return }
  Update-Session
  $item = $script:experimentCatalog[$script:lab]
  $problem = Get-LabProblem $item
  if ($problem) { Show-LauncherError $problem; return }
  if ($item.id -eq 'ember-vr') {
    Start-LauncherTask $item.title (Join-Path $script:root 'scripts/Start-EmberGalleryVR.ps1') @()
    return
  }
  if ($item.kind -eq 'script') {
    Start-LauncherTask $item.title (Join-Path $script:root $item.file) $item.arguments
    return
  }
  try {
    if ($item.kind -eq 'godot') {
      $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
      $args = @('--path',('"'+(Join-Path $script:root 'godot')+'"'),'--xr-mode','off','--log-file',('"'+(Join-Path $script:logs "bellworks-$stamp.log")+'"'),'--') + $item.arguments
      [void](Start-Process -FilePath $script:engine -ArgumentList $args -WorkingDirectory (Join-Path $script:root 'godot') -PassThru)
    } else {
      $exe = Join-Path $script:root $item.file
      if (!(Test-Path -LiteralPath $exe)) { throw "Missing exported build: $exe" }
      $exportRoot = Split-Path $exe -Parent
      $pack = Join-Path $exportRoot 'EmberGallery.pck'
      $exportLogs = Join-Path $exportRoot 'logs'
      New-Item -ItemType Directory -Force -Path $exportLogs | Out-Null
      $exportLog = Join-Path $exportLogs ('game-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
      $args = @('--main-pack',('"'+$pack+'"')) + $item.arguments + @('--log-file',('"'+$exportLog+'"'),'--','--playful-demo','--demo-persistent','--ember-gallery-demo')
      [void](Start-Process -FilePath $exe -ArgumentList $args -WorkingDirectory $exportRoot -PassThru)
    }
    Set-LauncherStatus "$($item.title) opened. Close its own window when finished."
  } catch { Show-LauncherError "Could not open $($item.title). $_" }
}


function Show-ExistingWindow($p) {
  if ([ForgeFocus]::IsIconic($p.MainWindowHandle)) { [void][ForgeFocus]::ShowWindow($p.MainWindowHandle,9) }
  [void][ForgeFocus]::SetForegroundWindow($p.MainWindowHandle)
}

function Write-LauncherEvent($message) {
  ("{0:o} {1}" -f (Get-Date),$message) | Add-Content (Join-Path $script:logs 'launcher-ui-errors.log')
}

# Native compositor clocks keep embers tied to the painting. Stop them while the game runs.
function Initialize-Hearth {
  $script:embers = [Windows.Media.Animation.Storyboard]::new()
  [Windows.Media.Animation.Timeline]::SetDesiredFrameRate($script:embers,24)
  $seed = [Random]::new(88)
  for ($i=0;$i -lt 14;$i++) {
    $spark = [Windows.Shapes.Ellipse]::new()
    $spark.Width = $seed.Next(2,5)
    $spark.Height = $spark.Width * 1.55
    $spark.Fill = '#FFD072'
    $spark.Opacity = 0
    $spark.Effect = [Windows.Media.Effects.DropShadowEffect]@{Color='#FF7613'; ShadowDepth=0; BlurRadius=7}
    $x = if ($i -lt 9) { 1064 + $seed.Next(-69,90) } else { 1444 + $seed.Next(-53,79) }
    $y = if ($i -lt 9) { 842 } else { 535 }
    [Windows.Controls.Canvas]::SetLeft($spark,$x)
    [Windows.Controls.Canvas]::SetTop($spark,$y)
    $spark.RenderTransform = [Windows.Media.TranslateTransform]::new()
    [void]$ui.Motes.Children.Add($spark)
    $seconds = $seed.Next(26,56)/10.0
    $wait = [TimeSpan]::FromMilliseconds($seed.Next(0,2750))
    foreach ($axis in 'X','Y','Light') {
      $motion = [Windows.Media.Animation.DoubleAnimation]::new()
      $motion.Duration = [TimeSpan]::FromSeconds($seconds)
      $motion.BeginTime = $wait
      $motion.RepeatBehavior = [Windows.Media.Animation.RepeatBehavior]::Forever
      $motion.From = 0
      if ($axis -eq 'Light') {
        $motion.To = 0.95
        $motion.Duration = [TimeSpan]::FromSeconds($seconds/2)
        $motion.AutoReverse = $true
        $dest = $spark
        $property = [Windows.UIElement]::OpacityProperty
      } else {
        $dest = $spark.RenderTransform
        if ($axis -eq 'X') {
          $motion.To = $seed.Next(-68,45)
          $motion.AccelerationRatio = .6
          $property = [Windows.Media.TranslateTransform]::XProperty
        } else {
          $motion.To = -$seed.Next(85,235)
          $property = [Windows.Media.TranslateTransform]::YProperty
        }
      }
      [Windows.Media.Animation.Storyboard]::SetTarget($motion,$dest)
      [Windows.Media.Animation.Storyboard]::SetTargetProperty($motion,[Windows.PropertyPath]::new($property))
      [void]$script:embers.Children.Add($motion)
    }
  }
  $window.Add_Activated({ Update-Hearth })
  $window.Add_Deactivated({ Update-Hearth })
}

function Update-Hearth {
  $lit = [Windows.SystemParameters]::ClientAreaAnimation -and $window.IsActive -and !$script:running -and !$script:task -and $script:page -eq 'Home' -and $window.WindowState -ne 'Minimized'
  if ($script:glowing -eq $lit) { return }
  $script:glowing = $lit
  if ($lit) { $script:embers.Begin($ui.Motes,$true) }
  else { $script:embers.Remove($ui.Motes) }
}

function Initialize-Launcher {
  [xml]$definition = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'shell.xaml') -Raw -Encoding UTF8
  $script:window = [Windows.Markup.XamlReader]::Load([System.Xml.XmlNodeReader]::new($definition))
  foreach ($node in $definition.SelectNodes('//*[@Name]')) {
    $key = $node.GetAttribute('Name')
    $control = $window.FindName($key)
    if ($control) { $ui[$key] = $control }
  }
  $area = [Windows.SystemParameters]::WorkArea
  $window.Width = [math]::Min($window.Width,$area.Width)
  $window.Height = [math]::Min($window.Height,$area.Height)
  $window.Icon = [Windows.Media.Imaging.BitmapFrame]::Create([Uri](Join-Path $PSScriptRoot 'assets/branns-forge-launcher.ico'))
  $image = [Windows.Media.Imaging.BitmapImage]::new()
  $image.BeginInit()
  $image.CacheOption = 'OnLoad'
  $image.UriSource = [Uri](Join-Path $PSScriptRoot 'assets/forge-at-dusk.png')
  $image.EndInit()
  $image.Freeze()
  $ui.Art.Source = $image
  Initialize-Hearth
  $ui.Scene.Add_SizeChanged({
    # Keep the goggles and anvil in view on wide screens. Crop the dark margin first.
    $w = $_.NewSize.Width
    $h = $_.NewSize.Height
    $scale = [math]::Max($h / 1024.0, [math]::Min($w / 1536.0, $h / 964.0))
    $ui.Painting.RenderTransform.ScaleX = $scale
    $ui.Painting.RenderTransform.ScaleY = $scale
    $left = $w - 1536*$scale
    if ($left -lt 0) { $left *= [math]::Max(0.4,0.72 - $w / (5*$h)) }
    [Windows.Controls.Canvas]::SetLeft($ui.Painting,$left)
    [Windows.Controls.Canvas]::SetTop($ui.Painting,($h-1024*$scale)*0.50)
  })
  $face = [Windows.Media.Typeface]::new([Windows.Media.FontFamily]::new('Georgia'),[Windows.FontStyles]::Normal,[Windows.FontWeights]::Bold,[Windows.FontStretches]::Normal)
  foreach ($name in 'BrannWord','ForgeWord') {
    $text = if ($name -eq 'BrannWord') { "BRANN$([char]0x2019)S" } else { 'FORGE' }
    $label = [Windows.Media.FormattedText]::new($text,[Globalization.CultureInfo]::InvariantCulture,[Windows.FlowDirection]::LeftToRight,$face,100,[Windows.Media.Brushes]::White,1.0)
    $ui[$name].Data = $label.BuildGeometry([Windows.Point]::new(0,0))
  }
  for ($i=0;$i -lt $script:modes.Count;$i++) { $script:modeButtons += New-Choice $i $script:modes[$i] $true }
  for ($i=0;$i -lt $script:experimentCatalog.Count;$i++) { $script:labButtons += New-Choice $i $script:experimentCatalog[$i] $false }
  if (!$script:testMode -and (Test-Path -LiteralPath $script:settingsPath)) {
    try {
      $pref = Get-Content -LiteralPath $script:settingsPath -Raw | ConvertFrom-Json
      if ($pref.desktop -is [bool] -and $pref.desktop) { $ui.Desktop.IsChecked = $true }
    } catch { Write-LauncherEvent "Display preference ignored. $_" }
  }
  $ui.Exit.Add_Click({ $window.Close() })
  $ui.Minimize.Add_Click({ $window.WindowState = 'Minimized' })
  $ui.Maximize.Add_Click({ $window.WindowState = if ($window.WindowState -eq 'Maximized') { 'Normal' } else { 'Maximized' } })
  $window.Add_StateChanged({
    $large = $window.WindowState -eq 'Maximized'
    Update-Hearth
    $ui.Maximize.ToolTip = if ($large) { 'Restore' } else { 'Maximize' }
    $ui.MaxShape.Data = if ($large) { 'M0,3 H8 V11 H0Z M3,3 V0 H11 V8 H8' } else { 'M0,0 H10 V10 H0Z' }
    $ui.Scene.Margin = if ($large) { '8' } else { '0' }
  })
  $window.Add_PreviewKeyDown({
    if ($_.Key -eq 'Escape' -and !$script:task -and $script:page -ne 'Home') { Exit-LauncherPage; $_.Handled = $true }
  })
  $ui.Mode.Add_Click({ Set-LauncherPage Modes })
  $ui.Options.Add_Click({ Set-LauncherPage Settings })
  $ui.GoBack.Add_Click({ Exit-LauncherPage })
  $ui.Done.Add_Click({ Set-LauncherPage Home })
  $ui.OpenLabs.Add_Click({ Select-Experiment $script:lab; Set-LauncherPage Labs })
  foreach ($box in $ui.Fuel,$ui.Fairy,$ui.Native,$ui.Browser) { $box.Add_Click({ Update-GameSummary }) }
  $ui.LaunchGame.Add_Click({ Invoke-GameLaunch })
  $ui.LaunchExperiment.Add_Click({ Start-Experiment })
  $ui.StopGame.Add_Click({ Show-Notice 'End this session?' 'This closes the managed game and its helpers. Any active commission will be cancelled and refunded. You can close just the launcher with the X above.' $true })
  $ui.Confirm.Add_Click({ Exit-LauncherPage; Start-LauncherTask 'Shutdown' (Join-Path $script:root 'stop.ps1') @() })
  $ui.Cancel.Add_Click({ Exit-LauncherPage })
  $ui.OpenLogs.Add_Click({ Start-Process explorer.exe -ArgumentList ('"'+$script:logs+'"') })
  Select-GameMode 0
  Select-Experiment 0
  Set-LauncherPage Home
}

$script:launcherMutex = $null
try {
  New-Item -ItemType Directory -Force -Path $script:logs | Out-Null
  Assert-LauncherConfiguration
  Add-Type -AssemblyName PresentationFramework,PresentationCore,WindowsBase
  if (!$script:testMode) {
    Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class ForgeFocus {
      [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr handle);
      [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr handle, int mode);
      [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr handle); }'
    $created = $false
    $script:launcherMutex = [Threading.Mutex]::new($true, 'Local\BrannsForgeLauncher', [ref]$created)
    if (!$created) {
      $open = Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -eq "Brann's Forge - Launcher" } | Select-Object -First 1
      if ($open) { Show-ExistingWindow $open }
      return
    }
    ("{0:o} opened launcher pid={1}" -f (Get-Date),$PID) | Add-Content (Join-Path $script:logs 'launcher-events.log')
  }
  Initialize-Launcher
  if ($script:testMode) {
    . (Join-Path $PSScriptRoot 'checks.ps1')
    Test-Launcher
    if ($SmokeTest) { Export-LauncherViews }
    return
  }
  Update-Session
  $script:timer = [Windows.Threading.DispatcherTimer]::new()
  $script:timer.Interval = [TimeSpan]::FromMilliseconds(420)
  $script:timer.Add_Tick({
    try {
      if ($script:task) { Complete-LauncherTask }
      elseif ((++$script:tick % 5) -eq 0) { Update-Session }
      if ($SmokeLaunchDesktop -and (!$script:task -or (Get-Date) -gt $script:deadline)) { $window.Close() }
    } catch {
      Write-LauncherEvent ("Status update " + $_.InvocationInfo.PositionMessage + " " + $_.Exception.Message)
      if ($script:task -and $script:task.HasExited) { $script:task = $null; Set-TaskBusy $false }
      Set-LauncherStatus 'Cannot check the session. See launcher-ui-errors.log in Logs.' $true
    }
  })
  $script:timer.Start()
  if ($SmokeLaunchDesktop) {
    if ($script:running) { throw 'A game is already running. Leave the session intact and run this check later.' }
    Select-GameMode 1
    $ui.Desktop.IsChecked = $true
    $script:deadline = (Get-Date).AddSeconds(45)
    Invoke-GameLaunch
  }
  [void]$window.ShowDialog()
  $script:timer.Stop()
  if ($SmokeLaunchDesktop -and !$script:launchSucceeded) { throw 'Launcher desktop start did not report ready.' }
} catch {
  Write-LauncherEvent ($_.InvocationInfo.PositionMessage + ' ' + $_.Exception.ToString())
  if (!$script:testMode -and !$SmokeLaunchDesktop) {
    Add-Type -AssemblyName PresentationFramework
    [void][Windows.MessageBox]::Show("The launcher could not open. $($_.Exception.Message) See logs/launcher-ui-errors.log.", "Brann's Forge")
  }
  throw
} finally {
  if ($script:launcherMutex) {
    if ($created) { $script:launcherMutex.ReleaseMutex() }
    $script:launcherMutex.Dispose()
  }
}
