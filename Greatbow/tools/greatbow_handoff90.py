"""Bound automated gamepad pivot pulses near a standard Guild release."""
from greatbow_strafe90 import ticks_left


def release_pivot(commands, marker):
    """Let queued aim input expire before the post-shot stick takes over.

    The test gamepad schedules pulses in 60 Hz frames and can deliver a batch
    on the launch frame. Recovery first reads lateral movement at tick three
    (six frames). Leave time for the game to sample the new axis.
    """
    if not commands or ticks_left(2, marker) > 15:
        return commands
    if ticks_left(2, marker) <= 2:
        return ()
    key, frames = commands[0].split()
    if len(commands) != 1 or key not in ("STICK_LEFT", "STICK_RIGHT"):
        raise ValueError("Expected a single horizontal pivot")
    return (f"{key} {min(3, int(frames))}",)
