@echo off
setlocal
set "X500_VERSION_CHECK_FILE=%~f0"
set "X500_VERSION_CHECK_PAUSE=1"
if /i "%~1"=="--no-pause" (
    set "X500_VERSION_CHECK_PAUSE=0"
    shift /1
)
set "X500_VERSION_CHECK_DISTRO=%~1"
set "X500_VERSION_CHECK_PX4_DIR=%~2"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "$ErrorActionPreference='Stop'; try { $text=[IO.File]::ReadAllText($env:X500_VERSION_CHECK_FILE); $marker=':x500-version-powershell'; & ([scriptblock]::Create($text.Substring($text.LastIndexOf($marker)+$marker.Length))) } catch { Write-Host $_.Exception.Message; exit 1 }"
set "X500_VERSION_CHECK_EXIT=%ERRORLEVEL%"
if "%X500_VERSION_CHECK_PAUSE%"=="1" (
    echo.
    pause
)
exit /b %X500_VERSION_CHECK_EXIT%
:x500-version-powershell
# Usage: check_version.cmd [--no-pause] [WSL_DISTRO] [PX4_WSL_PATH]
function Read-WslText([string]$text) {
    $bytes=[Text.Encoding]::GetEncoding(28591).GetBytes($text)
    if ($text.Contains([string][char]0) -or ($bytes.Length -ge 2 -and $bytes[0] -eq 255 -and $bytes[1] -eq 254)) {
        return [Text.Encoding]::Unicode.GetString($bytes).TrimStart([char]0xFEFF)
    }
    return [Text.Encoding]::UTF8.GetString($bytes).TrimStart([char]0xFEFF)
}

$wsl=Get-Command wsl.exe -CommandType Application -ErrorAction SilentlyContinue
if (!$wsl) { throw 'WSL was not found on this PC.' }

$bytesEncoding=[Text.Encoding]::GetEncoding(28591)
$start=New-Object System.Diagnostics.ProcessStartInfo
$start.FileName=$wsl.Source
$start.Arguments='--list --quiet'
$start.UseShellExecute=$false
$start.RedirectStandardOutput=$true
$start.RedirectStandardError=$true
$start.StandardOutputEncoding=$bytesEncoding
$start.StandardErrorEncoding=$bytesEncoding
$process=[Diagnostics.Process]::Start($start)
try {
    $stdout=$process.StandardOutput.ReadToEndAsync()
    $stderr=$process.StandardError.ReadToEndAsync()
    $process.WaitForExit()
    $listing=Read-WslText ($stdout.GetAwaiter().GetResult())
    $problem=Read-WslText ($stderr.GetAwaiter().GetResult())
    $listExit=$process.ExitCode
} finally {
    $process.Dispose()
}
if ($listExit -ne 0) {
    $details=("$listing " + $problem).Trim()
    throw "Could not list the WSL distributions (exit $listExit). $details"
}

