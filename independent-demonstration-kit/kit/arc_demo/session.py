"""Cold-process entry point for one session."""
import sys
from .canon import read_json
from . import suite

def main():
    phase, run_dir, cfg_path = sys.argv[1], sys.argv[2], sys.argv[3]
    cfg = read_json(cfg_path)
    if phase == "session-1":
        suite.session_1(run_dir, cfg)
    elif phase == "session-2":
        suite.session_2(run_dir, cfg)
    else:
        raise SystemExit("unknown phase")

if __name__ == "__main__":
    main()
