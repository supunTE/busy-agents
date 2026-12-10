#!/usr/bin/env python3
"""Theme kit: give any generated HTML page both a light and a dark mode.

themify(html) returns the page with:
  * an early <head> script that applies the saved choice (system / light / dark,
    localStorage key "work-brief-theme") before the page paints,
  * a generated stylesheet that maps every colour the page uses to its
    counterpart in the other mode (Tailwind arbitrary and named colour classes,
    and colours inside <style> blocks),
  * a small floating toggle button (system -> light -> dark).

The page's own design stays its default mode: a light page gains a dark mode
(rules under html.ob-dark), a dark page gains a light mode (rules under
html.ob-light). Running themify twice replaces the earlier block (idempotent).

Standard library only. CLI: theme_kit.py FILE [FILE ...]  (rewrites in place)
"""
import colorsys
import re
import sys

MARK_START = "<!--work-brief-theme:start-->"
MARK_END = "<!--work-brief-theme:end-->"
BTN_START = "<!--work-brief-theme-btn:start-->"
BTN_END = "<!--work-brief-theme-btn:end-->"
VERSION = "1"

TW = {
    "white": "#ffffff", "black": "#000000",
    "stone": ["#fafaf9", "#f5f5f4", "#e7e5e4", "#d6d3d1", "#a8a29e", "#78716c", "#57534e", "#44403c", "#292524", "#1c1917", "#0c0a09"],
    "gray": ["#f9fafb", "#f3f4f6", "#e5e7eb", "#d1d5db", "#9ca3af", "#6b7280", "#4b5563", "#374151", "#1f2937", "#111827", "#030712"],
    "slate": ["#f8fafc", "#f1f5f9", "#e2e8f0", "#cbd5e1", "#94a3b8", "#64748b", "#475569", "#334155", "#1e293b", "#0f172a", "#020617"],
    "zinc": ["#fafafa", "#f4f4f5", "#e4e4e7", "#d4d4d8", "#a1a1aa", "#71717a", "#52525b", "#3f3f46", "#27272a", "#18181b", "#09090b"],
    "neutral": ["#fafafa", "#f5f5f5", "#e5e5e5", "#d4d4d4", "#a3a3a3", "#737373", "#525252", "#404040", "#262626", "#171717", "#0a0a0a"],
    "red": ["#fef2f2", "#fee2e2", "#fecaca", "#fca5a5", "#f87171", "#ef4444", "#dc2626", "#b91c1c", "#991b1b", "#7f1d1d", "#450a0a"],
    "orange": ["#fff7ed", "#ffedd5", "#fed7aa", "#fdba74", "#fb923c", "#f97316", "#ea580c", "#c2410c", "#9a3412", "#7c2d12", "#431407"],
    "amber": ["#fffbeb", "#fef3c7", "#fde68a", "#fcd34d", "#fbbf24", "#f59e0b", "#d97706", "#b45309", "#92400e", "#78350f", "#451a03"],
    "yellow": ["#fefce8", "#fef9c3", "#fef08a", "#fde047", "#facc15", "#eab308", "#ca8a04", "#a16207", "#854d0e", "#713f12", "#422006"],
    "green": ["#f0fdf4", "#dcfce7", "#bbf7d0", "#86efac", "#4ade80", "#22c55e", "#16a34a", "#15803d", "#166534", "#14532d", "#052e16"],
    "emerald": ["#ecfdf5", "#d1fae5", "#a7f3d0", "#6ee7b7", "#34d399", "#10b981", "#059669", "#047857", "#065f46", "#064e3b", "#022c22"],
    "teal": ["#f0fdfa", "#ccfbf1", "#99f6e4", "#5eead4", "#2dd4bf", "#14b8a6", "#0d9488", "#0f766e", "#115e59", "#134e4a", "#042f2e"],
    "sky": ["#f0f9ff", "#e0f2fe", "#bae6fd", "#7dd3fc", "#38bdf8", "#0ea5e9", "#0284c7", "#0369a1", "#075985", "#0c4a6e", "#082f49"],
    "blue": ["#eff6ff", "#dbeafe", "#bfdbfe", "#93c5fd", "#60a5fa", "#3b82f6", "#2563eb", "#1d4ed8", "#1e40af", "#1e3a8a", "#172554"],
    "indigo": ["#eef2ff", "#e0e7ff", "#c7d2fe", "#a5b4fc", "#818cf8", "#6366f1", "#4f46e5", "#4338ca", "#3730a3", "#312e81", "#1e1b4b"],
    "violet": ["#f5f3ff", "#ede9fe", "#ddd6fe", "#c4b5fd", "#a78bfa", "#8b5cf6", "#7c3aed", "#6d28d9", "#5b21b6", "#4c1d95", "#2e1065"],
    "rose": ["#fff1f2", "#ffe4e6", "#fecdd3", "#fda4af", "#fb7185", "#f43f5e", "#e11d48", "#be123c", "#9f1239", "#881337", "#4c0519"],
}
SHADES = [50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950]

