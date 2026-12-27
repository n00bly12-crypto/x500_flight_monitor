@echo off
setlocal
cd /d "%~dp0"
echo [1/3] Checking Ubuntu 22.04 and ROS 2 ...
wsl.exe -d Ubuntu-22.04 --cd "%~dp0." -- bash -c "test -f X500_Monitor.html && test -f x500_display.py && test -f start_x500_live.sh && source /opt/ros/humble/setup.bash && source ~/px4_ros2_ws/install/setup.bash && python3 -c 'import rclpy, px4_msgs.msg'"
if errorlevel 1 goto failed
echo [2/3] Checking PX4 SITL and QGroundControl ...
wsl.exe -d Ubuntu-22.04 -- pgrep -x px4 >nul
if errorlevel 1 start "PX4 X500 SITL" wsl.exe -d Ubuntu-22.04 -- bash -lc "cd ~/PX4-Autopilot && make px4_sitl gz_x500"
wsl.exe -d Ubuntu-22.04 -- bash -lc "pgrep -ix QGroundControl >/dev/null || pgrep -ix QGroundControl- >/dev/null || test ! -f ~/QGroundControl-x86_64.AppImage"
if errorlevel 1 start "QGroundControl" wsl.exe -d Ubuntu-22.04 -- bash -lc "exec ~/QGroundControl-x86_64.AppImage"
echo [3/3] Live display: http://127.0.0.1:8765/#live
echo Keep this window open. It restarts the DDS Agent and monitor if they exit.
start "X500 connection" /min powershell.exe -NoProfile -Command "$u='http://127.0.0.1:8765/'; for($i=0;$i -lt 60;$i++){try{$d=Invoke-RestMethod ($u+'data?limit=1') -TimeoutSec 2; if($null -ne $d.run -and $d.reference -eq 'prearm'){Start-Process ($u+'#live');exit}}catch{};Start-Sleep 1}"
wsl.exe -d Ubuntu-22.04 --cd "%~dp0." -- bash ./start_x500_live.sh
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check the messages above. Use Ubuntu-22.04 with ROS 2 Humble and ~/px4_ros2_ws.
pause
exit /b 1
