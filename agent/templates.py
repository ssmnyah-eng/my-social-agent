# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""Post graphics from the brand's own templates.

The brand keeps every template image in ONE folder, brand/templates/, each file named for
the kind of post it's for (for example "whiteboard money math.png"). The images have no
words on them. brand/templates/templates.yaml says where the words go on each one (and a
stock photo, if the template has a spot for one), in pixels from the top-left corner, with
the font, size and line spacing.

A skill fills in the words in post.json:

    "graphic": {"template": "whiteboard money math",
                "text": {"title": "...", "body": "..."},
                "photo_search": "work truck"}

and `python -m agent graphic PACKAGE` does the rest: picks the template by its file name,
gets a Pexels photo if the template has a photo spot, places the words, shrinks them to fit
their box if needed, and saves image-01.jpg in the package. If words still don't fit, it
says which box, so the words can be cut.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

from . import library, paths
from .config import load_yaml

FOLDER = Path("brand") / "templates"
SPEC = FOLDER / "templates.yaml"
GOOGLE_FONTS = "https://fonts.googleapis.com/css2?family="


class TemplateError(Exception):
    pass


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def load(root: Path | None = None) -> list[dict]:
    root = root or paths.ROOT
    data = load_yaml(root / SPEC)
    return [t for t in (data.get("templates") or []) if isinstance(t, dict) and t.get("file")]


def ready_templates(root: Path | None = None) -> list[dict]:
    root = root or paths.ROOT
    return [t for t in load(root) if t.get("ready") is True and (root / FOLDER / t["file"]).is_file()]


def pick(name: str, root: Path | None = None) -> dict:
    """The ready template whose file name best matches `name` (all of name's words, then most words)."""
    want = _words(name)
    if not want:
        raise TemplateError("Say which template, for example 'whiteboard money math'.")
    best, score = None, 0
    for t in ready_templates(root):
        have = set(_words(Path(t["file"]).stem))
        s = sum(w in have for w in want) + (100 if all(w in have for w in want) else 0)
        if s > score:
            best, score = t, s
    if not best:
        names = ", ".join(Path(t["file"]).stem for t in ready_templates(root)) or "none yet"
        raise TemplateError(f"No ready template matches '{name}'. Ready templates: {names}.")
    return best


def _px(v) -> str:
    return f"{float(v):g}px"


def _google(family: str, weight: int) -> str:
    return f'<link rel="stylesheet" href="{GOOGLE_FONTS}{family.replace(" ", "+")}:wght@{weight}&display=block">'


def _font_css(spec: dict, root: Path) -> tuple[list[str], str]:
    """Returns (the <link> or @font-face lines, the CSS font-family) for one text box.

    font_file: the font's own file in the brand folder (for fonts that aren't Google Fonts).
    fallback_font: a Google Font to use when that file isn't there yet (for example Caveat
    in place of Linotype Feltpen).
    """
    family = str(spec.get("font") or "Inter")
    weight = int(spec.get("weight", 400))
    fallback = spec.get("fallback_font")
    heads, stack = [], [f'"{family}"']
    f = spec.get("font_file")
    have_file = False
    if f:
        path = (root / "brand" / str(f)).resolve()
        have_file = (root / "brand").resolve() in path.parents and path.is_file()
        if have_file:
            heads.append(f'@font-face {{ font-family: "{family}"; src: url("{path.as_uri()}"); font-weight: {weight}; }}')
        elif not fallback:
            raise TemplateError(f"The font file brand/{f} isn't in the brand folder.")
    elif not fallback:
        heads.append(_google(family, weight))
    if fallback:
        heads.append(_google(str(fallback), weight))
        stack.append(f'"{fallback}"')
    return heads, ", ".join(stack + ["sans-serif"])


