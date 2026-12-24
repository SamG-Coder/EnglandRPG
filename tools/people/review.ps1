# Open one local fitting without replacing the normal Village launch.
param(
    [Parameter(Mandatory)][string]$Resident,
    [string]$Executable='target/release/EnglandRPG.exe',
    [ValidateSet('Front','Left','Back','Right')][string]$Side='Front',
    [ValidateRange(0,10000)][int]$SmokeFrames=0,
    [switch]$Neural,
    [ValidateSet('before','after')][string]$NeuralStage,
    [switch]$Windowed
)
$ErrorActionPreference='Stop'
$manifest=(Resolve-Path -LiteralPath $Resident).Path
$figure=Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
$theta=[double]$figure.yaw + @{'Front'=0.0;'Left'=1.570796327;'Right'=-1.570796327;'Back'=3.141592654}[$Side]
$x,$y,$z=$figure.origin
if($figure.motion) {
    $distance=-[double]$figure.motion.steps[-1].translation[1]*0.5
    $x+=$distance*[Math]::Sin([double]$figure.yaw)
    $y-=$distance*[Math]::Cos([double]$figure.yaw)
    $z+=[double]$figure.motion.steps[-1].translation[2]*0.5
    if ($Side -in 'Front','Back') {
        # Leave room for the actor to approach the lens in this direction.
        $x+=1.65*[Math]::Sin($theta)
        $y-=1.65*[Math]::Cos($theta)
    }
}
$culture=[Globalization.CultureInfo]::InvariantCulture
$eye=[string]::Format($culture,'{0:F6},{1:F6},{2:F6}',($x+3.6*[Math]::Sin($theta)),($y-3.6*[Math]::Cos($theta)),($z+1.30))
$aim=[string]::Format($culture,'{0:F6},{1:F6},{2:F6}',$x,$y,($z+.87))
Push-Location (Join-Path $PSScriptRoot '../..')
$oldDlss=$env:ENGLANDRPG_DLSS_DIR
try {
    $env:ENGLANDRPG_DLSS_DIR=(Resolve-Path -LiteralPath out/dlss).Path
    $viewer=@('out/holding/village.json','--view','--animate','--resident',$manifest,
        '--leaf-normals','surface','--micromap','auto','--camera',$eye,$aim,'60',
        '--width','2560','--height','1440','--temporal','--depth','8','--coverage','4',
        '--nee','2','--bounce-nee','1','--filmic','--exposure','0.95',
        '--dlss','quality','--dlss-model','m','--ray-reconstruction','off')
    if(Test-Path -LiteralPath out/holding/village.plants.json){
        $viewer+=@('--plantings','out/holding/village.plants.json')
    }
    if($Neural){
        $viewer+=@('--dlss-nr','on','--nr-profile','natural','--nr-style','0','--nr-skin','52','--nr-mask','full')
        if($NeuralStage){$viewer+=@('--nr-stage',$NeuralStage)}
    } else { $viewer+=@('--dlss-nr','off') }
    if(!$Windowed){$viewer+='--fullscreen'}
    if($SmokeFrames){$viewer+=@('--smoke-frames',[string]$SmokeFrames,'--validate','--mute')}
    # PowerShell waits for a program with a window only in a pipeline.
    & (Resolve-Path -LiteralPath $Executable).Path @viewer | Out-Host
    if($LASTEXITCODE){throw "Character review exited with code $LASTEXITCODE"}
} finally {
    $env:ENGLANDRPG_DLSS_DIR=$oldDlss
    Pop-Location
}
