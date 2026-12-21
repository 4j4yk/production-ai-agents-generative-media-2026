"""Load local configuration without copying secrets into the homework folder."""
import os
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
MODULE2_ENV = ROOT.parent / "module-02-media-agent" / ".env"
# Shell values take priority, followed by HW3 and then existing HW2 settings.
for env_file in (ROOT / ".env", MODULE2_ENV):
    for key, value in dotenv_values(env_file).items():
        if value and key in {
            "BUCKET", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY",
            "AWS_DEFAULT_REGION", "AWS_SESSION_TOKEN", "NEBIUS_API_KEY", "S3_ENDPOINT_URL",
            "NEBIUS_SUBNET_ID",
        }:
            os.environ.setdefault(key, value)
