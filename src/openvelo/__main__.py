"""Entry point for `python -m openvelo` and `openvelo` CLI command."""

import sys


def main() -> None:
    """Launch OpenVelo."""
    from openvelo.app import OpenVeloApp

    app = OpenVeloApp()
    exit_code = app.run()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
