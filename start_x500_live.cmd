@echo off
setlocal
set "X500_LAUNCHER=%~f0"
powershell.exe -NoProfile -Command "$text=[IO.File]::ReadAllText($env:X500_LAUNCHER); $marker=':x500-powershell'; & ([scriptblock]::Create($text.Substring($text.LastIndexOf($marker)+$marker.Length)))"
set "X500_EXIT=%ERRORLEVEL%"
if not "%X500_EXIT%"=="0" if not "%X500_EXIT%"=="143" pause
exit /b %X500_EXIT%
:x500-powershell
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $env:X500_LAUNCHER
$bundle=Join-Path $root 'system'
$distro='Ubuntu-22.04'
$view='live'
Write-Host 'X500 Live v0.7.0'
$source=Join-Path $bundle 'x500_live.html'
$sample=Join-Path $bundle 'x500_live.py'
$supervisor=Join-Path $bundle 'x500_live.sh'
foreach($file in $source,$sample,$supervisor,(Join-Path $bundle 'sitl_guard.py')){
    if(-not (Test-Path -LiteralPath $file -PathType Leaf)){
        throw "Missing $([IO.Path]::GetFileName($file)). Restore the original X500 Live folder structure."
    }
}
$html=[IO.File]::ReadAllText($source)
Write-Host '[1/3] Starting Ubuntu 22.04 and loading ROS 2 Humble.'
$folder=& wsl.exe -d $distro --cd $bundle --exec pwd -P
if($LASTEXITCODE -ne 0 -or -not $folder){throw 'WSL could not open this folder.'}
$ros='source /opt/ros/humble/setup.bash && source ~/px4_ros2_ws/install/setup.bash'
& wsl.exe -d $distro --cd $bundle --exec bash -c ($ros+" && python3 -c 'import rclpy, px4_msgs.msg'")
if($LASTEXITCODE -ne 0){throw 'Ubuntu 22.04, ROS 2 Humble or the PX4 ROS workspace is not ready.'}
    & wsl.exe -d $distro --exec python3 -c 'import cv2, gz.transport13, gz.msgs10.image_pb2, gz.msgs10.pose_v_pb2; from cv2.aruco import ArucoDetector, generateImageMarker'
    if($LASTEXITCODE -ne 0){throw 'Camera packages unavailable. Check OpenCV with ArUco support and Gazebo Python packages in Ubuntu.'}
Write-Host '[ROS 2] Humble and the PX4 message workspace are ready.'

$matchesHtml={
    param($port,$expected)
    try {
        $response=Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$port/" -TimeoutSec 2
        $served=[Text.Encoding]::UTF8.GetString($response.RawContentStream.ToArray())
        $marker=[regex]::Match($served,'<meta name=\x22x500-launch-token\x22 content=\x22([A-Za-z0-9_-]{43})\x22>')
        return $marker.Success -and [string]::Equals(
            $served,$expected.Replace('<!-- launch-token -->',$marker.Groups[1].Value),
            [StringComparison]::Ordinal
        )
    } catch {return $false}
}

$listeners=@(& wsl.exe -d $distro --exec ss -H -ltnp)
$windowsPorts=@(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty LocalPort)
& wsl.exe -d $distro --exec pgrep -f '^bash +(\./)?x500_live\.sh( +8765)?$' | Out-Null
$defaultClaimed=$LASTEXITCODE -eq 0
$freePort=$null
$reusePort=$null
foreach($port in 8765..8774){
    $listener=$listeners | Where-Object {$_ -match (':'+$port+'\s')} | Select-Object -First 1
    if($listener -or $windowsPorts -contains $port){
        # Match the served dashboard directly. WSL paths may contain non-ASCII characters.
        if(& $matchesHtml $port $html){
            $reusePort=$port
            break
        }
        try {
            $busy=Invoke-RestMethod -Uri "http://127.0.0.1:$port/data?limit=1" -TimeoutSec 2
        } catch { $busy=$null }
        if($busy.reference -eq 'prearm' -and $null -ne $busy.launcher){
            throw "X500 Live already has another build on port $port. Use that dashboard or stop it when idle before switching versions."
        }
        continue
    }
    if($port -eq 8765 -and $defaultClaimed){continue}
    if($null -eq $freePort -and $windowsPorts -notcontains $port){$freePort=$port}
}
if($defaultClaimed -and $null -eq $reusePort){
    throw 'An X500 Live supervisor is starting. Wait for the current dashboard instead of opening a second server.'
}
if($null -eq $reusePort -and $null -eq $freePort){
    throw 'No free monitor port was found from 8765 to 8774.'
}
$port=if($null -ne $reusePort){$reusePort}else{$freePort}
$url="http://127.0.0.1:$port/#$view"
if($null -eq $reusePort -and $port -ne 8765){
    $current=$null
    try{$current=Invoke-RestMethod -Uri 'http://127.0.0.1:8765/data?limit=1' -TimeoutSec 2}catch{}
    if($current.armed -or $current.launcher.running){
        throw 'The current X500 is flying or running a flight script. Open the new monitor after it is idle.'
    }
}

