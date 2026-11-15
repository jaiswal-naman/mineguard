from __future__ import annotations

import os
from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.logging import configure_root_logger, get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    configure_root_logger(settings.LOG_LEVEL)
    logger.info("Starting PPE Detection API (env=%s)", settings.APP_ENV)

    # Ensure violation frames directory exists
    os.makedirs(settings.FRAMES_DIR, exist_ok=True)

    # Settings saved from the Settings page win over .env
    from app.core.runtime_settings import load_saved
    load_saved(settings)

    # Initialize database
    from app.db.session import init_db
    await init_db()
    logger.info("Database initialised")

    # Load YOLO model once and store on app state
    from app.core.detector import PPEDetector
    app.state.detector = PPEDetector(settings.MODEL_PATH, settings.DETECTION_CONFIDENCE)
    logger.info("YOLO model loaded from %s", settings.MODEL_PATH)

    # Optional pose model; fall back to box-only PPE assignment if it can't be loaded
    app.state.pose_estimator = None
    if settings.ENABLE_POSE:
        from app.core.pose import PoseEstimator
        try:
            app.state.pose_estimator = PoseEstimator(
                settings.POSE_MODEL_PATH, settings.POSE_CONFIDENCE
            )
        except Exception as exc:
            logger.warning("Pose model %s unavailable, continuing without pose: %s",
                           settings.POSE_MODEL_PATH, exc)

    # Optional fire and smoke model; the app still starts without it
    app.state.fire_detector = None
    if settings.FIRE_ENABLED:
        if os.path.exists(settings.FIRE_MODEL_PATH):
            from app.core.fire_detector import FireDetector
            app.state.fire_detector = FireDetector(settings.FIRE_MODEL_PATH, settings.FIRE_CONFIDENCE, settings.IMGSZ)
        else:
            logger.warning("Fire model not found, fire check off")

    # Start camera manager
    from app.camera.manager import CameraManager
    app.state.camera_manager = CameraManager(
        app.state.detector, app.state.pose_estimator, app.state.fire_detector
    )
    await app.state.camera_manager.start()
    logger.info("Camera manager started")

    yield

    # Shutdown
    logger.info("Shutting down camera manager...")
    await app.state.camera_manager.stop()
    logger.info("Shutdown complete")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Construction PPE Detection API",
        description="Real-time PPE compliance monitoring for construction sites",
        version="2.0.0",
        lifespan=lifespan,
    )

    from app.api.routes.health import router as health_router
    from app.api.routes.cameras import router as cameras_router
    from app.api.routes.violations import router as violations_router
    from app.api.routes.stream import router as stream_router
    from app.api.routes.headcount import router as headcount_router
    from app.api.routes.settings import router as settings_router
    from app.api.routes.telegram import router as telegram_router
    from app.api.routes.about import router as about_router

    app.include_router(health_router, prefix="/api/v1")
    app.include_router(cameras_router, prefix="/api/v1")
    app.include_router(violations_router, prefix="/api/v1")
    app.include_router(stream_router, prefix="/api/v1")
    app.include_router(headcount_router, prefix="/api/v1")
    app.include_router(settings_router, prefix="/api/v1")
    app.include_router(telegram_router, prefix="/api/v1")
    app.include_router(about_router, prefix="/api/v1")

    # Serve violation frame images
    os.makedirs(settings.FRAMES_DIR, exist_ok=True)
    app.mount("/frames", StaticFiles(directory=settings.FRAMES_DIR), name="frames")

    # Serve web dashboard (must be last)
    static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")

    return app


app = create_app()
