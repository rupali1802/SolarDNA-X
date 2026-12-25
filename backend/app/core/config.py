"""
SolarDNA-X backend configuration.

All values are overridable via environment variables / a .env file in backend/.
See ../.env.example (copy to backend/.env) for the full list.
"""
from typing import Optional, List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- General ---
    PROJECT_NAME: str = "SolarDNA-X"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"  # development | production

    # --- Database ---
    # MySQL in production/docker. Tests override this with an in-memory SQLite URL.
    DATABASE_URL: str = "mysql+pymysql://solardna:solardna@localhost:3306/solardna_x"

    # --- JWT auth ---
    JWT_SECRET: str = "CHANGE_ME_TO_A_LONG_RANDOM_SECRET_IN_PRODUCTION"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8

    # --- CORS ---
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    # --- MQTT (Raspberry Pi <-> backend) ---
    MQTT_ENABLED: bool = True
    MQTT_BROKER: str = "localhost"
    MQTT_PORT: int = 1883
    MQTT_USERNAME: Optional[str] = None
    MQTT_PASSWORD: Optional[str] = None
    MQTT_TOPIC_PREFIX: str = "solardna/panels"  # + /{panel_id}/telemetry

    # --- Health score thresholds, §17 (configurable) ---
    HEALTH_EXCELLENT_MIN: int = 90
    HEALTH_GOOD_MIN: int = 75
    HEALTH_WARNING_MIN: int = 50

    # --- Sensor offline detection, §40 (configurable) ---
    SENSOR_OFFLINE_MINUTES: int = 5

    # --- ML pipeline ---
    ML_MODELS_DIR: str = "../ml_models"
    PREDICTION_ON_EVERY_READING: bool = True

    # --- Alert thresholds, §39 ---
    TEMP_HIGH_THRESHOLD_C: float = 65.0
    VOLTAGE_MIN_V: float = 5.0
    VOLTAGE_MAX_V: float = 60.0
    CURRENT_MAX_A: float = 15.0
    POWER_DROP_PCT_ALERT: float = 30.0

    # --- SMS alert notifications ---
    SMS_ENABLED: bool = True
    SMS_PROVIDER: str = "simulation"  # simulation | twilio | fast2sms | webhook
    SMS_DEFAULT_RECIPIENT: str = ""
    SMS_NOTIFY_ON_WARNING: bool = True
    SMS_NOTIFY_ON_CRITICAL: bool = True
    SMS_WARNING_COOLDOWN_MINUTES: int = 30
    SMS_CRITICAL_COOLDOWN_MINUTES: int = 10
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""
    FAST2SMS_API_KEY: str = ""
    SMS_WEBHOOK_URL: str = ""
    SMS_WEBHOOK_AUTH_HEADER: str = ""

    # --- First admin bootstrap (used by scripts/seed_db.py only) ---
    FIRST_ADMIN_EMAIL: str = "admin@solardna-x.local"
    FIRST_ADMIN_PASSWORD: str = "ChangeMe123!"
    FIRST_ADMIN_NAME: str = "System Administrator"
    FIRST_ADMIN_PHONE: str = ""


settings = Settings()
