"""Allow running `python -m engram_hub`."""

import sys

from engram_hub import cli_main

if __name__ == "__main__":
    sys.exit(cli_main())
