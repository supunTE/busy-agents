#!/usr/bin/env python3
"""Build and archive a daily newspaper edition (The World Desk or The Technology Desk).

Usage:
    python3 build_edition.py --profile {world|tech} --edition-json FILE --images-json FILE [--out DIR]

Settings (optional):
    --out DIR or NEWSPAPER_HOME   archive folder; each profile gets its own subfolder
                                  (default: ~/busy-agents/newspapers)
    NEWSPAPER_TIMEZONE            IANA timezone used when the edition JSON has no date
                                  (default: this computer's local time)

On success prints the absolute path of the saved edition.html as the last stdout line.
Standard library only; never executes input content and performs no network access.
"""

import argparse
import html
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

BASE = Path(__file__).resolve().parent
TEMPLATES = BASE.parent / "templates"
DEFAULT_HOME = Path.home() / "busy-agents" / "newspapers"
sys.path.insert(0, str(BASE))
try:
    from theme_kit import themify
except Exception:  # a missing theme kit must never break the daily build
    def themify(page_html):
        return page_html

PROFILES = {
    "world": {
        "folder": "world-desk",
        "template": TEMPLATES / "world_desk_template.html",
        "index_title": "THE WORLD DESK \u2014 Archive",
        "masthead": "THE WORLD DESK",
    },
    "tech": {
        "folder": "tech-desk",
        "template": TEMPLATES / "tech_desk_template.html",
        "index_title": "THE TECHNOLOGY DESK \u2014 Archive",
        "masthead": "THE TECHNOLOGY DESK",
    },
}

MONTHS = {
    m: i
    for i, m in enumerate(
        [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December",
        ],
        start=1,
    )
}

CHIP_WORLD = (
    'inline-flex items-center px-3 py-1 rounded-full border border-stone-300 '
    'bg-paper-dark text-ink text-[11px] font-semibold uppercase tracking-wider select-none'
)


class BuildError(Exception):
    pass


def esc(value):
    return html.escape(str(value), quote=True)


def tab_short_date(value):
    match = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", str(value or ""))
    if match:
        day, month, year = match.groups()
        for name in MONTHS:
            if name.lower().startswith(month[:3].lower()):
                return "%d %s %s" % (int(day), name[:3], year)
    return str(value or "")


def tab_short_title(value):
    text = re.sub(r"^\s*the\s+", "", str(value or ""), flags=re.I).strip()
    return text.title() if text else ""


def plural(n, singular, plural_form=None):
    return singular if n == 1 else (plural_form or singular + "s")


def strip_fence(text):
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        while lines and lines[-1].strip().startswith("```"):
            lines.pop()
        text = "\n".join(lines)
    return text.strip()


def read_json(path, label):
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise BuildError("cannot read %s file: %s" % (label, exc))
    try:
        return json.loads(strip_fence(raw))
    except json.JSONDecodeError as exc:
        raise BuildError("invalid JSON in %s file: %s" % (label, exc))


def parse_edition_date(text):
    if isinstance(text, str) and text.strip():
        cleaned = " ".join(text.replace(",", " ").split())
        for fmt in ("%A %d %B %Y", "%d %B %Y", "%Y-%m-%d", "%B %d %Y"):
            try:
                return datetime.strptime(cleaned, fmt).date()
            except ValueError:
                pass
    return _today_local()


def _today_local():
    name = os.environ.get("NEWSPAPER_TIMEZONE", "").strip()
    if name:
        try:
            from zoneinfo import ZoneInfo

            return datetime.now(ZoneInfo(name)).date()
        except Exception:
            print("warning: unknown NEWSPAPER_TIMEZONE %r, using local time" % name, file=sys.stderr)
    return datetime.now().date()


def valid_image_url(url):
    return isinstance(url, str) and url.startswith("https://upload.wikimedia.org/")


def valid_source_url(url):
    return isinstance(url, str) and (url.startswith("http://") or url.startswith("https://"))


def host_of(url):
    m = re.match(r"^https?://([^/?#]+)", url)
    return m.group(1).lower() if m else ""


def site_favicon(url):
    host = host_of(url)
    if not host:
        return ""
    return (
        '<img src="https://www.google.com/s2/favicons?domain=%s&amp;sz=32" alt="" width="14" '
        'height="14" style="display:inline-block;vertical-align:-2px;margin-right:5px;'
        'border-radius:2px">' % esc(quote(host, safe=""))
    )


def normalise_sources(raw):
    out = []
    if not isinstance(raw, list):
        return out
    for item in raw:
        if isinstance(item, dict):
            name = item.get("name")
            url = item.get("url")
        else:
            name, url = None, None
        if not name:
            continue
        out.append({"name": str(name), "url": url if isinstance(url, str) else ""})
    return out


def normalise_stories(data):
    if not isinstance(data, dict):
        raise BuildError("edition JSON must be a single object")
    stories = data.get("stories")
    if not isinstance(stories, list) or not stories:
        raise BuildError("edition JSON has no stories")
    result = []
    for story in stories[:6]:
        if not isinstance(story, dict):
            raise BuildError("each story must be an object")
        category = str(story.get("category") or "")
        headline = str(story.get("headline") or "")
        deck = str(story.get("deck") or "")
        paragraphs = story.get("paragraphs")
        if not isinstance(paragraphs, list):
            paragraphs = []
        paragraphs = [str(p) for p in paragraphs if p is not None]
        sources = normalise_sources(story.get("sources"))
        words = sum(len(p.split()) for p in paragraphs)
        minutes = max(1, round(words / 200))
        topic = category.split("\u00b7")[-1].strip().upper() if category else ""
        result.append(
            {
                "category": category,
                "topic": topic,
                "headline": headline,
                "deck": deck,
                "paragraphs": paragraphs,
                "sources": sources,
                "read_minutes": minutes,
            }
        )
    return result


