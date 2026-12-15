"""Settings, read from the environment (and a .env file in the project root, if present)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DXNET_ORIGINS = ("https://maimaidx-eng.com", "https://maimaidx.jp")


def _read_dotenv(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


@dataclass
class Settings:
    client_id: str = ""
    api_key: str = ""
    public_url: str = "http://localhost:8000"  # where this backend is reachable by browsers
    frontend_url: str = "/"  # where to send players after login
    db_path: Path = ROOT / "data" / "app.db"
    token_enc_key: str = ""  # Fernet key for maishift tokens at rest
    maishift_url: str = "https://maimai.shiftpsh.com"
    chart_regions: tuple[str, ...] = ("intl", "jp")
    background_jobs: bool = True
    session_days: int = 30
    extra: dict = field(default_factory=dict)

    @property
    def redirect_uri(self) -> str:
        return self.public_url.rstrip("/") + "/auth/callback"

    @property
    def secure_cookies(self) -> bool:
        return self.public_url.startswith("https://")

    @classmethod
    def from_env(cls) -> "Settings":
        env = {**_read_dotenv(ROOT / ".env"), **os.environ}
        s = cls(
            client_id=env.get("CLIENT_ID", ""),
            api_key=env.get("MAISHIFT_API_KEY", ""),
            public_url=env.get("PUBLIC_URL", cls.public_url),
            frontend_url=env.get("FRONTEND_URL", cls.frontend_url),
            token_enc_key=env.get("TOKEN_ENC_KEY", ""),
            background_jobs=env.get("BACKGROUND_JOBS", "1") != "0",
        )
        if env.get("DB_PATH"):
            s.db_path = Path(env["DB_PATH"])
        return s
