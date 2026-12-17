#!/usr/bin/env python3
"""Upstream watcher: opens a GitHub issue when something our tools depend on changes.

Checks, as listed in .github/upstream-watch.json:
  * new releases (or tags) of the Keryx Labs / Suprnova repositories,
  * new commits on repositories without releases (keryx-gateway),
  * new repositories in the Keryx-Labs organisation,
  * the public APIs the Sentinel reads: still reachable, still the fields we parse.

It never changes code. Each finding becomes one issue (label 'upstream-update') with the
release notes, the changed files and which part of our tools uses it, so the fix can be
prepared as a pull request and approved by hand. Already reported findings carry a hidden
marker and are not reported twice.

Runs in GitHub Actions (.github/workflows/upstream-watch.yml). Locally:
  GITHUB_TOKEN=... python tools/upstream_watch.py --dry-run
Standard library only.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "..", ".github", "upstream-watch.json")
NOTES_MAX = 6000      # characters of release notes copied into an issue
FILES_MAX = 60        # changed files listed per issue
UA = "keryx-upstream-watch"


class HttpError(Exception):
    def __init__(self, code, msg):
        super().__init__(f"HTTP {code}: {msg}")
        self.code = code


def http_json(url, token=None, method="GET", body=None):
    headers = {"User-Agent": UA, "Accept": "application/json"}
    if token and url.startswith(API):
        headers["Authorization"] = f"Bearer {token}"
        headers["Accept"] = "application/vnd.github+json"
        headers["X-GitHub-Api-Version"] = "2022-11-28"
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise HttpError(e.code, e.read()[:300].decode("utf-8", "replace")) from None
    return json.loads(raw) if raw else None


# ---------------------------------------------------------------- findings

def marker(key):
    return f"<!-- upstream-watch:{key} -->"


def used_by_block(used_by):
    items = used_by if isinstance(used_by, list) else [used_by]
    return "**Betrifft bei uns:**\n" + "\n".join(f"- {u}" for u in items)


def clip(text, limit):
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit].rstrip() + "\n\n… (gekürzt, vollständig im Link oben)"


def changed_files(gh, repo, base, head):
    """File list between two refs, or None if GitHub can't compare them."""
    if not base:
        return None
    try:
        d = gh(f"{API}/repos/{repo}/compare/{urllib.parse.quote(base, safe='')}...{urllib.parse.quote(head, safe='')}")
    except HttpError:
        return None
    files = [f"`{f['filename']}` ({f.get('status', '')}, +{f.get('additions', 0)}/-{f.get('deletions', 0)})"
             for f in d.get("files") or []]
    more = len(files) - FILES_MAX
    files = files[:FILES_MAX] + ([f"… und {more} weitere"] if more > 0 else [])
    return {"files": files, "commits": d.get("total_commits")}


def files_block(info):
    if not info:
        return ""
    head = f"**Geänderte Dateien** ({info['commits']} Commits):" if info.get("commits") is not None else "**Geänderte Dateien:**"
    return head + "\n" + "\n".join(f"- {f}" for f in info["files"]) if info["files"] else ""


def check_releases(gh, cfg):
    repo, since = cfg["repo"], cfg["since"]
    rels = gh(f"{API}/repos/{repo}/releases?per_page=30") or []
    rels = [r for r in rels if not r.get("draft")]
    if rels:
        new = sorted((r for r in rels if (r.get("published_at") or "") > since), key=lambda r: r["published_at"])
        older = sorted((r for r in rels if (r.get("published_at") or "") <= since), key=lambda r: r["published_at"])
        out = []
        prev = older[-1]["tag_name"] if older else None
        for r in new:
            tag = r["tag_name"]
            assets = ", ".join(f"`{a['name']}`" for a in r.get("assets") or []) or "keine"
            body = "\n\n".join(x for x in [
                f"**{repo}** hat **{tag}** veröffentlicht ({r['published_at'][:10]}): {r.get('html_url', '')}",
                used_by_block(cfg.get("used_by", [])),
                f"**Dateien im Release:** {assets}",
                files_block(changed_files(gh, repo, prev, tag)),
                "**Release-Notes:**\n\n" + (clip(r.get("body"), NOTES_MAX) or "_(keine)_"),
            ] if x)
            out.append({"key": f"release:{repo}@{tag}",
                        "title": f"Upstream: {repo} {tag}" + (" (Vorabversion)" if r.get("prerelease") else ""),
                        "body": body})
            prev = tag
        return out
    # no releases at all: fall back to tags, dated by their commit
    tags = gh(f"{API}/repos/{repo}/tags?per_page=15") or []
    out = []
    for t in tags:
        c = gh(t["commit"]["url"])
        date = (c.get("commit", {}).get("committer") or {}).get("date") or ""
        if date > since:
            out.append({"key": f"release:{repo}@{t['name']}",
                        "title": f"Upstream: {repo} {t['name']} (Tag)",
                        "body": f"**{repo}** hat den Tag **{t['name']}** ({date[:10]}): "
                                f"https://github.com/{repo}/tree/{urllib.parse.quote(t['name'])}\n\n"
                                + used_by_block(cfg.get("used_by", []))})
    return out