def normalise_images(data):
    images = {}
    if isinstance(data, dict):
        data = data.get("images", [])
    if not isinstance(data, list):
        raise BuildError("images JSON must be an array")
    for item in data:
        if not isinstance(item, dict):
            continue
        try:
            number = int(item.get("story_number"))
        except (TypeError, ValueError):
            continue
        url = item.get("wikimedia_url")
        if valid_image_url(url):
            images[number] = {"url": url, "caption": str(item.get("caption") or "")}
    return images


# ---------------------------------------------------------------- world


def world_credit(number, images):
    image = images.get(number)
    if not image:
        return ""
    return (
        '<img src="%s" alt="%s" loading="lazy" decoding="async">'
        '<span class="plate-credit">Wikimedia Commons</span>'
        % (esc(image["url"]), esc(image["caption"]))
    )


def world_source_links(sources):
    parts = []
    for source in sources:
        name = esc(source["name"])
        if valid_source_url(source["url"]):
            parts.append(
                '<a class="source-link" href="%s" target="_blank" rel="noopener" '
                'onclick="event.stopPropagation()"><img src="https://www.google.com/s2/'
                'favicons?domain=%s&sz=32" alt="" class="source-favicon"><span>%s</span></a>'
                % (esc(source["url"]), esc(host_of(source["url"])), name)
            )
        else:
            parts.append("<span>%s</span>" % name)
    return " ".join(parts)


def world_meta(story):
    return (
        '<div class="flex items-center justify-between text-xs font-sans font-bold '
        'uppercase tracking-wider text-accent mb-1"><span>%s</span>'
        '<span class="text-stone-500 font-normal"><i class="fa-regular fa-clock mr-1"></i>'
        "%d min read</span></div>"
        % (esc(story["category"]), story["read_minutes"])
    )


def world_footer(story, read_label, tight=False):
    label = "Sources:" if len(story["sources"]) > 1 else "Source:"
    spacing = "pt-2 mt-3" if tight else "pt-3 mt-4"
    return (
        '<div class="%s border-t border-stone-300 flex flex-wrap items-center '
        'justify-between gap-2 text-xs font-sans text-stone-600">'
        '<span class="flex flex-wrap items-center gap-x-2 gap-y-1">'
        '<span class="font-semibold text-ink"><i class="fa-regular fa-newspaper mr-1"></i>%s</span> %s'
        "</span>"
        '<span class="text-accent font-bold group-hover:underline">%s '
        '<i class="fa-solid fa-arrow-right text-[10px]"></i></span>'
        "</div>"
        % (spacing, label, world_source_links(story["sources"]), esc(read_label))
    )


def world_lead(story, index, images, alone):
    span = "lg:col-span-12" if alone else "lg:col-span-7 column-divider-right pr-0 lg:pr-6"
    body = []
    if story["paragraphs"]:
        body.append(
            '<p class="font-body text-ink text-sm leading-relaxed mb-3 drop-cap">%s</p>'
            % esc(story["paragraphs"][0])
        )
    if len(story["paragraphs"]) > 1:
        body.append(
            '<p class="font-body text-sm leading-relaxed text-stone-700 line-clamp-3">%s</p>'
            % esc(story["paragraphs"][1])
        )
    return (
        '<article data-category="%s" class="article-card %s flex flex-col justify-between '
        'group cursor-pointer" onclick="openModal(%d)"><div>%s'
        '<h2 class="font-headline text-2xl sm:text-4xl font-bold leading-tight text-ink '
        'group-hover:text-accent transition-colors mb-3">%s</h2>'
        '<p class="font-sans font-semibold text-stone-700 text-sm sm:text-base leading-snug '
        'mb-4 italic border-l-2 border-accent pl-3">%s</p>'
        '<div class="mb-4"><div class="editorial-plate rounded aspect-[4/3] w-full" '
        'data-story="%d">%s</div></div>%s</div>%s</article>'
        % (
            esc(story["topic"]),
            span,
            index,
            world_meta(story),
            esc(story["headline"]),
            esc(story["deck"]),
            index + 1,
            world_credit(index + 1, images),
            "".join(body),
            world_footer(story, "Read Full Story"),
        )
    )


def world_secondary(story, index, images):
    paragraph = ""
    if story["paragraphs"]:
        paragraph = (
            '<p class="font-body text-ink text-xs sm:text-sm leading-relaxed mb-2 line-clamp-4">%s</p>'
            % esc(story["paragraphs"][0])
        )
    return (
        '<article data-category="%s" class="article-card lg:col-span-5 flex flex-col '
        'justify-between group cursor-pointer" onclick="openModal(%d)"><div>%s'
        '<h3 class="font-headline text-xl sm:text-2xl font-bold leading-tight text-ink '
        'group-hover:text-accent transition-colors mb-2">%s</h3>'
        '<p class="font-sans text-xs sm:text-sm text-stone-700 leading-snug mb-3 italic">%s</p>'
        '<div class="mb-3"><div class="editorial-plate rounded aspect-[4/3] w-full" '
        'data-story="%d">%s</div></div>%s</div>%s</article>'
        % (
            esc(story["topic"]),
            index,
            world_meta(story),
            esc(story["headline"]),
            esc(story["deck"]),
            index + 1,
            world_credit(index + 1, images),
            paragraph,
            world_footer(story, "Read Full Story"),
        )
    )


