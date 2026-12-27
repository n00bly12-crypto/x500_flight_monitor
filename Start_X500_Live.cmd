@echo off
setlocal
set "X500_LAUNCHER=%~f0"
powershell.exe -NoProfile -Command "$text=[IO.File]::ReadAllText($env:X500_LAUNCHER); $marker=':x500-powershell'; & ([scriptblock]::Create($text.Substring($text.LastIndexOf($marker)+$marker.Length)))"
set "X500_EXIT=%ERRORLEVEL%"
if not "%X500_EXIT%"=="0" pause
exit /b %X500_EXIT%
:x500-powershell
$ErrorActionPreference='Stop'
$bundle=Split-Path -Parent $env:X500_LAUNCHER
$distro='Ubuntu-22.04'
$source=Join-Path $bundle 'X500_Monitor.html'
$sample=Join-Path $bundle 'x500_display.py'
$supervisor=Join-Path $bundle 'start_x500_live.sh'
foreach($file in $source,$sample,$supervisor){
    if(-not (Test-Path -LiteralPath $file -PathType Leaf)){
        throw "Missing $([IO.Path]::GetFileName($file)). Extract the files together before running this CMD."
    }
}
$html=[IO.File]::ReadAllText($source)
Write-Host '[1/3] Starting Ubuntu 22.04 and loading ROS 2 Humble.'
$folder=& wsl.exe -d $distro --cd $bundle --exec pwd -P
if($LASTEXITCODE -ne 0 -or -not $folder){throw 'WSL could not open this folder.'}
$ros='source /opt/ros/humble/setup.bash && source ~/px4_ros2_ws/install/setup.bash'
& wsl.exe -d $distro --cd $bundle --exec bash -c ($ros+" && python3 -c 'import rclpy, px4_msgs.msg'")
if($LASTEXITCODE -ne 0){throw 'Ubuntu 22.04, ROS 2 Humble or the PX4 ROS workspace is not ready.'}
Write-Host '[ROS 2] Humble and the PX4 message workspace are ready.'

$matchesHtml={
    param($port,$expected)
    try {
        $response=Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$port/" -TimeoutSec 2
        $served=[string]$response.Content
        $marker=[regex]::Match($served,'<meta name=\x22x500-launch-token\x22 content=\x22([A-Za-z0-9_-]{43})\x22>')
        return $marker.Success -and [string]::Equals(
            $served,$expected.Replace('<!-- launch-token -->',$marker.Groups[1].Value),
            [StringComparison]::Ordinal
        )
    } catch {return $false}
}

$listeners=@(& wsl.exe -d $distro --exec ss -H -ltnp)
$windowsPorts=@(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty LocalPort)
& wsl.exe -d $distro --exec pgrep -f '^bash +(\./)?start_x500_live\.sh( +8765)?$' | Out-Null
$defaultClaimed=$LASTEXITCODE -eq 0
$freePort=$null
$reusePort=$null
foreach($port in 8765..8774){
    $listener=$listeners | Where-Object {$_ -match (':'+$port+'\s')} | Select-Object -First 1
    if($listener){
        if($listener -match 'pid=(\d+)'){
            $monitorPid=$Matches[1]
            $cwd=& wsl.exe -d $distro --exec readlink -f "/proc/$monitorPid/cwd"
            if("$cwd" -ceq "$folder" -and (& $matchesHtml $port $html)) {
                $reusePort=$port
                break
            }
        }
        continue
    }
    if($port -eq 8765 -and $defaultClaimed){continue}
    if($null -eq $freePort -and $windowsPorts -notcontains $port){$freePort=$port}
}
if($null -eq $reusePort -and $null -eq $freePort){
    throw 'No free monitor port was found from 8765 to 8774.'
}
$port=if($null -ne $reusePort){$reusePort}else{$freePort}
$url="http://127.0.0.1:$port/#live"
if($null -eq $reusePort -and $port -ne 8765){
    $current=$null
    try{$current=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/data?limit=1' -TimeoutSec 2}catch{}
    if($current.armed -or $current.launcher.running){
        throw 'The current X500 is flying or running a flight script. Open the new monitor after it is idle.'
    }
}

function Start-Ubuntu($command){
    Start-Process -FilePath wsl.exe -ArgumentList @('-d',$distro,'--exec','bash','-lc',('"'+$command+'"')) -WindowStyle Hidden
}
Write-Host '[2/3] Checking PX4 SITL, QGroundControl and DDS'
& wsl.exe -d $distro --exec pgrep -x px4 | Out-Null
if($LASTEXITCODE -eq 0){Write-Host '[PX4] Reusing the running simulator.'}
else{
    Write-Host '[PX4] Starting Gazebo X500 SITL.'
    Start-Ubuntu 'cd ~/PX4-Autopilot && make px4_sitl gz_x500'
}
& wsl.exe -d $distro --exec pgrep -ix 'QGroundControl|QGroundControl-' | Out-Null
if($LASTEXITCODE -eq 0){Write-Host '[QGroundControl] Already running.'}
else{
    & wsl.exe -d $distro --exec bash -lc 'test -x ~/QGroundControl-x86_64.AppImage'
    if($LASTEXITCODE -eq 0){Start-Ubuntu 'exec ~/QGroundControl-x86_64.AppImage'}
    else{Write-Host '[QGroundControl] AppImage was not found in the Ubuntu home folder.'}
}

$openDashboard={
    param($port,$expected,$probe)
    $probePage=[scriptblock]::Create($probe)
    $address="http://127.0.0.1:$port"
    $deadline=[DateTime]::UtcNow.AddSeconds(45)
    $pageReady=$false
    while([DateTime]::UtcNow -lt $deadline){
        if(-not $pageReady){$pageReady=& $probePage $port $expected}
        if($pageReady){
            try{
                $state=Invoke-RestMethod -Uri "$address/data?limit=1" -TimeoutSec 2
                if($state.reference -eq 'prearm' -and $null -ne $state.stale -and $state.stale.Count -eq 0){
                    Start-Process "$address/#live"
                    return
                }
            }catch{}
        }
        Start-Sleep -Seconds 1
    }
    if($pageReady -and (& $probePage $port $expected)){
        Start-Process "$address/#live"
    }
}

if($null -ne $reusePort){
    Write-Host "[3/3] Opening this folder's monitor at $url"
    & $openDashboard $port $html ($matchesHtml.ToString())
    exit 0
}
if($port -ne 8765){Write-Host "[Display] This folder will use port $port."}
Write-Host "[3/3] Starting the DDS Agent and live monitor at $url"
Write-Host 'The dashboard opens when telemetry arrives. Keep this window open.'
$browserJob=Start-Job -ScriptBlock $openDashboard -ArgumentList $port,$html,($matchesHtml.ToString())
try{
    & wsl.exe -d $distro --cd $bundle --exec bash ./start_x500_live.sh "$port"
    $status=$LASTEXITCODE
}finally{
    Remove-Job -Job $browserJob -Force
}
exit $status
