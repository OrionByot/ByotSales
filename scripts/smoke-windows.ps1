param([Parameter(Mandatory=$true)][string]$Artifacts)
$ErrorActionPreference='Stop'
$Artifacts=(Resolve-Path -LiteralPath $Artifacts).Path
$root=Join-Path ([IO.Path]::GetTempPath()) ("ByotSales-CI-"+[guid]::NewGuid().ToString("N"))
$first=Join-Path $root 'First install';$second=Join-Path $root 'Second install';$third=Join-Path $root 'Migration'
New-Item -ItemType Directory -Path $root | Out-Null
function Install([string]$Exe,[string]$Target,[string]$Migration=''){
  $arguments='--test-install "'+$Target+'"'
  if($Migration){$arguments+=' "'+$Migration+'"'}
  (Start-Process -FilePath $Exe -ArgumentList $arguments -WindowStyle Hidden -Wait -PassThru).ExitCode
}
function Assert($Condition,[string]$Message){if(-not $Condition){throw $Message}}
function CheckShortcuts([string]$Target){
  $shell=New-Object -ComObject WScript.Shell
  foreach($file in @((Join-Path $Target '_test-shortcuts\Desktop\ByotSales.lnk'),(Join-Path $Target '_test-shortcuts\StartMenu\ByotSales\ByotSales.lnk'))){
    Assert (Test-Path -LiteralPath $file) "Missing shortcut: $file"
    $shortcut=$shell.CreateShortcut($file)
    Assert ($shortcut.TargetPath -eq (Join-Path $Target 'ByotSales.exe')) "Wrong launch shortcut target: $file"
    Assert ($shortcut.WorkingDirectory -eq $Target) "Wrong shortcut working directory: $file"
    Assert (Test-Path -LiteralPath $shortcut.TargetPath) "Shortcut target absent: $file"
  }
}
$thin=Join-Path $Artifacts 'ByotSales-Setup-x64.exe'
$offline=Join-Path $Artifacts 'ByotSales-Setup-x64-Offline.exe'
foreach($name in 'ByotSales.exe','ByotSales-Uninstall.exe','ByotSales-Setup-x64.exe','ByotSales-Setup-x64-Offline.exe'){
  $info=(Get-Item -LiteralPath (Join-Path $Artifacts $name)).VersionInfo
  Assert ($info.ProductName -eq 'ByotSales') "Invalid product name: $name"
  Assert ($info.FileVersion -eq '2.11.3.0') "Invalid file version: $name"
}
Assert ((Install $thin $first) -eq 0) 'Fresh thin installation failed'
CheckShortcuts $first
$py=Join-Path $first 'runtime\python\python.exe'
$env:BYOT_TEST_INSTALL=$first
& $py -B -c "import pathlib,sys,os; root=pathlib.Path(os.environ['BYOT_TEST_INSTALL']);sys.path.insert(0,str(root/'Sistema'));import modulos_rtmoda as m;assert not m.MODULOS; import app; from PIL import Image; jpg=root/'test.jpg';Image.new('RGB',(50,40),'red').save(jpg);a=m.create('Fictitious A','excel',str(jpg));b=m.create('Fictitious B','oechsle',str(root/'Sistema'/'ByotSales.svg'));assert a.root!=b.root; assert all((x.root/'datos'/'logo_vista.png').exists() for x in (a,b));[(app.activate_module(x),app.database().execute('pragma integrity_check').fetchone()[0]) for x in (a,b)];print('Clean brand/logo smoke passed')"
Assert ($LASTEXITCODE -eq 0) 'Brand and logo smoke failed'
$registry=Join-Path $first 'marcas.json';$before=(Get-FileHash -LiteralPath $registry).Hash
$held=Start-Process -FilePath $py -ArgumentList '-B -c "import time;time.sleep(90)"' -WindowStyle Hidden -PassThru
try{
  Start-Sleep -Milliseconds 1500
  Assert (-not $held.HasExited) 'Process guard test process was not held open'
  Assert ((Install $offline $second) -eq 0) 'Fresh installation incorrectly blocked by unrelated portable process'
  CheckShortcuts $second
  Assert ((Install $thin $first) -ne 0) 'Update allowed while target was running'
  Assert ((Install $thin $third $first) -ne 0) 'Migration allowed while source was running'
} finally {
  if(-not $held.HasExited){Stop-Process -Id $held.Id;Wait-Process -Id $held.Id -ErrorAction SilentlyContinue}
}
$databases=Get-ChildItem -LiteralPath (Join-Path $first 'marcas') -Recurse -File -Filter rtmoda.sqlite
$hashes=@{};foreach($db in $databases){$hashes[$db.FullName]=(Get-FileHash -LiteralPath $db.FullName).Hash}
Assert ((Install $offline $first) -eq 0) 'Stopped target failed to update'
Assert ((Get-FileHash -LiteralPath $registry).Hash -eq $before) 'Update changed brand registry'
foreach($db in $databases){Assert ((Get-FileHash -LiteralPath $db.FullName).Hash -eq $hashes[$db.FullName]) 'Update changed a database'}
CheckShortcuts $first
# Simulate a ByotSales window inside the exact temporary installation.
# The marker is produced only when the normal WM_DELETE_WINDOW handler runs.
$closeMarker=Join-Path $first '_closed_gracefully'
$closeScript=Join-Path $first '_test_close.py'
@'
import tkinter as tk
from pathlib import Path
r=tk.Tk();r.title("ByotSales - Fictitious");r.attributes("-alpha",0)
def close():
    Path(__file__).with_name("_closed_gracefully").write_text("closed",encoding="utf8")
    r.destroy()
