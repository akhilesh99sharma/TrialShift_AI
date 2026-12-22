"""Task 21.1: the time-horizon table (Requirement 40).

The implementation already exists in ``trialshift.allocation.horizon`` (Phase 3, analysis A9) and is
re-exported here unchanged so the siteselect package has one entry point. It reproduces the eight rows of
``site_screen_results.txt`` within 1e-6 (``tests/unit/test_allocation_horizon.py``). It is a sensitivity
test on period averages and an in-sample comparison; it is not the prior-climate selector
(``siteselect.selector``) and does not measure realized field performance.
"""
from trialshift.allocation.horizon import COLUMNS, WINDOWS, planner_separation, reproduce_horizon_table
__all__ = ["COLUMNS", "WINDOWS", "planner_separation", "reproduce_horizon_table"]
