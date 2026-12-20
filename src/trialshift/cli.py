"""Shared CLI wrapper: catches exceptions, writes the RunRecord, exits non-zero."""
from __future__ import annotations

import sys
from typing import Any, Callable, Dict, Optional, Sequence

from trialshift.run_record import PathLike, RunRecord, seed_everything

EXIT_OK = 0
EXIT_FAILED = 1


def run_with_record(
    main: Callable[[RunRecord], Any],
    config: Optional[Dict[str, Any]] = None,
    seed: Optional[int] = None,
    output_dir: PathLike = "outputs",
    inputs: Sequence[PathLike] = (),
) -> int:
    """Run ``main(record)`` and return an exit code (0 ok, 1 failed).

    ``main`` may register outputs via ``record.add_output``. On any exception a
    record with status "failed" and the traceback in the log is written.
    """
    config = dict(config or {})
    if seed is None:
        seed = config.get("seed", config.get("seeds", {}).get("global") if isinstance(config.get("seeds"), dict) else None)
    record = RunRecord(config=config, output_dir=str(output_dir))
    try:
        if seed is not None:
            record.seeds = seed_everything(int(seed))
        for p in inputs:
            record.add_input(p)
        logger = record.get_logger()
        logger.info("Run %s started", record.run_id)
        main(record)
        logger.info("Run %s completed", record.run_id)
        record.complete()
        return EXIT_OK
    except BaseException as exc:  # noqa: BLE001 - must record everything
        if isinstance(exc, KeyboardInterrupt):
            pass
        try:
            record.fail(exc)
        except Exception as inner:  # pragma: no cover
            print(f"failed to write run record: {inner}", file=sys.stderr)
        print(f"Run {record.run_id} failed: {exc}", file=sys.stderr)
        return EXIT_FAILED
    finally:
        record.close_logger()


def cli_main(
    main: Callable[[RunRecord], Any],
    config: Optional[Dict[str, Any]] = None,
    seed: Optional[int] = None,
    output_dir: PathLike = "outputs",
    inputs: Sequence[PathLike] = (),
) -> None:
    """Entry point for scripts/run_*.py: exits the process with the exit code."""
    sys.exit(run_with_record(main, config, seed, output_dir, inputs))
