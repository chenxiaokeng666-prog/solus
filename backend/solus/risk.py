"""Tool risk tiers and smart approval.

low     reads and harmless commands: never asked.
medium  changes something reversible or local: asked only in manual mode.
high    hard to undo (force push, installs, rm -r outside scratch, pipes
        to a shell): asked unless the owner set a standing "always" rule.
block   catastrophic (wipe home or root, raw disk writes, fork bombs):
        refused outright, never asked.

Modes (config approval_mode): smart (default), manual (ask for medium and
high), off (only block still applies)."""
import os
import re

LOW, MEDIUM, HIGH, BLOCK = "low", "medium", "high", "block"
MODES = ("smart", "manual", "off")

_BLOCK = [
    re.compile(r"\brm\s+(-\w+\s+)*-[a-zA-Z]*[rR][a-zA-Z]*\s+(-\w+\s+)*(/|~|\$HOME|/home|/storage)(\s|/?$|/\*)"),
    re.compile(r"\brm\s+(-\w+\s+)*-[a-zA-Z]*[rR][a-zA-Z]*\s+(-\w+\s+)*/\*"),
    re.compile(r"\bmkfs"),
    re.compile(r"\bdd\b[^;&|]*\bof=/dev/"),
    re.compile(r">\s*/dev/(sd|nvme|mmcblk|block)"),
    re.compile(r":\(\)\s*\{\s*:\|:&\s*\};:"),
    re.compile(r"\bchmod\s+-R\s+\d+\s+(/|~)(\s|$)"),
]
_READ_ONLY = re.compile(
    r"^\s*(ls|cat|head|tail|wc|grep|pwd|echo|date|whoami|df|du|"
    r"stat|file|which|uname|uniq|cut|tr|jq|diff|"
    r"git\s+(status|log|diff|show)|python3?\s+--version)\b"
    r"[^;&|><`$]*$")


def _scratch(path: str, data_dir: str) -> bool:
    path = os.path.expanduser(path.strip("'\""))
    if not path or path.startswith("-"):
        return False
    full = os.path.abspath(path) if os.path.isabs(path) else \
        os.path.abspath(os.path.join(data_dir, path))
    roots = [os.path.abspath(data_dir), "/tmp"]
    return any(full == r or full.startswith(r + os.sep) for r in roots)


def _rm_in_scratch(cmd: str, data_dir: str) -> bool:
    """Every target of an rm -r lives under the data dir or /tmp."""
    m = re.search(r"\brm\s+((?:--?[\w-]+\s+)+)(.+)$", cmd)
    if not m or ".." in m.group(2) or re.search(r"[;&|`$]", m.group(2)):
        return False
    targets = m.group(2).split()
    return bool(targets) and all(_scratch(t, data_dir) for t in targets)


_ROOTS = {"/", "/home", "/storage", "/sdcard", "/system", "/data", "/etc",
          "/usr", "/bin", "/root", "~", "$HOME", "${HOME}"}


def _rm_blocked(cmd: str) -> bool:
    """rm -r on a root-like target, however the flags are spelled: long
    flags, "--", //, /./ and a quoted path are normalised first."""
    import posixpath
    import shlex
    try:
        toks = shlex.split(cmd)
    except ValueError:
        toks = cmd.split()
    for i, t in enumerate(toks):
        if os.path.basename(t) != "rm":
            continue
        flags, targets, rec, end = [], [], False, False
        for a in toks[i + 1:]:
            if a in (";", "&&", "||", "|", "&"):
                break
            if end or not a.startswith("-") or a == "-":
                targets.append(a)
            elif a == "--":
                end = True
            else:
                flags.append(a)
                if a == "--recursive" or (not a.startswith("--")
                                          and re.search(r"[rR]", a)):
                    rec = True
        if not rec:
            continue
        if "--no-preserve-root" in flags:
            return True
        for a in targets:
            a = a.strip("'\"")
            if a in ("~", "$HOME", "${HOME}") or a.startswith(("~/*", "$HOME/*")):
                return True
            n = posixpath.normpath(a) if a else a
            if n.startswith("//"):
                n = "/" + n.lstrip("/")
            if n in _ROOTS or posixpath.dirname(n) == "/" and n.endswith("*"):
                return True
            if a.rstrip("/").endswith(("/*", "/.*")) and \
                    posixpath.dirname(n) in _ROOTS:
                return True
    return False


