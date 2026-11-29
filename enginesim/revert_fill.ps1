<# revert_fill.ps1 - go back to her model WITHOUT the inner lining ("fill").  usage: .\revert_fill.ps1   (close the game / sim first: the .tpac is locked while it runs; `python sim.py down`)
   Restores backups\cirith_armor_NOFILL_before_lining.tpac (3D geometry + normal + PBR, no lining) into the repo module folder and the game's Modules\CirithSim\AssetPackages.
   To re-apply the fill later: python transplant\add_lining.py, then pack transplant\out_rig\slots_3d_filled.bin (see HANDOFF.md). #>
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$bak = Join-Path $here 'backups\cirith_armor_NOFILL_before_lining.tpac'
$dst = @((Join-Path $here 'CirithSim\module\AssetPackages\cirith_armor.tpac'), 'T:\SteamLibrary\steamapps\common\Mount & Blade II Bannerlord\Modules\CirithSim\AssetPackages\cirith_armor.tpac')
if (Get-Process Bannerlord -ErrorAction SilentlyContinue) { Write-Host 'Bannerlord is running - close it first (the package is locked).'; exit 1 }
foreach ($d in $dst) { Copy-Item $bak $d -Force; Write-Host "restored -> $d" }
