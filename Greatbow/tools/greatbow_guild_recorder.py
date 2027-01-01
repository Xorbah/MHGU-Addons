"""Choose the tested Guild recorder for new solo High Rank runs."""
from hashlib import sha256
from pathlib import Path

from audit_greatbow_openings import CONTROLLER as OPENINGS_HUNTER, RECORDER as OPENINGS_RECORDER
from audit_greatbow_survival import RECORDERS


def openings_recorder(folder):
    """Derive the Diablos trial from the frozen Base loop without changing it."""
    controller = Path(__file__).with_name("greatbow_diablos.py")
    if sha256(controller.read_bytes()).hexdigest() != OPENINGS_HUNTER:
        raise ValueError("Unexpected Diablos controller")
    path = Path(folder) / "openings.py"
    if not path.exists():
        original = guild_recorder(folder, 1002, arm="Base").read_bytes()
        hook = b" planner=guild_hunter(q)"
        if original.count(hook) != 1:
            raise ValueError("Unexpected Guild entry point")
        script = original.replace(hook, (
            b" from greatbow_diablos import DiablosHunter\n"
            b" planner=DiablosHunter(q)\n"
            b" r['openings_hash']=hashlib.sha256((policy.parent/'greatbow_diablos.py').read_bytes()).hexdigest()"
        ))
        if sha256(script).hexdigest() != OPENINGS_RECORDER:
            raise ValueError("Unexpected generated Diablos recorder")
        with path.open("xb") as output:
            output.write(script)
    if sha256(path.read_bytes()).hexdigest() != OPENINGS_RECORDER:
        raise ValueError("Unexpected Diablos recorder")
    return path


def guild_recorder(folder, quest, *, arm=None):
    """Allow explicit comparison arms, otherwise use the measured matchup choice.

    The private harness keeps the frozen input loops beside the captures.
    Do not silently substitute a different controller for a missing recording arm.
    """
    if arm is None:
        arm = {1006: "Defense", 807: "Defense", 1002: "Openings"}[quest]
    if arm == "Strafe90":
        if quest != 1002:
            raise ValueError("Strafe trial only available for Diablos")
        from greatbow_strafe90_recorder import strafe90_recorder
        return strafe90_recorder(folder, guild_recorder(folder, quest, arm="Evade108"))
    if arm == "Evade108":
        if quest != 1002:
            raise ValueError("Evasion trial only available for Diablos")
        from greatbow_evade108_recorder import evade108_recorder
        return evade108_recorder(folder, guild_recorder(folder, quest, arm="Release108"))
    if arm == "Release108":
        if quest != 1002:
            raise ValueError("Release timing trial only available for Diablos")
        from greatbow_release108_recorder import release108_recorder
        return release108_recorder(folder, guild_recorder(folder, quest, arm="Escape"))
    if arm == "Escape":
        if quest != 1002:
            raise ValueError("Escape trial only available for Diablos")
        from greatbow_escape_recorder import escape_recorder
        return escape_recorder(folder, guild_recorder(folder, quest, arm="Tempo"))
    if arm == "Tempo":
        if quest != 1002:
            raise ValueError("Tempo trial only available for Diablos")
        from greatbow_tempo_recorder import tempo_recorder
        return tempo_recorder(folder, guild_recorder(folder, quest, arm="Range"))
    if arm == "Range":
        if quest != 1002:
            raise ValueError("Range trial only available for Diablos")
        from greatbow_range_recorder import range_recorder
        return range_recorder(folder, guild_recorder(folder, quest, arm="Sight"))
    if arm == "Sight":
        if quest != 1002:
            raise ValueError("Sight trial only available for Diablos")
        from greatbow_sight_recorder import sight_recorder
        return sight_recorder(folder, guild_recorder(folder, quest, arm="Exit"))
    if arm == "Exit":
        if quest != 1002:
            raise ValueError("Exit trial only available for Diablos")
        from greatbow_exit_recorder import exit_recorder
        return exit_recorder(folder, openings_recorder(folder))
    if arm == "Openings":
        if quest != 1002:
            raise ValueError("Opening trial only available for Diablos")
        return openings_recorder(folder)
    filename = {"Defense": "defense.py", "Base": "selected.py"}[arm]
    path = Path(folder) / filename
    if sha256(path.read_bytes()).hexdigest() != RECORDERS[arm]:
        raise ValueError(f"Unexpected Guild recorder for {arm}")
    return path
