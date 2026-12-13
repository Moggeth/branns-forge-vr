# These checks render and exercise the real controls without starting any game or service.
function Invoke-TestButton($button) {
  if (!$button.IsEnabled) { throw "Button disabled: $($button.Name)" }
  $button.RaiseEvent([Windows.RoutedEventArgs]::new([Windows.Controls.Button]::ClickEvent))
}

function Test-Launcher {
  $script:embers.Begin($ui.Motes,$true)
  $script:embers.Remove($ui.Motes)
  $expected = @('','-DirectorLocal','-FairyCoop','-WorldBuilder','-WorldBuilder -OrchardPlanet')
  for ($i=0; $i -lt 5; $i++) {
    Invoke-TestButton $ui.Mode
    Invoke-TestButton $script:modeButtons[$i]
    if ($script:page -ne 'Home' -or $script:role -ne $i) { throw 'Mode selection failed.' }
    foreach ($desktop in $false,$true) {
      $ui.Desktop.IsChecked = $desktop
      $ui.VR.IsChecked = !$desktop
      $flags = @(Get-GameArguments) -join ' '
      $target = if ($desktop) { ('-Desktop ' + $expected[$i]).Trim() } else { $expected[$i] }
      if ($flags -ne $target) { throw "Expected '$target', got '$flags'." }
    }
  }
  Select-GameMode 1
  Invoke-TestButton $ui.Options
  $ui.Browser.IsChecked = $true
  $ui.Fairy.IsChecked = $true
  $ui.Fuel.IsChecked = $true
  Invoke-TestButton $ui.Done
  if ((@(Get-GameArguments) -join ' ') -ne '-Desktop -DirectorMode -FairyCoop -ExperimentalFuelCombat') { throw 'Director extras failed.' }
  $ui.Fairy.IsChecked = $ui.Fuel.IsChecked = $false
  $ui.VR.IsChecked = $ui.Native.IsChecked = $true
  Select-GameMode 0
  Invoke-TestButton $ui.OpenLabs
  for ($i=0; $i -lt $script:experimentCatalog.Count; $i++) {
    Invoke-TestButton $script:labButtons[$i]
    if ($script:lab -ne $i -or $ui.LaunchExperiment.IsEnabled -eq [bool](Get-LabProblem $script:experimentCatalog[$i])) { throw "Lab choice $i failed." }
  }
  Select-Experiment 0
  Invoke-TestButton $ui.GoBack
  Invoke-TestButton $ui.StopGame
  if ($script:page -ne 'Notice') { throw 'Session shutdown needs confirmation.' }
  Invoke-TestButton $ui.Cancel
  if ($script:page -ne 'Home' -or $script:task) { throw 'Unexpected process launch.' }
  $me = Get-Process -Id $PID
  $fake = @{pid=$PID; path=$me.Path; started=$me.StartTime.AddSeconds(-20)}
  if (Get-RecordedProcess $fake) { throw 'Accepted a stale record.' }
  $fake.started = $me.StartTime
  if (!(Get-RecordedProcess $fake)) { throw 'Ignored a matching record.' }
  Write-Output 'PASS game modes, display choices, extras, lab entries, stop confirmation and process identity'
}

function Save-LauncherView([string]$page,[string]$file,[int]$width=1000,[int]$height=688) {
  Set-LauncherPage $page
  $scene = $ui.Scene
  $scene.Measure([Windows.Size]::new($width,$height))
  $scene.Arrange([Windows.Rect]::new(0,0,$width,$height))
  $scene.UpdateLayout()
  foreach ($id in 'Options','LaunchGame','GoBack','OpenLogs','OpenLabs','Mode','Maximize') {
    if ([string]::IsNullOrWhiteSpace([Windows.Automation.AutomationProperties]::GetName($ui[$id]))) { throw "Missing accessible name for $id" }
  }
  $bitmap = [Windows.Media.Imaging.RenderTargetBitmap]::new($width,$height,96,96,[Windows.Media.PixelFormats]::Pbgra32)
  $bitmap.Render($scene)
  $encoder = [Windows.Media.Imaging.PngBitmapEncoder]::new()
  $encoder.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bitmap))
  $stream = [IO.File]::Create((Join-Path $script:previewRoot "outputs/$file.png"))
  try { $encoder.Save($stream) } finally { $stream.Dispose() }
}

