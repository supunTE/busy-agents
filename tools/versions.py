#!/usr/bin/env python3
"""Version rules for kits and apps. The standard is docs/guidelines/versions.md.

  python3 tools/versions.py check            Is every version in order? Run before every push.
  python3 tools/versions.py release NAME     Start a new version: raises the number by the right
                                             amount and drafts the changelog from the commits.
             [--level patch|minor|major]     Raise it by more than the minimum (never by less).

Exit codes: 0 in order, 1 something to fix, 2 wrong use. Needs git and Python 3.9+, nothing else.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMIT_URL = "https://github.com/supunTE/busy-agents/commit/"
LEVELS = ["patch", "minor", "major"]
TOOL = "busy-agents.sh"
VERSION_LINE = re.compile(r'^(\s*"version"\s*:\s*")([^"]*)(")', re.M)
HEADING = re.compile(r"^## (\S+) \((\d{4}-\d{2}-\d{2})\)$")
LINK = re.compile(r"\[([0-9a-f]{7,40})\]\(([^)]*)\)")
AFTER = "- **After updating:**"
EXAMPLE = "abc1234"  # the made-up commit number guides may use
# A commit number in running text: 7 to 40 of 0-9a-f with a digit and a letter, not a colour.
COMMIT = re.compile(r"(?<![\w#])(?=[a-f]*\d)(?=\d*[a-f])[0-9a-f]{7,40}(?!\w)")


def git(*args, ok=False):
    r = subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True)
    if r.returncode and not ok:
        sys.exit("git %s: %s" % (" ".join(args), r.stderr.strip()))
    return r.stdout if r.returncode == 0 else None


def read(path):
    try:
        with open(os.path.join(ROOT, path), encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def write(path, text):
    with open(os.path.join(ROOT, path), "w", encoding="utf-8") as f:
        f.write(text)


def parse(version):
    if not re.fullmatch(r"(0|[1-9]\d*)(\.(0|[1-9]\d*)){2}", version or ""):
        return None
    return tuple(int(n) for n in version.split("."))


def raise_by(version, level):
    a, b, c = version
    return {"patch": (a, b, c + 1), "minor": (a, b + 1, 0), "major": (a + 1, 0, 0)}[level]


def level_between(old, new):
    """Which single step leads from old to new, or None (skipped or lowered)."""
    return next((lv for lv in LEVELS if raise_by(old, lv) == new), None)


def dotted(version):
    return ".".join(map(str, version))


class Item:
    """One kit or app folder."""

    def __init__(self, folder):
        self.dir = folder
        self.name = os.path.basename(folder)
        self.type = "kit" if folder.startswith("kits/") else "app"
        self.json = "%s/%s.json" % (folder, self.type)
        self.log = folder + "/CHANGELOG.md"
        found = VERSION_LINE.search(read(self.json) or "")
        self.version = found.group(2) if found else ""
        self.entries = self.read_log(read(self.log) or "")

    @staticmethod
    def read_log(text):
        entries = []
        for line in text.splitlines():
            m = HEADING.match(line)
            if m:
                entries.append({"version": m.group(1), "date": m.group(2), "lines": []})
            elif line.startswith("## "):
                entries.append({"version": line[3:], "date": "", "lines": []})
            elif entries and line.strip():
                entries[-1]["lines"].append(line)
        return entries

    def json_at(self, commit):
        """The kit.json/app.json at a commit, or the one on disk for None."""
        text = read(self.json) if commit is None else git("show", "%s:%s" % (commit, self.json), ok=True)
        try:
            return json.loads(text) if text else {}
        except ValueError:
            return {}

    def commits(self):
        """Commits that changed what users get, oldest first. The changelog and
        the version number on their own do not count."""
        out = []
        for c in git("log", "--reverse", "--format=%H", "--", self.dir).split():
            files = git("diff-tree", "--no-commit-id", "--name-only", "-r", "--root", c, "--", self.dir).split("\n")
            files = [f for f in files if f and f != self.log]
            if files == [self.json]:
                old, new = self.json_at(c + "^"), self.json_at(c)
                old.pop("version", None), new.pop("version", None)
                if old == new:
                    continue
            if files:
                out.append(c)
        return out

    def named(self, entry):
        """Full commit ids named in a changelog entry (unknown ones left out)."""
        ids = []
        for h, _ in LINK.findall("\n".join(entry["lines"])):
            full = git("rev-parse", "--verify", "--quiet", h + "^{commit}", ok=True)
            if full:
                ids.append(full.strip())
        return ids

    def state_of(self, entry):
        """The commit that holds this version's files: the later of the commit
        that set the number and the ones its entry names. None: not committed."""
        order = git("log", "--reverse", "--format=%H").split()
        found = [c for c in self.named(entry) if c in order]
        for c in git("log", "--reverse", "--format=%H", "--", self.json).split():
            if self.json_at(c).get("version") == entry["version"]:
                found.append(c)
                break
        else:
            return None
        return max(found, key=order.index)

    def needed(self, old, new):
        """(level, reasons) the change between two commits asks for at least."""
        args = ["diff", "--name-status", "--no-renames", old, new or "HEAD", "--", self.dir]
        changed = [ln.split("\t", 1) for ln in git(*args).splitlines()]
        changed = [(s, p[len(self.dir) + 1:]) for s, p in changed if p != self.log]
        why = {"major": [], "minor": []}
        for _, path in changed:
            if re.match(r"workflow/(?!workflow\.md$)", path):
                why["minor"].append("prompts or workflow changed: " + path)
            elif path.startswith("connect/"):
                why["minor"].append("connection changed: " + path)
            elif path == "manifest.json":
                why["major"].append("app permissions changed: manifest.json")
            elif path.endswith((".example.md", ".example")):
                why["minor"].append("a file the user fills in changed: " + path)
        a, b = self.json_at(old), self.json_at(new or "HEAD")
        sa, sb = a.get("settings") or {}, b.get("settings") or {}
        for key in sorted(set(sa) | set(sb)):
            req = isinstance(sb.get(key), dict) and sb[key].get("required")
            was = isinstance(sa.get(key), dict) and sa[key].get("required")
            if key not in sb:
                why["major"].append("setting removed or renamed: " + key)
            elif req and not was:
                why["major"].append("setting is now required: " + key)
            elif sa.get(key) != sb[key]:
                why["minor"].append("setting new or changed: " + key)
        for key in ("requires", "sources", "editions", "connect", "secrets"):
            if a.get(key) != b.get(key):
                why["minor"].append("%s changed in %s.json" % (key, self.type))
        for level in ("major", "minor"):
            if why[level]:
                return level, why[level]
        return "patch", []

    def waiting(self):
        """Commits that no changelog entry names yet."""
        named = {c for e in self.entries for c in self.named(e)}
        return [c for c in self.commits() if c not in named]

    def uncommitted(self):
        lines = (git("status", "--porcelain", "-uall", "--", self.dir) or "").splitlines()
        return [ln[3:] for ln in lines if ln[3:] not in (self.log, self.json)]


def items():
    out = []
    for group in ("kits", "apps"):
        base = os.path.join(ROOT, group)
        for name in sorted(os.listdir(base)) if os.path.isdir(base) else []:
            if os.path.isdir(os.path.join(base, name)) and not name.startswith("."):
                out.append(Item("%s/%s" % (group, name)))
    return out


def check_item(it):
    bad = []
    if parse(it.version) is None:
        return ["%s needs a version like 0.1.0 (found %r)" % (it.json, it.version)]
    if not it.entries:
        return ["no CHANGELOG.md with an entry like: ## %s (YYYY-MM-DD)" % it.version]
    if it.entries[0]["version"] != it.version:
        bad.append("version is %s but the newest changelog entry is %s" % (it.version, it.entries[0]["version"]))

    today = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()  # any timezone
    for e in it.entries:
        v = e["version"]
        try:
            datetime.date.fromisoformat(e["date"])
        except ValueError:
            bad.append("entry %r: the heading must be ## X.Y.Z (YYYY-MM-DD)" % v)
            continue
        if parse(v) is None:
            bad.append("entry %r: not a version like 0.1.0" % v)
        if e["date"] > today:
            bad.append("%s: the date is in the future" % v)
        if "TODO" in "\n".join(e["lines"]):
            bad.append("%s: finish the TODO points in the changelog" % v)
        if not any(LINK.search(ln) for ln in e["lines"]):
            bad.append("%s: no point names a commit" % v)
        for ln in e["lines"]:
            if not ln.startswith("- **"):
                bad.append("%s: every point starts with the part that changed: %s" % (v, ln[:60]))
            elif not ln.startswith(AFTER) and not LINK.search(ln):
                bad.append("%s: this point names no commit: %s" % (v, ln[:60]))
            for h, url in LINK.findall(ln):
                if url != COMMIT_URL + h:
                    bad.append("%s: the link of commit %s goes somewhere else" % (v, h))
                if git("merge-base", "--is-ancestor", h, "HEAD", ok=True) is None:
                    bad.append("%s: commit %s is not in this branch" % (v, h))
                elif not git("diff-tree", "--no-commit-id", "--name-only", "-r", "--root", h, "--", it.dir):
                    bad.append("%s: commit %s did not change %s" % (v, h, it.dir))
    if bad:
        return bad

    for new, old in zip(it.entries, it.entries[1:]):
        if new["date"] < old["date"]:
            bad.append("%s is dated before %s" % (new["version"], old["version"]))
        got = level_between(parse(old["version"]), parse(new["version"]))
        if got is None:
            bad.append("%s cannot follow %s: raise one number by 1 and set the ones after it to 0"
                       % (new["version"], old["version"]))
            continue
        start = it.state_of(old)
        if start is None:
            bad.append("%s was never committed, so %s cannot follow it" % (old["version"], new["version"]))
            continue
        need, why = it.needed(start, it.state_of(new))
        if LEVELS.index(got) < LEVELS.index(need):
            bad.append("%s is too small a step from %s, it should be %s (%s)" % (
                new["version"], old["version"], dotted(raise_by(parse(old["version"]), need)), "; ".join(why)))
        if got != "patch" and not any(ln.startswith(AFTER) for ln in new["lines"]):
            bad.append("%s needs an \"After updating\" point (%s)" % (new["version"], "; ".join(why) or got + " step"))

    left = it.waiting()
    if left:
        bad.append("%d commit(s) not in any version yet: %s. Run: python3 tools/versions.py release %s" % (
            len(left), ", ".join(c[:7] for c in left), it.name))
    return bad


def check_repo(all_items):
    bad = []
    last = git("log", "-1", "--format=%h", "--", TOOL).strip()
    raised = git("log", "-1", "--format=%h", "-G^BA_VERSION=", "--", TOOL).strip()
    if last != raised:
        bad.append("%s changed in %s without a new BA_VERSION (last raised in %s)" % (TOOL, last, raised))
    get = lambda c: re.search(r'^BA_VERSION="?([^"\s]*)', git("show", "%s:%s" % (c, TOOL), ok=True) or "", re.M)
    now, before = get(raised), get(raised + "^")
    if now is None or parse(now.group(1)) is None:
        bad.append("%s needs a BA_VERSION like 0.1.0" % TOOL)
    elif before and parse(before.group(1)) and level_between(parse(before.group(1)), parse(now.group(1))) is None:
        bad.append("BA_VERSION %s cannot follow %s" % (now.group(1), before.group(1)))
    readme = read("README.md") or ""
    for it in all_items:
        if "](%s)" % it.dir not in readme:
            bad.append("README.md has no row for " + it.dir)
    logs = {it.log for it in all_items}  # check_item reads these
    for doc in git("ls-files", "-z", "--", "*.md").split("\0"):
        for h in sorted(set(COMMIT.findall(read(doc) or ""))) if doc and doc not in logs else []:
            if h != EXAMPLE and git("merge-base", "--is-ancestor", h, "HEAD", ok=True) is None:
                bad.append("%s names commit %s, which is not in this branch (squashed or rewritten?)" % (doc, h))
    return bad


def cmd_check():
    everything, failed = items(), False
    for it in everything:
        bad = check_item(it)
        failed |= bool(bad)
        print("\n".join("FAIL  %s: %s" % (it.dir, b) for b in bad) or "OK    %s %s" % (it.dir, it.version))
        if it.uncommitted():
            print("NOTE  %s: has changes that are not committed yet" % it.dir)
    bad = check_repo(everything)
    failed |= bool(bad)
    for b in bad:
        print("FAIL  " + b)
    print("Some versions need fixing. The standard: docs/guidelines/versions.md" if failed
          else "All versions are in order.")
    return 1 if failed else 0


def part_of(it, path):
    """The bold word a changelog point starts with, from the file that changed."""
    rules = [
        (r"workflow/workflow\.md|.*\.example\.md|README\.md|SETUP\.md|diagrams/", "Setup guide"),
        (r"workflow/", "Prompts"),
        (r"templates/", "Page design"),
        (r"examples/", "Examples"),
        (r"(kit|app)\.json", "Settings"),
        (r"(kit|app|selftest)\.sh|selftest", "Checks"),
        (r"", "Script" if it.type == "kit" else "Connection"),
    ]
    return next(name for rule, name in rules if re.match(rule, path))


def cmd_release(name, level):
    it = next((i for i in items() if i.name == name), None)
    if it is None:
        print("no kit or app named %r" % name, file=sys.stderr)
        return 2
    if git("status", "--porcelain", "-uall", "--", it.dir):
        print("FAIL  %s has changes that are not committed. Commit the change first; the version is its own commit." % it.dir)
        return 1
    left = it.waiting()
    if not left:
        print("Nothing to release: every commit of %s is already in a version." % name)
        return 0
    if parse(it.version) is None:
        print("FAIL  %s needs a version like 0.1.0" % it.json)
        return 1

    if it.entries:
        start = it.state_of(it.entries[0])
        need, why = it.needed(start, None)
        level = level or need
        if LEVELS.index(level) < LEVELS.index(need):
            print("FAIL  %s is too small, this change needs %s:" % (level, need))
            print("\n".join("      " + w for w in why))
            return 1
        new = dotted(raise_by(parse(it.version), level))
    else:
        need, why, new = "patch", ["first version"], it.version

    points = []
    for c in left:
        short, subject = git("log", "-1", "--format=%h%x00%s", c).strip().split("\0")
        files = git("diff-tree", "--no-commit-id", "--name-only", "-r", "--root", c, "--", it.dir).split("\n")
        parts = []
        for f in files:
            if f and f != it.log and part_of(it, f[len(it.dir) + 1:]) not in parts:
                parts.append(part_of(it, f[len(it.dir) + 1:]))
        points += ["- **%s:** TODO %s ([%s](%s%s))" % (p, subject, short, COMMIT_URL, short) for p in parts]
    if it.entries and level != "patch":
        points.append(AFTER + " TODO what users do now (" + ("; ".join(why) or level + " step") + ")")
    block = "## %s (%s)\n\n%s\n" % (new, datetime.date.today().isoformat(), "\n".join(points))

    log = read(it.log)
    if log is None:
        title = it.json_at(None).get("title", name)
        log = ("# Changelog: %s\n\nNewest first. Each point names the part that changed and the commit "
               "that changed it.\n" % title)
    at = log.find("\n## ")
    log = log.rstrip("\n") + "\n\n" + block if at < 0 else log[:at + 1] + block + "\n" + log[at + 1:]
    write(it.log, log)
    write(it.json, VERSION_LINE.sub(lambda m: m.group(1) + new + m.group(3), read(it.json), count=1))

    print("%s %s -> %s" % (name, it.version if it.entries else "new", new))
    print("\n".join("  because: " + w for w in why) or "  because: only files users take over as they are")
    print("Next:\n  1. Rewrite the TODO points in %s in plain words; merge or drop the ones users do not notice,"
          "\n     but keep every commit number.\n  2. python3 tools/versions.py check\n"
          "  3. Commit %s and %s together: \"Release %s %s\"" % (it.log, it.log, it.json, name, new))
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="is every version in order?")
    r = sub.add_parser("release", help="start a new version")
    r.add_argument("name")
    r.add_argument("--level", choices=LEVELS)
    a = p.parse_args()
    return cmd_check() if a.cmd == "check" else cmd_release(a.name, a.level)


if __name__ == "__main__":
    sys.exit(main())
