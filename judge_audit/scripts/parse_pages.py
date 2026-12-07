#!/usr/bin/env python3
"""Parse ACL Anthology landing pages: title, venue, abstract, github URLs."""
import html
import json
import os
import re

BASE = "/Users/saifmacbook5/Desktop/cv/AI safety research/judge_audit"
PAGES = f"{BASE}/papers/pages"

GITHUB_RE = re.compile(r'https?://github\.com/[A-Za-z0-9_.\-/]+')
BOILER = ("github.com/acl-org/acl-anthology",)


def strip_tags(s):
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


def parse_page(pid):
    path = f"{PAGES}/{pid}.html"
    if not os.path.exists(path):
        return {"anthology_id": pid, "fetch_ok": False}
    raw = open(path, encoding="utf-8", errors="replace").read()
    if len(raw) < 20000:
        return {"anthology_id": pid, "fetch_ok": False}
    out = {"anthology_id": pid, "fetch_ok": True}
    m = re.search(r'<meta name="citation_title" content="([^"]*)"', raw)
    out["title"] = m.group(1) if m else None
    # venue: <dt>Venue:</dt><dd>...
    m = re.search(r"<dt>\s*Venue:?\s*</dt>\s*<dd>(.*?)</dd>", raw, re.S)
    out["venue_dd"] = strip_tags(m.group(1)) if m else None
    m = re.search(r"<dt>\s*Volume:?\s*</dt>\s*<dd>(.*?)</dd>", raw, re.S)
    out["volume_dd"] = strip_tags(m.group(1)) if m else None
    # abstract
    m = re.search(r'<div class="card-body acl-abstract">(.*?)</div>', raw, re.S)
    if m:
        ab = m.group(1)
        ab = re.sub(r"<span>\s*Abstract\s*</span>", " ", ab)
        out["abstract"] = strip_tags(re.sub(r"<[^>]+>", " ", ab))
    else:
        out["abstract"] = None
    # github urls
    urls = []
    for u in GITHUB_RE.findall(raw):
        u = u.rstrip(".,;)")
        if any(b in u for b in BOILER):
            continue
        # require owner/repo shape
        if len(u.split("github.com/")[1].split("/")) >= 2:
            if u not in urls:
                urls.append(u)
    out["github_urls"] = urls
    out["url_in_abstract"] = any(
        u.replace("https://", "") in (out.get("abstract") or "") for u in urls
    )
    return out


def main():
    ids = [l.strip() for l in open(f"{BASE}/papers/ids.txt") if l.strip()]
    recs = [parse_page(i) for i in ids]
    with open(f"{BASE}/papers/pages_parsed.json", "w") as fh:
        json.dump(recs, fh, indent=1)
    ok = [r for r in recs if r.get("fetch_ok")]
    print(f"parsed ok: {len(ok)}/{len(ids)}")
    withcode = [r for r in ok if r.get("github_urls")]
    print(f"with github url on page: {len(withcode)}")
    for r in withcode:
        print(f"  {r['anthology_id']}\t{r['github_urls']}")
    # abstract presence
    noab = [r for r in ok if not r.get("abstract")]
    print(f"no abstract on page: {len(noab)}: {[r['anthology_id'] for r in noab]}")


if __name__ == "__main__":
    main()