function Export-LauncherViews {
  $script:previewRoot = $script:root
  New-Item -ItemType Directory -Path (Join-Path $script:root 'outputs') -Force | Out-Null
  Save-LauncherView Home launcher-preview
  Save-LauncherView Home launcher-original-size 936 703
  Save-LauncherView Modes launcher-modes
  Save-LauncherView Labs launcher-preview-labs
  Select-GameMode 1
  $ui.Desktop.IsChecked = $true
  $ui.Fairy.IsChecked = $true
  Update-GameSummary
  Save-LauncherView Settings launcher-settings
  Save-LauncherView Home launcher-small 750 540
  Save-LauncherView Home launcher-wide 1366 768
  Test-LauncherTasks
  $window.Close()
  Write-Output 'PASS launcher render checks'
}

function Wait-TestTask {
  $deadline = [datetime]::UtcNow.AddSeconds(15)
  while ($script:task -and [datetime]::UtcNow -lt $deadline) {
    Start-Sleep -Milliseconds 60
    Complete-LauncherTask
  }
  if ($script:task) { throw 'Launcher did not release the task lock.' }
}

function Test-LauncherTasks {
  # Keep every command, session and preference write within a disposable fixture.
  $original = $script:root
  $originalLogs = $script:logs
  $originalPrefs = $script:settingsPath
  $fixture = Join-Path ([IO.Path]::GetTempPath()) ('forge launcher ' + [guid]::NewGuid())
  [void](New-Item -ItemType Directory -Path $fixture)
  try {
    $script:previewRoot = $original
    $script:root = $fixture
    $script:logs = Join-Path $fixture 'logs'
    $script:settingsPath = Join-Path $script:logs 'prefs.json'
    Set-Content -LiteralPath (Join-Path $fixture 'start.ps1') -Value @'
param([switch]$Desktop,[switch]$WorldBuilder,[switch]$OrchardPlanet)
if (!$Desktop -or !$WorldBuilder -or !$OrchardPlanet) { throw 'SteamVR did not become ready within 90 seconds.' }
Write-Output 'Brann is ready.'
'@
    Set-Content -LiteralPath (Join-Path $fixture 'stop.ps1') -Value 'Write-Output "Fixture shutdown"'
    Select-GameMode 4
    $ui.Desktop.IsChecked = $true
    Invoke-TestButton $ui.LaunchGame
    if (!$script:task -or $ui.LaunchGame.IsEnabled) { throw 'Play must lock during startup.' }
    Wait-TestTask
    if (!$script:launchSucceeded -or !(Get-Content -LiteralPath $script:settingsPath -Raw | ConvertFrom-Json).desktop) { throw 'Successful display choice missing.' }
    $self = Get-Process -Id $PID
    $session = @{game=@{pid=$PID; started=$self.StartTime.ToUniversalTime().ToString('o'); path=$self.Path; desktopMode=$true; orchardPlanet=$true}}
    $record = Join-Path $script:logs 'runtime.json'
    $session | ConvertTo-Json | Set-Content -LiteralPath $record
    Update-Session
    if (!$script:running -or $ui.PlayLabel.Text -ne 'Return to game' -or $ui.Setup.Visibility -ne 'Collapsed') { throw 'Live session not detected.' }
    Save-LauncherView Home launcher-playing
    Invoke-TestButton $ui.StopGame
    Invoke-TestButton $ui.Confirm
    Wait-TestTask
    if ((Read-LauncherLog $script:taskOut) -notmatch 'Fixture shutdown') { throw 'Unexpected stop task.' }
    Remove-Item -LiteralPath $record
    Update-Session
    Select-GameMode 0
    Invoke-TestButton $ui.LaunchGame
    Wait-TestTask
    if ($script:page -ne 'Notice' -or !$ui.Details.Text.Contains('choose Desktop') -or $ui.Details.Text.Contains('CategoryInfo')) { throw 'Startup error not explained.' }
    Save-LauncherView Notice launcher-error
    Invoke-TestButton $ui.Cancel
    if (!$ui.LaunchGame.IsEnabled) { throw 'Play did not recover after a failed launch.' }
    Select-GameMode 4
    $script:launchSucceeded = $false
    Invoke-TestButton $ui.LaunchGame
    Wait-TestTask
    if (!$script:launchSucceeded) { throw 'A retry must work after a failed launch.' }
  } finally {
    $script:root = $original
    $script:logs = $originalLogs
    $script:settingsPath = $originalPrefs
    if ((Split-Path $fixture -Parent) -eq [IO.Path]::GetTempPath().TrimEnd('\') -and (Split-Path $fixture -Leaf) -match '^forge launcher [a-f0-9-]{36}$') {
      Remove-Item -LiteralPath $fixture -Recurse -Force
    }
  }
  Write-Output 'PASS simulated start, preferences, return, confirmation, shutdown, failure and recovery'
}
