"""Compatibility wrapper: run from the reviewed repository or install its package."""
from pathlib import Path
import sys

source = Path(__file__).resolve().parents[1] / 'src'
if source.is_dir():
    sys.path.insert(0, str(source))
try:
    from exness_bot.collection import entrypoint
except ImportError:
    raise SystemExit('Install the reviewed project package or run from its repository; this collector now shares Forex-first policy.')

if __name__ == '__main__':
    entrypoint()