def build_html(template: dict, texts: dict, root: Path, photo: Path | None = None) -> str:
    root = root or paths.ROOT
    bg = (root / FOLDER / template["file"]).resolve()
    if (root / FOLDER).resolve() not in bg.parents or not bg.is_file():
        raise TemplateError(f"brand/templates/{template['file']} is missing.")
    w, h = (template.get("size") or [1080, 1350])[:2]
    heads, boxes, covers_extra = [], [], []
    for name, spec in (template.get("text") or {}).items():
        words = (texts or {}).get(name)
        if not words:
            continue
        box = spec.get("box")
        if not (isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) for v in box)):
            raise TemplateError(f"The '{name}' box on {template['file']} isn't set yet in templates.yaml.")
        font_heads, family = _font_css(spec, root)
        heads.extend(font_heads)
        x, y, bw, bh = box
        size = float(spec.get("size", 48))
        lh = spec.get("line_height_px")
        line = _px(lh) if lh else f"{float(spec.get('line_height', 1.2)):g}"
        valign = {"top": "flex-start", "bottom": "flex-end"}.get(spec.get("valign", "center"), "center")
        style = (f"left:{_px(x)};top:{_px(y)};width:{_px(bw)};height:{_px(bh)};"
                 f"font-family:{family};font-weight:{int(spec.get('weight', 400))};font-size:{_px(size)};"
                 f"line-height:{line};color:{spec.get('color', '#111111')};"
                 f"text-align:{spec.get('align', 'left')};justify-content:{valign};")
        min_size = float(spec.get("min_size", round(size * 0.6)))
        # If line spacing is fixed to the paper's lines, shrink letters but keep the spacing.
        inner = html.escape(str(words)).replace(chr(10), "<br>")
        bub = spec.get("bubble")
        if isinstance(bub, dict) and isinstance(bub.get("box"), list) and len(bub["box"]) == 4:
            # bubble: the chat bubble drawn in the template is covered with the page color and
            # drawn again sized to the words, so a short message gets a short bubble.
            ox, oy, ow, oh = bub["box"]
            pad = max(0.0, float(x) - float(ox))
            covers_extra.append(
                f'<div class="cover" style="left:{_px(ox - 3)};top:{_px(oy - 3)};width:{_px(ow + 6)};height:{_px(oh + 6)};'
                f'background:{html.escape(str(bub.get("page_color", "#ffffff")))}"></div>')  # 3 px more, for soft edges
            side = "flex-end" if spec.get("align") == "right" else "flex-start"
            inner = (f'<span style="display:inline-flex;align-items:center;box-sizing:border-box;'
                     f'height:{_px(oh)};max-width:100%;padding:0 {_px(pad)};'
                     f'background:{html.escape(str(bub.get("color", "#E0E1E6")))};'
                     f'border-radius:{_px(bub.get("radius", 22))}">{inner}</span>')
            style = (f"left:{_px(ox)};top:{_px(oy)};width:{_px(ow)};height:{_px(oh)};"
                     f"font-family:{family};font-weight:{int(spec.get('weight', 400))};font-size:{_px(size)};"
                     f"line-height:{line};color:{spec.get('color', '#111111')};"
                     f"align-items:{side};justify-content:center;")
        hl = spec.get("highlight")
        if hl:
            # A solid color behind the words, sized to them (like a highlighter), line by line.
            inner = (f'<span style="background:{html.escape(str(hl))};padding:0.08em 0.3em;'
                     f'-webkit-box-decoration-break:clone;box-decoration-break:clone">{inner}</span>')
        boxes.append(f'<div class="box" data-name="{html.escape(name)}" data-min="{min_size:g}" '
                     f'style="{html.escape(style)}"><div>{inner}</div></div>')
    photo_div = ""
    pspot = template.get("photo")
    if pspot and photo:
        x, y, pw, ph = pspot["box"]
        photo_div = (f'<div class="photo" style="left:{_px(x)};top:{_px(y)};width:{_px(pw)};height:{_px(ph)};'
                     f'background-image:url(&quot;{photo.resolve().as_uri()}&quot;)"></div>')
    # cover: plain rectangles painted over the template, for example to hide sample words
    # that are still in the picture.
    covers = []
    for c in template.get("cover") or []:
        x, y, cw, ch = c["box"]
        covers.append(f'<div class="cover" style="left:{_px(x)};top:{_px(y)};width:{_px(cw)};height:{_px(ch)};'
                      f'background:{html.escape(str(c.get("color", "#ffffff")))}"></div>')
    # logo: a spot for the brand's logo picture (brand/brand-kit.yaml → logo → main, or the spot's
    # own file), shrunk to fit its box without stretching.
    logo_div = ""
    lspot = template.get("logo")
    if lspot:
        from .config import Settings, value
        f = lspot.get("file") or value((Settings(root).brand_kit.get("logo") or {}).get("main"))
        lp = (root / "brand" / str(f)).resolve() if f and "[" not in str(f) else None
        if not lp or (root / "brand").resolve() not in lp.parents or not lp.is_file():
            raise TemplateError(f"{template['file']} has a logo spot, but the logo file isn't in brand/ yet.")
        x, y, lw, lh = lspot["box"]
        logo_div = (f'<img class="logo" src="{lp.as_uri()}" style="left:{_px(x)};top:{_px(y)};'
                    f'width:{_px(lw)};height:{_px(lh)}">')
    under = template.get("photo_under_template", False)
    layers = ([photo_div, f'<img class="bg" src="{bg.as_uri()}">'] if under
              else [f'<img class="bg" src="{bg.as_uri()}">', photo_div])
    return f"""<!doctype html>
<html><head><meta charset="utf-8">
{chr(10).join(h for h in heads if h.startswith("<link"))}
<style>
{chr(10).join(h for h in heads if h.startswith("@font-face"))}
html, body {{ margin: 0; }}
.canvas {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; background: #fff; }}
.bg {{ position: absolute; inset: 0; width: 100%; height: 100%; }}
.photo {{ position: absolute; background: center/cover no-repeat; }}
.cover {{ position: absolute; }}
.logo {{ position: absolute; object-fit: contain; }}
.box {{ position: absolute; display: flex; flex-direction: column; overflow: hidden; box-sizing: border-box;
        overflow-wrap: break-word; }}
</style></head>
<body><div class="canvas">
{chr(10).join(x for x in layers if x)}
{chr(10).join(covers + covers_extra)}
{logo_div}
{chr(10).join(boxes)}
</div>
<script>
// Shrink words that don't fit their box, down to the box's smallest size.
document.fonts.ready.then(() => {{
  const over = [];
  for (const b of document.querySelectorAll('.box')) {{
    let size = parseFloat(getComputedStyle(b).fontSize);
    const min = parseFloat(b.dataset.min);
    const fits = () => b.scrollHeight <= b.clientHeight + 1 && b.scrollWidth <= b.clientWidth + 1;
    while (!fits() && size > min) {{ size -= 1; b.style.fontSize = size + 'px'; }}
    if (!fits()) over.push(b.dataset.name);
  }}
  window.__overflow = over; window.__done = true;
}});
</script></body></html>
"""


