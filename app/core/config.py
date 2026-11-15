from __future__ import annotations

from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    APP_ENV: Literal["dev", "staging", "prod"] = "dev"
    LOG_LEVEL: str = "INFO"
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./ppe_detection.db"

    # Model
    MODEL_PATH: str = "Model/ppe.pt"
    DETECTION_CONFIDENCE: float = 0.5

    # Person tracking (per-worker IDs and per-worker violations)
    ENABLE_TRACKING: bool = True
    TRACK_IOU_THRESHOLD: float = 0.3
    TRACK_MAX_AGE: int = 30  # frames a lost track is kept alive
    TRACK_MIN_HITS: int = 3  # frames before a track gets an ID
    PPE_SMOOTHING_WINDOW: int = 15  # frames of majority vote per worker (1 = off)

    # Pose estimation (keypoints used to locate head/torso for PPE assignment)
    ENABLE_POSE: bool = True
    POSE_MODEL_PATH: str = "yolo11n-pose.pt"
    POSE_CONFIDENCE: float = 0.5

    # Violation frames storage
    FRAMES_DIR: str = "violation_frames"

    # Settings changed from the Settings page are kept here (read after .env)
    SETTINGS_FILE: str = "settings.json"

    # Alert timing
    ALERT_COOLDOWN_SECONDS: int = 60
    VIOLATION_PERSIST_SECONDS: int = 10

    # Email
    SENDER_EMAIL: str = ""
    RECEIVER_EMAIL: str = ""
    EMAIL_PASSWORD: str = ""
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587

    # Optional webhook alerts
    SLACK_WEBHOOK_URL: str = ""
    WEBHOOK_URL: str = ""

    # Where the models run: auto picks the Mac GPU (mps) or an NVIDIA GPU when there is one
    DEVICE: str = "auto"
    IMGSZ: int = 640

    # Mine edition: jacket rule
    REQUIRE_VEST: bool = True

    # Mine edition: sound on this computer (siren, then a Hindi sentence)
    SIREN_ENABLED: bool = True
    SIREN_SECONDS: int = 3
    SIREN_FILE: str = "app/assets/siren.wav"
    VOICE_ENABLED: bool = True
    VOICE_NAME: str = "Lekha"

    # Mine edition: Telegram (alerts are sent only when both are set)
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHAT_ID: str = ""

    # Mine edition: person too close to a machine
    NEAR_MACHINE_ENABLED: bool = True
    NEAR_MACHINE_MARGIN: float = 0.5
    NEAR_MACHINE_PERSIST_SECONDS: float = 2.0

    # Mine edition: head count at the entry (a line per camera in this JSON file)
    COUNT_LINES_FILE: str = "count_lines.json"
    COUNT_CONFIRM_FRAMES: int = 3

    # Mine edition: person lying down
    MAN_DOWN_ENABLED: bool = True
    MAN_DOWN_PERSIST_SECONDS: float = 10.0

    # Mine edition: fire and smoke
    FIRE_ENABLED: bool = True
    FIRE_MODEL_PATH: str = "Model/fire_smoke.pt"
    FIRE_CONFIDENCE: float = 0.4
    FIRE_EVERY_N_FRAMES: int = 5
    FIRE_PERSIST_SECONDS: float = 3.0


settings = Settings()
