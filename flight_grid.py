"""Optional 4 m grid survey for an isolated Gazebo X500 only.
Uses the existing square controller, with the same average speed and guards.
Default or "--check" is read-only. "--preview" prints the route.
Only "--fly-sitl" requests a simulated flight. No marker controls the aircraft.
"""
import subprocess
import sys
import flight_square

if __name__ == "__main__":
    try:
        flight_square.main()
    except (RuntimeError, OSError, ImportError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print("Grid flight stopped |", exc or "Canceled by the user", file=sys.stderr)
        sys.exit(1)