def make_graphic(package_id: str, root: Path | None = None, env: dict | None = None,
                 out_name: str = "image-01.jpg", render=None, photo_finder=None) -> list[str]:
    """Builds one package's graphic from its `graphic` field. Returns lines to print."""
    root = root or paths.ROOT
    pkg = library.find(package_id, root)
    if not pkg:
        raise TemplateError(f"No package called {package_id}.")
    g = pkg.data.get("graphic") or {}
    if not g.get("template"):
        raise TemplateError("This package has no graphic.template in post.json.")
    if Path(out_name).name != out_name or Path(out_name).suffix.lower() not in (".jpg", ".jpeg", ".png"):
        raise TemplateError("The image's file name must be a plain .jpg or .png name.")
    t = pick(g["template"], root)
    lines = [f"Template: {t['file']}"]

    photo = None
    if t.get("photo"):
        name = pkg.data.get("photo")
        if not (name and (pkg.folder / name).is_file()):
            if not g.get("photo_search"):
                raise TemplateError(f"{t['file']} has a photo spot, so graphic.photo_search needs a few words.")
            if photo_finder is None:
                from .pexels import find_photo as photo_finder
            lines.append(photo_finder(pkg.id, g["photo_search"], root=root, env=env))
            pkg = library.find(pkg.id, root)
            name = pkg.data.get("photo")
        if not name or Path(name).name != name:
            raise TemplateError("post.json's photo must be a plain file name in the package folder.")
        photo = pkg.folder / name

    texts = dict(g.get("text") or {})
    if "business_name" in (t.get("text") or {}) and not texts.get("business_name"):
        # The brand's name goes in its spot on every picture that has one.
        from .config import Settings, value
        name = value(Settings(root).brand_kit.get("brand_name"))
        if name and "[" not in str(name):
            texts["business_name"] = str(name)
    page = pkg.folder / "graphic.html"
    page.write_text(build_html(t, texts, root, photo), encoding="utf-8")
    if render is None:
        from .render import render_fitted as render
    w, h = (t.get("size") or [1080, 1350])[:2]
    over = render(page, pkg.folder / out_name, int(w), int(h))

    media = [m for m in (pkg.data.get("media") or []) if (m.get("file") if isinstance(m, dict) else m) != out_name]
    media.insert(0, {"file": out_name, "type": "image"})
    pkg.data["media"] = media
    checks = pkg.data.setdefault("checks", {})
    if over:
        checks["graphic"] = f"Words still too long for: {', '.join(over)}. Cut them and run graphic again."
        lines.append(checks["graphic"])
    else:
        checks.pop("graphic", None)
        lines.append(f"Saved {out_name} in {pkg.folder.name}.")
    pkg.save()
    return lines
