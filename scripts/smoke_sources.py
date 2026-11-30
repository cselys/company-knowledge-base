"""Smoke test for the source adapters — no network, no tokens.

Fakes stand in for the Drive service, the Notion HTTP session and the
Dropbox client, returning REAL corpus files so the mirrored output can
run through the real extractor + chunker and reconcile end to end.

Run from the demo root:  python scripts/smoke_sources.py
Exits non-zero on any failed expectation.
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

os.environ.setdefault("GDRIVE_FOLDER_ID", "fake-folder")
os.environ.setdefault("NOTION_API_KEY", "fake-token")

from sources import dropbox as dropbox_mod
from sources import gdrive as gdrive_mod
from sources import notion as notion_mod
from sources.common import write_mirror
import chunk as chunk_mod
import extract as extract_mod

CORPUS = ROOT / "fixtures" / "corpus"


class _Req:
    def __init__(self, payload):
        self._payload = payload

    def execute(self):
        return self._payload


class FakeDriveFiles:
    def list(self, **kw):
        return _Req({"files": [
            {"id": "d1", "name": "IT Security Policy", "mimeType": "application/vnd.google-apps.document"},
            {"id": "d2", "name": "Pricing 2026", "mimeType": "application/vnd.google-apps.spreadsheet"},
            {"id": "d3", "name": "relay-quick-reference.pdf", "mimeType": "application/pdf"},
            {"id": "d4", "name": "Archive", "mimeType": "application/vnd.google-apps.folder"},
            {"id": "d5", "name": "logo.png", "mimeType": "image/png"},
        ]})

    def export_media(self, fileId, mimeType):
        src = {"d1": "it-security-policy.docx", "d2": "pricing-2026.xlsx"}[fileId]
        return _Req((CORPUS / src).read_bytes())

    def get_media(self, fileId):
        return _Req((CORPUS / "relay-quick-reference.pdf").read_bytes())


class FakeDrive:
    def files(self):
        return FakeDriveFiles()


class FakeResp:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        pass


class FakeNotionSession:
    def post(self, url, json=None, headers=None):
        return FakeResp({"results": [
            {"object": "page", "id": "page-1", "url": "https://notion.so/page-1",
             "properties": {"Name": {"type": "title",
                                     "title": [{"plain_text": "Office Locations"}]}}},
            {"object": "database", "id": "db-123456"},
        ]})

    def get(self, url, params=None, headers=None):
        return FakeResp({"results": [
            {"type": "heading_2", "heading_2": {"rich_text": [{"plain_text": "Headquarters"}]}},
            {"type": "paragraph", "paragraph": {"rich_text": [{"plain_text": "The HQ office is in Austin, Texas."}]}},
            {"type": "bulleted_list_item", "bulleted_list_item": {"rich_text": [{"plain_text": "Parking is free."}]}},
        ]})


class FileMetadata:
    def __init__(self, name, path_lower):
        self.name, self.path_lower = name, path_lower


class FolderMetadata:
    def __init__(self, name, path_lower):
        self.name, self.path_lower = name, path_lower


class FakeDropbox:
    def files_list_folder(self, path, recursive=False):
        class Listing:
            entries = [FileMetadata("onboarding-checklist.txt", "/kb demo/onboarding-checklist.txt"),
                       FileMetadata("team-photo.png", "/kb demo/team-photo.png"),
                       FolderMetadata("Old", "/kb demo/old")]
        return Listing()

    def files_download(self, path_lower):
        class Resp:
            content = (CORPUS / "onboarding-checklist.txt").read_bytes()
        return None, Resp()


def main():
    failures = []

    def check(label, cond):
        print(("PASS " if cond else "FAIL ") + label)
        if not cond:
            failures.append(label)

    drive = gdrive_mod.fetch(service=FakeDrive())
    notion = notion_mod.fetch(session=FakeNotionSession())
    dropbox = dropbox_mod.fetch(client=FakeDropbox())

    check("drive pulled 3 (doc export, sheet export, pdf)", len(drive["files"]) == 3)
    check("drive names carry export suffixes",
          {f["name"] for f in drive["files"]} ==
          {"IT Security Policy.docx", "Pricing 2026.xlsx", "relay-quick-reference.pdf"})
    check("drive skipped folder + png", len(drive["skipped"]) == 2 and not drive["errors"])
    check("notion pulled 1 page as .md",
          len(notion["files"]) == 1 and notion["files"][0]["name"] == "Office Locations.md")
    check("notion page rendered with heading + text",
          b"Headquarters" in notion["files"][0]["data"]
          and b"Austin" in notion["files"][0]["data"])
    check("notion database skipped with reason",
          len(notion["skipped"]) == 1 and not notion["errors"])
    check("dropbox pulled 1, skipped png + folder",
          len(dropbox["files"]) == 1 and len(dropbox["skipped"]) == 2
          and not dropbox["errors"])

    with tempfile.TemporaryDirectory() as tmp:
        manifest = write_mirror([drive, notion, dropbox], tmp)
        check("mirror holds all 5 pulled files", len(manifest) == 5)
        total_chunks = 0
        for row in manifest:
            text = extract_mod.extract_text(Path(tmp) / row["saved_as"])
            chunks = chunk_mod.chunk_text(row["saved_as"], text)
            if not chunks:
                failures.append(f"0 chunks from {row['saved_as']}")
            total_chunks += len(chunks)
        check(f"every mirrored file extracts and chunks (total {total_chunks})",
              total_chunks >= 5 and not failures)

    print("SMOKE " + ("FAILED" if failures else "PASSED"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