_PATHISH = re.compile(r"^(/|~|\.)")


def _read_args_outside(c: str, data_dir: str) -> bool:
    """Any path-like argument (or any of a git verb's output flags) that
    leaves the data dir and /tmp makes a "read-only" command MEDIUM."""
    import shlex
    if re.search(r"--output\b|--ext-diff|--textconv", c):
        return True
    try:
        toks = shlex.split(c)
    except ValueError:
        return True
    for a in toks[1:]:
        if a.startswith("-") and "=" not in a:
            continue
        if "=" in a and a.startswith("-"):
            a = a.split("=", 1)[1]
        if _PATHISH.match(a) and not _scratch(a, data_dir):
            return True
        if ".." in a.split("/"):
            return True
    return False


def classify_shell(cmd: str, high_patterns: list, data_dir: str = "./data"
                   ) -> str:
    c = cmd or ""
    if any(p.search(c) for p in _BLOCK) or _rm_blocked(c):
        return BLOCK
    if any(p.search(c) for p in high_patterns):
        if re.search(r"\brm\s+-", c) and _rm_in_scratch(c, data_dir) \
                and not any(p.search(c) for p in high_patterns
                            if "rm" not in p.pattern):
            return MEDIUM         # clearing scratch space is routine
        return HIGH
    if _READ_ONLY.match(c):
        if _read_args_outside(c, data_dir):
            return MEDIUM
        return LOW
    return MEDIUM


def needs_ask(tier: str, mode: str) -> bool:
    if tier == BLOCK:
        return False              # refused, never asked
    if mode == "off":
        return False
    if mode == "manual":
        return tier in (MEDIUM, HIGH)
    return tier == HIGH


_SEL_WORDS = {"pay", "payment", "buy", "purchase", "order", "checkout",
              "delete", "send", "submit", "confirm", "donate", "transfer"}


def _row_label(row: str) -> str:
    m = re.match(r'\s*\[\d+\]\s+\S+\s+"(.*?)"', row or "")
    return m.group(1) if m else ""


def browser_outward(name: str, args: dict, rows: dict | None = None,
                    host: str = "", rows_fresh: bool = True) -> str:
    """A browser step that sends, pays, orders, deletes, submits or uploads:
    returns a short summary for the approval card (with the page host when
    known), or "" for reads and plain navigation. rows maps element
    numbers from the last browser_state to their rows; a click by number
    is judged on that element's label, and one that cannot be resolved is
    treated as outward (B5)."""
    from .phone import classify_label
    on = f" on {host}" if host else ""
    rows = rows or {}
    labels = [_row_label(r) for r in rows.values()]
    if name == "browser_click":
        # judge every way the click can name its target: the text, the
        # label of the numbered element it will really hit, the selector
        label = str(args.get("text") or args.get("label") or "")
        if label:
            hit = classify_label(label)
            if hit:
                return f'Click "{label[:60]}" ({hit[0]}){on}'
        eid = args.get("id")
        if eid not in (None, ""):
            row = rows.get(str(eid))
            if row is None:
                return f"Click element {eid} (not on the last page read){on}"
            rl = _row_label(row)
            hit = classify_label(rl) if rl else None
            if hit:
                return f'Click "{rl[:60]}" ({hit[0]}){on}'
        sel = str(args.get("selector") or "")
        words = {w for w in re.split(r"[^a-z0-9]+", sel.lower()) if w}
        if words & _SEL_WORDS and words & (_SEL_WORDS - {"confirm", "submit"}):
            return f"Click {sel[:60]}{on}"
        if sel and classify_label("", sel):
            return f"Click {sel[:60]}{on}"
        return ""
    if name in ("browser_fill", "browser_type") and args.get("submit"):
        return f"Fill a form and submit it{on}"
    if name == "browser_press":
        key = str(args.get("key", "")).strip().lower()
        if key in ("enter", "return", "numpadenter", "numpad_enter"):
            if not rows or not rows_fresh or any(classify_label(l) for l in labels if l):
                return f"Press Enter in a form that can send or submit{on}"
        return ""
    if name == "browser_upload":
        fn = os.path.basename(str(args.get("path") or "")) or "a file"
        return f"Upload {fn[:60]}{on}"
    return ""
