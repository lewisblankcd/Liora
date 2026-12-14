"""Serve the LIORA live dashboard without generating synthetic UI data."""

from pathlib import Path
from fastapi.responses import HTMLResponse


class DashboardController:
    """Render the static shell; live values arrive through WebSocket."""

    _template = Path(__file__).with_name("dashboard_enhanced.html")

    def render_dashboard(self, telemetry: dict | None = None) -> HTMLResponse:
        try:
            return HTMLResponse(self._template.read_text(encoding="utf-8"))
        except OSError as exc:
            return HTMLResponse(
                f"<h1>LIORA dashboard unavailable</h1><p>{exc}</p>",
                status_code=500,
            )
