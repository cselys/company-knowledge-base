"""Google Drive adapter.

Auth: a service account JSON key (GOOGLE_CREDENTIALS_JSON). Share the
Drive folder with the service account's email as Viewer — no OAuth
consent dance, nothing interactive at runtime, which is what a demo
(and later a client's nightly sync) wants.

Pulls ONE folder level (GDRIVE_FOLDER_ID). Google-native files are
exported into extractor formats: Docs -> .docx, Sheets -> .xlsx,
Slides -> .pdf. Uploaded files download as-is. Subfolders and
unsupported types are reported as skipped, never silently dropped.

Note: media downloads use request.execute(), which loads a file into
memory — right-sized for document corpora, not for video archives.
"""
import os
from pathlib import Path

from .common import SUPPORTED_SUFFIXES

EXPORT_MAP = {
    "application/vnd.google-apps.document": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".docx"),
    "application/vnd.google-apps.spreadsheet": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsx"),
    "application/vnd.google-apps.presentation": ("application/pdf", ".pdf"),
}
FOLDER_MIME = "application/vnd.google-apps.folder"


def _build_service():
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError(
            "Google client libraries missing — pip install google-api-python-client google-auth"
        ) from exc
    key_path = os.environ.get("GOOGLE_CREDENTIALS_JSON", "")
    if not key_path or not Path(key_path).exists():
        raise RuntimeError("GOOGLE_CREDENTIALS_JSON is not set or the file does not exist")
    creds = service_account.Credentials.from_service_account_file(
        key_path, scopes=["https://www.googleapis.com/auth/drive.readonly"])
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def fetch(service=None):
    result = {"source": "gdrive", "files": [], "skipped": [], "errors": []}
    folder_id = os.environ.get("GDRIVE_FOLDER_ID", "")
    if not folder_id:
        result["errors"].append({"name": "(config)", "error": "GDRIVE_FOLDER_ID is not set"})
        return result
    if service is None:
        service = _build_service()
    listing = service.files().list(
        q=f"'{folder_id}' in parents and trashed = false",
        fields="files(id,name,mimeType,modifiedTime)",
        pageSize=100).execute()
    for entry in listing.get("files", []):
        name, mime, fid = entry["name"], entry["mimeType"], entry["id"]
        try:
            if mime == FOLDER_MIME:
                result["skipped"].append({"name": name, "reason": "subfolder (adapter pulls one level)"})
                continue
            if mime in EXPORT_MAP:
                export_mime, suffix = EXPORT_MAP[mime]
                data = service.files().export_media(fileId=fid, mimeType=export_mime).execute()
                out_name = name if name.lower().endswith(suffix) else name + suffix
            elif Path(name).suffix.lower() in SUPPORTED_SUFFIXES:
                data = service.files().get_media(fileId=fid).execute()
                out_name = name
            else:
                result["skipped"].append({"name": name, "reason": f"unsupported type {mime}"})
                continue
            result["files"].append({"name": out_name, "data": data,
                                    "origin": f"drive:{fid} {name}"})
        except Exception as exc:  # reported, not swallowed
            result["errors"].append({"name": name, "error": str(exc)})
    return result
