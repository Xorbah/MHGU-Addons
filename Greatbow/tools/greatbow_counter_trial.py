"""Separate Adept follow-up trial. Only the test hunter changes."""
from greatbow_high_rank import FieldHunter
from greatbow_punish import READY


class CounterHunter(FieldHunter):
    def __init__(self, quest, style):
        if style != 3:
            raise ValueError("Counter follow-up requires Adept")
        super().__init__(quest, style)
        self.evade_start = None

    def technique_input(self, now, phase, tick, draws, shots, counters, stamina, distance):
        before = self.counter
        buttons = super().technique_input(now, phase, tick, draws, shots, counters, stamina, distance)
        if self.counter != before and self.counter_until > now:
            # The game grants 240 frames starting on action 171. Reserve time for the stick.
            self.evade_start = now
            self.counter_until = now+3.72
        return buttons

    def prioritize(self, now, action, drawn, distance, height, hp, stamina):
        return (self.evade_start is not None and now <= self.counter_until and
                self.motion is not None and action in READY and drawn and
                135 <= distance <= 2300 and abs(height) <= 155 and stamina >= 250 and
                (hp >= 35 or (hp > 0 and not self.danger(now))))

    def play(self, now, action, distance, drawn, stamina, stick, height, hp, slot, counters):
        if self.prioritize(now, action, drawn, distance, height, hp, stamina):
            # Keep retrying until an actual plant, a hit reaction or the window expires.
            self.events.append([round(now, 2), "evade counter", round(distance)])
            return .42, (stick+" 10", "R 40 7")
        return super().play(now, action, distance, drawn, stamina, stick, height, hp, slot, counters)
