"""Allow ``python -m andorra_cli`` to run the command-line interface."""
import sys

from .cli import main

if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
