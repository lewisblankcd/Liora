"""FastAPI REST API for LIORA dashboard"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse

from dashboard.api.routes import router, set_system_components
from dashboard.web.dashboard_controller import DashboardController
from dashboard.api.control_mode_routes import router as control_router, set_orchestrator as set_control_orchestrator
from system_orchestrator import LIORAOrchestrator

logger = logging.getLogger(__name__)

app_state = {
    "sensor_manager": None,
    "optimizer": None,
    "orchestrator": None,
    "running": False,
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown lifecycle"""
    logger.info("Dashboard API starting...")
    app_state["running"] = True

    # Create live orchestrator here
    try:
        orchestrator = LIORAOrchestrator(
            config_path="config.json",
            use_synthetic=True,
        )
        app_state["orchestrator"] = orchestrator

        # If you want these exposed too
        app_state["sensor_manager"] = getattr(orchestrator, "data_source", None)
        app_state["optimizer"] = getattr(orchestrator, "hybrid_controller", None)

        set_system_components(
            sensor_manager=app_state["sensor_manager"],
            optimizer=app_state["optimizer"],
            orchestrator=app_state["orchestrator"],
        )

        set_control_orchestrator(orchestrator)

        logger.info("LIORA orchestrator connected to dashboard API")

    except Exception as e:
        logger.exception(f"Failed to initialize orchestrator: {e}")

    yield

    logger.info("Dashboard API shutting down...")
    app_state["running"] = False


app = FastAPI(
    title="LIORA Smart Cold Storage API",
    description="Real-time control, monitoring, telemetry, and health tracking",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(control_router)

# Pass orchestrator to control mode routes after app creation
@app.on_event("startup")
async def setup_control_routes():
    """Setup control routes with orchestrator reference"""
    orchestrator = app_state.get("orchestrator")
    if orchestrator:
        set_control_orchestrator(orchestrator)
        logger.info("Control mode routes initialized with orchestrator")


# Dashboard controller instance
dashboard_controller = DashboardController()


@app.get("/")
async def root_dashboard():
    """Redirect root to /api/dashboard"""
    return RedirectResponse(url="/api/dashboard")


@app.get("/api/dashboard", response_class=HTMLResponse)
async def api_dashboard():
    """Serve dashboard at /api/dashboard"""
    orchestrator = app_state.get("orchestrator")
    telemetry = {}
    if orchestrator:
        history = orchestrator.get_telemetry_history()
        if history:
            telemetry = history[-1]
    return dashboard_controller.render_dashboard(telemetry)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "running": app_state["running"],
        "sensor_manager_connected": app_state["sensor_manager"] is not None,
        "optimizer_connected": app_state["optimizer"] is not None,
        "orchestrator_connected": app_state["orchestrator"] is not None,
    }


@app.get("/api/system/status")
async def get_system_status():
    latest = None
    orchestrator = app_state.get("orchestrator")

    if orchestrator:
        history = orchestrator.get_telemetry_history()
        if history:
            latest = history[-1]

    return {
        "system": "LIORA",
        "mode": latest["scenario"]["detected"] if latest else "idle",
        "running": app_state["running"],
        "cycle": latest["cycle"] if latest else 0,
        "health_status": latest["health"]["status"] if latest else "unknown",
        "health_index": latest["health"]["health_index"] if latest else None,
        "rul_hours": latest["health"]["rul_hours"] if latest else None,
    }


@app.get("/api/system/config")
async def get_system_config():
    orchestrator = app_state.get("orchestrator")
    if orchestrator and hasattr(orchestrator, "config"):
        cfg = orchestrator.config
        return {
            "target_temperature_c": cfg.get("target_temperature_c", 4.0),
            "max_current_a": cfg.get("max_current_a", 5.0),
            "control_frequency_hz": cfg.get("control_frequency_hz", 10),
            "use_synthetic": getattr(orchestrator, "use_synthetic", True),
        }

    return {
        "target_temperature_c": 4.0,
        "max_current_a": 5.0,
        "control_frequency_hz": 10,
        "use_synthetic": True,
    }


async def start_dashboard(port: int = 8000, sensor_manager=None, optimizer=None, host: str = "127.0.0.1"):
    """Start the dashboard server asynchronously"""
    import uvicorn

    # Store sensor_manager and optimizer in app_state for routes to use
    if sensor_manager is not None:
        app_state["sensor_manager"] = sensor_manager
    if optimizer is not None:
        app_state["optimizer"] = optimizer

    config = uvicorn.Config(app, host=host, port=port, log_level="info")
    server = uvicorn.Server(config)
    await server.serve()