PROP = {
    "bg": ("background-color", "bg"), "text": ("color", "text"),
    "border": ("border-color", "border"), "border-t": ("border-top-color", "border"),
    "border-b": ("border-bottom-color", "border"), "border-l": ("border-left-color", "border"),
    "border-r": ("border-right-color", "border"), "border-x": ("border-left-color", "border"),
    "border-y": ("border-top-color", "border"), "divide": ("border-color", "border"),
    "ring": ("--tw-ring-color", "border"), "outline": ("outline-color", "border"),
    "decoration": ("text-decoration-color", "text"), "fill": ("fill", "text"),
    "stroke": ("stroke", "text"), "placeholder": ("color", "text"),
}
VARIANTS = {"hover": ":hover", "focus": ":focus", "focus-visible": ":focus-visible", "active": ":active"}
MEDIA = {"sm": "640px", "md": "768px", "lg": "1024px", "xl": "1280px"}

ARB_RE = re.compile(r'(?<![\w\-\[])((?:[a-z][a-z0-9-]*:)*)(bg|text|border(?:-[tblrxy])?|divide|ring|outline|decoration|fill|stroke|placeholder)-\[#([0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})\](?:/(\d{1,3}))?(?![\w\-\]])')
NAMED_RE = re.compile(r'(?<![\w\-\[])((?:[a-z][a-z0-9-]*:)*)(bg|text|border(?:-[tblrxy])?|divide|ring|outline|decoration|fill|stroke|placeholder)-(white|black|' + "|".join(k for k in TW if k not in ("white", "black")) + r')(?:-(50|100|200|300|400|500|600|700|800|900|950))?(?:/(\d{1,3}))?(?![\w\-\]])')
HEX_RE = re.compile(r'#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\b')
RGBA_RE = re.compile(r'rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(?:,\s*([0-9.]+)\s*)?\)')


# ---------------------------------------------------------------- colour maths

def hex_rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def rgb_hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c * 255))) for c in rgb)


def _hls(rgb):
    return colorsys.rgb_to_hls(*rgb)


def _from(h, l, s):
    return colorsys.hls_to_rgb(h, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))


