"""One-time Dropbox OAuth: mint the refresh token for .env.

Before running: create an app at dropbox.com/developers/apps
(Scoped access, App folder or Full Dropbox), put DROPBOX_APP_KEY and
DROPBOX_APP_SECRET in .env, and run this script. Open the URL it
prints, approve, paste the code back. The refresh token it prints
goes into .env as DROPBOX_REFRESH_TOKEN — it does not expire, unlike
the ~4-hour access tokens the App Console hands out.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

import config  # noqa: F401  (loads .env)


def main():
    try:
        import dropbox
    except ImportError:
        print("Dropbox SDK missing — pip install dropbox")
        return 1
    key = os.environ.get("DROPBOX_APP_KEY", "")
    secret = os.environ.get("DROPBOX_APP_SECRET", "")
    if not key or not secret:
        print("Set DROPBOX_APP_KEY and DROPBOX_APP_SECRET in .env first.")
        return 1
    flow = dropbox.DropboxOAuth2FlowNoRedirect(
        key, secret, token_access_type="offline")
    print("1. Open this URL and approve access:\n")
    print("   " + flow.start() + "\n")
    code = input("2. Paste the authorization code here: ").strip()
    result = flow.finish(code)
    print("\nAdd this line to .env:\n")
    print(f"DROPBOX_REFRESH_TOKEN={result.refresh_token}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
