from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://tracker_user:tracker_password@localhost:5432/package_tracker"
    cors_origins: list[str] = ["http://localhost:5173"]
    # Auto-simulation: seconds between steps, and whether it starts running with the server.
    simulation_interval_seconds: float = 1.0
    simulation_autostart: bool = False
    # Road geometry. The public demo server is fine for learning, not for production traffic.
    # Set to "" to skip it and use straight lines (tests do this).
    osrm_base_url: str = "https://router.project-osrm.org"
    # Dashboard sign-in. Set session_cookie_secure=true when served over HTTPS.
    session_days: int = 7
    session_cookie_secure: bool = False
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
