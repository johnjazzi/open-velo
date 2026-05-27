"""Heart rate display widget — current HR + zone indicator."""

from textual.containers import Vertical
from textual.reactive import reactive
from textual.widgets import Label, Static


# HR zones as % of max HR (rough defaults, overridable)
HR_ZONES = [
    (0.60, "Z1", "#8395a7"),   # Active Recovery
    (0.70, "Z2", "#54a0ff"),   # Endurance
    (0.80, "Z3", "#2ecc71"),   # Tempo
    (0.90, "Z4", "#feca57"),   # Threshold
    (0.95, "Z5", "#ff6b6b"),   # VO2max
    (1.00, "Z6", "#ff0000"),   # Anaerobic
]


def hr_zone(hr: int, max_hr: int = 190) -> tuple[str, str]:
    """Return (zone_name, color) for a given heart rate."""
    if max_hr <= 0 or hr <= 0:
        return "--", "#8395a7"
    pct = hr / max_hr
    for threshold, name, color in HR_ZONES:
        if pct <= threshold:
            return name, color
    return "Z6", "#ff0000"


class HeartRateDisplay(Vertical):
    """Heart rate display with zone indicator."""

    hr: reactive[int] = reactive(0)
    max_hr: int = 190

    def compose(self) -> None:
        yield Static("HEART RATE", classes="section-title")
        yield Label("0", id="hr-big", classes="hr-number")
        yield Label("bpm", id="hr-unit")
        yield Label("Zone: --", id="hr-zone")

    def watch_hr(self, hr: int) -> None:
        """Update HR display."""
        big = self.query_one("#hr-big", Label)
        big.update(str(hr))

        zone_name, color = hr_zone(hr, self.max_hr)
        big.styles.color = color

        zone_label = self.query_one("#hr-zone", Label)
        zone_label.update(f"Zone: {zone_name}")
        zone_label.styles.color = color
