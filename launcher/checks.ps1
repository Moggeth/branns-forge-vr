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
  $bitmap = [Windows.Media.Imaging.RenderTargetBitmap]::new($width,$height,96,96,[Windows.Media.PixelFormats]::Pbgra32)
  $bitmap.Render($scene)
  $encoder = [Windows.Media.Imaging.PngBitmapEncoder]::new()
  $encoder.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bitmap))
  $stream = [IO.File]::Create((Join-Path $script:root "outputs/$file.png"))
  try { $encoder.Save($stream) } finally { $stream.Dispose() }
}

function Export-LauncherViews {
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
  $window.Close()
  Write-Output 'PASS launcher render checks'
}