function Start-Ubuntu($component){
    Start-Process -FilePath wsl.exe -ArgumentList @('-d',$distro,'--cd',('"'+$bundle+'"'),'--exec','bash','./x500_component.sh',$component) -WindowStyle Hidden
}
Write-Host '[2/3] Checking PX4 SITL, QGroundControl and DDS'
$uidLinux=(& wsl.exe -d $distro --exec id -u).Trim()
if($uidLinux -notmatch '^\d+$'){throw 'Could not determine Ubuntu user ID.'}
$topics=@(& wsl.exe -d $distro --exec env "GZ_PARTITION=x500_live_$uidLinux" gz topic -l)
if($LASTEXITCODE -ne 0){throw 'Cannot check Gazebo. Check gz topic -l in Ubuntu.'}
$hasWorld=[bool]($topics -match '^/world/.*/clock$')
& wsl.exe -d $distro --exec pgrep -x px4 | Out-Null
if($hasWorld -ne ($LASTEXITCODE -eq 0)){
    throw 'PX4 and the X500 world are not paired. Use the Stop X500 Live button when idle, then reopen this launcher.'
}
& wsl.exe -d $distro --exec pgrep -x px4 | Out-Null
if($LASTEXITCODE -eq 0 -or ($topics -match '^/world/.*/clock$')){
    if($topics -notcontains '/x500_live/front' -or $topics -notcontains '/x500_live/down'){
        throw 'Close the current PX4 SITL and Gazebo session before starting X500 Live.'
    }
    Write-Host '[PX4] Reusing the dual camera simulator.'
}else{
    Write-Host '[PX4] Starting X500 Live.'
    Start-Process -FilePath wsl.exe -ArgumentList @('-d',$distro,'--cd',('"'+$bundle+'"'),'--exec','bash','./launch_field.sh') -WindowStyle Hidden
}
& wsl.exe -d $distro --exec pgrep -ix 'QGroundControl|QGroundControl-' | Out-Null
if($LASTEXITCODE -eq 0){Write-Host '[QGroundControl] Already running.'}
else{
    & wsl.exe -d $distro --exec bash -lc 'test -x ~/QGroundControl-x86_64.AppImage'
    if($LASTEXITCODE -eq 0){Start-Ubuntu 'qgc'}
    else{Write-Host '[QGroundControl] AppImage was not found in the Ubuntu home folder.'}
}

$openDashboard={
    param($port,$expected,$probe,$view)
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
                    Start-Process "$address/#$view"
                    return
                }
            }catch{}
        }
        Start-Sleep -Seconds 1
    }
    if($pageReady -and (& $probePage $port $expected)){
        Start-Process "$address/#$view"
    }
}

if($null -ne $reusePort){
    Write-Host "[3/3] Opening this folder's monitor at $url"
    & $openDashboard $port $html ($matchesHtml.ToString()) $view
    exit 0
}
if($port -ne 8765){Write-Host "[Display] This folder will use port $port."}
Write-Host "[3/3] Starting the DDS Agent and live monitor at $url"
Write-Host 'The dashboard opens when telemetry arrives. Keep this window open.'
$browserJob=Start-Job -ScriptBlock $openDashboard -ArgumentList $port,$html,($matchesHtml.ToString()),$view
try{
    & wsl.exe -d $distro --cd $bundle --exec bash ./x500_live.sh "$port"
    $status=$LASTEXITCODE
}finally{
    Remove-Job -Job $browserJob -Force
}
exit $status
