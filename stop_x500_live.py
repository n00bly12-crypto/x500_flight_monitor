"""Stop only the local X500 simulation trees started from this installation."""
import os
from pathlib import Path
import select
import signal
import time

ROOT = Path(__file__).resolve().parent
SUPERVISORS = {ROOT / path for path in (
    "launch_field.sh", "x500_component.sh"
)}


def snapshot():
    # Bash keeps its running script open on fd 255, even after changing directory.
    # Match the absolute file, never just a process name, port, or working directory.
    parents, roots, names = {}, {}, {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            if entry.stat().st_uid != os.getuid():
                continue
            pid = int(entry.name)
            stat = (entry / "stat").read_text().rsplit(")", 1)[1].split()
            if stat[0] == "Z":
                continue
            parents[pid] = int(stat[1])
            names[pid] = (entry / "comm").read_text().strip()
            # Gazebo can outlive its launcher. Only reclaim an exact, tagged
            # simulation from this installation, never an unrelated gz session.
            if names[pid] in ("ruby", "gz", "gz-sim-server", "px4"):
                args = (entry / "cmdline").read_bytes().replace(b"\0", b" ")
                if args.startswith(b"gz sim ") or names[pid] == "px4":
                    owner = b"X500_SIM_OWNER=" + os.fsencode(ROOT)
                    if owner in (entry / "environ").read_bytes().split(b"\0"):
                        roots[pid] = names[pid]
            if names[pid] == "bash":
                script = (entry / "fd/255").readlink()
                if script in SUPERVISORS:
                    roots[pid] = script.name
        except (OSError, ValueError, IndexError):
            continue
    # The server must live long enough to acknowledge the POST. Its supervisor
    # collects the DDS agent when the server exits with the stop code.
    owned = set(roots) | {os.getpid()}
    while True:
        children = {pid for pid, parent in parents.items() if parent in owned}
        if children <= owned:
            break
        owned.update(children)
    return {pid: names[pid] for pid in owned if pid != os.getpid()}, roots


def active(fd):
    return not select.select([fd], [], [], 0)[0]


def stop():
    handles = {}
    sent = set()
    try:
        # Pin process identities and repeat while supervisors are exiting, in
        # case a monitor was being restarted at the time of the first scan.
        start = time.monotonic()
        for _ in range(92):
            processes, roots = snapshot()
            for pid, name in processes.items():
                if pid in handles:
                    continue
                try:
                    fd = os.pidfd_open(pid)
                except ProcessLookupError:
                    continue
                if pid not in snapshot()[0]:
                    os.close(fd)
                    continue
                handles[pid] = (fd, name)
            elapsed = time.monotonic() - start
            for pid, (fd, name) in handles.items():
                if not active(fd):
                    continue
                # PX4 needs the Gazebo clock while exiting. The field launcher
                # then stops and waits for Gazebo in its EXIT trap. Allow time
                # for renderer cleanup without repeatedly interrupting it.
                if elapsed >= 9:
                    sig = signal.SIGKILL
                elif elapsed >= 6:
                    sig = signal.SIGTERM
                elif roots.get(pid) == "launch_field.sh":
                    continue
                elif name in ("ruby", "gz", "gz-sim-server"):
                    if elapsed < 3:
                        continue
                    sig = signal.SIGTERM
                elif elapsed >= 2:
                    sig = signal.SIGTERM
                elif pid in roots or name == "px4" or name.startswith("python"):
                    sig = signal.SIGINT if name == "px4" else signal.SIGTERM
                else:
                    continue
                if (pid, sig) in sent:
                    continue
                try:
                    signal.pidfd_send_signal(fd, sig)
                    sent.add((pid, sig))
                except ProcessLookupError:
                    pass
            if not roots and not any(active(fd) for fd, _ in handles.values()):
                print("X500 Live stopped." if handles else "X500 Live is already stopped.")
                return 0
            time.sleep(.12)
        print("Still running:", [p for p, (fd, _) in handles.items() if active(fd)])
        return 1
    finally:
        for fd, _ in handles.values():
            os.close(fd)
