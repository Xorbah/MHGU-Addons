"""Local dependencies for the Connected Fields builders. Offline tests need no game."""
import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
DEV = Path(os.environ.get("MHGU_DEV") or PROJECT / ".local").expanduser().resolve()
WORK = DEV / "work"
LAB_ROOT = WORK / "connected-field-0222"
GAME_ROOT = Path(os.environ.get("MHGU_GAME") or DEV / "MHGURecomp").expanduser().resolve()


def tool_dir():
    """Load format readers only from the configured Definitive Edition source."""
    path = DEV / "upstream" / "definitive-edition" / "tools"
    required = ("arcpack", "mod", "mrl", "sbc", "sdl", "sis", "tex")
    missing = [name for name in required if not (path / (name + ".py")).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing Definitive Edition tools in {path}: {', '.join(missing)}. "
                                "Set MHGU_DEV to your local development root.")
    return path
