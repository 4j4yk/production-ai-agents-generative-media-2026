"""Read-only checks. Never submits a Job or prints credentials."""
import asyncio
import json
import os
import shutil
import subprocess

import boto3
from botocore.exceptions import BotoCoreError, ClientError

import hw3_env  # noqa: F401


def check_cloud():
    bucket = os.environ.get("BUCKET", "")
    region = os.environ.get("AWS_DEFAULT_REGION", "eu-north1")
    if not bucket:
        print("BUCKET: missing")
        return
    print("Bucket:", bucket, "| region:", region)
    if not shutil.which("nebius"):
        print("Nebius CLI: missing")
    else:
        try:
            result = subprocess.run(
                ["nebius", "--no-browser", "--auth-timeout", "5s", "storage", "bucket",
                 "get-by-name", "--name", bucket, "--format", "json"],
                capture_output=True, text=True, timeout=20,
            )
            if result.returncode:
                print("Nebius CLI: unavailable or unauthorized. Sign in from Terminal.")
            else:
                info = json.loads(result.stdout)
                print("Nebius bucket project:", info["metadata"]["parent_id"])
        except (ValueError, subprocess.TimeoutExpired, KeyError):
            print("Nebius CLI: check timed out or returned unexpected data.")
    try:
        client = boto3.client("s3", region_name=region,
                              endpoint_url=f"https://storage.{region}.nebius.cloud")
        client.list_objects_v2(Bucket=bucket, Prefix="runs/03-batch-media-generation-at-scale/", MaxKeys=1)
        print("S3 HW3 prefix listing: OK")
    except (BotoCoreError, ClientError) as exc:
        code = exc.response.get("Error", {}).get("Code", "unknown") if isinstance(exc, ClientError) else type(exc).__name__
        print("S3 check failed:", code, "— check credentials and HW3 prefix permissions.")
    if not os.getenv("NEBIUS_API_KEY"):
        print("Token Factory: key missing")
    else:
        print("Token Factory key: configured (model access still needs verification)")


if __name__ == "__main__":
    check_cloud()
