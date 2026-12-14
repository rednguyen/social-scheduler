#!/usr/bin/env python3
"""Schedule a batch of WoopSocial posts from a manifest JSON.

Runs inside GitHub Actions. The API key comes only from the
WOOPSOCIAL_API_KEY environment variable (a GitHub Secret) and is
never printed. Modes:
  check    - read-only: list projects + social accounts
  validate - upload media, validate every post, create nothing
  schedule - upload media, validate every post, then create all posts

Manifest format: see batch.example.json. Media paths are relative
to the manifest file. scheduledFor is ISO 8601 UTC.
"""
import argparse
import json
import mimetypes
import os
import sys
import urllib.request
import uuid
from pathlib import Path

BASE = "https://api.woopsocial.com/v1"
TIKTOK_DEFAULTS = {
    "postType": "VIDEO",
    "postMode": "DIRECT_POST",
    "privacyLevel": "PUBLIC_TO_EVERYONE",
    "allowComment": True,
    "allowDuet": False,
    "allowStitch": False,
    "isYourBrand": False,
    "isBrandedContent": False,
    "autoAddMusic": True,  # TikTok picks commercial-library track (Suzy 2026-12-14); upload videos silent
}


def api(method, path, key, body=None, raw=None, content_type=None):
    req = urllib.request.Request(BASE + path, method=method)
    req.add_header("Authorization", f"Bearer {key}")
    data = raw
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    elif content_type:
        req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, data=data, timeout=120) as resp:
            text = resp.read().decode()
            return resp.status, json.loads(text) if text else {}
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")
        raise SystemExit(f"{method} {path} -> HTTP {e.code}: {text[:500]}")


def upload_media(path, project_id, key):
    boundary = uuid.uuid4().hex
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode()
    raw = head + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    _, resp = api("POST", f"/media?projectId={project_id}", key,
                  raw=raw, content_type=f"multipart/form-data; boundary={boundary}")
    return resp["mediaId"]


def build_payload(post, media_ids):
    account = dict(post["account"])
    if account.get("platform") == "TIKTOK":
        for k, v in TIKTOK_DEFAULTS.items():
            account.setdefault(k, v)
    if account.get("platform") == "INSTAGRAM":
        account.setdefault("postType", "POST")
    return {
        "content": [{
            "text": post["text"],
            "media": [{"type": "MEDIA_LIBRARY", "mediaId": m} for m in media_ids],
        }],
        "schedule": {"type": "SCHEDULE_FOR_LATER", "scheduledFor": post["scheduledFor"]},
        "socialAccounts": [account],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["check", "validate", "schedule"], required=True)
    ap.add_argument("--manifest", default="batch.json")
    ap.add_argument("--dry-run", action="store_true",
                    help="print payloads with placeholder media IDs, no network")
    args = ap.parse_args()

    key = os.environ.get("WOOPSOCIAL_API_KEY", "")
    if not key and not args.dry_run:
        raise SystemExit("WOOPSOCIAL_API_KEY secret is not set")

    if args.mode == "check":
        _, projects = api("GET", "/projects", key)
        _, accounts = api("GET", "/social-accounts", key)
        print(json.dumps({"projects": projects, "socialAccounts": accounts}, indent=2))
        return

    manifest_path = Path(args.manifest)
    manifest = json.loads(manifest_path.read_text())
    project_id = manifest["projectId"]
    posts = manifest["posts"]
    print(f"Batch {manifest.get('batchId', '?')}: {len(posts)} posts, mode={args.mode}")

    payloads = []
    for post in posts:
        files = list(post.get("mediaFiles", []))
        for url in post.get("mediaUrls", []):
            name = url.rsplit("/",1)[-1].split("?")[0] or "media.bin"
            dest = manifest_path.parent / "media" / name
            dest.parent.mkdir(exist_ok=True)
            if not args.dry_run:
                urllib.request.urlretrieve(url, dest)
            files.append(f"media/{name}")
        if args.dry_run:
            media_ids = [f"<media:{f}>" for f in files]
        else:
            media_ids = [
                upload_media(manifest_path.parent / f, project_id, key)
                for f in files
            ]
        payloads.append(build_payload(post, media_ids))

    if args.dry_run:
        print(json.dumps(payloads, indent=2))
        return

    # Validate everything before creating anything.
    for i, payload in enumerate(payloads):
        status, resp = api("POST", "/posts/validate", key, body=payload)
        print(f"validate[{i}] HTTP {status}: {json.dumps(resp)[:300]}")
        if resp.get("valid") is False:
            raise SystemExit(f"Post {i} failed validation, nothing created")

    if args.mode == "validate":
        print("All posts valid. Nothing created.")
        return

    results = []
    for i, payload in enumerate(payloads):
        _, resp = api("POST", "/posts", key, body=payload)
        results.append({"index": i, "postId": resp.get("id"),
                        "socialAccountPosts": resp.get("socialAccountPosts")})
        print(f"scheduled[{i}] postId={resp.get('id')}")
    Path("woopsocial-results.json").write_text(json.dumps(results, indent=2))
    print("Done. Results in woopsocial-results.json")
    print("Do NOT re-run schedule mode for this batch without checking "
          "WoopSocial first - a re-run would create duplicates.")


if __name__ == "__main__":
    main()
