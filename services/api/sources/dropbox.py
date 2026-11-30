"""Dropbox adapter.

Auth: OAuth refresh token (DROPBOX_REFRESH_TOKEN + DROPBOX_APP_KEY +
DROPBOX_APP_SECRET). Run scripts/dropbox_auth.py once to mint the
refresh token — access tokens alone expire in ~4 hours, the refresh
token is what makes an unattended sync possible.

Pulls ONE folder level (DROPBOX_FOLDER, e.g. "/KB Demo"). Files whose
suffix the extractor cannot read are reported as skipped.
"""
import os
from pathlib import Path

from .common import SUPPORTED_SUFFIXES


def _build_client():
    try:
        import dropbox
    except ImportError as exc:
        raise RuntimeError("Dropbox SDK missing — pip install dropbox") from exc
    missing = [k for k in ("DROPBOX_REFRESH_TOKEN", "DROPBOX_APP_KEY", "DROPBOX_APP_SECRET")
               if not os.environ.get(k)]
    if missing:
        raise RuntimeError(f"missing env: {', '.join(missing)} "
                           "(run scripts/dropbox_auth.py first)")
    return dropbox.Dropbox(oauth2_refresh_token=os.environ["DROPBOX_REFRESH_TOKEN"],
                           app_key=os.environ["DROPBOX_APP_KEY"],
                           app_secret=os.environ["DROPBOX_APP_SECRET"])


def fetch(client=None):
    result = {"source": "dropbox", "files": [], "skipped": [], "errors": []}
    folder = os.environ.get("DROPBOX_FOLDER", "/KB Demo")
    if client is None:
        client = _build_client()
    listing = client.files_list_folder(folder, recursive=False)
    for entry in listing.entries:
        kind = type(entry).__name__
        name = entry.name
        if kind == "FolderMetadata":
            result["skipped"].append({"name": name, "reason": "subfolder (adapter pulls one level)"})
            continue
        if Path(name).suffix.lower() not in SUPPORTED_SUFFIXES:
            result["skipped"].append({"name": name,
                                       "reason": f"unsupported suffix {Path(name).suffix}"})
            continue
        try:
            _, response = client.files_download(entry.path_lower)
            result["files"].append({"name": name, "data": response.content,
                                    "origin": f"dropbox:{entry.path_lower}"})
        except Exception as exc:  # reported, not swallowed
            result["errors"].append({"name": name, "error": str(exc)})
    return result