def map_rgb(rgb, role, to_dark):
    h, l, s = _hls(rgb)
    chroma = max(rgb) - min(rgb)
    sat = s > 0.25 and 0.12 < l < 0.92
    if to_dark:
        if role == "bg":
            if l >= 0.80:
                if chroma >= 0.06:  # visibly tinted (chips, notes): keep a dark tint
                    return _from(h, 0.08 + (l - 0.80) * 0.40, min(s, 0.55) * 0.55)
                return _from(h, 0.06 + (l - 0.80) * 0.45, 0.0 if chroma < 0.02 else 0.06)
            if l < 0.28:
                return _from(h, max(l, 0.10) + 0.02, s * 0.9)
            if chroma > 0.35:
                return rgb
            return _from(h, l * 0.65, s * 0.9)
        if role == "text":
            if l < 0.58:
                if sat:
                    return _from(h, max(0.64, min(0.80, 1 - l * 0.6)), min(1, s * 1.05))
                return _from(h, max(0.62, 1 - l * 0.85), s * 0.6)
            return rgb
        if role == "border":
            if l >= 0.58:
                return _from(h, 0.17 + (1 - l) * 0.40, (min(s, 0.6) * 0.5) if chroma >= 0.08 else (0.0 if chroma < 0.02 else 0.06))
            return _from(h, max(0.30, l), s)
        return rgb
    # to light
    if role == "bg":
        if l <= 0.30:
            return _from(h, 0.975 - l * 0.30, s * (0.5 if sat else 0.35))
        if l >= 0.85:
            return _from(h, max(0.12, 1.02 - l), s)
        return _from(h, min(0.92, l + (1 - l) * 0.55), s * 0.8)
    if role == "text":
        if l > 0.50:
            if sat:
                return _from(h, max(0.26, min(0.40, 1 - l * 0.75)), s)
            return _from(h, max(0.08, min(0.42, (1 - l) * 0.9 + 0.06)), s * 0.6)
        # dark text on a dark page only sits on bright accents; keep it
        return rgb
    if role == "border":
        if l <= 0.45:
            return _from(h, 0.86 - l * 0.30, s * 0.5)
        return _from(h, min(0.80, l + 0.15), s * 0.6)
    return rgb


def map_hex(hx, role, to_dark):
    return rgb_hex(map_rgb(hex_rgb(hx), role, to_dark))


def map_rgba(m, role, to_dark):
    r, g, b = (int(m.group(i)) / 255 for i in (1, 2, 3))
    a = float(m.group(4)) if m.group(4) is not None else 1.0
    _, l, _ = _hls((r, g, b))
    if role == "shadow":
        if l < 0.5:
            return "rgba(0,0,0,%.3g)" % min(0.65, a * (2.4 if to_dark else 0.45))
        return "rgba(255,255,255,%.3g)" % (a * (0.06 if to_dark else 1.0))
    if a < 0.999 and ((to_dark and l > 0.7) or (not to_dark and l < 0.3)):
        # translucent overlay: faint ones are highlights that also work in the
        # other mode; strong ones are glare that must fade.
        if a < 0.3:
            return m.group(0)
        nr = map_rgb((r, g, b), role, to_dark)
        return "rgba(%d,%d,%d,%.3g)" % (round(nr[0] * 255), round(nr[1] * 255), round(nr[2] * 255), a * 0.15)
    nr = map_rgb((r, g, b), role, to_dark)
    if a >= 0.999:
        return rgb_hex(nr)
    return "rgba(%d,%d,%d,%.3g)" % (round(nr[0] * 255), round(nr[1] * 255), round(nr[2] * 255), a)


# ---------------------------------------------------------------- detection

def page_is_dark(html):
    m = re.search(r'<body[^>]*class="([^"]*)"', html)
    if m:
        for cls in m.group(1).split():
            mm = ARB_RE.fullmatch(cls) if ARB_RE.fullmatch(cls) else None
            if mm and mm.group(2) == "bg":
                return _hls(hex_rgb(mm.group(3)))[1] < 0.4
            nm = NAMED_RE.fullmatch(cls)
            if nm and nm.group(2) == "bg":
                hx = named_hex(nm.group(3), nm.group(4))
                if hx:
                    return _hls(hex_rgb(hx))[1] < 0.4
    cvars = {}
    for style in re.findall(r'<style[^>]*>(.*?)</style>', html, re.S):
        for name, val in re.findall(r'(--[\w-]+)\s*:\s*([^;}]+)', style):
            cvars.setdefault(name, val.strip())
    for style in re.findall(r'<style[^>]*>(.*?)</style>', html, re.S):
        for sel, body in re.findall(r'([^{}]+)\{([^{}]*)\}', style):
            sels = [x.strip() for x in sel.split(",")]
            if any(x in ("body", "html", ":root") for x in sels):
                mm = re.search(r'background(?:-color)?\s*:\s*([^;]+)', body)
                if mm:
                    bgv = re.sub(r'var\((--[\w-]+)[^)]*\)', lambda v: cvars.get(v.group(1), ''), mm.group(1))
                    cm = HEX_RE.search(bgv)
                    if cm:
                        return _hls(hex_rgb(cm.group(0)))[1] < 0.4
                    rm = RGBA_RE.search(bgv)
                    if rm:
                        return _hls(tuple(int(rm.group(i)) / 255 for i in (1, 2, 3)))[1] < 0.4
    return False