def world_compact(story, index, images, last):
    paragraph = ""
    if story["paragraphs"]:
        paragraph = (
            '<p class="font-body text-ink text-xs sm:text-sm leading-relaxed mb-2 line-clamp-4">%s</p>'
            % esc(story["paragraphs"][0])
        )
    divider = "" if last else " column-divider-right pr-0 lg:pr-6"
    return (
        '<article data-category="%s" class="article-card flex flex-col justify-between '
        'group cursor-pointer%s" onclick="openModal(%d)"><div>%s'
        '<h3 class="font-headline text-xl font-bold leading-tight text-ink '
        'group-hover:text-accent transition-colors mb-2">%s</h3>'
        '<p class="font-sans text-xs text-stone-700 leading-snug mb-3 italic">%s</p>'
        '<div class="mb-3"><div class="editorial-plate rounded aspect-[4/3] w-full" '
        'data-story="%d">%s</div></div>%s</div>%s</article>'
        % (
            esc(story["topic"]),
            divider,
            index,
            world_meta(story),
            esc(story["headline"]),
            esc(story["deck"]),
            index + 1,
            world_credit(index + 1, images),
            paragraph,
            world_footer(story, "Read Full Story"),
        )
    )


def world_feature(story, index, images):
    paragraph = ""
    if story["paragraphs"]:
        paragraph = (
            '<p class="font-body text-ink text-xs sm:text-sm leading-relaxed mb-3 line-clamp-4">%s</p>'
            % esc(story["paragraphs"][0])
        )
    return (
        '<article data-category="%s" class="article-card group cursor-pointer bg-paper-dark/50 '
        'p-4 sm:p-6 rounded border border-stone-300" onclick="openModal(%d)">'
        '<div class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">'
        '<div class="lg:col-span-7">%s'
        '<h3 class="font-headline text-2xl sm:text-3xl font-bold leading-tight text-ink '
        'group-hover:text-accent transition-colors mb-3">%s</h3>'
        '<p class="font-sans font-medium text-stone-800 text-sm sm:text-base leading-snug '
        'mb-3 italic">%s</p>%s%s</div>'
        '<div class="lg:col-span-5"><div class="editorial-plate rounded aspect-[4/3] w-full" '
        'data-story="%d">%s</div></div></div></article>'
        % (
            esc(story["topic"]),
            index,
            world_meta(story),
            esc(story["headline"]),
            esc(story["deck"]),
            paragraph,
            world_footer(story, "Read Full Analysis", tight=True),
            index + 1,
            world_credit(index + 1, images),
        )
    )


def world_rows(stories, images):
    rows = []
    rows.append(
        '    <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 pb-8 border-b-2 border-stone-400">'
    )
    rows.append(world_lead(stories[0], 0, images, alone=len(stories) == 1))
    if len(stories) > 1:
        rows.append(world_secondary(stories[1], 1, images))
    rows.append("</div>")

    middle = stories[2:5]
    if middle:
        rows.append(
            '    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 py-8 '
            'border-b-2 border-stone-400">'
        )
        for offset, story in enumerate(middle):
            rows.append(
                world_compact(story, 2 + offset, images, last=offset == len(middle) - 1)
            )
        rows.append("</div>")

    if len(stories) > 5:
        rows.append('    <div class="pt-8">')
        rows.append(world_feature(stories[5], 5, images))
        rows.append("</div>")

    return "\n".join(rows)


def world_chips(stories):
    seen = []
    for story in stories:
        if story["topic"] and story["topic"] not in seen:
            seen.append(story["topic"])
    return "".join(
        '<span class="%s">%s</span>' % (CHIP_WORLD, esc(topic.title())) for topic in seen
    )


def fill_marker(text, marker, content):
    pattern = re.compile(r"[ \t]*" + re.escape(marker) + r"[ \t]*\n?")
    replacement = content + "\n" if content else ""
    return pattern.sub(lambda _m: replacement, text, count=1)


def derive(data, images):
    stories = normalise_stories(data)
    names = []
    for story in stories:
        for source in story["sources"]:
            if source["name"] not in names:
                names.append(source["name"])
    meta = {
        "title": str(data.get("title") or ""),
        "date": str(data.get("date") or ""),
        "subtitle": str(data.get("subtitle") or ""),
        "note": data.get("note"),
        "stories": stories,
        "source_count": len(names),
        "source_names": ", ".join(names),
    }
    return meta