def check_commits(gh, cfg):
    repo, since = cfg["repo"], cfg["since"]
    commits = gh(f"{API}/repos/{repo}/commits?per_page=50&since={urllib.parse.quote(since)}") or []
    if not commits:
        return []
    newest, oldest = commits[0]["sha"], commits[-1]["sha"]
    lines = [f"- [`{c['sha'][:7]}`]({c.get('html_url', '')}) {c['commit']['message'].splitlines()[0][:120]} "
             f"({(c['commit'].get('committer') or {}).get('date', '')[:10]})" for c in commits]
    parent = None
    try:
        first = gh(f"{API}/repos/{repo}/commits/{oldest}")
        parent = (first.get("parents") or [{}])[0].get("sha")
    except HttpError:
        pass
    body = "\n\n".join(x for x in [
        f"**{repo}** hat {len(commits)} neue Commits seit {since[:10]} (Repo ohne Releases): https://github.com/{repo}/commits",
        used_by_block(cfg.get("used_by", [])),
        "**Commits:**\n" + "\n".join(lines),
        files_block(changed_files(gh, repo, parent, newest)),
    ] if x)
    return [{"key": f"commits:{repo}@{newest}", "group": f"commits:{repo}", "title": f"Upstream: {repo} neue Commits bis {newest[:7]}", "body": body}]


def check_org(gh, cfg):
    org, since = cfg["org"], cfg["since"]
    repos = gh(f"{API}/orgs/{org}/repos?per_page=100&sort=created&direction=desc") or []
    out = []
    for r in repos:
        if (r.get("created_at") or "") > since:
            out.append({"key": f"newrepo:{r['full_name']}",
                        "title": f"Upstream: neues Repo {r['full_name']}",
                        "body": f"Bei **{org}** gibt es ein neues Repository: {r.get('html_url')}\n\n"
                                f"> {r.get('description') or '(ohne Beschreibung)'}\n\n"
                                "Prüfen, ob es für den Sentinel oder das Mining OS wichtig ist."})
    return out


# ---------------------------------------------------------------- API shape checks

def has_path(d, path):
    """'a.b', 'list[].x' (every entry, at least one), '[].x' (top-level list)."""
    parts = [p for p in re.split(r"\.", path) if p]
    cur = [d]
    for p in parts:
        is_list = p.endswith("[]")
        name = p[:-2] if is_list else p
        nxt = []
        for v in cur:
            if name:
                if not isinstance(v, dict) or name not in v:
                    return False
                v = v[name]
            if is_list:
                if not isinstance(v, list) or not v:
                    return False
                nxt.extend(v)
            else:
                nxt.append(v)
        cur = nxt
    return True


def check_api(get_any, cfg, address):
    """Finding dict if the API changed in a way that breaks us, else None. Network hiccups are not findings."""
    url = cfg["url"]
    if cfg.get("needs_address"):
        if not address:
            return None
        url = url.replace("{address}", urllib.parse.quote(address, safe=""))
    try:
        d = get_any(url)
    except HttpError as e:
        if e.code in (404, 410):
            problem = f"Der Endpunkt antwortet mit HTTP {e.code} (nicht mehr vorhanden?)."
        else:
            return None          # 5xx, rate limits, …: temporary
    except (urllib.error.URLError, TimeoutError, OSError):
        return None
    except ValueError:
        problem = "Die Antwort ist kein JSON mehr."
    else:
        missing = [f for f in cfg.get("fields", []) if not has_path(d, f)]
        any_of = cfg.get("any_of", [])
        if any_of and not any(has_path(d, f) for f in any_of):
            missing.append("eins von: " + ", ".join(any_of))
        if not missing:
            return None
        sample = json.dumps(d, ensure_ascii=False)[:800]
        problem = ("Diese Felder fehlen jetzt in der Antwort: " + "; ".join(f"`{m}`" for m in missing)
                   + f"\n\nAntwort (Anfang):\n```json\n{sample}\n```")
    shown = cfg["url"]   # never put the address into the issue
    return {"key": f"api:{cfg['name']}",
            "title": f"Upstream: API geändert – {cfg['name']}",
            "body": f"**{cfg['name']}** ({shown})\n\n{problem}\n\n" + used_by_block(cfg.get("used_by", [])),
            "api": True}