def named_hex(name, shade):
    if name in ("white", "black"):
        return TW[name]
    if not shade:
        return None
    return TW[name][SHADES.index(int(shade))]


# ---------------------------------------------------------------- css generation

def esc(cls):
    return re.sub(r'([\[\]#/:.%()!,])', r'\\\1', cls)


def rule_for_class(full, variants, prefix, color_hex, alpha, scope, to_dark):
    prop, role = PROP[prefix]
    mapped = map_hex(color_hex, role, to_dark)
    if alpha is not None:
        r, g, b = hex_rgb(mapped)
        val = "rgba(%d,%d,%d,%.3g)" % (round(r * 255), round(g * 255), round(b * 255), int(alpha) / 100)
    else:
        val = mapped
    sel = "." + esc(full)
    media = None
    pseudo = ""
    for v in [v for v in variants.split(":") if v]:
        if v in VARIANTS:
            pseudo += VARIANTS[v]
        elif v in MEDIA:
            media = MEDIA[v]
        elif v == "group-hover":
            sel = ".group:hover " + sel
        elif v == "group-open":
            sel = ".group[open] " + sel
        elif v in ("selection", "dark", "print", "before", "after", "first", "last", "odd", "even", "disabled"):
            return None
        else:
            return None
    if prefix == "divide":
        target = "%s %s%s > :not([hidden]) ~ :not([hidden])" % (scope, sel, pseudo)
    elif prefix == "placeholder":
        target = "%s %s%s::placeholder" % (scope, sel, pseudo)
    else:
        target = "%s %s%s" % (scope, sel, pseudo)
    extra = ""
    if prefix == "border-x":
        extra = "border-right-color:%s;" % val
    if prefix == "border-y":
        extra = "border-bottom-color:%s;" % val
    css = "%s{%s:%s;%s}" % (target, prop, val, extra)
    if media:
        css = "@media (min-width:%s){%s}" % (media, css)
    return css


CFG_RE = re.compile(r'colors\s*:\s*\{([^{}]*)\}')
PAIR_RE = re.compile(r'([\'"]?)([A-Za-z][\w-]*)\1\s*:\s*[\'"](#[0-9A-Fa-f]{3,6})[\'"]')


def custom_colors(html):
    cols = {}
    for cfg in re.findall(r'tailwind\.config\s*=\s*(.*?)</script>', html, re.S):
        for block in CFG_RE.findall(cfg):
            for _q, name, hx in PAIR_RE.findall(block):
                cols[name] = hx
    return cols


def custom_rules(html, scope, to_dark, seen):
    cols = custom_colors(html)
    if not cols:
        return []
    names = "|".join(re.escape(n) for n in sorted(cols, key=len, reverse=True))
    rx = re.compile(r'(?<![\w\-\[])((?:[a-z][a-z0-9-]*:)*)(bg|text|border(?:-[tblrxy])?|divide|ring|outline|decoration|fill|stroke|placeholder)-(' + names + r')(?:/(\d{1,3}))?(?![\w\-\]])')
    out = []
    for m in rx.finditer(html):
        full = m.group(0)
        if full in seen:
            continue
        seen.add(full)
        r = rule_for_class(full, m.group(1), m.group(2), cols[m.group(3)], m.group(4), scope, to_dark)
        if r:
            out.append(r)
    return out


