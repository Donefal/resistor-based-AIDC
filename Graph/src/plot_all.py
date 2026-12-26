"""Master script to run all graph generation for Analyze 1, 2, and 3."""

import argparse
import logging
import sys
from pathlib import Path

# Add src to path so we can import utils and individual plotters
sys.path.insert(0, str(Path(__file__).resolve().parent))

from plot_analyze1 import run_all as run_analyze1
from plot_analyze2 import run_all as run_analyze2
from plot_analyze3 import run_all as run_analyze3

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
log = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate all graphs for resistor-based AIDC analysis report"
    )
    parser.add_argument(
        "--analyze",
        type=int,
        choices=[1, 2, 3],
        default=None,
        help="Generate graphs for a specific analysis (1, 2, or 3)",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Generate graphs for all analyses (1, 2, and 3)",
    )
    args = parser.parse_args()

    if args.all or args.analyze == 1:
        run_analyze1()

    if args.all or args.analyze == 2:
        run_analyze2()

    if args.all or args.analyze == 3:
        run_analyze3()

    if not args.all and args.analyze is None:
        parser.print_help()
        sys.exit(1)

    log.info("=== All Graph Generation Complete ===")
    log.info("Figures saved to:")
    log.info("  Graph/figures/analyze1/")
    log.info("  Graph/figures/analyze2/")
    log.info("  Graph/figures/analyze3/")


if __name__ == "__main__":
    main()