r.protocol("WM_DELETE_WINDOW",close)
r.deiconify();r.mainloop()
'@ | Set-Content -LiteralPath $closeScript -Encoding utf8
$pythonw=Join-Path $first 'runtime\python\pythonw.exe'
$gui=Start-Process -FilePath $pythonw -ArgumentList ('-B "'+$closeScript+'"') -WindowStyle Hidden -PassThru
try{
  $limit=(Get-Date).AddSeconds(12)
  do{Start-Sleep -Milliseconds 250;$gui.Refresh()}while(-not $gui.HasExited -and $gui.MainWindowHandle -eq 0 -and (Get-Date) -lt $limit)
  Assert (-not $gui.HasExited -and $gui.MainWindowHandle -ne 0) 'Graceful close test window unavailable'
  $result=(Start-Process -FilePath $offline -ArgumentList ('--test-install-close "'+$first+'"') -WindowStyle Hidden -Wait -PassThru).ExitCode
  Assert ($result -eq 0) 'Update with a closable running window failed'
  Assert (Test-Path -LiteralPath $closeMarker) 'Window did not close via its normal handler'
  Assert ((Get-FileHash -LiteralPath $registry).Hash -eq $before) 'Graceful update changed registry'
  foreach($db in $databases){Assert ((Get-FileHash -LiteralPath $db.FullName).Hash -eq $hashes[$db.FullName]) 'Graceful update changed a database'}
} finally {
  if(-not $gui.HasExited){Stop-Process -Id $gui.Id;Wait-Process -Id $gui.Id -ErrorAction SilentlyContinue}
}
$bad=Join-Path $root 'Tampered dependencies';New-Item -ItemType Directory -Path $bad | Out-Null
Copy-Item -LiteralPath $thin -Destination (Join-Path $bad 'ByotSales-Setup-x64.exe')
Set-Content -LiteralPath (Join-Path $bad 'ByotSales-Runtime-windows-x64.zip') -Value 'tampered'
Assert ((Install (Join-Path $bad 'ByotSales-Setup-x64.exe') (Join-Path $root 'Rejected')) -ne 0) 'Tampered runtime incorrectly accepted'
Assert (-not (Test-Path -LiteralPath (Join-Path $root 'Rejected\ByotSales.exe'))) 'Rejected runtime installed app'
Write-Host 'Verified: metadata, shortcut targets, fresh install with separate portable process, blocked active target/migration, data-preserving graceful update, and rejected tampered runtime.'