def class_rules(html, scope, to_dark):
    out, seen = [], set()
    out.extend(custom_rules(html, scope, to_dark, seen))
    for m in ARB_RE.finditer(html):
        full = m.group(0)
        if full in seen:
            continue
        seen.add(full)
        r = rule_for_class(full, m.group(1), m.group(2), m.group(3), m.group(4), scope, to_dark)
        if r:
            out.append(r)
    for m in NAMED_RE.finditer(html):
        full = m.group(0)
        if full in seen:
            continue
        hx = named_hex(m.group(3), m.group(4))
        if not hx:
            continue
        seen.add(full)
        r = rule_for_class(full, m.group(1), m.group(2), hx, m.group(5), scope, to_dark)
        if r:
            out.append(r)
    return out


def role_of(prop):
    p = prop.strip().lower()
    if p.startswith("background"):
        return "bg"
    if "shadow" in p:
        return "shadow"
    if p.startswith("border") or p.startswith("outline") or p == "column-rule-color":
        return "border"
    if p in ("color", "fill", "stroke", "caret-color", "text-decoration-color", "-webkit-text-fill-color"):
        return "text"
    return None


def var_role(name):
    n = name.lower()
    if any(k in n for k in ("ink", "text", "fg", "fore", "subtle", "muted", "faint", "accent", "link", "title", "heading")):
        return "text"
    if any(k in n for k in ("bg", "card", "paper", "surface", "back", "canvas", "panel", "page", "sheet")):
        return "bg"
    if any(k in n for k in ("line", "border", "rule", "divider", "edge", "stroke")):
        return "border"
    if "shadow" in n:
        return "shadow"
    return "text"


def map_value(value, role, to_dark):
    v = HEX_RE.sub(lambda m: map_hex(m.group(0), role, to_dark), value)
    v = RGBA_RE.sub(lambda m: map_rgba(m, role, to_dark), v)
    return v


def scope_selector(sel, scope):
    out = []
    for s in sel.split(","):
        s = s.strip()
        if not s:
            continue
        if s in ("html", ":root"):
            out.append(scope)
        elif s.startswith("html"):
            out.append(scope + s[4:])
        elif s.startswith("body"):
            out.append(scope + " " + s)
        else:
            out.append(scope + " " + s)
    return ",".join(out)


def style_rules(html, scope, to_dark):
    out = []
    blocks = re.findall(r'<style(?![^>]*data-ob-theme)[^>]*>(.*?)</style>', html, re.S)
    for css in blocks:
        css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
        out.extend(_rules_from_css(css, scope, to_dark))
    return out


def _rules_from_css(css, scope, to_dark):
    out = []
    i = 0
    n = len(css)
    while i < n:
        j = css.find("{", i)
        if j < 0:
            break
        head = css[i:j].strip()
        depth, k = 1, j + 1
        while k < n and depth:
            if css[k] == "{":
                depth += 1
            elif css[k] == "}":
                depth -= 1
            k += 1
        body = css[j + 1:k - 1]
        i = k
        if head.startswith("@media"):
            inner = _rules_from_css(body, scope, to_dark)
            if inner:
                out.append("%s{%s}" % (head, "".join(inner)))
            continue
        if head.startswith("@"):
            continue
        decls = []
        for decl in body.split(";"):
            if ":" not in decl:
                continue
            prop, val = decl.split(":", 1)
            role = role_of(prop) if not prop.strip().startswith("--") else var_role(prop.strip())
            if to_dark and role == "border" and "var(--" in val:
                # borders drawn in a text colour turn bright in dark mode: soften them
                soft = re.sub(r'var\((--[\w-]+)\)', lambda v: ("color-mix(in srgb, var(%s) 30%%, transparent)" % v.group(1)) if var_role(v.group(1)) == "text" else v.group(0), val)
                if soft != val:
                    decls.append("%s:%s" % (prop.strip(), soft.strip()))
                continue
            if not role or not (HEX_RE.search(val) or RGBA_RE.search(val)):
                continue
            nv = map_value(val, role, to_dark)
            if nv != val:
                decls.append("%s:%s" % (prop.strip(), nv.strip()))
        if re.search(r'(?:background-blend-mode|mix-blend-mode)\s*:\s*multiply', body) and to_dark:
            decls.append("background-blend-mode:normal" if "background-blend-mode" in body else "mix-blend-mode:normal")
        if re.search(r'(?:background-blend-mode|mix-blend-mode)\s*:\s*screen', body) and not to_dark:
            decls.append("background-blend-mode:normal" if "background-blend-mode" in body else "mix-blend-mode:normal")
        if decls:
            out.append("%s{%s}" % (scope_selector(head, scope), ";".join(decls)))
    return out


