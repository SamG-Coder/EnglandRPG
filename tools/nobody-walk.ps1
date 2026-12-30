#Requires -Version 7
# Generate camera keys only. The game evaluates the original resident's
# planted contacts, body articulation, hair and clothing at each time.
param([Parameter(Mandatory)] $Actor, [int] $Width, [int] $Height)
$ErrorActionPreference = 'Stop'
$steps = @($Actor.motion.steps)
$n = $steps.Count
$feet = @($Actor.motion.stance)
if (-not $Actor.motion.stance) {
    $feet = @(@{translation=@(0.,0.,0.)}, @{translation=@(0.,0.,0.)})
}
$feet += $steps
# The support-curve keys match Walk::travel in src/people/stride.rs.
# Keep the camera off the additional lateral sway of the hips.
$times = @(($steps[0].time - 0.635)) + @($steps.time)
$positions = @()
$velocity = @()
for ($i=0; $i -le $n; $i++) {
    $positions += ,@(0..2 | ForEach-Object {
        0.5 * ($feet[$i].translation[$_] + $feet[$i+1].translation[$_])
    })
}
for ($i=0; $i -le $n; $i++) {
    $velocity += ,@(0..2 | ForEach-Object {
        if ($i -eq 0 -or $i -eq $n) { 0.0 }
        else { ($positions[$i+1][$_] - $positions[$i-1][$_]) / ($times[$i+1] - $times[$i-1]) }
    })
}
$range = 3.85
$hfov = 360.0 / [Math]::PI * [Math]::Atan(0.5 * 2.14 * $Width / $Height / $range)
$c, $s = [Math]::Cos($Actor.yaw), [Math]::Sin($Actor.yaw)
$count = [int][Math]::Ceiling(60.0 * ($times[-1] + 0.65))
$i = 0
for ($frame=0; $frame -lt $count; $frame++) {
    $time = $frame / 60.0
    while ($i -lt $n-1 -and $time -ge $times[$i+1]) { $i++ }
    $dt = $times[$i+1] - $times[$i]
    $u = [Math]::Clamp((($time - $times[$i]) / $dt),0.0,1.0)
    $h = $u*$u*(3.0 - 2.0*$u)
    $dx, $dy, $dz = 0..2 | ForEach-Object {
        (1.0-$h) * $positions[$i][$_] + $h * $positions[$i+1][$_] +
            $dt*$u*(1.0-$u)*((1.0-$u)*$velocity[$i][$_] - $u*$velocity[$i+1][$_])
    }
    $x = $Actor.origin[0] + $c*$dx - $s*$dy
    $y = $Actor.origin[1] + $s*$dx + $c*$dy
    $z = $Actor.origin[2] + $dz
    $pan = $frame / ($count-1.0)
    $yaw = $Actor.yaw + (4. + 32.*$pan*$pan*(3.-2.*$pan))*[Math]::PI/180.
    $eye = @(($x + $range*[Math]::Sin($yaw)),($y - $range*[Math]::Cos($yaw)),($z + 1.19))
    @{ eye=$eye; aim=@($x,$y,($z + 0.875)); fov=$hfov; cut=($frame -eq 0); time=@{wind=$time} }
}