$installed=@($listing -split '\r?\n' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if (!$installed.Count) { throw 'No WSL distributions are registered.' }
$selected=$env:X500_VERSION_CHECK_DISTRO
if ($selected) {
    if ($selected -notin $installed) { throw "WSL distribution '$selected' was not found. Available: $($installed -join ', ')." }
} elseif ('Ubuntu-22.04' -in $installed) {
    $selected='Ubuntu-22.04'
} elseif ('Ubuntu' -in $installed) {
    $selected='Ubuntu'
} else {
    $selected=$installed | Where-Object { $_ -match 'ubuntu' } | Select-Object -First 1
    if (!$selected -and $installed.Count -eq 1) { $selected=$installed[0] }
    if (!$selected) { throw "Specify the Ubuntu distribution as the first argument. Available: $($installed -join ', ')." }
}

$probe=@'
cd "$HOME" || exit 1
export GIT_OPTIONAL_LOCKS=0
result=0

printf '\n[Ubuntu]\n'
if [ -r /etc/os-release ]; then
    . /etc/os-release
    printf '%s\n' "${PRETTY_NAME:-${VERSION_ID:-Unknown release}}"
    if [ "${ID:-}" != ubuntu ]; then
        printf 'The selected WSL distribution is not Ubuntu.\n'
        result=1
    fi
else
    printf 'Could not read /etc/os-release.\n'
    result=1
fi

printf '\n[ROS 2]\n'
found_ros=0
for prefix in /opt/ros/*; do
    if [ ! -x "$prefix/bin/ros2" ]; then
        continue
    fi
    distro=${prefix##*/}
    package_version=
    if command -v dpkg-query >/dev/null 2>&1; then
        package=$(dpkg-query -W -f='${Status} ${Version}' "ros-$distro-ros2cli" 2>/dev/null)
        case "$package" in
            'install ok installed '*) package_version=${package#'install ok installed '} ;;
        esac
    fi
    if [ -z "$package_version" ] && [ -r "$prefix/share/ros2cli/package.xml" ]; then
        package_version=$(awk -F'[<>]' '/<version>/{print $3; exit}' "$prefix/share/ros2cli/package.xml")
    fi
    printf '%s (ros2cli %s)\n' "$distro" "${package_version:-version unavailable}"
    found_ros=1
done
if [ "$found_ros" -eq 0 ]; then
    printf 'No ROS 2 CLI installation found under /opt/ros.\n'
    result=1
fi

printf '\n[PX4]\n'
custom_path=$(printf '%s' "${1:-}" | base64 -d)
px4_dir=${custom_path:-"$HOME/PX4-Autopilot"}
case "$px4_dir" in
    '~') px4_dir=$HOME ;;
    '~/'*) px4_dir="$HOME/${px4_dir:2}" ;;
esac
printf 'Checkout: %s\n' "$px4_dir"
source_commit=
if [ -d "$px4_dir/src/lib/version" ] && [ -e "$px4_dir/.git" ] && command -v git >/dev/null 2>&1; then
    source_commit=$(git -C "$px4_dir" rev-parse --verify HEAD 2>/dev/null)
fi
if [ -n "$source_commit" ]; then
    source_version=$(git -C "$px4_dir" describe --exclude 'ext/*' --tags --always --dirty 2>/dev/null)
    printf 'Source version: %s\nSource commit:  %s\n' "${source_version:-$source_commit}" "$source_commit"
else
    printf 'PX4 source version unavailable. Check the checkout path and Git installation.\n'
    result=1
fi

build="$px4_dir/build/px4_sitl_default"
header="$build/src/lib/version/build_git_version.h"
if [ ! -x "$build/bin/px4" ]; then
    printf 'SITL binary not found in build/px4_sitl_default/bin.\n'
elif [ ! -r "$header" ]; then
    printf 'SITL binary found. Its build version header is unavailable.\n'
else
    build_tag=$(awk -F'"' '/^#define[[:space:]]+PX4_GIT_TAG_STR[[:space:]]/{print $2; exit}' "$header")
    build_commit=$(awk -F'"' '/^#define[[:space:]]+PX4_GIT_VERSION_STR[[:space:]]/{print $2; exit}' "$header")
    printf 'SITL build version: %s\nSITL build commit:  %s\n' "${build_tag:-unavailable}" "${build_commit:-unavailable}"
    if [ -n "$source_commit" ] && [ -n "$build_commit" ] && [ "$source_commit" != "$build_commit" ]; then
        printf 'The SITL build was generated from a different PX4 commit.\n'
    fi
fi

exit "$result"
'@

$utf8=[Text.Encoding]::UTF8
$encodedProbe=[Convert]::ToBase64String($utf8.GetBytes($probe.Replace("`r`n","`n")))
$encodedPath=[Convert]::ToBase64String($utf8.GetBytes([string]$env:X500_VERSION_CHECK_PX4_DIR))
$command="set -o pipefail; printf %s $encodedProbe | base64 -d | bash -s -- $encodedPath"
Write-Host "X500 version check"
Write-Host "WSL distribution: $selected"
& $wsl.Source --distribution $selected --exec bash -c $command
exit $LASTEXITCODE
