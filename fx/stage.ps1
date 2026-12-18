# Stage an independently built x64 ReShade runtime and its notices next to the player.
param([Parameter(Mandatory)][string]$Bin, [Parameter(Mandatory)][string]$Output)
$ErrorActionPreference = 'Stop'
foreach ($item in 'ReShade64.dll', 'ReShade-LICENSE.md') {
    if (!(Test-Path -LiteralPath (Join-Path $Bin $item) -PathType Leaf)) { throw "Missing $item" }
}
$dir = Join-Path $Output 'VeyraFX'
New-Item -ItemType Directory -Force $dir, "$dir/Textures", "$dir/Shaders", "$dir/Presets" | Out-Null
Copy-Item "$Bin/ReShade64.dll", "$Bin/*.md", "$PSScriptRoot/Coast-LICENSE.txt" $dir -Force
Get-ChildItem -LiteralPath $Bin -File | Where-Object Name -match 'LICENSE|COPYING|COPYRIGHT' | Copy-Item -Destination $dir -Force
Copy-Item "$PSScriptRoot/Shaders/Coast.fx" "$dir/Shaders" -Force
Copy-Item "$PSScriptRoot/Presets/*.ini" "$dir/Presets" -Force
