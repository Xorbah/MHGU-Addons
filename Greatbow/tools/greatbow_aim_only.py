"""Separate controller for the follow-up aiming comparison."""
from greatbow_cue import CueHunter
from greatbow_target import TargetHunter


class AimHunter(TargetHunter):
    """Keep the progress-timed controller's attack and item decisions."""
    play = CueHunter.play
    prioritize = CueHunter.prioritize
