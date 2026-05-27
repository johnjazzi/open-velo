"""File path input dialog — simple modal for entering a file path."""

from textual.app import ComposeResult
from textual.containers import Center, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Static


class FilePathDialog(ModalScreen[str | None]):
    """Modal dialog that prompts user for a file path."""

    BINDINGS = [
        ("escape", "dismiss(None)", "Cancel"),
    ]

    def __init__(self, prompt: str, callback) -> None:
        super().__init__()
        self._prompt = prompt
        self._callback = callback

    def compose(self) -> ComposeResult:
        with Center():
            with Vertical(id="dialog"):
                yield Static(self._prompt, id="dialog-prompt")
                yield Input(placeholder="/path/to/file.gpx", id="dialog-input")
                with Horizontal(id="dialog-buttons"):
                    yield Button("Cancel", id="btn-cancel", variant="error")
                    yield Button("OK", id="btn-ok", variant="success")

    def on_mount(self) -> None:
        """Focus the input field on mount."""
        self.query_one("#dialog-input", Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button press."""
        if event.button.id == "btn-ok":
            path = self.query_one("#dialog-input", Input).value.strip()
            self._callback(path)
            self.dismiss(path)
        elif event.button.id == "btn-cancel":
            self._callback(None)
            self.dismiss(None)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle Enter key in input field."""
        path = event.value.strip()
        self._callback(path)
        self.dismiss(path)

    def action_dismiss(self, value: str | None) -> None:
        """Dismiss with value."""
        self._callback(value)
        self.dismiss(value)
