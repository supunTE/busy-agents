#!/usr/bin/env python3
"""Build the Daily Work Brief page and rebuild the archive index.

Standard library only (Python 3.9+).

  python3 build_brief.py --state
  python3 build_brief.py --brief-json <file> --art-json <file> [--out DIR] [--no-state]

Settings (environment variables):
  WORK_BRIEF_HOME      archive folder (default ~/busy-agents/work-brief);
                       --out DIR wins over it
  WORK_BRIEF_TIMEZONE  IANA timezone for the date on the page, e.g. Europe/Warsaw
                       (default: this computer's local time)
"""

import argparse
import html
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timedelta
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
try:
    from theme_kit import themify
except Exception:  # a missing theme kit must never break the daily build
    def themify(page_html):
        return page_html
TEMPLATE_PATH = os.path.join(os.path.dirname(SCRIPT_DIR), "templates",
                             "daily_brief_template.html")
DEFAULT_ROOT = "~/busy-agents/work-brief"

MONTHS = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]

ALLOWED_IMAGE_HOSTS = {
    "upload.wikimedia.org",
    "images.metmuseum.org",
    "collectionapi.metmuseum.org",
}

# Sources with an icon come first in this order; any other source id the brief
# names (lower-case letters, digits and dashes) is shown after them by name.
SRC_ORDER = ["github", "linear", "slack"]
SRC_LABEL = {
    "github": "GitHub", "linear": "Linear", "slack": "Slack",
    "gitlab": "GitLab", "bitbucket": "Bitbucket", "jira": "Jira",
    "asana": "Asana", "trello": "Trello", "notion": "Notion",
    "clickup": "ClickUp", "teams": "Teams", "discord": "Discord",
    "gmail": "Gmail", "outlook": "Outlook", "calendar": "Calendar",
}
SRC_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,23}$")

ICONS = {
    "github": '<svg class="ico" viewBox="0 0 16 16" aria-label="GitHub"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38v-1.33c-2.23.48-2.7-1.07-2.7-1.07-.36-.92-.89-1.17-.89-1.17-.73-.5.06-.49.06-.49.8.06 1.23.83 1.23.83.72 1.23 1.88.87 2.34.67.07-.52.28-.87.51-1.07-1.78-.2-3.65-.89-3.65-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82a7.6 7.6 0 0 1 4 0c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48v2.2c0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>',
    "linear": '<svg class="ico" viewBox="0 0 100 100" aria-label="Linear"><path fill="currentColor" d="M1.2 61.5a49 49 0 0 0 37.3 37.3L1.2 61.5zM0 46.9l53.1 53.1a49 49 0 0 0 9.2-1.6L1.6 37.7A49 49 0 0 0 0 46.9zm3.9-17.4 66.6 66.6a49 49 0 0 0 7-4L7.9 22.5a49 49 0 0 0-4 7zm8.8-13A49 49 0 0 1 50 0a50 50 0 0 1 50 50 49 49 0 0 1-16.5 37.3L12.7 16.5z"/></svg>',
    "slack": '<svg class="ico" viewBox="0 0 24 24" aria-label="Slack"><path fill="#E01E5A" d="M5 15a2 2 0 1 1-2-2h2v2zm1 0a2 2 0 1 1 4 0v5a2 2 0 1 1-4 0v-5z"/><path fill="#36C5F0" d="M9 5a2 2 0 1 1 2-2v2H9zm0 1a2 2 0 1 1 0 4H4a2 2 0 1 1 0-4h5z"/><path fill="#2EB67D" d="M19 9a2 2 0 1 1 2 2h-2V9zm-1 0a2 2 0 1 1-4 0V4a2 2 0 1 1 4 0v5z"/><path fill="#ECB22E" d="M15 19a2 2 0 1 1-2 2v-2h2zm0-1a2 2 0 1 1 0-4h5a2 2 0 1 1 0 4h-5z"/></svg>',
}

class BuildError(Exception):
    pass


# ---------------------------------------------------------------- helpers

_ROOT_OVERRIDE = None


def archive_root():
    root = _ROOT_OVERRIDE or os.environ.get("WORK_BRIEF_HOME") or DEFAULT_ROOT
    return os.path.abspath(os.path.expanduser(root))


