"""Unusual Whales fork: API for the web UI's sector Dashboard.

* ``GET  /api/uw-dashboard/snapshot`` - last good snapshot (404 before the first refresh).
* ``POST /api/uw-dashboard/refresh``  - start an on-demand refresh (no schedule).
* ``GET  /api/uw-dashboard/refresh``  - the current or last run and its steps.
"""

from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException

from src.uw_dashboard import refresh


def register_uw_dashboard_routes(app: FastAPI, require_auth) -> None:
    @app.get("/api/uw-dashboard/snapshot", dependencies=[Depends(require_auth)])
    def snapshot() -> dict:
        data = refresh.load_snapshot()
        if data is None:
            raise HTTPException(404, "No dashboard snapshot yet. Click Refresh to pull live data.")
        return data

    @app.post("/api/uw-dashboard/refresh", dependencies=[Depends(require_auth)])
    def start() -> dict:
        return refresh.start_refresh().to_dict()

    @app.get("/api/uw-dashboard/refresh", dependencies=[Depends(require_auth)])
    def status() -> dict:
        run = refresh.current_run()
        return run.to_dict() if run else {"id": None, "status": "idle", "steps": []}
