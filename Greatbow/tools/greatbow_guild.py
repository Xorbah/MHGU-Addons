"""Entry point for live Guild test hunts. No player-facing assistance."""
from greatbow_cue import CueHunter
from greatbow_target import TargetHunter


def guild_hunter(quest):
    """Select only measured improvements. Leave other quest behavior intact.

    The recorder calls observe() before choosing actions. Pass the current
    dx, dz and camera angle to face() before deciding whether to plant when
    the controller supports it. aim() returns ordinary stick commands.
    """
    if quest == 1006:
        return TargetHunter(quest)
    return CueHunter(quest)