def local_now():
    """Now in WORK_BRIEF_TIMEZONE, or in this computer's local time."""
    name = os.environ.get("WORK_BRIEF_TIMEZONE", "").strip()
    if name:
        try:
            return datetime.now(ZoneInfo(name))
        except Exception:  # unknown zone or no tz database
            sys.stderr.write("warning: unknown WORK_BRIEF_TIMEZONE %r, using local time\n"
                             % name)
    return datetime.now().astimezone()


def state_path(root=None):
    return os.path.join(root or archive_root(), "seen.json")


def esc_text(value):
    return html.escape("" if value is None else str(value), quote=False)


def esc_attr(value):
    return html.escape("" if value is None else str(value), quote=True)


def safe_url(value):
    if not isinstance(value, str):
        return "#"
    value = value.strip()
    if not value:
        return "#"
    try:
        parts = urlsplit(value)
    except ValueError:
        return "#"
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
        return "#"
    return esc_attr(value)


def valid_image_url(value):
    """Return the URL when it is an allowed https image source, else ''."""
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if not value:
        return ""
    try:
        parts = urlsplit(value)
    except ValueError:
        return ""
    if parts.scheme.lower() != "https":
        return ""
    host = (parts.hostname or "").lower()
    if host not in ALLOWED_IMAGE_HOSTS:
        return ""
    if parts.port not in (None, 443):
        return ""
    return value


def safe_image_url(value):
    url = valid_image_url(value)
    return esc_attr(url) if url else ""


def source_icon(source):
    return ICONS.get(source or "", "")


REF_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/#-]{0,120}$")


def normalise_references(brief):
    """The brief's frozen reference list: ids, links and status captured at build time."""
    raw = brief.get("references")
    refs = []
    seen = set()
    if not isinstance(raw, list):
        return refs
    for item in raw:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "").strip()
        label = str(item.get("label") or "").strip()
        url = safe_url(item.get("url"))
        if not REF_KEY_RE.match(key) or not label or not url or key.lower() in seen:
            continue
        seen.add(key.lower())
        title = str(item.get("title") or "").strip() or label
        aliases = []
        lowered = set()
        for value in [label] + list(item.get("aliases") or []):
            value = str(value).strip()
            if len(value) >= 2 and value.lower() not in lowered:
                aliases.append(value)
                lowered.add(value.lower())
        comments = item.get("comments")
        try:
            comments = max(0, int(comments)) if comments is not None else 0
        except (TypeError, ValueError):
            comments = 0
        updated = str(item.get("updated") or "").strip()[:40]
        facts = []
        for value in item.get("facts") or []:
            value = str(value).strip()
            if value and len(value) <= 120 and value not in facts:
                facts.append(value)
            if len(facts) == 5:
                break
        refs.append({
            "key": key,
            "label": label,
            "aliases": aliases,
            "title": title[:160],
            "url": url,
            "source": str(item.get("source") or "").strip().lower()[:24],
            "kind": str(item.get("kind") or "").strip().lower()[:32],
            "status": str(item.get("status") or "").strip()[:60],
            "comments": comments,
            "updated": updated,
            "facts": facts,
        })
    return refs


def linkify_refs(text, refs):
    """Wrap known reference labels in text with a hoverable .ref span."""
    if not text or not refs:
        return text
    lookup = {}
    for ref in refs:
        for alias in ref["aliases"]:
            lookup.setdefault(esc_text(alias), ref["key"])
    if not lookup:
        return text
    aliases = sorted(lookup, key=len, reverse=True)
    pattern = re.compile(
        r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(a) for a in aliases) + r")(?![A-Za-z0-9_])"
    )

    def wrap(match):
        found = match.group(1)
        key = lookup.get(found)
        if not key:
            return found
        return '<span class="ref" tabindex="0" data-ref="%s">%s</span>' % (
            esc_attr(key), found)

    return pattern.sub(wrap, text)


def render_refs_data(refs):
    if not refs:
        return ""
    payload = {
        ref["key"]: {k: ref[k] for k in
                     ("label", "title", "url", "source", "kind", "status",
                      "comments", "updated", "facts")}
        for ref in refs
    }
    raw = json.dumps(payload, ensure_ascii=False)
    raw = raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return ('<script type="application/json" id="refs-data">%s</script>' % raw)


