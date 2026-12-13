<#
Render a layer stack on a VPN render node (MotionGraphics remote-render), then collect it.
  .\remote_layer.ps1 -Upto 2 -Node epyc24 [-Tag L2] [-Name main] [-Extra "--layers=2 --only=sv01_st_peters"]   # stage + start (detached)
  .\remote_layer.ps1 -Upto 2 -Node epyc24 [-Tag L2] [-Name main] -Collect      # poll: exit 4 = still running, 0 = done and copied back
The node runner only accepts folders inside the MotionGraphics workspace, so every (node, name) pair gets its own staging
copy under MotionGraphics\projects\_scratch\amg-layers-<node>-<name> (inputs only; out\ is never pushed). Use a distinct
-Name per concurrent worker. Collected outputs land in layers\out\<Tag>\ plus stats-/ranwar-<Tag>.* in layers\out\.
#>
param([int]$Upto = 1, [string]$Node = "epyc24", [string]$Tag = "", [string]$Name = "main", [string]$Extra = "", [switch]$Collect,
      [string]$MG = "C:\Suresh\Software\MotionGraphics")
if (-not $Tag) { $Tag = "L$Upto" }
$layers = $PSScriptRoot; $map = Split-Path $layers -Parent
$rel = "_scratch\amg-layers-$Node-$Name"; $stage = Join-Path $MG "projects\$rel"
if (-not $Collect) {
    New-Item -ItemType Directory -Force "$stage\greybox-map\layers\tex" | Out-Null
    foreach ($f in "scene.json", "kits.json", "grass.json", "cameras.json", "ranwar-greybox.blend") { Copy-Item "$map\$f" "$stage\greybox-map\$f" -Force }
    Get-ChildItem "$stage\greybox-map\layers\*.py" | Remove-Item -Force
    Copy-Item "$layers\*.py" "$stage\greybox-map\layers\" -Force
    Copy-Item "$layers\tex\*" "$stage\greybox-map\layers\tex\" -Force
    if (Test-Path "$stage\greybox-map\layers\out") { Remove-Item -Recurse -Force "$stage\greybox-map\layers\out" }
    $cmd = "/root/motion/.tools/blender-5.3.0/blender -b --factory-startup --python greybox-map/layers/build_layers.py -- --upto=$Upto --tag=$Tag $Extra"
    & "$MG\scripts\remote.ps1" run $rel -Node $Node -Detach -Pull "greybox-map/layers/out" -- $cmd 2>&1 | Where-Object { "$_" -match "remote-render|rror" }
    exit $LASTEXITCODE
}
& "$MG\scripts\remote.ps1" poll $rel 2>&1 | Where-Object { "$_" -match "remote-render|rror" }
$rc = $LASTEXITCODE
if ($rc -eq 0) {
    $src = "$stage\greybox-map\layers\out"
    if (Test-Path "$src\$Tag") { New-Item -ItemType Directory -Force "$layers\out\$Tag" | Out-Null; Copy-Item "$src\$Tag\*" "$layers\out\$Tag\" -Force }
    foreach ($f in "stats-$Tag.json", "ranwar-$Tag.glb", "ranwar-$Tag.blend") { if (Test-Path "$src\$f") { Copy-Item "$src\$f" "$layers\out\$f" -Force } }
    Write-Host "COLLECTED $Tag from $Node"
    & "$MG\scripts\remote.ps1" log $rel --lines 60 2>$null | Select-String "LAYER|RENDERED|DONE|Error|Traceback" | ForEach-Object { $_.Line }
}
exit $rc
