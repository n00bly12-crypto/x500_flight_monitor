# X500 Live v0.7.0

[English](README.md) · 한국어

Windows에서 PX4 X500 모의 비행을 실행하고 전방·하방 Gazebo 카메라, 3D 비행 궤적과 수평 지도를 한 화면에서 확인합니다.

> [!IMPORTANT]
> **탭을 닫기 전에 오른쪽 위의 Stop X500 Live를 꼭 누르세요.**
> 브라우저만 닫으면 시뮬레이터는 계속 실행됩니다. 정상 종료 시 착륙과 시동 해제를 확인하고 필요한 로그를 저장한 뒤 **Stop X500 Live**를 한 번 누르세요. **Stopped**가 표시된 후 탭을 닫으세요. 종료하지 않으면 다음 실행 시 이전 월드에 연결되거나 포트 충돌이 발생할 수 있습니다.

[v0.5.0 이후 카메라 성능 변화](#성능과-점검)

## 두 카메라로 ArUco 탐색하기

**X500 Vision 기본 카메라 모델** — 전방·하방 모두 640 × 480, 수평 화각 65°, 목표 30 FPS입니다. 실측 보정값이 없는 웹캠의 추정 모델을 사용합니다. 렌즈 왜곡은 없다고 가정하며 초점거리는 약 502.3 px, 주점은 (319.5, 239.5)입니다. 장착 위치와 방향, 연습장 표식 크기는 그대로입니다. 아래의 480 × 270 성능 기록은 이전 버전에서 측정했습니다.

Front와 Down에 카메라에서 마커까지의 직선거리가 m 단위로 표시됩니다. 각 카메라 기준으로 X는 오른쪽, Y는 아래쪽, Z는 전방입니다. E와 N은 필드 기준 동쪽과 북쪽 좌표(m)입니다. 바닥 마커는 동기화된 카메라 자세와 바닥 높이를 이용합니다. 수직 마커이거나 자세 정보가 없으면 한 변 길이(수직 0.70 m, 바닥 0.50 m)를 이용합니다. 필드 좌표는 자세 수신 후 표시합니다. 픽셀 중심은 영상에 표시됩니다.

### 미터 단위 좌표 읽기

카메라 중심이 원점입니다. 영상의 오른쪽이 X, 아래쪽이 Y, 렌즈 정면이 Z의 양의 방향입니다. 단위는 모두 m입니다.

![카메라가 수직 아래를 볼 때 깊이 4 m, 수평 거리 1 m, 직선거리 4.12 m](docs/marker-distance.ko.svg)

카메라가 평평한 지면을 수직으로 내려다보면 **R**은 수평 거리이고 **Z**는 마커 평면에서 카메라까지의 높이입니다. 마커 ID 옆에는 직선거리 **D**가 표시됩니다.

$$
R = \sqrt{X^2 + Y^2} = \sqrt{0.60^2 + 0.80^2} = 1.00\,\mathrm{m}
$$

$$
D = \sqrt{X^2 + Y^2 + Z^2} = \sqrt{1^2 + 4^2} = \sqrt{17}\,\mathrm{m} \approx 4.12\,\mathrm{m}
$$

(X, Y, Z) = (0.60, 0.80, 4.00) m인 경우 직선거리는 **4.12 m**이고 마커는 카메라 바로 아래 지점에서 **1 m** 떨어져 있습니다. 정렬할 때는 R과 X, Y의 부호를 확인하세요. 카메라가 기울어지면 지면 기준 좌표로 변환한 뒤 수평 거리와 높이를 구합니다.

X500 Live의 하방 카메라는 기체 원점보다 0.137 m 아래에 있습니다. 기체가 수평이고 필드 기준 원점 높이가 4.000 m, 마커 평면 높이가 0.017 m이면 카메라 깊이는 **3.846 m**입니다. E와 N은 지도상의 동쪽 및 북쪽 좌표입니다.

**Stacked**를 선택하면 전방과 하방 영상을 동시에 분석합니다. **ArUco survey**에서 바닥 ID 1~4를 확인하세요. 서쪽을 향한 ID 5와 6은 같은 격자 중앙(E 6 m, N −2 m)에 있으며 중심 높이는 각각 2 m와 4 m입니다. 두 표식은 바닥 집계에서 제외됩니다. **Expand**를 누르면 [전체 배치도](docs/ArUco_field.svg)와 좌표를 볼 수 있습니다.

[사각 비행](flight_square.py)과 [원형 비행](flight_circle.py)은 4 m 고도에서 같은 네 지점을 지납니다. 마커 검출은 관찰용이며 비행은 PX4 위치 제어를 사용합니다. [v0.7.0 개발 기록](DEVELOPMENT.ko.md#aruco-07)에서 시험 범위와 화면 변경 사항을 확인하세요.

### v0.7.0 화면

![왼쪽 전방 카메라에 ID 6과 5, 하방 카메라에 ID 1이 보이며 가운데 지도에는 두 수직 마커가 5/6으로 표시됩니다.](docs/screenshots/dashboard-v070-56.png)

Gazebo 정지 영상으로 만든 오프라인 미리보기입니다. 실제 웹캠에서는 마커 크기를 확인한 뒤 [X500 Vision](https://github.com/n00bly12-crypto/x500_vision/blob/main/README.ko.md)의 `--field` 옵션을 사용하세요.

### 이전 v0.7.0 화면 · ID 7 배치

기존 ID 7 배치에서 Gazebo 카메라만 실행한 시험입니다. PX4를 연결하지 않아 비행 정보 대기 메시지가 표시됩니다.

![전방 ID 7과 하방 ID 1을 동시에 검출한 대시보드](docs/screenshots/dashboard-v070.png)

<details><summary>확인한 바닥 마커 네 개와 전방 표지의 위치</summary>

![확인한 바닥 마커 네 개와 전방 표지의 위치](docs/screenshots/top-view-v070.png)

</details>

<details><summary>검출 및 시야 이탈 시각과 추정 좌표</summary>

![검출 및 시야 이탈 시각과 추정 좌표](docs/screenshots/history-v070.png)

</details>

## 실시간 모니터 실행

실제 비행 제어기를 연결하지 않은 독립된 SITL 환경에서 사용하세요. **처음이라면** [시뮬레이션 작동 원리](#시뮬레이션-작동-원리)와 [실행 환경 점검](#실행-환경-점검)을 먼저 읽어 보세요. 실행 도구는 이미 설치된 프로그램을 시작합니다. 저장소를 복제해도 필요한 프로그램이 자동으로 설치되지는 않습니다. [오프라인 재생](#샘플-비행-재생)에는 브라우저, HTML 파일, JSON 로그만 있으면 됩니다.

GitHub 소스 ZIP에는 실행 파일이 빠져 있습니다. PowerShell에서 아래 명령을 실행하세요.

    git clone https://github.com/n00bly12-crypto/x500_live.git
    cd x500_live
    .\start_x500_live.cmd

비행 정보가 수신되고 **2/2 LIVE**가 표시되면 [flight_hover.py](flight_hover.py)를 선택하세요. **Preflight Check** 통과 후 **Start SITL Flight**를 누르면 2 m 호버링 후 착륙을 요청합니다. [원형](flight_circle.py)과 [사각형](flight_square.py) 비행도 지원합니다.

## 시뮬레이션 작동 원리

2 m 호버링 실습에서 **Python은 목표 위치를 정하고, PX4는 기체를 제어하며, Gazebo는 그 결과로 기체가 어떻게 움직이는지 계산합니다.** ROS 2는 Python 프로그램과 PX4 사이에서 명령과 측정값을 전달합니다. 브라우저에서는 결과를 확인하고 로컬 세션을 시작하거나 종료할 수 있습니다.

```mermaid
flowchart LR
    UI["브라우저"] -->|"실행 요청"| Bridge["X500 Live Python 서버"]
    Bridge -->|"스크립트 실행"| Script["Python 비행 임무"]
    Script -->|"Offboard 목표값"| ROS["ROS 2 + px4_msgs"]
    ROS <-->|"DDS"| Agent["Micro XRCE-DDS Agent"]
    Agent <-->|"UDP 8888"| PX4["PX4 SITL"]
    PX4 -->|"모터 명령"| GZ["Gazebo X500"]
    GZ -->|"센서값과 시뮬레이션 시각"| PX4
    ROS -->|"비행 데이터"| Bridge
    GZ -->|"Gazebo Transport로 카메라 영상 전달"| Bridge
    Bridge -->|"로컬 HTTP로 JSON과 JPEG 전송"| UI
    QGC["QGroundControl"] <-->|"MAVLink"| PX4
```

**영상과 비행 데이터의 전송 경로는 서로 다릅니다.** 두 카메라가 보여도 ROS 2가 PX4의 기체 상태를 수신하는지는 별도로 확인해야 합니다. 반면 Gazebo의 시계가 멈추면 시뮬레이션 시간에 맞춰 동작하는 PX4도 영향을 받아 영상과 비행 데이터가 함께 지연될 수 있습니다.

### 실시간 비행에 필요한 환경

| 구성 요소 | X500 Live에서 하는 일 | 준비 사항 |
| --- | --- | --- |
| Windows, PowerShell, Git | [실행 도구](start_x500_live.cmd)가 Linux 프로세스를 시작하고 대시보드를 엽니다. Git으로 실행 파일을 포함한 저장소를 내려받습니다. | 저장소 전체를 복제한 폴더에서 CMD를 실행하세요. Python, HTML, 셸 파일은 같은 폴더에 두세요. |
| WSL 2와 Ubuntu 22.04 | WSL은 Windows에서 Linux를 실행하는 환경입니다. Ubuntu 안에서 시뮬레이터, ROS 2, 비행 스크립트와 로컬 서버가 동작합니다. | 기본 배포판과 관계없이 실행 도구는 이름이 `Ubuntu-22.04`인 배포판을 선택합니다. `~/`는 해당 Ubuntu 사용자의 홈 디렉터리입니다. |
| ROS 2 Humble과 `rclpy` | ROS 2는 이름이 붙은 통신 채널인 토픽을 통해 프로그램 간 메시지를 전달합니다. Python 라이브러리로 비행 스크립트는 목표값을 발행하고 모니터는 기체 상태를 구독합니다. | 실행 시 `/opt/ros/humble/setup.bash`를 불러옵니다. |
| `px4_msgs` | 위치, 착륙 상태, 목표값 등 PX4와 Python이 주고받는 메시지의 필드와 자료형을 정의합니다. | PX4와 호환되는 메시지를 `~/px4_ros2_ws`에서 빌드하세요. 이곳의 `install/setup.bash`를 불러옵니다. 모니터는 `vehicle_status_v4`와 `vehicle_local_position_v1` 토픽을 사용합니다. |
| Micro XRCE-DDS Agent | PX4 내부의 DDS 클라이언트와 ROS 2를 연결해 비행 명령과 기체 상태를 양방향으로 전달합니다. | Ubuntu의 PATH에서 `MicroXRCEAgent`를 실행할 수 있어야 합니다. UDP 8888이 비어 있으면 자동으로 시작합니다. 이미 사용 중이면 어떤 프로세스가 점유했는지 확인하세요. |
| PX4 SITL | SITL은 비행 제어 소프트웨어를 컴퓨터에서 실행하는 방식입니다. PX4는 비행 가능 상태를 점검하고 기체의 위치를 추정하며 목표값을 모터 명령으로 변환합니다. | `~/PX4-Autopilot`과 SITL 빌드 도구가 필요합니다. 실행 파일이나 Gazebo 설정이 없으면 [시뮬레이터 실행 스크립트](system/launch_field.sh)가 `make px4_sitl`을 실행합니다. 비행 스크립트는 로컬 `px4-commander`도 사용합니다. |
| Gazebo Harmonic | X500의 움직임, 센서, 시뮬레이션 시간과 두 카메라 영상을 계산합니다. 별도의 3D 창을 띄우지 않고 서버만 실행합니다. | `gz sim`, OGRE 렌더러, PX4의 X500 모델과 월드 파일이 필요합니다. [pov_world.py](system/pov_world.py)가 카메라를 포함한 임시 월드를 구성합니다. |
| Python 3와 영상 라이브러리 | [pov.py](system/pov.py)가 Gazebo Transport로 영상을 받고 NumPy로 픽셀을 읽어 OpenCV로 JPEG를 만듭니다. | Ubuntu의 `python3`에서 `gz.transport13`, `gz.msgs10.image_pb2`, `numpy`, `cv2`를 불러올 수 있어야 합니다. 나중에 Flight를 선택해도 시작 시 카메라 패키지를 점검합니다. |
| QGroundControl | PX4의 비행 전 점검 메시지를 보여 주고 MAVLink로 지상국 연결을 유지합니다. 기본 제공 스크립트는 지상국 연결 끊김 여부를 확인합니다. | SITL에 연결하거나 자동 실행을 위해 `~/QGroundControl-x86_64.AppImage`에 실행 권한이 있는 파일을 두세요. |
| WSLg와 그래픽 드라이버 | WSLg는 Linux 그래픽 앱을 표시하고 Gazebo가 Windows GPU를 사용할 수 있게 합니다. CPU로 영상을 그리면 시뮬레이션 시간이 느려질 수 있습니다. | 카메라 두 대를 사용할 때는 GPU 가속을 권장합니다. 렌더러 확인 방법은 [성능과 점검](#성능과-점검)을 참고하세요. |
| 브라우저와 로컬 서버 | [x500_live.py](system/x500_live.py)가 대시보드를 제공하고 선택한 스크립트를 실행하며 비행 정보와 영상을 전달합니다. | 실행 도구가 여는 주소를 사용하세요. 기본 주소는 `http://127.0.0.1:8765/#live`이며 8765~8774 포트를 확인합니다. HTML 파일을 직접 열면 오프라인 모드로 시작합니다. |

### 실행 환경 점검

확인한 환경은 PX4 **v1.18.0**, Gazebo Sim **8.16.0**(Harmonic), Python **3.10.12**, OpenCV **5.0.0**, NumPy **2.2.6**입니다. 이 값은 시험에 사용한 버전이며 최소 요구 버전은 아닙니다. PX4와 ROS 2 메시지 정의는 서로 호환돼야 합니다.

저장소 폴더에서 **PowerShell**을 열고 배포판 이름과 PX4 소스 및 빌드 버전을 확인하세요. [check_version.cmd](system/check_version.cmd)는 Ubuntu, ROS 2, PX4 정보를 표시합니다. 카메라를 시험하거나 비행을 시작하지 않습니다.

```powershell
wsl -l -v
.\system\check_version.cmd --no-pause Ubuntu-22.04
wsl -d Ubuntu-22.04
```

이어서 열린 **Ubuntu 셸**에서 실행 도구가 사용하는 경로와 패키지를 점검하세요. 각 실행 파일의 경로가 나오고 마지막 줄에 `Imports OK`가 표시돼야 합니다.

```bash
source /opt/ros/humble/setup.bash
source ~/px4_ros2_ws/install/setup.bash
command -v gz MicroXRCEAgent make flock ss pgrep
gz sim --versions
ros2 pkg prefix px4_msgs
python3 -c "import rclpy, px4_msgs.msg, gz.transport13, gz.msgs10.image_pb2, cv2, numpy, gz.msgs10.pose_v_pb2; from cv2.aruco import ArucoDetector, generateImageMarker; print('Imports OK')"
```

영상만 보이고 비행 데이터가 없다면 **X500 Live를 실행한 상태에서** 에이전트를 확인하고 위에서 설정을 불러온 Ubuntu 셸에서 아래 명령을 실행하세요.

```bash
ros2 topic list | grep -E '^/fmu/out/(vehicle_status_v4|vehicle_local_position_v1|vehicle_land_detected)$'
```

세 토픽 이름이 모두 표시돼야 합니다. 이름만으로는 최신 데이터가 들어오는지 알 수 없습니다. 대시보드에 지연 경고가 없는지 확인하고 실습을 시작하기 전에 **Preflight Check**를 실행하세요.

## 주요 버튼

| 버튼 | 기능 |
| --- | --- |
| **Choose Python File** | WSL에서 실행할 신뢰할 수 있는 SITL 스크립트를 선택합니다. 지원하는 옵션에 따라 버튼이 달라집니다. |
| **Preflight Check** | 선택한 스크립트에 `--check`를 전달합니다. 기본 제공 스크립트는 시동을 걸지 않고 기체 상태와 목표를 확인합니다. 실패하면 원인을 해결한 후 다시 점검하세요. |
| **Start SITL Flight** | `--fly-sitl`로 모의 비행을 시작합니다. Offboard 전환, 시동 및 이륙이 가능하므로 착륙과 시동 해제까지 확인하세요. |
| **Stacked / Front / Down / Flight** | 두 카메라, 전방, 하방, 비행 화면만 보기 중 선택합니다. 다른 요청이 없으면 숨긴 영상의 구독이 해제됩니다. |
| **Camera Replay / Return to Live** | 화면에 표시한 영상을 최대 15초까지 재생합니다. 재생 중에도 시뮬레이션은 계속됩니다. 새 비행 전 실시간 화면으로 복귀하세요. |
| **Flight Data / Export Log** | 그래프를 펼치고 비행 데이터를 JSON으로 저장합니다. 영상은 메모리에만 보관되며 새로고침하면 사라집니다. |
| **Stop X500 Live** | 실행 중인 스크립트와 이 세션에서 시작한 PX4 SITL, Gazebo, QGroundControl, DDS Agent 및 모니터를 즉시 종료합니다. 착륙 명령을 보내거나 실제 기체를 제어하지 않습니다. |

종료가 확인되지 않으면 오류 메시지와 실행 중인 프로세스를 확인한 후 재시작하세요. 브라우저와 Ubuntu는 계속 열려 있습니다. HTML 파일만 연 상태에서는 종료 버튼을 사용할 수 없습니다.

착륙과 시동 해제가 확인되면 점검 또는 비행 전에 Offboard나 Land에서 Hold로 자동 복귀할 수 있습니다. 최신 데이터와 다른 제어 노드의 동작 여부를 확인하며 강제 시동 해제는 하지 않습니다.

## 성능과 점검

### v0.6.0 — 30 FPS 카메라 성능

X500 Live v0.6.0은 480 × 270 해상도에서 **카메라당 30 FPS**를 목표로 합니다. 인라인 JPEG 적용 후 두 카메라는 평균 29.99 FPS를 기록했습니다. [초기 20 FPS 버전](https://github.com/n00bly12-crypto/x500_live/tree/3307c72b9f72d9599884b9cd5a794716b4b7bf52)은 이전 커밋에서 확인할 수 있습니다.

목표 30 FPS에서 다섯 쌍의 비행을 비교했습니다. JPEG를 브라우저에 직접 전달하자 **비행별 최대 간격의 평균이 86.44 ms에서 57.30 ms로 34% 줄었습니다.** 비행마다 전방·하방 영상의 연속 로딩 완료 간격 중 가장 긴 값을 사용했습니다. 각 시험의 95백분위 중 가장 큰 값은 36.5 ms로 같았고, 긴 끊김이 줄었습니다.

![30 FPS 카메라 성능](docs/performance/30fps/history.ko.png)

[전체 비행 57회 (CSV)](docs/performance/30fps/history.csv) · [최적화 기록과 머신러닝 관점의 해석](DEVELOPMENT.ko.md#transport-30) · [시험 보고서 (EN)](docs\performance\30fps/report.md) · [카메라별 측정값 (CSV)](docs\performance\30fps/timings.csv)

브라우저 너비가 1100 CSS 픽셀 이상이면 **Flight Script**가 카메라와 경로 화면 오른쪽에 표시됩니다. **Camera Replay**와 **Flight Data**는 아래에서 전체 너비로 펼쳐집니다. 창이 좁으면 실행 패널이 카메라 아래로 이동합니다.

영상이 끊기면 **Flight**로 전환하고 Ubuntu에서 `grep GL_RENDERER ~/.gz/rendering/ogre.log`로 GPU 사용 여부를 확인하세요. 시험 환경에서는 D3D12가 표시되었습니다. 별도 터미널에서 Gazebo에 접근하려면 `export GZ_PARTITION=x500_live_$(id -u)`를 먼저 실행하세요. PX4 소스를 수정한 경우 PX4-Autopilot에서 `make px4_sitl`로 다시 빌드하세요.

## 샘플 비행 재생

1. [x500_live.html](system/x500_live.html)과 [합성 2 m 호버링 로그](docs/examples/synthetic-2m-hover.json)를 내려받습니다. GitHub 파일 화면에서 각각 **Download raw file**을 누릅니다.
2. 브라우저에서 HTML을 열고 **Open Log**(로그 열기)를 눌러 JSON 파일을 선택합니다.
3. **2 m Hover Check**(2 m 호버링 판정)를 켜고 타임라인에서 상승, 호버링, 착륙 구간을 확인합니다.

이 예제는 위치 표본 170개와 미리 설정한 이벤트 시각으로 구성한 합성 데이터입니다. PX4나 Gazebo를 실행하지 않고 재생 기능을 확인할 수 있습니다.

| 시동 후 경과 시간 | 확인할 내용 |
| --- | --- |
| 2초 | 이륙 표시가 나타나고 상승이 시작됩니다. |
| 6–11초 | 고도가 2 m 부근에서 유지됩니다. Auto Land 시점에 도달하면 호버링 판정에서 이 구간을 평가합니다. |
| 11초 | Auto Land 표시가 나타납니다. 호버링 판정을 켜 두었다면 **Passed**(기준 충족)가 표시됩니다. |
| 15초 / 17초 | 접지와 시동 해제 표시가 차례로 나타납니다. |

실시간 비행은 **Export Log**(로그 내보내기)로 텔레메트리를 저장한 뒤 같은 방법으로 JSON을 열어 확인할 수 있습니다.

## Offboard 제어와 비행 단계

PX4의 **Offboard 모드**에서는 선택한 ROS 2 비행 스크립트가 목표 위치를 보냅니다. 기본 호버링 실습에서 `OffboardControlMode`는 외부 제어 노드가 동작 중임을 알리는 신호를 보내고 위치 제어를 선택합니다. `TrajectorySetpoint`는 목표 위치를 전달합니다. 스크립트는 Offboard 전환을 요청하기 전에 신호를 보내기 시작하고, PX4가 `nav_state = 14`를 보고할 때까지 기다립니다. 시작점의 북쪽·동쪽 좌표를 유지하고 아래쪽(Down) 좌표에서 2 m를 빼서 상승 목표를 설정합니다.

| 화면 항목 | 표시 내용 |
| --- | --- |
| **Observed Flight Phase**(관측 비행 단계) | 실시간 패널은 PX4의 비행 모드, 시동 여부, 착륙 감지 및 페일세이프 상태를 최근 위치 표본과 함께 봅니다. 시동 전에는 **Offboard active**(Offboard 활성)가 표시될 수 있습니다. 이륙 후 같은 Offboard 모드 안에서 **Climbing**(상승), **Holding position**(위치 유지), **Moving in flight**(비행 중 이동)처럼 기체 움직임에 따라 표시가 바뀝니다. 공중에서 PX4가 자동 착륙 모드(`navState = 18`)를 보고하면 **Landing**(착륙 중)이 표시됩니다. |
| **Phase Log**(단계 로그) | 브라우저가 감지한 Hold, Offboard, Auto Land 모드 전환과 비행 단계 변화를 기록합니다. 기록 시간은 브라우저 시계를 기준으로 합니다. **Export Log**는 재생에 사용할 비행 텔레메트리를 저장합니다. |
| **3D Flight Path**(3D 비행 궤적) | 단계 배지는 선택된 표본과 이륙·접지 등의 기록된 이벤트를 따릅니다. 실시간 기록에서는 Offboard 중에도 보조 상태 표시가 `ARMED`일 수 있습니다. 목표점 기준 로그를 재생하면 화면 표시 규칙에 따라 착륙 전 구간에 `OFFBOARD`가 표시됩니다. 실제 비행 중 모드 전환은 관측 비행 단계와 단계 로그에서 확인합니다. |
| **2 m Hover Check**(2 m 호버링 판정) | Auto Land 진입 직전 5초를 별도로 평가합니다. 해당 구간에 충분한 표본이 있고, 2 m 목표 고도 대비 오차가 ±20 cm 이내이며 수평 이탈이 35 cm 이내인지 확인합니다. 3D 배지에는 현재 표본 하나가 위치 기준을 만족하는 순간부터 **Hovering**(호버링)이 표시될 수 있습니다. |

미션 상태 머신은 선택한 비행 스크립트가 실행합니다. 기본 호버링 스크립트는 X500이 지상에 있고 시동 해제 상태이며 Hold 모드에서 비행 준비가 됐는지 확인합니다. 이후 Offboard 진입, 시동, 상승 순서로 진행합니다. 공중에서 호버링 기준을 연속 5초 동안 충족하면 착륙을 요청합니다. 착륙과 시동 해제를 확인한 뒤 Hold 모드로 복귀합니다. 다른 스크립트를 선택하면 미션 순서가 바뀌며, 대시보드는 PX4의 텔레메트리와 기체 움직임을 계속 관측합니다.

구현은 [호버링 스크립트](flight_hover.py), [텔레메트리 브리지](system/x500_live.py), [대시보드](system/x500_live.html)에서 확인할 수 있습니다.

## 문제 해결

| 증상 | 확인할 항목 |
| --- | --- |
| 모니터가 PX4 텔레메트리를 기다림 | Gazebo의 PX4 SITL과 Micro XRCE-DDS Agent가 실행 중이고 ROS 2 워크스페이스의 환경 설정을 불러왔는지 확인합니다. |
| 사전 점검이 대기 중이거나 QGroundControl 연결이 끊김 | QGroundControl에서 비행 준비 메시지를 확인합니다. 실습을 시작하기 전에 기체가 지상에서 Hold 모드이며 시동이 해제됐는지 확인합니다. |
| 저장한 실시간 로그에 호버링 결과가 표시되지 않음 | **2 m Hover Check**를 켜고 타임라인을 Auto Land 표시 이후로 이동합니다. 판정에는 진입 직전 5초의 위치 표본이 필요합니다. |

## 프로젝트 파일

| 경로 | 역할 |
| --- | --- |
| [start_x500_live.cmd](start_x500_live.cmd) | Windows에서 실시간 모니터 시작 |
| [x500_live.sh](system/x500_live.sh) | WSL에서 DDS 에이전트와 Python 브리지 관리 |
| [x500_live.py](system/x500_live.py) | ROS 2 텔레메트리 전달과 로컬 비행 스크립트 실행 |
| [x500_live.html](system/x500_live.html) | 실시간 대시보드와 JSON 로그 재생 |
| [flight_hover.py](flight_hover.py) | 사전 점검, 2 m 호버링, 착륙 확인을 포함한 SITL 실습 |

현재 버전의 개발 과정과 검증 내역은 [개발 기록](DEVELOPMENT.ko.md)을 참고하세요.