# ---------------------------------------------------------------- assembly

INIT_JS = """(function(){var d=document.documentElement,K='work-brief-theme',B=%s;function f(){var t='system';try{t=localStorage.getItem(K)||'system'}catch(e){}var dk=t==='dark'||(t==='system'&&window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches);d.classList.toggle('ob-dark',dk&&!B);d.classList.toggle('ob-light',!dk&&B);d.style.colorScheme=dk?'dark':'light';d.setAttribute('data-ob-theme',t)}f();window.__obTheme=f;try{matchMedia('(prefers-color-scheme: dark)').addEventListener('change',f)}catch(e){}})();"""

BTN_CSS = """#ob-theme-btn{position:fixed;right:16px;bottom:16px;z-index:9999;width:40px;height:40px;border-radius:9999px;display:flex;align-items:center;justify-content:center;cursor:pointer;border:1px solid rgba(128,118,104,.45);background:rgba(252,251,247,.86);color:#3A332C;box-shadow:0 4px 14px rgba(0,0,0,.18);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);transition:transform .15s ease}
#ob-theme-btn:hover{transform:translateY(-1px)}#ob-theme-btn:focus-visible{outline:2px solid #C9A255;outline-offset:2px}
html.ob-dark #ob-theme-btn,html[data-ob-base=dark]:not(.ob-light) #ob-theme-btn{background:rgba(38,33,28,.86);color:#EDE6DA;border-color:rgba(160,148,130,.35)}
#ob-theme-btn svg{width:18px;height:18px}#ob-theme-btn .i{display:none}
html[data-ob-theme=system] #ob-theme-btn .i-system,html[data-ob-theme=light] #ob-theme-btn .i-light,html[data-ob-theme=dark] #ob-theme-btn .i-dark{display:block}
@media print{#ob-theme-btn{display:none!important}}"""

BTN_HTML = """<button type="button" id="ob-theme-btn" aria-label="Colour theme" title="Theme: system / light / dark"><svg class="i i-system" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></svg><svg class="i i-light" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg><svg class="i i-dark" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z"/></svg></button><script>(function(){var b=document.getElementById('ob-theme-btn');if(!b)return;var o=['system','light','dark'],N={system:'Theme: follows your system',light:'Theme: light',dark:'Theme: dark'};function lab(){var t=document.documentElement.getAttribute('data-ob-theme')||'system';b.title=N[t]+' (click to change)';b.setAttribute('aria-label',N[t])}lab();b.addEventListener('click',function(){var t=document.documentElement.getAttribute('data-ob-theme')||'system';var n=o[(o.indexOf(t)+1)%3];try{localStorage.setItem('work-brief-theme',n)}catch(e){}window.__obTheme&&window.__obTheme();lab()})})();</script>"""


