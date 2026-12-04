#!/usr/bin/env python3
"""Install a shared Light/Dark control on all first-party HTML documents."""
import argparse
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
VERSION = "1"
OPEN = re.compile(r"<head(?:\s[^>]*)?>", re.I)
ENCODING = re.compile(r"\s*<meta\s+charset\s*=\s*['\"]?[^>]+>", re.I)
MARK = '<!-- nied-shared-theme -->'
BOOT = '(()=>{const r=document.documentElement;let t;try{const s=localStorage;t=s.getItem(\'nied-site-theme\');if(t!==\'dark\'&&t!==\'light\'){const w=s.getItem(\'nieom-world-theme\'),q=s.getItem(\'niedQuizTheme\');t=w===\'dark\'||w===\'light\'?w:q===\'dark\'||q===\'light\'?q:null;if(t)s.setItem(\'nied-site-theme\',t)}}catch{}r.dataset.niedTheme=t===\'dark\'?\'dark\':\'light\';if(r.dataset.niedTheme&&location.pathname.endsWith(\'/quizzes/world-bhugol-ras-pyq.html\'))r.dataset.theme=r.dataset.niedTheme})();'
PATCH = (f'\n{MARK}\n<script>{BOOT}</script>\n'
         f'<link rel="stylesheet" href="/assets/css/nied-site-theme.css?v={VERSION}">\n'
         f'<script defer src="/assets/js/nied-site-theme.js?v={VERSION}"></script>\n'
         '<!-- /nied-shared-theme -->')
CLOSE = '<!-- /nied-shared-theme -->'
MANAGED = re.compile(r'\n?' + re.escape(MARK) + r'.*?' + re.escape(CLOSE), re.S)
EXTENSIONS = {".html", ".htm"}

def eligible(path):
    return (path.is_file() and path.suffix.lower() in EXTENSIONS and
            not any(x.startswith(".") or x in {"node_modules", "_site"} 
                    for x in path.relative_to(SITE).parts))

def inject(content, path):
    # Rebuild only our own marked block; no general reserialization of HTML.
    cleaned = MANAGED.sub("", content, count=1)
    head = OPEN.search(cleaned)
    if not head:
        # GitHub will serve support HTML snippets as pages as well. Give these
        # documents an implicit head without wrapping/reformatting their bodies.
        if not re.search(r"<html(?:\s|>)", cleaned, re.I):
            return "<head>" + PATCH + "</head>\n" + cleaned
        html_tag = re.search(r"<html(?:\s[^>]*)?>", cleaned, re.I)
        if not html_tag:
            raise ValueError(f"Cannot find HTML opening tag: {path}")
        place = html_tag.end()
        return cleaned[:place] + "<head>" + PATCH + "</head>" + cleaned[place:]
    place = head.end()
    charset = ENCODING.match(cleaned, place)
    if charset:
        place = charset.end()
    return cleaned[:place] + PATCH + cleaned[place:]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    total, changed = 0, []
    for file in sorted(SITE.rglob("*")):
        if not eligible(file):
            continue
        total += 1
        data = file.read_bytes()
        try:
            content = data.decode("utf-8")
        except UnicodeDecodeError as e:
            raise RuntimeError(f"Non-UTF-8 HTML: {file}") from e
        result = inject(content, file)
        if inject(result, file) != result:
            raise RuntimeError(f"Non-idempotent theme processing: {file}")
        if result != content:
            changed.append(file)
            if not args.check:
                file.write_bytes(result.encode("utf-8"))
    print(f"Theme inventory: {total} HTML pages, {len(changed)} require sync.")
    if args.check and changed:
        print("Not yet synced:", *[str(p.relative_to(SITE)) for p in changed[:30]])
        raise SystemExit(1)

if __name__ == "__main__":
    main()
