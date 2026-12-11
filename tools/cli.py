r"""SHOTOKAN command line (2026-12-10): py tools\cli.py <command> ... ; py tools\cli.py help lists the commands.
The code is in shotokan\cli.py; this file only makes it runnable from any folder."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shotokan.cli import main

main()