FIX_JS = """(function(){var D=document;function P(s){var m=/rgba?\\(([^)]+)\\)/.exec(s);if(!m)return null;var p=m[1].split(/[\\s,\\/]+/).filter(Boolean).map(Number);return [p[0],p[1],p[2],p.length>3?p[3]:1]}
function L(c){function f(v){v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)}return .2126*f(c[0])+.7152*f(c[1])+.0722*f(c[2])}
function R(a,b){var x=L(a),y=L(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)}
function M(t,b){var a=t[3];return [t[0]*a+b[0]*(1-a),t[1]*a+b[1]*(1-a),t[2]*a+b[2]*(1-a),1]}
function H(c){var r=c[0]/255,g=c[1]/255,b=c[2]/255,mx=Math.max(r,g,b),mn=Math.min(r,g,b),h=0,s=0,l=(mx+mn)/2;if(mx!==mn){var d=mx-mn;s=l>.5?d/(2-mx-mn):d/(mx+mn);h=mx===r?(g-b)/d+(g<b?6:0):mx===g?(b-r)/d+2:(r-g)/d+4;h/=6}return [h,s,l]}
function C(h,s,l){function q(p,q,t){if(t<0)t+=1;if(t>1)t-=1;return t<1/6?p+(q-p)*6*t:t<1/2?q:t<2/3?p+(q-p)*(2/3-t)*6:p}if(s===0)return [l*255,l*255,l*255,1];var Q=l<.5?l*(1+s):l+s-l*s,Pp=2*l-Q;return [q(Pp,Q,h+1/3)*255,q(Pp,Q,h)*255,q(Pp,Q,h-1/3)*255,1]}
function skip(el){var e=el;for(var i=0;i<6&&e&&e!==D.body;i++){if(e.matches&&e.matches('svg,#ob-theme-btn,script,style,img'))return true;var k=e.children;for(var j=0;j<k.length;j++){var n=k[j].tagName;if(n==='IMG'||n==='PICTURE'||n==='VIDEO'||(n==='svg'&&getComputedStyle(k[j]).position==='absolute'))return true}e=e.parentElement}return false}
function bg(el){var st=[],e=el,op=1;while(e&&e.nodeType===1){var cs=getComputedStyle(e);op*=parseFloat(cs.opacity)||1;var bi=cs.backgroundImage;if(bi&&bi!=='none'&&!/^radial-gradient\\(rgb/.test(bi))return null;var c=P(cs.backgroundColor);if(c&&c[3]>0){st.push(c);if(c[3]>=.99)break}e=e.parentElement}if(op<.95)return null;var base=[255,255,255,1];if(!e){var hc=P(getComputedStyle(D.body).backgroundColor);if(hc&&hc[3]>0)base=hc}for(var i=st.length-1;i>=0;i--)base=M(st[i],base);return base}
function fix(){var w=D.createTreeWalker(D.body,NodeFilter.SHOW_TEXT),n,done=new Set();while(n=w.nextNode()){if(n.textContent.trim().length<1)continue;var el=n.parentElement;if(!el||done.has(el))continue;done.add(el);if(el.hasAttribute('data-ob-fix'))continue;var cs=getComputedStyle(el);if(cs.display==='none'||cs.visibility==='hidden')continue;if(skip(el))continue;var fg=P(cs.color);if(!fg)continue;var b=bg(el);if(!b)continue;if(fg[3]<1)fg=M(fg,b);var sz=parseFloat(cs.fontSize),need=(sz>=18||(sz>=14&&parseInt(cs.fontWeight)>=700))?3.1:4.6;if(R(fg,b)>=need)continue;var hs=H(fg),up=R([255,255,255,1],b)>R([0,0,0,1],b),l=hs[2],c=fg;for(var k=0;k<40&&R(c,b)<need;k++){l=up?Math.min(1,l+.03):Math.max(0,l-.03);c=C(hs[0],hs[1],l)}el.style.setProperty('color','rgb('+Math.round(c[0])+','+Math.round(c[1])+','+Math.round(c[2])+')','important');el.setAttribute('data-ob-fix','1')}}
function reset(){var f=D.querySelectorAll('[data-ob-fix]');for(var i=0;i<f.length;i++){f[i].style.removeProperty('color');f[i].removeAttribute('data-ob-fix')}}
var t=null,pf=false;function run(delay,full){pf=pf||full;clearTimeout(t);t=setTimeout(function(){var f=pf;pf=false;if(f){reset();setTimeout(function(){try{fix()}catch(e){}},260)}else{try{fix()}catch(e){}}},delay)}
window.__obFix=function(){run(380,true)};
function boot(){run(250,true);setTimeout(function(){try{fix()}catch(e){}},1400);setTimeout(function(){try{fix()}catch(e){}},3000)}if(D.readyState==='complete')boot();else window.addEventListener('load',boot);
try{new MutationObserver(function(ms){for(var i=0;i<ms.length;i++){var m=ms[i];if(m.target===D.body&&m.attributeName==='class'){run(380,true);return}if(m.type==='childList'||m.attributeName==='hidden'||m.attributeName==='open'||m.attributeName==='class'){run(200,false);return}}}).observe(D.body,{subtree:true,childList:true,attributes:true,attributeFilter:['hidden','class','open']})}catch(e){}
try{new MutationObserver(function(){run(380,true)}).observe(D.documentElement,{attributes:true,attributeFilter:['class']})}catch(e){}})();"""