def stories_json_payload(stories, world):
    payload = []
    for story in stories:
        item = {
            "category": story["category"],
            "headline": story["headline"],
            "deck": story["deck"],
            "paragraphs": story["paragraphs"],
            "sources": story["sources"],
            "read_minutes": story["read_minutes"],
        }
        if world:
            item = {
                "category": story["category"],
                "topic": story["topic"],
                "headline": story["headline"],
                "deck": story["deck"],
                "paragraphs": story["paragraphs"],
                "sources": story["sources"],
                "read_minutes": story["read_minutes"],
            }
        payload.append(item)
    raw = json.dumps(payload, ensure_ascii=False)
    return raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def render_world(data, images, template):
    meta = derive(data, images)
    stories = meta["stories"]
    text = template
    text = text.replace("[[title]]", esc(meta["title"]))
    text = text.replace("[[date]]", esc(meta["date"]))
    text = text.replace("[[short_date]]", esc(tab_short_date(meta["date"])))
    text = text.replace("[[short_title]]", esc(tab_short_title(meta["title"])))
    text = text.replace("[[subtitle]]", esc(meta["subtitle"]))
    text = text.replace("[[story_count]]", str(len(stories)))
    text = text.replace("[[source_count]]", str(meta["source_count"]))
    text = text.replace("[[source_names]]", esc(meta["source_names"]))
    text = text.replace("[[stories_json]]", stories_json_payload(stories, world=True))
    note = meta["note"]
    note_html = ""
    if isinstance(note, str) and note.strip():
        note_html = (
            '<div class="mt-3 font-sans text-xs italic text-stone-600">%s</div>'
            % esc(note.strip())
        )
    text = fill_marker(text, "<!-- NOTE -->", note_html)
    text = fill_marker(text, "<!-- TOPIC_CHIPS -->", "      " + world_chips(stories))
    text = fill_marker(text, "<!-- ROWS -->", world_rows(stories, images))
    if "[[" in text or re.search(r"<!--[^>]*-->", text):
        raise BuildError("world template still contains unresolved placeholders")
    return text


# ---------------------------------------------------------------- tech


def tech_sources(sources, colour):
    parts = []
    for source in sources:
        name = esc(source["name"])
        if valid_source_url(source["url"]):
            parts.append(
                '<a class="source-link %s" href="%s" target="_blank" rel="noopener">'
                '<img src="https://www.google.com/s2/favicons?domain=%s&sz=32" alt="" '
                'class="source-favicon"><span>%s</span></a>'
                % (colour, esc(source["url"]), esc(host_of(source["url"])), name)
            )
        else:
            parts.append("<span>%s</span>" % name)
    return " ".join(parts)


def tech_slot(number, aspect, images):
    return (
        '<div class="editorial-plate %s w-full border border-stone-800" data-story="%d">%s</div>'
        % (aspect, number, world_credit(number, images))
    )


def tech_paragraphs(story, cls_first, cls_rest):
    out = []
    for i, paragraph in enumerate(story["paragraphs"]):
        cls = cls_first if i == 0 else cls_rest
        if i == 0 and "drop-cap" not in cls:
            cls = cls + " drop-cap"
        out.append('<p class="%s">%s</p>' % (cls, esc(paragraph)))
    return "".join(out)


def tech_lead(story, images):
    cat = esc(story["category"].upper())
    return (
        '<article id="dispatch-01" class="border-brutal-b grid grid-cols-1 lg:grid-cols-12 '
        'bg-alabaster-card">'
        '<div class="lg:col-span-7 p-6 sm:p-10 lg-border-b-0 lg-border-brutal-r '
        'flex flex-col justify-between"><div>'
        '<div class="flex items-center justify-between font-mono text-xs font-bold uppercase mb-4">'
        '<span class="bg-cobalt text-white px-2.5 py-1">01 // %s</span>'
        '<span class="text-stone-500"><i class="fa-regular fa-clock mr-1"></i>%d min read</span></div>'
        '<h2 class="font-display text-3xl sm:text-5xl font-extrabold leading-[1.05] '
        'tracking-tight mb-4 hover:text-cobalt transition-colors cursor-pointer" '
        'onclick="openReaderDrawer(0)">%s</h2>'
        '<p class="font-serif italic text-lg sm:text-xl text-stone-800 leading-snug mb-6 '
        'border-l-4 border-cobalt pl-4 py-1">%s</p>%s</div>'
        '<div class="pt-6 border-brutal-t flex flex-wrap items-center justify-between '
        'font-mono text-xs gap-4"><div class="flex flex-wrap items-center gap-3">%s</div>'
        '<button onclick="openReaderDrawer(0)" class="bg-obsidian hover:bg-cobalt text-white '
        'px-4 py-2 font-bold uppercase transition flex items-center gap-1.5">'
        '<span>Expand Dispatch</span><i class="fa-solid fa-expand text-xs"></i></button></div></div>'
        '<div class="lg:col-span-5 p-6 bg-obsidian text-alabaster flex flex-col '
        'order-first lg:order-none border-brutal-b lg-border-b-0">'
        '<div class="flex items-center justify-between font-mono text-xs text-stone-400 mb-3 '
        'border-b border-stone-800 pb-2"><span class="text-acid-volt font-bold">'
        '<i class="fa-solid fa-image mr-1"></i> PLATE 01</span>'
        '<span class="uppercase truncate ml-3">%s</span></div>%s</div></article>'
        % (
            cat,
            story["read_minutes"],
            esc(story["headline"]),
            esc(story["deck"]),
            tech_paragraphs(
                story,
                "font-serif text-base sm:text-lg leading-relaxed mb-4 drop-cap",
                "font-serif text-base sm:text-lg leading-relaxed mb-4",
            ),
            tech_sources(story["sources"], "text-cobalt"),
            cat,
            tech_slot(1, "aspect-[4/3] lg:aspect-auto lg:flex-grow lg:min-h-[320px]", images),
        )
    )


