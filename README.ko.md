# X500 Live v0.14.0

[English](README.md) · 한국어

Windows에서 PX4 X500 모의 비행을 실행하고 전방·하방 Gazebo 카메라, 3D 비행 궤적과 수평 지도를 한 화면에서 확인합니다.

> [!IMPORTANT]
> **탭을 닫기 전에 오른쪽 위의 Stop X500 Live를 꼭 누르세요.**
> 브라우저만 닫으면 시뮬레이터는 계속 실행됩니다. 정상 종료 시 착륙과 시동 해제를 확인하고 필요한 로그를 저장한 뒤 **Stop X500 Live**를 한 번 누르세요. **Stopped**가 표시된 후 탭을 닫으세요. 종료하지 않으면 다음 실행 시 이전 월드에 연결되거나 포트 충돌이 발생할 수 있습니다.

## 실시간 모니터 실행

실제 비행 제어기를 연결하지 않은 독립된 SITL 환경에서 사용하세요. WSL Ubuntu-22.04, ROS 2 Humble, Gazebo Harmonic, `~/PX4-Autopilot`, PX4 버전과 일치하는 메시지를 빌드한 `~/px4_ros2_ws`, MicroXRCEAgent, Python gz.transport13, gz.msgs10, OpenCV, NumPy가 필요합니다. QGroundControl 자동 실행 경로는 `~/QGroundControl-x86_64.AppImage`입니다. [check_version.cmd](check_version.cmd)로 환경을 확인할 수 있습니다.

GitHub 소스 ZIP에는 실행 파일이 빠져 있습니다. PowerShell에서 아래 명령을 실행하세요.

    git clone --branch v0.14.0 https://github.com/n00bly12-crypto/x500_live.git
    cd x500_live
    .\start_x500_live.cmd

비행 정보가 수신되고 **2/2 LIVE**가 표시되면 [flight_hover.py](flight_hover.py)를 선택하세요. **Preflight Check** 통과 후 **Start SITL Flight**를 누르면 2 m 호버링 후 착륙을 요청합니다. [원형](flight_circle.py)과 [사각형](flight_square.py) 비행도 지원합니다.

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

CPU 렌더링 중 Gazebo 시계가 멈추는 현상을 재현했습니다. WSLg에서 Intel Iris Xe를 사용하고 PX4 대화형 셸을 끈 뒤 두 카메라를 켜고 2 m 호버링을 두 번 연속 완료했습니다. 카메라당 약 8 FPS였고 위치 갱신 최대 간격은 각각 68 ms와 87 ms였습니다. [최적화 과정과 시험 범위](DEVELOPMENT.md#v0140)를 참고하세요.

영상이 끊기면 **Flight**로 전환하고 Ubuntu에서 `grep GL_RENDERER ~/.gz/rendering/ogre.log`로 GPU 사용 여부를 확인하세요. 시험 환경에서는 D3D12가 표시되었습니다. 별도 터미널에서 Gazebo에 접근하려면 `export GZ_PARTITION=x500_live_$(id -u)`를 먼저 실행하세요. PX4 소스를 수정한 경우 PX4-Autopilot에서 `make px4_sitl`로 다시 빌드하세요.

## 샘플 비행 재생

1. [x500_live.html](x500_live.html)과 [합성 2 m 호버링 로그](docs/examples/synthetic-2m-hover.json)를 내려받습니다. GitHub 파일 화면에서 각각 **Download raw file**을 누릅니다.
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

구현은 [호버링 스크립트](flight_hover.py), [텔레메트리 브리지](x500_live.py), [대시보드](x500_live.html)에서 확인할 수 있습니다.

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
| [x500_live.sh](x500_live.sh) | WSL에서 DDS 에이전트와 Python 브리지 관리 |
| [x500_live.py](x500_live.py) | ROS 2 텔레메트리 전달과 로컬 비행 스크립트 실행 |
| [x500_live.html](x500_live.html) | 실시간 대시보드와 JSON 로그 재생 |
| [flight_hover.py](flight_hover.py) | 사전 점검, 2 m 호버링, 착륙 확인을 포함한 SITL 실습 |

현재 버전의 개발 과정과 검증 내역은 [DEVELOPMENT.md(영어)](DEVELOPMENT.md)를 참고하세요.
