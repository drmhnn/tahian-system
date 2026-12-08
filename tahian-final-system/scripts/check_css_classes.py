"""Lists Tailwind classes used in templates that are missing from static/tahian.css.
tahian.css is generated, so a missing class means the stylesheet must be rebuilt
(see README: "Rebuilding the stylesheet"). Run from the project folder:
    python scripts/check_css_classes.py
"""
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
css = (root / "static" / "tahian.css").read_text(encoding="utf-8")

def css_escape(name):
    """Write a class name the way Tailwind writes it in CSS:  sm:p-4  ->  sm\\:p-4"""
    result = ""
    for position, letter in enumerate(name):
        if letter.isalnum() or letter in "-_":
            if position == 0 and letter.isdigit():  # a leading digit is written as \\3 plus the digit
                following = name[1:2]
                result += "\\3" + letter + (" " if following and following in "0123456789abcdefABCDEF" else "")
            else:
                result += letter
        elif letter == ",":
            result += "\\2c "
        else:
            result += "\\" + letter
    return result


missing = {}
for template in sorted((root / "templates").glob("*.html")):
    text = template.read_text(encoding="utf-8")
    text = re.sub(r"\{#.*?#\}", "", text, flags=re.S)       # ignore Jinja comments
    for match in re.finditer(r'(?<=\s)class="([^"]*)"', text):  # plain class="..." (not Alpine :class)
        # Jinja tags are dropped, but the quoted class names inside them ('bg-sage text-moss' if ...) are checked too.
        value = re.sub(r"\{%.*?%\}|\{\{.*?\}\}", lambda tag: " " + " ".join(w for q in re.findall(r"'([^']*)'", tag.group(0)) for w in q.split() if "-" in w or ":" in w) + " ", match.group(1))
        for name in value.split():
            if "{" in name or "}" in name:
                continue
            selector = "." + css_escape(name)
            if selector not in css and name not in ("nav-link", "button-primary", "workspace", "order-banner-fabric"):
                missing.setdefault(name, set()).add(template.name)

for name, files in sorted(missing.items()):
    print(name, "->", ", ".join(sorted(files)))
print(len(missing), "class(es) not found in tahian.css")
sys.exit(1 if missing else 0)