def tech_band(story, images):
    cat = esc(story["category"].upper())
    return (
        '<article id="dispatch-02" class="bg-obsidian text-alabaster border-brutal-b '
        'p-6 sm:p-12"><div class="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">'
        '<div class="lg:col-span-5 bg-obsidian-muted p-5 border border-stone-800">'
        '<div class="flex items-center justify-between font-mono text-xs text-stone-400 mb-3 '
        'border-b border-stone-800 pb-2"><span class="text-acid-volt font-bold">'
        '<i class="fa-solid fa-image mr-1"></i> PLATE 02</span>'
        '<span class="uppercase truncate ml-3">%s</span></div>%s</div>'
        '<div class="lg:col-span-7 space-y-4">'
        '<div class="flex items-center justify-between font-mono text-xs uppercase font-bold '
        'text-stone-400"><span class="bg-acid-volt text-obsidian px-2.5 py-1">02 // %s</span>'
        '<span><i class="fa-regular fa-clock mr-1"></i>%d min read</span></div>'
        '<h2 class="font-display text-3xl sm:text-5xl font-extrabold text-white leading-tight '
        'tracking-tight hover:text-acid-volt transition-colors cursor-pointer" '
        'onclick="openReaderDrawer(1)">%s</h2>'
        '<p class="font-serif italic text-lg sm:text-xl text-acid-volt leading-snug '
        'border-l-4 border-acid-volt pl-4 py-1">%s</p>%s'
        '<div class="pt-4 border-t border-stone-800 flex flex-wrap items-center justify-between '
        'font-mono text-xs gap-4"><div class="flex flex-wrap items-center gap-3">%s</div>'
        '<button onclick="openReaderDrawer(1)" class="bg-acid-volt hover:bg-white text-obsidian '
        'px-4 py-2 font-bold uppercase transition flex items-center gap-1.5">'
        '<span>Read Dispatch</span><i class="fa-solid fa-arrow-right text-xs"></i></button>'
        "</div></div></div></article>"
        % (
            cat,
            tech_slot(2, "aspect-[4/3]", images),
            cat,
            story["read_minutes"],
            esc(story["headline"]),
            esc(story["deck"]),
            tech_paragraphs(
                story,
                "font-serif text-base sm:text-lg text-stone-300 leading-relaxed drop-cap",
                "font-serif text-base sm:text-lg text-stone-300 leading-relaxed",
            ),
            tech_sources(story["sources"], "text-acid-volt"),
        )
    )


SPLIT_STYLE = {
    2: ("vermilion", "bg-alabaster-card"),
    3: ("cobalt", "bg-alabaster"),
    4: ("cobalt", "bg-alabaster"),
    5: ("vermilion", "bg-alabaster-card"),
}


def tech_split(story, index, images, alone):
    accent_name, bg = SPLIT_STYLE[index]
    accent = "text-" + accent_name
    span = "lg:col-span-12" if alone else "lg:col-span-6"
    number = index + 1
    return (
        '<article id="dispatch-%02d" class="%s p-6 sm:p-10 flex flex-col justify-between %s">'
        "<div>"
        '<div class="flex items-center justify-between font-mono text-xs font-bold uppercase '
        'mb-3 text-stone-600"><span class="%s">%02d // %s</span>'
        '<span><i class="fa-regular fa-clock mr-1"></i>%d min read</span></div>'
        '<h3 class="font-display text-2xl sm:text-3xl font-extrabold leading-tight mb-3 '
        'hover:%s transition-colors cursor-pointer" onclick="openReaderDrawer(%d)">%s</h3>'
        '<p class="font-serif italic text-base sm:text-lg text-stone-700 leading-snug mb-4 '
        'border-l-4 border-%s pl-3">%s</p>'
        '<div class="my-4 bg-obsidian p-3 border border-stone-800">'
        '<div class="flex items-center justify-between font-mono text-[11px] text-stone-400 mb-2">'
        '<span class="text-acid-volt font-bold">PLATE %02d</span>'
        '<span class="uppercase truncate ml-3">%s</span></div>%s</div>%s</div>'
        '<div class="pt-4 border-t border-stone-300 flex flex-wrap items-center justify-between '
        'font-mono text-xs gap-3"><div class="flex flex-wrap items-center gap-3">%s</div>'
        '<button onclick="openReaderDrawer(%d)" class="bg-obsidian hover:bg-%s text-white '
        'px-3 py-1.5 font-bold uppercase transition">Read Story</button></div></article>'
        % (
            number,
            span,
            bg,
            accent,
            number,
            esc(story["category"].upper()),
            story["read_minutes"],
            accent,
            index,
            esc(story["headline"]),
            accent_name,
            esc(story["deck"]),
            number,
            esc(story["category"].upper()),
            tech_slot(number, "aspect-[16/9]", images),
            tech_paragraphs(
                story,
                "font-serif text-base leading-relaxed mb-4 drop-cap",
                "font-serif text-base leading-relaxed mb-4",
            ),
            tech_sources(story["sources"], accent),
            index,
            accent_name,
        )
    )


def tech_rows(stories, images):
    parts = []
    if len(stories) >= 1:
        parts.append(tech_lead(stories[0], images))
    if len(stories) >= 2:
        parts.append(tech_band(stories[1], images))
    for start, count in ((2, 2), (4, 2)):
        group = stories[start:start + count]
        if not group:
            continue
        cards = "".join(
            tech_split(story, start + offset, images, alone=len(group) == 1)
            for offset, story in enumerate(group)
        )
        parts.append(
            '<div class="grid grid-cols-1 lg:grid-cols-12 border-brutal-b divide-y '
            'lg:divide-y-0 lg:divide-x divide-obsidian bg-alabaster">' + cards + "</div>"
        )
    return "\n    ".join(parts)


