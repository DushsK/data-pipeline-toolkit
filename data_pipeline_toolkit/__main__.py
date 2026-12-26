"""Allow ``python -m data_pipeline_toolkit ...``."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