# ---------------------------------------------------------------- issues

def existing_markers(gh, repo, label):
    """{marker key: issue state} for all issues carrying the label."""
    seen, page = {}, 1
    while True:
        batch = gh(f"{API}/repos/{repo}/issues?labels={urllib.parse.quote(label)}&state=all&per_page=100&page={page}") or []
        for i in batch:
            for k in re.findall(r"<!-- upstream-watch:(.+?) -->", i.get("body") or ""):
                if seen.get(k) != "open":
                    seen[k] = i["state"]
        if len(batch) < 100:
            return seen
        page += 1


def ensure_label(repo, label, token):
    try:
        http_json(f"{API}/repos/{repo}/labels/{urllib.parse.quote(label)}", token)
    except HttpError as e:
        if e.code != 404:
            raise
        http_json(f"{API}/repos/{repo}/labels", token, "POST",
                  {"name": label, "color": "f5a623", "description": "Neue Version oder Änderung bei Keryx Labs / Suprnova"})


FOOTER = ("\n\n---\n**So geht es weiter:** Schick den Link zu diesem Issue an Claude im Projekt. Claude prüft, "
          "ob Sentinel oder Mining OS angepasst werden müssen, und bereitet einen Pull Request vor, den du nur noch "
          "freigibst. Danach `since` in `.github/upstream-watch.json` nachziehen (macht Claude im selben PR).\n\n"
          "_Automatisch erstellt vom Upstream-Wächter (`.github/workflows/upstream-watch.yml`)._")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="print findings, create no issues")
    ap.add_argument("--config", default=CONFIG)
    args = ap.parse_args()

    token = os.environ.get("GITHUB_TOKEN", "")
    target = os.environ.get("GITHUB_REPOSITORY", "neuralmarscore/keryx-node-sentinel")
    address = os.environ.get("WATCH_ADDRESS", "").strip()
    with open(args.config, encoding="utf-8") as f:
        conf = json.load(f)
    label = conf.get("label", "upstream-update")

    def gh(url):
        return http_json(url, token)

    findings, errors = [], []
    for cfg in conf.get("repos", []):
        try:
            findings += check_commits(gh, cfg) if cfg.get("watch") == "commits" else check_releases(gh, cfg)
        except Exception as e:                    # one broken source must not hide the others
            errors.append(f"{cfg['repo']}: {e}")
    for cfg in conf.get("orgs", []):
        try:
            findings += check_org(gh, cfg)
        except Exception as e:
            errors.append(f"{cfg['org']}: {e}")
    for cfg in conf.get("apis", []):
        try:
            f = check_api(lambda u: http_json(u), cfg, address)
            if f:
                findings.append(f)
        except Exception as e:
            errors.append(f"{cfg['name']}: {e}")

    seen = {} if args.dry_run else existing_markers(gh, target, label)
    if findings and not args.dry_run:
        ensure_label(target, label, token)
    created = 0
    for f in findings:
        state = seen.get(f["key"])
        # releases/commits/new repos: once ever. API breakages: again if the earlier issue was closed but it broke again.
        if state == "open" or (state and not f.get("api")):
            continue
        if f.get("group") and seen.get(f["group"]) == "open":
            continue        # an open issue for this repo's commits already exists; it is handled as one batch
        body = f["body"] + FOOTER + "\n" + marker(f["key"]) + ("\n" + marker(f["group"]) if f.get("group") else "")
        if args.dry_run:
            print(f"\n===== {f['title']}\n{body}")
            continue
        issue = http_json(f"{API}/repos/{target}/issues", token, "POST",
                          {"title": f["title"][:250], "body": body[:65000], "labels": [label]})
        print(f"opened #{issue['number']}: {f['title']}")
        created += 1

    print(f"{len(findings)} finding(s), {created} new issue(s)")
    for e in errors:
        print(f"::warning::{e}")
    if not address:
        print("Note: WATCH_ADDRESS is not set, the address-based APIs (balance, holder reward, service) were skipped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