def tech_ticker(stories):
    sequence = (
        '<span class="flex items-center text-acid-volt font-bold">'
        '<i class="fa-solid fa-bolt mr-2"></i> Today\'s Dispatches</span>'
        '<span class="text-stone-500">\u2022</span>'
    )
    for index, story in enumerate(stories):
        sequence += (
            '<span><strong class="text-white">%02d //</strong> %s</span>'
            '<span class="text-stone-500">\u2022</span>'
            % (index + 1, esc(story["headline"]))
        )
    return sequence + sequence


def tech_jump_links(stories):
    links = []
    for index, story in enumerate(stories):
        links.append(
            '<a href="#dispatch-%02d" title="%s" class="shrink-0 inline-flex items-baseline gap-2 leading-none '
            'hover:text-acid-volt transition">'
            '<span class="text-acid-volt">%02d</span><span>%s</span></a>'
            % (index + 1, esc(story["headline"]), index + 1, esc(story["category"].upper()))
        )
    half = '<span class="text-stone-600" aria-hidden="true">\u2022</span>'.join(links)
    if not half:
        return ""
    half += '<span class="text-stone-600" aria-hidden="true">\u2022</span>'
    return half + '<span class="contents" aria-hidden="true">' + half + "</span>"


def render_tech(data, images, template):
    meta = derive(data, images)
    stories = meta["stories"]
    text = template
    text = text.replace("[[title]]", esc(meta["title"] or "THE TECHNOLOGY DESK"))
    text = text.replace("[[date]]", esc(meta["date"]))
    text = text.replace("[[short_date]]", esc(tab_short_date(meta["date"])))
    text = text.replace(
        "[[short_title]]", esc(tab_short_title(meta["title"] or "THE TECHNOLOGY DESK"))
    )
    text = text.replace("[[subtitle]]", esc(meta["subtitle"]))
    text = text.replace("[[story_count]]", str(len(stories)))
    text = text.replace("[[source_count]]", str(meta["source_count"]))
    text = text.replace("[[source_names]]", esc(meta["source_names"]))
    text = text.replace("[[stories_json]]", stories_json_payload(stories, world=False))
    note = meta["note"]
    note_html = ""
    if isinstance(note, str) and note.strip():
        note_html = (
            '<div class="px-4 py-2 border-t border-obsidian font-mono text-xs italic '
            'text-center">%s</div>' % esc(note.strip())
        )
    text = fill_marker(text, "<!-- NOTE -->", note_html)
    text = fill_marker(text, "<!-- TICKER -->", tech_ticker(stories))
    text = fill_marker(text, "<!-- JUMP_LINKS -->", tech_jump_links(stories))
    text = fill_marker(text, "<!-- ROWS -->", tech_rows(stories, images))
    if "[[" in text or re.search(r"<!--[^>]*-->", text):
        raise BuildError("tech template still contains unresolved placeholders")
    return text


# ---------------------------------------------------------------- archive


def save_atomic(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".html")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        os.chmod(temp_name, 0o644)
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def head_of(page):
    match = re.search(r"<!DOCTYPE html>.*?</head>", page, re.S | re.I)
    if not match:
        raise BuildError("template has no complete head")
    return match.group(0)


def archive_title(head, title):
    return re.sub(r"<title>.*?</title>", "<title>%s</title>" % esc(title), head, count=1, flags=re.S)


def scan_editions(root):
    found = []
    if not root.is_dir():
        return found
    for month_dir in root.iterdir():
        if not month_dir.is_dir() or not re.match(r"^\d{4}-[A-Za-z]+$", month_dir.name):
            continue
        for day_dir in month_dir.iterdir():
            if not day_dir.is_dir() or not re.match(r"^\d{4}-\d{2}-\d{2}$", day_dir.name):
                continue
            edition = day_dir / "edition.html"
            if edition.is_file():
                try:
                    found.append((datetime.strptime(day_dir.name, "%Y-%m-%d").date(), month_dir.name, edition))
                except ValueError:
                    continue
    found.sort(key=lambda item: item[0], reverse=True)
    return found


def edition_facts(page):
    facts = {"headline": "", "deck": "", "count": 0, "image": "", "category": "", "subtitle": ""}
    sub = re.search(r'class="masthead-subtitle">(.*?)</p>', page, re.S) or re.search(
        r'font-headline italic">&ldquo;(.*?)&rdquo;</div>', page, re.S)
    if sub:
        facts["subtitle"] = html.unescape(re.sub(r"<[^>]+>", "", sub.group(1))).strip()
    match = re.search(
        r'<script type="application/json" id="stories-data">(.*?)</script>', page, re.S
    )
    if match:
        try:
            stories = json.loads(match.group(1))
        except json.JSONDecodeError:
            stories = None
        if isinstance(stories, list) and stories:
            lead = stories[0] if isinstance(stories[0], dict) else {}
            facts["headline"] = str(lead.get("headline") or lead.get("title") or "")
            facts["deck"] = str(lead.get("deck") or "")
            facts["category"] = str(lead.get("category") or "")
            facts["count"] = len(stories)
    if not facts["count"]:
        facts["count"] = len(re.findall(r"<article\b", page, re.I))
    if not facts["headline"]:
        heading = re.search(r"<h[12][^>]*>(.*?)</h[12]>", page, re.S | re.I)
        if heading:
            facts["headline"] = re.sub(r"<[^>]+>", "", heading.group(1)).strip()
    image = re.search(r'data-story="1"[^>]*>\s*<img[^>]+src="([^"]+)"', page, re.I)
    if image:
        facts["image"] = image.group(1)
    else:
        first = re.search(r'<img[^>]+src="([^"]+)"', page, re.I)
        if first:
            facts["image"] = first.group(1)
    return facts


