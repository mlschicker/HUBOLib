#!/usr/bin/env python3
"""Deprecated alias — please use ``solver_results_summary.py`` instead.

This script used to be the monolithic summariser that handled every solver
(QBPP, HUES, SCIP, Gurobi, …). It was split into modules under
``plot_modules/solver_*.py`` and renamed to ``solver_results_summary.py``
because the file no longer had anything QBPP-specific.

Running this shim forwards to the new script so existing callers keep working.
"""

from __future__ import annotations

import sys
from pathlib import Path

if __name__ == "__main__":
    print(
        "qbpp_log_summary.py is deprecated. "
        "Use 'solver_results_summary.py' instead — same CLI arguments.",
        file=sys.stderr,
    )
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    from solver_results_summary import main  # noqa: E402
    main()
