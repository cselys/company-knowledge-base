"""Notion adapter.

Auth: an internal-integration token (NOTION_API_KEY). Create it at
notion.so/my-integrations, then share the pages you want pulled with
that integration (page menu -> Connect to). The API only ever sees
pages shared with the integration — that share list IS the scope.

Every shared page is rendered to a .md file (headings, lists, to-dos,
quotes, code). Databases are reported as skipped in this version —
pages carry the documents in most workspaces; database rows are a
later add, and the skip is stated, not silent.
"""
import os

import requests

from .common import sanitize_filename

API = "https://api.notion.com/v1"
VERSION = "2022-06-28"


def _headers():
    return {"Authorization": f"Bearer {os.environ.get('NOTION_API_KEY', '')}",
            "Notion-Version": VERSION, "Content-Type": "application/json"}


def _rich_text(rich):
    return "".join(part.get("plain_text", "") for part in rich or [])


def _page_title(page):
    for prop in (page.get("properties") or {}).values():
        if prop.get("type") == "title":
            title = _rich_text(prop.get("title"))
            if title:
                return title
    return f"untitled-{page.get('id', '')[:8]}"


def _render_blocks(blocks):
    lines = []
    for block in blocks:
        btype = block.get("type", "")
        text = _rich_text((block.get(btype) or {}).get("rich_text"))
        if btype == "heading_1":
            lines.append(f"# {text}")
        elif btype == "heading_2":
            lines.append(f"## {text}")
        elif btype == "heading_3":
            lines.append(f"### {text}")
        elif btype == "bulleted_list_item":
            lines.append(f"- {text}")
        elif btype == "numbered_list_item":
            lines.append(f"1. {text}")
        elif btype == "to_do":
            mark = "x" if (block.get(btype) or {}).get("checked") else " "
            lines.append(f"- [{mark}] {text}")
        elif btype == "quote":
            lines.append(f"> {text}")
        elif btype == "code":
            lang = (block.get(btype) or {}).get("language", "")
            lines.append(f"```{lang}\n{text}\n```")
        elif btype == "divider":
            lines.append("---")
        elif text:
            lines.append(text)
    return "\n\n".join(line for line in lines if line.strip())


def fetch(session=None):
    result = {"source": "notion", "files": [], "skipped": [], "errors": []}
    if not os.environ.get("NOTION_API_KEY"):
        result["errors"].append({"name": "(config)", "error": "NOTION_API_KEY is not set"})
        return result
    session = session or requests.Session()
    headers = _headers()
    resp = session.post(f"{API}/search",
                        json={"filter": {"property": "object", "value": "page"},
                              "page_size": 100},
                        headers=headers)
    resp.raise_for_status()
    for item in resp.json().get("results", []):
        obj = item.get("object")
        if obj == "database":
            result["skipped"].append({"name": item.get("id", "")[:8],
                                       "reason": "database (v1 pulls pages)"})
            continue
        if obj != "page":
            continue
        title = _page_title(item)
        try:
            blocks_resp = session.get(f"{API}/blocks/{item['id']}/children",
                                      params={"page_size": 100}, headers=headers)
            blocks_resp.raise_for_status()
            body = _render_blocks(blocks_resp.json().get("results", []))
            text = f"# {title}\n\n{body}\n"
            result["files"].append({
                "name": sanitize_filename(title) + ".md",
                "data": text.encode("utf-8"),
                "origin": item.get("url") or f"notion:{item['id']}"})
        except Exception as exc:  # reported, not swallowed
            result["errors"].append({"name": title, "error": str(exc)})
    return result