def human_date(day):
    return "%s, %d %s %d" % (day.strftime("%A"), day.day, day.strftime("%B"), day.year)


def month_label(day):
    return "%s %d" % (day.strftime("%B"), day.year)


def edition_groups(editions):
    groups = []
    for day, month_folder, path in editions:
        key = (day.year, day.month, month_label(day))
        if not groups or groups[-1][0] != key:
            groups.append((key, []))
        groups[-1][1].append((day, month_folder, path))
    return groups


def render_world_index(root, template):
    head = archive_title(head_of(template), PROFILES["world"]["index_title"])
    editions = scan_editions(root)
    sections = []
    for (year, month, label), group in edition_groups(editions):
        cards = []
        for day, month_folder, path in group:
            page = path.read_text(encoding="utf-8")
            facts = edition_facts(page)
            if facts["image"]:
                plate = (
                    '<div class="editorial-plate aspect-[16/9] w-full" style="border:0">'
                    '<img src="%s" alt="" loading="lazy"></div>' % esc(facts["image"])
                )
            else:
                plate = '<div class="editorial-plate aspect-[16/9] w-full" style="border:0"></div>'
            cards.append(
                '<a href="%s/edition.html" class="group block bg-paper-dark/40 border border-stone-300 '
                'rounded overflow-hidden hover:border-accent hover:shadow-lg transition">%s'
                '<div class="p-4"><div class="font-sans text-xs font-bold uppercase tracking-wider '
                'text-accent">%s</div><h3 class="font-headline text-xl font-bold leading-tight text-ink '
                'group-hover:text-accent transition-colors mt-1 mb-2">%s</h3>'
                '<p class="font-body italic text-sm text-stone-700 line-clamp-2">%s</p>'
                '<div class="flex justify-between border-t border-stone-300 pt-2 mt-3 text-xs font-sans '
                'text-stone-600"><span>%d %s</span><span class="text-accent font-semibold">'
                "Read edition \u2192</span></div></div></a>"
                % (
                    esc("%s/%s" % (month_folder, day.isoformat())),
                    plate,
                    esc(human_date(day)),
                    esc(facts["headline"]),
                    esc(facts["deck"]),
                    facts["count"],
                    plural(facts["count"], "story", "stories"),
                )
            )
        sections.append(
            '  <section class="mt-10"><h2 class="font-masthead text-2xl sm:text-3xl font-bold '
            'uppercase tracking-wide text-ink pb-2 mb-6 border-b border-ink flex items-baseline '
            'justify-between">%s <span class="font-sans text-xs font-semibold tracking-wider '
            'text-stone-500">%d %s</span></h2><div class="grid grid-cols-1 md:grid-cols-2 '
            'lg:grid-cols-3 gap-6">%s</div></section>'
            % (esc(label), len(group), plural(len(group), "edition"), "".join(cards))
        )
    total = len(editions)
    body = (
        '\n<body class="min-h-screen flex flex-col font-body selection:bg-accent selection:text-white">'
        '\n<main class="max-w-7xl mx-auto w-full px-3 sm:px-6 my-4 sm:my-8 flex-grow">'
        '\n<div class="print-page bg-paper-card border border-stone-300 shadow-xl p-4 sm:p-8 md:p-10 relative">'
        '\n  <div class="pb-5 border-b-4 border-double border-ink">'
        '\n    <div class="flex flex-col sm:flex-row items-center justify-between gap-1 py-2 '
        'border-b border-ink font-sans text-[11px] sm:text-xs font-semibold uppercase '
        'tracking-[0.18em] text-ink"><div>Edition Archive</div><div>%d %s</div></div>'
        '\n    <div class="text-center py-6 sm:py-8"><h1 class="font-masthead text-4xl sm:text-6xl '
        'md:text-7xl lg:text-8xl font-extrabold tracking-tight text-ink uppercase leading-none">'
        'THE WORLD DESK</h1></div>'
        '\n    <div class="flex items-center gap-3 sm:gap-5"><span class="flex-1 border-t border-ink" '
        'aria-hidden="true"></span><span class="whitespace-nowrap font-headline italic text-base '
        'sm:text-lg text-ink-light">Every daily edition, newest first</span>'
        '<span class="flex-1 border-t border-ink" aria-hidden="true"></span></div>'
        "\n  </div>\n%s"
        '\n  <footer class="mt-12 pt-6 border-t border-stone-300 font-sans text-xs text-stone-600 '
        'text-center"><span class="font-bold text-ink font-masthead tracking-wider uppercase '
        'text-sm">THE WORLD DESK</span><span class="mx-2">\u2022</span>Published Daily</footer>'
        "\n</div>\n</main>\n</body>\n</html>\n"
    ) % (total, plural(total, "edition"), "\n".join(sections))
    return head + body