def title_with_icon(title, icon):
    return "%s %s" % (title, icon) if icon else title


def join_en(items):
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return items[0] + " and " + items[1]
    return ", ".join(items[:-1]) + ", and " + items[-1]


def strip_fence(text):
    t = text.lstrip("\ufeff").strip()
    m = re.match(r"^```[^\n]*\n(.*?)\n?```$", t, re.S)
    if m:
        return m.group(1)
    return t


def load_json_file(path):
    if not path:
        raise BuildError("missing JSON input path")
    if not os.path.exists(path):
        raise BuildError("input not found: %s" % path)
    try:
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
    except OSError as exc:
        raise BuildError("cannot read %s: %s" % (path, exc))
    try:
        return json.loads(strip_fence(raw))
    except json.JSONDecodeError as exc:
        raise BuildError("invalid JSON in %s: %s" % (path, exc))


def load_template():
    try:
        with open(TEMPLATE_PATH, encoding="utf-8") as fh:
            return fh.read()
    except OSError as exc:
        raise BuildError("cannot read template %s: %s" % (TEMPLATE_PATH, exc))


def atomic_write(path, text):
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".tmp-", suffix=".part")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def parse_day(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00")).date()
    except ValueError:
        return None


# ---------------------------------------------------------------- state

def load_state(path):
    if not os.path.exists(path):
        return {"keys": {}, "last_run": None}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {"keys": {}, "last_run": None}
    if not isinstance(data, dict):
        data = {}
    keys = data.get("keys")
    if not isinstance(keys, dict):
        keys = {}
    return {"keys": keys, "last_run": data.get("last_run")}


def cmd_state():
    now = local_now()
    data = load_state(state_path())
    last_run = data.get("last_run")
    print("LAST_RUN: %s" % (last_run if isinstance(last_run, str) and last_run else "none"))
    print("SEEN:")
    cutoff = now.date() - timedelta(days=14)
    rows = []
    for key, value in data["keys"].items():
        if not isinstance(key, str):
            continue
        day = parse_day(value)
        if day is None or day < cutoff:
            continue
        rows.append((day, key))
    rows.sort(key=lambda r: (r[0], r[1]), reverse=True)
    for _day, key in rows[:200]:
        print(key)
    print_user_file("SOURCES", "sources.md")
    print_user_file("PROJECTS", "projects.md")
    return 0


def print_user_file(label, name, limit=20000):
    """Print one of the user's own files (sources.md: where to read,
    projects.md: what is in scope) after the SEEN keys."""
    path = os.path.join(archive_root(), name)
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read(limit + 1)
    except OSError:
        print("%s: none (no %s in %s)" % (label, name, archive_root()))
        return
    if len(text) > limit:
        text = text[:limit] + "\n[cut: %s is longer than %d characters]" % (name, limit)
    print("%s (from %s):" % (label, path))
    print(text.strip() or "(empty)")


# ---------------------------------------------------------------- render

def render_push(block, push, refs=()):
    title = linkify_refs(esc_text(push.get("title")), refs)
    body = linkify_refs(esc_text(push.get("body")), refs)
    url = safe_url(push.get("url"))
    icon = source_icon(push.get("source"))
    for token, value in (
        ("PUSH_TITLE", title),
        ("PUSH_BODY", body),
        ("PUSH_URL", url),
        ("PUSH_ICON", icon),
    ):
        block = block.replace(token, value)
    return block.replace("<!-- PUSH -->", "").replace("<!-- /PUSH -->", "")


def render_todos(todos, refs=()):
    if not todos:
        return ""
    out = ['<section class="sec"><div class="lab"><h3 class="h">Top to-dos</h3></div>']
    for i, todo in enumerate(todos):
        lab = '<div class="lab"></div>' if i > 0 else ""
        title = linkify_refs(esc_text(todo.get("title")), refs)
        icon = source_icon(todo.get("source"))
        body = linkify_refs(esc_text(todo.get("body")), refs)
        url = safe_url(todo.get("url"))
        label = esc_attr("Mark done: " + str(todo.get("title") or ""))
        out.append(
            '<div class="row todo">%s'
            '<button class="box" type="button" aria-pressed="false" '
            'aria-label="%s" data-key="todo-%d">'
            '<svg viewBox="0 0 16 16" aria-hidden="true">'
            '<path d="M4.5 8.2 7 10.6l4.6-5" fill="none" stroke="currentColor" '
            'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
            '</svg></button>'
            '<div class="it"><a href="%s" target="_blank" rel="noopener">'
            '<h4>%s</h4></a><p>%s</p></div></div>'
            % (lab, label, i + 1, url, title_with_icon(title, icon), body)
        )
    out.append("</section>")
    return "".join(out)


def render_updates(updates, refs=()):
    if not updates:
        return ""
    out = []
    for i, upd in enumerate(updates):
        number = "%02d" % (i + 1)
        if i == 0:
            out.append('<section class="sec">'
                       '<div class="lab"><h3 class="h">New updates</h3></div>')
        else:
            out.append('<div class="lab"></div>')
        out.append('<span class="num">%s</span>' % number)
        title = linkify_refs(esc_text(upd.get("title")), refs)
        tag = upd.get("tag")
        tag_html = '<span class="tag">%s</span>' % esc_text(tag) if tag else ""
        body = linkify_refs(esc_text(upd.get("body")), refs)
        icon = source_icon(upd.get("source"))
        url = safe_url(upd.get("url"))
        heading = title_with_icon(title, icon)
        if tag_html:
            heading += " " + tag_html
        out.append(
            '<div class="it"><a href="%s" target="_blank" rel="noopener">'
            '<h4>%s</h4></a><p>%s</p></div>'
            % (url, heading, body)
        )
    out.append("</section>")
    return "".join(out)


def render_sources(sources_used):
    ordered = []
    seen = set()
    if isinstance(sources_used, list):
        wanted = [str(s).strip().lower() for s in sources_used if isinstance(s, str)]
        for src in SRC_ORDER + wanted:
            if src in wanted and src not in seen and SRC_ID.match(src):
                ordered.append(src)
                seen.add(src)
    if not ordered:
        return "your work"
    parts = ["%s<b>%s</b>" % (source_icon(src), esc_text(source_label(src)))
             for src in ordered[:8]]
    return join_en(parts)


def source_label(src):
    return SRC_LABEL.get(src) or src.replace("-", " ").title()


def render_brief(brief, art, now):
    weekday = now.strftime("%A")
    date_str = "%d %s %d" % (now.day, MONTHS[now.month - 1][:3].upper(), now.year)
    hour12 = now.hour % 12 or 12
    time_str = "%d:%02d %s" % (hour12, now.minute, "AM" if now.hour < 12 else "PM")
    tab_title = "%s Brief \u00b7 %s" % (weekday, date_str)

    credit_parts = [
        str(art.get(k)).strip()
        for k in ("title", "artist", "year", "medium")
        if art.get(k) is not None and str(art.get(k)).strip()
    ]
    credit = esc_text(", ".join(credit_parts))

    page = load_template()
    refs = normalise_references(brief)

    # Push card
    start = page.find("<!-- PUSH -->")
    end = page.find("<!-- /PUSH -->")
    if start == -1 or end == -1 or end < start:
        raise BuildError("template is missing the PUSH block")
    end += len("<!-- /PUSH -->")
    block = page[start:end]
    push = brief.get("push")
    if isinstance(push, dict) and push:
        page = page[:start] + render_push(block, push, refs) + page[end:]
    else:
        page = page[:start] + page[end:]

    todos = brief.get("todos") or []
    updates = brief.get("updates") or []
    if not isinstance(todos, list):
        raise BuildError("todos must be a list")
    if not isinstance(updates, list):
        raise BuildError("updates must be a list")
    todos = [t for t in todos if isinstance(t, dict)]
    updates = [u for u in updates if isinstance(u, dict)]

    page = page.replace("<!-- TODOS -->", render_todos(todos, refs), 1)
    page = page.replace("<!-- UPDATES -->", render_updates(updates, refs), 1)
    page = page.replace("<!-- SOURCES -->", render_sources(brief.get("sources_used")), 1)

    for token, value in (
        ("[[weekday]]", esc_text(weekday)),
        ("[[date]]", esc_text(date_str)),
        ("[[time]]", esc_text(time_str)),
        ("[[tab_title]]", esc_text(tab_title)),
        ("[[caption]]", esc_text(brief.get("caption"))),
        ("[[image_url]]", safe_image_url(art.get("image_url"))),
        ("[[credit]]", credit),
    ):
        page = page.replace(token, value)

    if "[[" in page:
        raise BuildError("unfilled template placeholder remains")
    if "<!-- " in page:
        raise BuildError("template comment marker remains")

    push_title = ""
    if isinstance(push, dict) and push:
        push_title = str(push.get("title") or "").strip()
    if not push_title and todos:
        push_title = str(todos[0].get("title") or "").strip()

    meta = {
        "weekday": weekday,
        "date": date_str,
        "push_title": push_title,
        "image_url": valid_image_url(art.get("image_url")),
        "caption": str(brief.get("caption") or ""),
        "todo_count": len(todos),
        "update_count": len(updates),
    }
    meta_json = json.dumps(meta, ensure_ascii=False).replace("<", "\\u003c")
    meta_tag = ('<script type="application/json" id="brief-meta">%s</script>'
                % meta_json)
    if "</body>" not in page:
        raise BuildError("template has no </body>")
    # The brief-meta script must come before the tick script, which reads it.
    refs_tag = render_refs_data(refs)
    scripts = ((refs_tag + "\n") if refs_tag else "") + meta_tag
    anchor = "<script>\n(function(){var meta={}"
    if anchor in page:
        page = page.replace(anchor, scripts + "\n" + anchor, 1)
    else:
        page = page.replace("</body>", scripts + "\n</body>", 1)

    return page, now


def save_brief(page, now, root):
    folder = os.path.join(root, "%d-%s" % (now.year, MONTHS[now.month - 1]),
                          now.strftime("%Y-%m-%d"))
    path = os.path.join(folder, "brief.html")
    page = themify(page)
    atomic_write(path, page)
    return path


def merge_state(brief, now, root):
    path = state_path(root)
    data = load_state(path)
    keys = dict(data["keys"])
    seen_keys = brief.get("seen_keys") or []
    if isinstance(seen_keys, list):
        for key in seen_keys:
            if isinstance(key, str) and key.strip():
                keys[key.strip()] = now.date().isoformat()
    cutoff = now.date() - timedelta(days=30)
    clean = {}
    for k, v in keys.items():
        day = parse_day(v)
        if isinstance(k, str) and day is not None and day >= cutoff:
            clean[k] = v
    keys = clean
    state = {"keys": keys, "last_run": now.isoformat(timespec="seconds")}
    atomic_write(path, json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    return path


# ---------------------------------------------------------------- index

META_RE = re.compile(
    r'<script type="application/json" id="brief-meta">(.*?)</script>', re.S)
MONTH_DIR_RE = re.compile(r"^(\d{4})-([A-Z][a-z]+)$")
DAY_DIR_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")

INDEX_CSS = """
.idxwrap{width:min(1080px,calc(100% - 40px));margin:0 auto}
.ihd{text-align:center;margin:10px 0 0}
.ihd .the{display:block;font:italic 500 28px/1.2 Newsreader,Georgia,serif;color:var(--b-yellow)}
.ihd .main{display:block;margin-top:2px;font:500 clamp(40px,7vw,72px)/1.05 Newsreader,Georgia,serif;color:var(--b-yellow);letter-spacing:-.01em}
.isub{text-align:center;margin:12px 0 0;font:italic 400 15px/1.5 Newsreader,Georgia,serif;color:#B8B6B0}
.irule{border:0;border-top:1px solid #2A2A2A;margin:24px 0 0}
.mrow{display:flex;justify-content:space-between;align-items:baseline;gap:16px;margin-top:56px;padding-bottom:10px;border-bottom:1px solid #2A2A2A}
.mname{font:italic 500 26px/1.25 Newsreader,Georgia,serif;color:var(--b-ink)}
.mcount{font:400 13px/1.4 Inter,sans-serif;color:var(--b-faint);white-space:nowrap}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:24px;margin-top:24px}
.bcard{display:block;background:var(--b-card);border:1px solid transparent;border-radius:10px;overflow:hidden;text-decoration:none;transition:transform .15s ease,border-color .15s ease}
.bcard:hover{transform:translateY(-2px);border-color:#3A3A3A}
.thumb{position:relative;aspect-ratio:766/396;background:#232220;overflow:hidden}
.thumb img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.thumb .t{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;color:var(--b-yellow);text-shadow:0 2px 16px rgba(0,0,0,.45)}
.thumb .the{font:italic 500 clamp(12px,2.4vw,16px)/1 Newsreader,Georgia,serif;margin-bottom:-.04em}
.thumb .mn{font:500 clamp(20px,5vw,30px)/1 Newsreader,Georgia,serif;letter-spacing:-.01em}
.cbody{padding:18px 20px}
.cdate{font:italic 400 15px/1.4 Newsreader,Georgia,serif;color:var(--b-muted)}
.ctitle{margin:6px 0 10px;font:600 16px/1.35 Inter,sans-serif;color:var(--b-ink);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.cmeta{display:flex;justify-content:space-between;align-items:baseline;gap:12px;font:400 13px/1.4 Inter,sans-serif;color:var(--b-faint)}
.cmeta .read{color:var(--b-yellow);white-space:nowrap}
.ifoot{text-align:center;margin-top:60px;font:400 18px/1.4 Newsreader,Georgia,serif;color:#8E8C86}
.ifoot b{font-weight:400;color:var(--b-ink)}
.ifoot .heart{color:var(--b-ink);font-variant-emoji:text}
@media (max-width:560px){.grid{grid-template-columns:1fr}}
"""

def read_brief_meta(path):
    """Return the brief's meta dict; older briefs may carry only some keys."""
    meta = {}
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        return meta
    match = META_RE.search(text)
    if not match:
        return meta
    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError:
        return meta
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, (str, int, float)) and not isinstance(value, bool):
                meta[key] = value
    return meta


def card_date(meta_date, day):
    """Turn the brief's '26 NOV 2026' into '26 Nov 2026'."""
    parts = str(meta_date or "").split()
    if len(parts) == 3 and len(parts[1]) == 3:
        return "%s %s %s" % (parts[0], parts[1].capitalize(), parts[2])
    try:
        year, month, daynum = day.split("-")
        return "%d %s %s" % (int(daynum), MONTHS[int(month) - 1][:3], year)
    except (ValueError, IndexError):
        return str(meta_date or day)


def count_label(meta):
    parts = []
    todos = meta.get("todo_count")
    updates = meta.get("update_count")
    if isinstance(todos, (int, float)) and not isinstance(todos, bool):
        parts.append("%d to-do%s" % (int(todos), "" if int(todos) == 1 else "s"))
    if isinstance(updates, (int, float)) and not isinstance(updates, bool):
        parts.append("%d update%s" % (int(updates), "" if int(updates) == 1 else "s"))
    return " \u00b7 ".join(parts)


def collect_months(root):
    months = []
    try:
        names = os.listdir(root)
    except OSError:
        return months
    for name in names:
        matched = MONTH_DIR_RE.match(name)
        if not matched:
            continue
        month_index = next((i + 1 for i, m in enumerate(MONTHS)
                            if m == matched.group(2)), None)
        if month_index is None:
            continue
        month_dir = os.path.join(root, name)
        if not os.path.isdir(month_dir):
            continue
        entries = []
        for day in sorted(os.listdir(month_dir), reverse=True):
            if not DAY_DIR_RE.match(day):
                continue
            brief_path = os.path.join(month_dir, day, "brief.html")
            if not os.path.isfile(brief_path):
                continue
            entries.append({
                "href": "%s/%s/brief.html" % (name, day),
                "day": day,
                "meta": read_brief_meta(brief_path),
            })
        if not entries:
            continue
        months.append({
            "key": (int(matched.group(1)), month_index),
            "label": "%s %s" % (matched.group(2), matched.group(1)),
            "entries": entries,
        })
    months.sort(key=lambda m: m["key"], reverse=True)
    return months


def render_card(entry):
    meta = entry["meta"]
    weekday = str(meta.get("weekday") or "").strip()
    image = safe_image_url(meta.get("image_url"))
    title = str(meta.get("push_title") or "").strip() or "Your brief"
    title_word = ("%s Brief" % weekday) if weekday else "Daily Brief"
    counts = count_label(meta)

    thumb = ['<div class="thumb">']
    if image:
        thumb.append('<img src="%s" alt="">' % image)
    thumb.append('<div class="t"><span class="the">The</span>'
                 '<span class="mn">%s</span></div></div>' % esc_text(title_word))

    return (
        '<a class="bcard" href="%s">%s<div class="cbody">'
        '<div class="cdate">%s</div>'
        '<div class="ctitle">%s</div>'
        '<div class="cmeta"><span>%s</span><span class="read">Read \u2192</span></div>'
        '</div></a>'
        % (esc_attr(entry["href"]), "".join(thumb),
           esc_text(card_date(meta.get("date"), entry["day"])),
           esc_text(title), esc_text(counts))
    )


def build_index(root):
    template = load_template()
    head_match = re.search(r"<head>.*?</head>", template, re.S)
    if not head_match:
        raise BuildError("template has no <head>")
    head = head_match.group(0)
    head = re.sub(r"<title>.*?</title>",
                  "<title>Your briefs \u00b7 The Daily Brief</title>", head, flags=re.S)
    head = head.replace("</style>", INDEX_CSS + "</style>", 1)

    months = collect_months(root)
    body = ['<div class="page">', '<div class="idxwrap">',
            '<div class="ihd"><span class="the">The</span>'
            '<span class="main">Brief Archive</span></div>',
            '<p class="isub">Every morning brief, newest first</p>',
            '<hr class="irule">']

    if not months:
        body.append('<p class="isub" style="margin-top:56px">No briefs yet.</p>')
    for month in months:
        count = len(month["entries"])
        body.append('<div class="mrow"><span class="mname">%s</span>'
                    '<span class="mcount">%d brief%s</span></div>'
                    % (esc_text(month["label"]), count, "" if count == 1 else "s"))
        body.append('<div class="grid">')
        body.extend(render_card(entry) for entry in month["entries"])
        body.append("</div>")

    body.append('<div class="ifoot">Made for you with '
                '<span class="heart" aria-label="love">&#9829;&#xFE0E;</span></div>')
    body.append("</div></div>")

    page = ("<!DOCTYPE html>\n<html lang=\"en\">\n" + head + "\n<body>\n"
            + "\n".join(body) + "\n</body>\n</html>\n")
    path = os.path.join(root, "index.html")
    page = themify(page)
    atomic_write(path, page)
    return path


# ---------------------------------------------------------------- build

def cmd_build(brief_path, art_path, no_state=False):
    now = local_now()
    brief = load_json_file(brief_path)
    art = load_json_file(art_path)
    if not isinstance(brief, dict):
        raise BuildError("brief JSON must be an object")
    if not isinstance(art, dict):
        raise BuildError("art JSON must be an object")
    root = archive_root()
    page, now = render_brief(brief, art, now)
    path = save_brief(page, now, root)
    if not no_state:
        merge_state(brief, now, root)
    build_index(root)
    print(path)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Build the Daily Work Brief page and archive index.")
    parser.add_argument("--state", action="store_true",
                        help="print the last run, recently seen keys, sources.md and projects.md")
    parser.add_argument("--brief-json", help="path to the brief JSON")
    parser.add_argument("--art-json", help="path to the art JSON")
    parser.add_argument("--out", help="archive folder (default: WORK_BRIEF_HOME "
                        "or ~/busy-agents/work-brief)")
    parser.add_argument("--no-state", action="store_true",
                        help="build the page and index without touching seen.json")
    args = parser.parse_args(argv)
    global _ROOT_OVERRIDE
    _ROOT_OVERRIDE = args.out

    try:
        if args.state:
            return cmd_state()
        if args.brief_json and args.art_json:
            return cmd_build(args.brief_json, args.art_json, args.no_state)
        sys.stderr.write("error: use --state or both --brief-json and --art-json\n")
        return 1
    except BuildError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 1
    except Exception as exc:  # noqa: BLE001 - one clean line on stderr
        sys.stderr.write("error: %s: %s\n" % (type(exc).__name__, exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