def strip_theme(html):
    html = re.sub(re.escape(MARK_START) + r'.*?' + re.escape(MARK_END), '', html, flags=re.S)
    html = re.sub(re.escape(BTN_START) + r'.*?' + re.escape(BTN_END), '', html, flags=re.S)
    return html


def themify(html, extra_css=""):
    """Return html with light and dark modes. Safe to run more than once."""
    if not isinstance(html, str) or "<head" not in html.lower():
        return html
    base = strip_theme(html)
    dark_base = page_is_dark(base)
    scope = "html.ob-light" if dark_base else "html.ob-dark"
    to_dark = not dark_base
    rules = style_rules(base, scope, to_dark) + class_rules(base, scope, to_dark)
    keep = ""
    if to_dark:
        # keep drawn figures and photos readable: diagrams stay on a light plate
        keep = ("html.ob-dark figure svg,html.ob-dark .keep-light{background:#F4EFE6;border-radius:10px}"
                "html.ob-dark img{filter:brightness(.92)}")
    # Inline diagrams drawn in dark ink with no background of their
    # own: give them a fixed light paper plate in every mode and stock.
    plate = 'svg[viewBox="0 0 400 300"]{background:#FBF8F1;border-radius:6px}'
    css = "".join(rules) + keep + plate + extra_css + BTN_CSS
    head_block = ('%s<script data-ob-theme="v%s">%s</script><style data-ob-theme="v%s">%s</style>%s'
                  % (MARK_START, VERSION, INIT_JS % ("true" if dark_base else "false"), VERSION, css, MARK_END))
    # data-ob-base on <html>
    base = re.sub(r'<html(?![^>]*data-ob-base)([^>]*)>', r'<html\1 data-ob-base="%s">' % ("dark" if dark_base else "light"), base, count=1)
    base = re.sub(r'data-ob-base="(light|dark)"', 'data-ob-base="%s"' % ("dark" if dark_base else "light"), base, count=1)
    # head script must come early: right after <head ...>
    base = re.sub(r'(<head[^>]*>)', lambda m: m.group(1) + head_block, base, count=1, flags=re.I)
    btn = BTN_START + BTN_HTML + '<script>' + FIX_JS + '</script>' + BTN_END
    if re.search(r'</body>', base, re.I):
        idx = [m.start() for m in re.finditer(r'</body>', base, re.I)][-1]
        base = base[:idx] + btn + base[idx:]
    else:
        base = base + btn
    return base


def main(paths):
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            src = fh.read()
        out = themify(src)
        if out != src:
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(out)
            print("themed", p)
        else:
            print("unchanged", p)


if __name__ == "__main__":
    main(sys.argv[1:])