def render_tech_index(root, template):
    head = archive_title(head_of(template), PROFILES["tech"]["index_title"])
    editions = scan_editions(root)
    sections = []
    for (year, month, label), group in edition_groups(editions):
        cards = []
        for day, month_folder, path in group:
            page = path.read_text(encoding="utf-8")
            facts = edition_facts(page)
            if facts["image"]:
                plate = (
                    '<div class="editorial-plate aspect-[16/9] w-full border-brutal-b">'
                    '<img src="%s" alt="" loading="lazy"></div>' % esc(facts["image"])
                )
            else:
                plate = '<div class="editorial-plate aspect-[16/9] w-full border-brutal-b"></div>'
            deck = ""
            if facts["deck"]:
                deck = (
                    '<p class="font-serif italic text-sm text-stone-700 line-clamp-2">%s</p>'
                    % esc(facts["deck"])
                )
            cards.append(
                '<a href="%s/edition.html" class="group block border-brutal bg-alabaster-card '
                'transition hover:-translate-x-0.5 hover:-translate-y-0.5 '
                'hover:shadow-[6px_6px_0px_0px_rgba(13,15,18,1)]">%s<div class="p-4">'
                '<div class="font-mono text-xs font-bold uppercase tracking-wider text-cobalt">%s</div>'
                '<h3 class="font-display text-xl font-extrabold leading-tight mt-1 mb-2 '
                'group-hover:text-cobalt transition-colors">%s</h3>%s'
                '<div class="flex justify-between border-t border-stone-300 pt-2 mt-3 font-mono '
                'text-xs text-stone-600"><span>%d %s</span><span class="text-cobalt font-bold">'
                "Read edition \u2192</span></div></div></a>"
                % (
                    esc("%s/%s" % (month_folder, day.isoformat())),
                    plate,
                    esc(human_date(day)),
                    esc(facts["headline"]),
                    deck,
                    facts["count"],
                    plural(facts["count"], "dispatch", "dispatches"),
                )
            )
        sections.append(
            '<section><h2 class="flex items-center justify-between bg-obsidian text-acid-volt '
            'font-mono text-sm font-bold uppercase tracking-wider px-4 py-2 mb-6"><span>%s</span>'
            '<span class="text-stone-400">%d %s</span></h2><div class="grid grid-cols-1 '
            'md:grid-cols-2 lg:grid-cols-3 gap-6">%s</div></section>'
            % (esc(label), len(group), plural(len(group), "edition"), "".join(cards))
        )
    total = len(editions)
    body = (
        '\n<body class="min-h-screen flex flex-col font-serif selection:bg-acid-volt '
        'selection:text-obsidian"><div class="max-w-[1440px] mx-auto w-full px-2 sm:px-6 my-4 '
        'flex-grow"><div class="bg-alabaster-card border-brutal shadow-[8px_8px_0px_0px_rgba'
        '(13,15,18,1)] overflow-hidden"><header class="border-brutal-b bg-alabaster">'
        '<div class="flex flex-col sm:flex-row items-center justify-between gap-1 px-4 py-2 '
        'border-brutal-b text-xs font-mono font-bold uppercase tracking-wider"><span>Edition '
        'Archive</span><span>%d %s</span></div><div class="px-4 sm:px-8 py-8 sm:py-12 '
        'border-brutal-b text-center"><h1 class="font-display text-5xl sm:text-7xl md:text-8xl '
        'lg:text-9xl font-extrabold tracking-tighter text-obsidian uppercase leading-none">'
        'THE TECHNOLOGY DESK</h1></div><div class="px-4 py-3 bg-obsidian text-alabaster font-mono '
        'text-xs uppercase tracking-wider text-center">Every daily edition, newest first</div>'
        '</header><main class="p-4 sm:p-8 space-y-10">%s</main>'
        '<footer class="border-brutal-t bg-obsidian text-stone-400 px-8 py-6 font-mono text-[11px] '
        'flex flex-col sm:flex-row justify-between items-center gap-2"><span class="font-display '
        'text-base font-bold text-white uppercase">THE TECHNOLOGY DESK</span>'
        "<span>Published daily</span></footer></div></div></body>\n</html>\n"
    ) % (total, plural(total, "edition"), "\n".join(sections))
    return head + body


# ---------------------------------------------------------------- main


def build(profile, edition_path, images_path, out_dir=None):
    settings = PROFILES[profile]
    home = Path(out_dir or os.environ.get("NEWSPAPER_HOME") or DEFAULT_HOME).expanduser()
    root = (home / settings["folder"]).resolve()
    template_path = Path(settings["template"])
    if not template_path.is_file():
        raise BuildError("template not found: %s" % template_path)
    template = template_path.read_text(encoding="utf-8")

    data = read_json(edition_path, "edition")
    images = normalise_images(read_json(images_path, "images"))

    day = parse_edition_date(data.get("date") if isinstance(data, dict) else None)
    folder = root / ("%d-%s" % (day.year, day.strftime("%B"))) / day.isoformat()
    try:
        folder.resolve().relative_to(root)
    except ValueError:
        raise BuildError("archive path escapes the archive root")

    if profile == "world":
        page = render_world(data, images, template)
        index_render = render_world_index
    else:
        page = render_tech(data, images, template)
        index_render = render_tech_index

    edition_file = folder / "edition.html"
    save_atomic(edition_file, themify(page))
    save_atomic(root / "index.html", themify(index_render(root, template)))
    return edition_file


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build and archive a newspaper edition.")
    parser.add_argument("--profile", required=True, choices=sorted(PROFILES))
    parser.add_argument("--edition-json", required=True)
    parser.add_argument("--images-json", required=True)
    parser.add_argument("--out", default=None, help="archive folder (default: NEWSPAPER_HOME or ~/busy-agents/newspapers)")
    args = parser.parse_args(argv)

    try:
        edition_file = build(args.profile, args.edition_json, args.images_json, args.out)
    except BuildError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    except Exception as exc:  # unexpected failures still leave no partial files
        print("error: %s" % exc, file=sys.stderr)
        return 1
    print(edition_file)
    return 0


if __name__ == "__main__":
    sys.exit(main())
