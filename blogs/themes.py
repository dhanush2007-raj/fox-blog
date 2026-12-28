from __future__ import annotations

import re

FOX_SVG_ICON = (
    '<svg class="fox-icon" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" '
    'width="24" height="24" fill="none" stroke="currentColor" stroke-width="2.1" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M5 6 L11 11 L21 11 L27 6 L25 19 L16 26 L7 19 Z"/>'
    '<circle cx="12.2" cy="16.5" r="1.1" fill="currentColor" stroke="none"/>'
    '<circle cx="19.8" cy="16.5" r="1.1" fill="currentColor" stroke="none"/>'
    '<path d="M14.3 21.2 L16 22.7 L17.7 21.2"/>'
    "</svg>"
)

FOX_FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
    '<rect width="32" height="32" rx="6" fill="#161412"/>'
    '<path d="M5 6 L11 11 L21 11 L27 6 L25 19 L16 26 L7 19 Z" '
    'fill="#d95d24" stroke="#f4ede4" stroke-width="1.8" stroke-linejoin="round"/>'
    '<circle cx="12.2" cy="16.5" r="1.3" fill="#161412"/>'
    '<circle cx="19.8" cy="16.5" r="1.3" fill="#161412"/>'
    '<path d="M14.2 21 L16 22.8 L17.8 21" fill="none" stroke="#161412" stroke-width="1.8" stroke-linecap="round"/>'
    "</svg>"
)

# Animated footer fox marks: key -> (blink, hover, label)
FOX_FOOTER_MARKS: dict[str, tuple[str, str, str]] = {
    "^•ᴥ•^": ("^-ᴥ-^", "^•ᴥ•^~", "Original animated ^•ᴥ•^"),
    "ᐱ•ᴥ•ᐱ": ("ᐱ-ᴥ-ᐱ", "ᐱ•ᴥ•ᐱ~", "Canadian Syllabics PI (ᐱ•ᴥ•ᐱ)"),
    "/ᐠ•ᴥ•ᐟ\\": ("/ᐠ-ᴥ-ᐟ\\", "/ᐠ•ᴥ•ᐟ\\~", "Canadian Syllabics tall ears (/ᐠ•ᴥ•ᐟ\\)"),
    "Λ•ᴥ•Λ": ("Λ-ᴥ-Λ", "ΛಠᴥಠΛ", "Greek Lambda + Kannada alert hover (Λ•ᴥ•Λ)"),
    "ᐱ•ㅅ•ᐱ": ("ᐱ-ㅅ-ᐱ", "ᐱ•ㅅ•ᐱ~", "Canadian Syllabics + Korean Siot (ᐱ•ㅅ•ᐱ)"),
    "∧•ㅅ•∧": ("∧-ㅅ-∧", "∧•ㅅ•∧~", "Math Wedge + Korean Siot (∧•ㅅ•∧)"),
    "Λ•ν•Λ": ("Λ-ν-Λ", "Λ•ν•Λ~", "Greek Lambda + Greek Nu (Λ•ν•Λ)"),
    "Δ•ν•Δ": ("Δ-ν-Δ", "Δ•ν•Δ~", "Greek Delta + Greek Nu (Δ•ν•Δ)"),
}

THEMES: dict[str, dict[str, object]] = {
    "fox": {
        "name": "Fox Classic",
        "description": "Warm paper by day, warm obsidian den & amber by night.",
        "width": "760px",
        "font_main": "Verdana, system-ui, -apple-system, sans-serif",
        "font_secondary": "Verdana, system-ui, -apple-system, sans-serif",
        "font_scale": "1em",
        "light": {
            "background": "#fffdf9", "heading": "#1f1b18", "text": "#3d352e",
            "link": "#b84514", "visited": "#824565", "code_bg": "#f4efe8",
            "code_color": "#241e1a", "blockquote": "#4f443b", "surface": "#f5efe6",
            "muted": "#665c52", "border": "rgba(61, 53, 46, 0.18)", "accent": "#d95d24",
            "danger": "#b82e35", "info": "#2b6cb0", "tint": "8%",
            "hl_kw": "#a63a0f", "hl_str": "#2b6b3f", "hl_num": "#8c3c72", "hl_com": "#786d63", "hl_fn": "#1d5b99",
        },
        "dark": {
            "background": "#161412", "heading": "#f4ede4", "text": "#ddd4c8",
            "link": "#f08a4b", "visited": "#c996b5", "code_bg": "#0d0b0a",
            "code_color": "#e6ddd0", "blockquote": "#c7bcb0", "surface": "#231f1c",
            "muted": "#a69b90", "border": "rgba(221, 212, 200, 0.18)", "accent": "#f08a4b",
            "danger": "#ff8589", "info": "#8cc2dd", "tint": "20%",
            "hl_kw": "#f08a4b", "hl_str": "#8cc99b", "hl_num": "#d89ec7", "hl_com": "#8f8479", "hl_fn": "#89bee0",
        },
    },
    "oled": {
        "name": "True OLED Black",
        "description": "True pitch-black OLED (#000000) canvas with crisp neutral borders and fox-orange accents.",
        "width": "760px",
        "font_main": "Verdana, system-ui, -apple-system, sans-serif",
        "font_secondary": "Verdana, system-ui, -apple-system, sans-serif",
        "font_scale": "1em",
        "light": {
            "background": "#ffffff", "heading": "#000000", "text": "#222222",
            "link": "#c44900", "visited": "#75486e", "code_bg": "#f4f4f4",
            "code_color": "#111111", "blockquote": "#333333", "surface": "#f5f5f5",
            "muted": "#595959", "border": "#dcdcdc", "accent": "#d95d24",
            "danger": "#b82e35", "info": "#255e9c", "tint": "8%",
            "hl_kw": "#b53f0a", "hl_str": "#206b3a", "hl_num": "#7c3875", "hl_com": "#666666", "hl_fn": "#1b5599",
        },
        "dark": {
            "background": "#000000", "heading": "#ffffff", "text": "#dcdcdc",
            "link": "#ff8c42", "visited": "#c996b5", "code_bg": "#080808",
            "code_color": "#e8e8e8", "blockquote": "#b8b8b8", "surface": "#0b0b0b",
            "muted": "#8e8e8e", "border": "#222222", "accent": "#ff7a29",
            "danger": "#ff7b82", "info": "#8cc2dd", "tint": "18%",
            "hl_kw": "#ff8c42", "hl_str": "#88d498", "hl_num": "#d89ec7", "hl_com": "#7d7d7d", "hl_fn": "#82c0ff",
        },
    },
    "bear": {
        "name": "Bear Classic",
        "description": "Exact crisp white / deep petrol-teal palette measured from Bear Blog.",
        "width": "800px",
        "font_main": "Verdana, sans-serif",
        "font_secondary": "Verdana, sans-serif",
        "font_scale": "1em",
        "light": {
            "background": "#ffffff", "heading": "#222222", "text": "#444444",
            "link": "#3273dc", "visited": "#8b6fcb", "code_bg": "#f2f2f2",
            "code_color": "#222222", "blockquote": "#222222", "surface": "#eceff4",
            "muted": "#6b6b6b", "border": "rgba(128, 128, 128, 0.2)", "accent": "salmon",
            "danger": "#c23a40", "info": "#3273dc", "tint": "8%",
            "hl_kw": "#2659b5", "hl_str": "#2a7541", "hl_num": "#8b46a3", "hl_com": "#737373", "hl_fn": "#b04723",
        },
        "dark": {
            "background": "#01242e", "heading": "#eeeeee", "text": "#dddddd",
            "link": "#8cc2dd", "visited": "#a58fe0", "code_bg": "#000000",
            "code_color": "#dddddd", "blockquote": "#cccccc", "surface": "#004052",
            "muted": "#aaaaaa", "border": "rgba(128, 128, 128, 0.25)", "accent": "salmon",
            "danger": "#ff8589", "info": "#8cc2dd", "tint": "22%",
            "hl_kw": "#8cc2dd", "hl_str": "#97d1a5", "hl_num": "#cfa6e8", "hl_com": "#8aa3ad", "hl_fn": "#f29e74",
        },
    },
    "forest": {
        "name": "Pine Den",
        "description": "Soft sage paper light mode and deep evergreen night mode.",
        "width": "760px",
        "font_main": "Verdana, system-ui, sans-serif",
        "font_secondary": "Verdana, system-ui, sans-serif",
        "font_scale": "1em",
        "light": {
            "background": "#f8faf7", "heading": "#1b261d", "text": "#334036",
            "link": "#246b45", "visited": "#61507a", "code_bg": "#ebf0ea",
            "code_color": "#1e2920", "blockquote": "#3f4f42", "surface": "#e9efe8",
            "muted": "#59695d", "border": "rgba(30, 50, 35, 0.18)", "accent": "#c85a26",
            "danger": "#b83238", "info": "#246b45", "tint": "8%",
            "hl_kw": "#206640", "hl_str": "#9e4d18", "hl_num": "#6e428c", "hl_com": "#697a6d", "hl_fn": "#1d5b85",
        },
        "dark": {
            "background": "#101a14", "heading": "#e8f0ea", "text": "#cfdbd2",
            "link": "#7fd4a1", "visited": "#b5a0d6", "code_bg": "#080f0b",
            "code_color": "#dce8df", "blockquote": "#b7c7bb", "surface": "#1a2b21",
            "muted": "#8fa394", "border": "rgba(207, 219, 210, 0.18)", "accent": "#eb844b",
            "danger": "#ff8589", "info": "#7fd4a1", "tint": "20%",
            "hl_kw": "#7fd4a1", "hl_str": "#eb9f6e", "hl_num": "#c8a8e8", "hl_com": "#7c9482", "hl_fn": "#85c1e8",
        },
    },
    "serif": {
        "name": "Newspaper Serif",
        "description": "Bookish Georgia serif typography on crisp newsprint.",
        "width": "720px",
        "font_main": "Georgia, 'Times New Roman', serif",
        "font_secondary": "Georgia, 'Times New Roman', serif",
        "font_scale": "1.06em",
        "light": {
            "background": "#fbfaf6", "heading": "#141414", "text": "#2c2c2c",
            "link": "#9e3410", "visited": "#6b4770", "code_bg": "#efede6",
            "code_color": "#1f1f1f", "blockquote": "#3d3d3d", "surface": "#f0eee7",
            "muted": "#616161", "border": "rgba(20, 20, 20, 0.16)", "accent": "#b84514",
            "danger": "#b82e35", "info": "#255e9c", "tint": "8%",
            "hl_kw": "#9e3410", "hl_str": "#25663b", "hl_num": "#783873", "hl_com": "#6e6e6e", "hl_fn": "#1f4e8c",
        },
        "dark": {
            "background": "#181715", "heading": "#f2efe9", "text": "#d9d4cb",
            "link": "#e88b58", "visited": "#c29bb8", "code_bg": "#0e0d0c",
            "code_color": "#e5e0d8", "blockquote": "#c2bcb2", "surface": "#252320",
            "muted": "#9e988e", "border": "rgba(242, 239, 233, 0.18)", "accent": "#e88b58",
            "danger": "#ff8589", "info": "#8cc2dd", "tint": "20%",
            "hl_kw": "#e88b58", "hl_str": "#8cc99b", "hl_num": "#d4a1cf", "hl_com": "#8f8980", "hl_fn": "#89bee0",
        },
    },
    "mono": {
        "name": "Terminal Mono",
        "description": "Typewriter monospace layout for notes, logs, and engineering journals.",
        "width": "760px",
        "font_main": "Consolas, Menlo, 'Courier New', monospace",
        "font_secondary": "Consolas, Menlo, 'Courier New', monospace",
        "font_scale": "0.96em",
        "light": {
            "background": "#faf9f5", "heading": "#111111", "text": "#2e2e2e",
            "link": "#b5420e", "visited": "#6e4c85", "code_bg": "#ecebe4",
            "code_color": "#111111", "blockquote": "#404040", "surface": "#eeede6",
            "muted": "#5e5e5e", "border": "rgba(17, 17, 17, 0.2)", "accent": "#cf5219",
            "danger": "#b82e35", "info": "#255e9c", "tint": "8%",
            "hl_kw": "#b5420e", "hl_str": "#25663b", "hl_num": "#783873", "hl_com": "#6e6e6e", "hl_fn": "#1f4e8c",
        },
        "dark": {
            "background": "#121212", "heading": "#f0f0f0", "text": "#d4d4d4",
            "link": "#f29150", "visited": "#bfa0db", "code_bg": "#080808",
            "code_color": "#e6e6e6", "blockquote": "#b8b8b8", "surface": "#1e1e1e",
            "muted": "#999999", "border": "rgba(240, 240, 240, 0.2)", "accent": "#f29150",
            "danger": "#ff8589", "info": "#8cc2dd", "tint": "20%",
            "hl_kw": "#f29150", "hl_str": "#88cc99", "hl_num": "#d4a1cf", "hl_com": "#888888", "hl_fn": "#89bee0",
        },
    },
}

_DANGEROUS_CSS_PATTERNS = [
    re.compile(r"</\s*style", re.IGNORECASE),
    re.compile(r"@import\b", re.IGNORECASE),
    re.compile(r"expression\s*\(", re.IGNORECASE),
    re.compile(r"javascript\s*:", re.IGNORECASE),
    re.compile(r"-moz-binding\s*:", re.IGNORECASE),
    re.compile(r"behavior\s*:", re.IGNORECASE),
]


def sanitize_css(raw_css: str) -> str:
    cleaned = raw_css or ""
    for pat in _DANGEROUS_CSS_PATTERNS:
        cleaned = pat.sub("/* blocked */", cleaned)
    return cleaned[:20000]


def _vars_block(palette: dict[str, str], width: str, font_main: str, font_secondary: str, font_scale: str) -> str:
    return (
        f"--width: {width};--font-main: {font_main};--font-secondary: {font_secondary};"
        f"--font-scale: {font_scale};--background-color: {palette['background']};"
        f"--heading-color: {palette['heading']};--text-color: {palette['text']};"
        f"--link-color: {palette['link']};--visited-color: {palette['visited']};"
        f"--code-background-color: {palette['code_bg']};--code-color: {palette['code_color']};"
        f"--blockquote-color: {palette['blockquote']};--surface: {palette['surface']};"
        f"--muted: {palette['muted']};--border: {palette['border']};--accent: {palette['accent']};"
        f"--danger: {palette['danger']};--info: {palette['info']};--tint: {palette['tint']};"
        f"--hl-kw: {palette['hl_kw']};--hl-str: {palette['hl_str']};--hl-num: {palette['hl_num']};"
        f"--hl-com: {palette['hl_com']};--hl-fn: {palette['hl_fn']};--radius: 3px;"
    )


def build_inline_css(
    theme_key: str = "fox",
    color_mode: str = "auto",
    custom_css: str = "",
    include_admin: bool = False,
    footer_fox_mark: str = "^•ᴥ•^",
) -> str:
    theme = THEMES.get(theme_key, THEMES["fox"])
    width = str(theme["width"])
    font_main = str(theme["font_main"])
    font_secondary = str(theme["font_secondary"])
    font_scale = str(theme["font_scale"])
    light = theme["light"]  # type: ignore[assignment]
    dark = theme["dark"]  # type: ignore[assignment]

    if footer_fox_mark not in FOX_FOOTER_MARKS:
        footer_fox_mark = "^•ᴥ•^"
    blink_mark, hover_mark, _ = FOX_FOOTER_MARKS[footer_fox_mark]
    rest_css = footer_fox_mark.replace("\\", "\\\\").replace('"', '\\"')
    blink_css = blink_mark.replace("\\", "\\\\").replace('"', '\\"')
    hover_css = hover_mark.replace("\\", "\\\\").replace('"', '\\"')

    if color_mode == "dark":
        root_css = f":root {{ color-scheme: dark; {_vars_block(dark, width, font_main, font_secondary, font_scale)} }}"
    elif color_mode == "light":
        root_css = f":root {{ color-scheme: light; {_vars_block(light, width, font_main, font_secondary, font_scale)} }}"
    else:
        root_css = (
            f":root {{ color-scheme: light dark; {_vars_block(light, width, font_main, font_secondary, font_scale)} }}"
            f"@media (prefers-color-scheme: dark) {{ :root {{ {_vars_block(dark, width, font_main, font_secondary, font_scale)} }} }}"
        )

    base_css = """
*, *::before, *::after { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  font-family: var(--font-secondary); font-size: var(--font-scale);
  margin: auto; padding: 20px; max-width: var(--width); text-align: left;
  background-color: var(--background-color); word-wrap: break-word;
  overflow-wrap: break-word; line-height: 1.55; color: var(--text-color);
}
.skip-link { position: absolute; left: -9999px; top: 0; background: var(--heading-color); color: var(--background-color); padding: 6px 10px; }
.skip-link:focus { left: 10px; top: 10px; z-index: 100; }
h1, h2, h3, h4, h5, h6 { font-family: var(--font-main); color: var(--heading-color); line-height: 1.3; text-wrap: balance; }
p { text-wrap: pretty; }
a { color: var(--link-color); cursor: pointer; text-decoration: none; }
a:hover { text-decoration: underline; text-underline-offset: 2px; }
a:focus-visible, button:focus-visible, input:focus-visible, textarea:focus-visible, select:focus-visible, summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
header { margin-bottom: 1.5em; }
.title { display: inline-flex; align-items: center; gap: 8px; }
.title:hover { text-decoration: none; }
.title h1 { font-size: 1.5em; margin: 0.4em 0; display: inline-flex; align-items: center; gap: 8px; }
.fox-icon { color: var(--accent); flex-shrink: 0; }
.fox-mark { font-weight: 400; font-family: Consolas, Menlo, monospace; white-space: nowrap; display: inline-block; color: var(--accent); cursor: default; transition: transform 0.15s ease; }
.fox-perked::before { content: "__FOX_REST__"; animation: fox-blink 8s infinite; }
.fox-perked:hover { transform: translateY(-1px); }
.fox-perked:hover::before { content: "__FOX_HOVER__"; animation: none; }
@keyframes fox-blink { 0%, 94% { content: "__FOX_REST__"; } 95%, 100% { content: "__FOX_BLINK__"; } }
@media (prefers-reduced-motion: reduce) { .fox-perked::before { animation: none; } }
nav { margin-top: 4px; }
header nav { display: flex; flex-flow: row wrap; justify-content: space-between; gap: 8px; }
nav a { margin-right: 10px; }
header nav a:last-child { margin-right: 0; }
strong, b { color: var(--heading-color); }
a strong, a b { color: inherit; }
main { line-height: 1.65; }
table { width: 100%; border-collapse: collapse; margin: 1.2em 0; }
th, td { border-bottom: 1px solid var(--border); padding: 8px 10px; text-align: left; }
th { color: var(--heading-color); }
hr { border: 0; border-top: 1px dashed var(--muted); margin: 1.8em 0; opacity: 0.6; }
img, video, audio { max-width: 100%; height: auto; border-radius: var(--radius); }
video, audio { margin: 1em 0; display: block; }
code { font-family: Consolas, Menlo, monospace; font-size: 0.92em; padding: 2px 5px; border-radius: var(--radius); background-color: var(--code-background-color); color: var(--code-color); }
pre { background-color: var(--code-background-color); color: var(--code-color); padding: 14px 16px; border-radius: var(--radius); overflow-x: auto; line-height: 1.45; margin: 1.2em 0; border: 1px solid var(--border); }
pre code { padding: 0; background: transparent; font-size: 0.9em; }
.highlight .k, .highlight .kd, .highlight .kn, .highlight .kr, .highlight .kt, .highlight .ow { color: var(--hl-kw); font-weight: bold; }
.highlight .s, .highlight .s1, .highlight .s2, .highlight .sb, .highlight .sd, .highlight .si { color: var(--hl-str); }
.highlight .m, .highlight .mi, .highlight .mf, .highlight .mh { color: var(--hl-num); }
.highlight .c, .highlight .c1, .highlight .cm, .highlight .cp { color: var(--hl-com); font-style: italic; }
.highlight .nf, .highlight .nc, .highlight .nb { color: var(--hl-fn); }
blockquote { border-left: 2px solid color-mix(in srgb, var(--accent) 60%, transparent); color: var(--blockquote-color); padding-left: 18px; margin-left: 0; font-style: italic; }
time { font-family: Consolas, Menlo, monospace; font-size: 0.92em; color: var(--muted); }
.muted { color: var(--muted); }
ul.blog-posts { list-style-type: none; padding: 0; margin: 1em 0; }
ul.blog-posts li { display: flex; align-items: baseline; gap: 12px; padding: 3px 0; }
ul.blog-posts li span.post-date { flex: 0 0 120px; }
ul.blog-posts li a:visited { color: var(--visited-color); }
ul.discover-posts { list-style: none; padding: 0; margin: 1em 0; }
ul.discover-posts li { display: flex; gap: 12px; padding: 8px 0; line-height: 1.35; }
ul.discover-posts li .rank { flex: 0 0 36px; font-family: Consolas, Menlo, monospace; color: var(--muted); }
.tags { display: flex; flex-wrap: wrap; gap: 6px; margin: 1.2em 0; }
.tag { display: inline-block; background-color: var(--surface); color: var(--text-color); padding: 2px 8px; border-radius: var(--radius); font-size: 0.88em; }
.tag:hover { text-decoration: none; background-color: color-mix(in srgb, var(--surface), var(--accent) 18%); }
.tag.active { border: 1px solid var(--accent); color: var(--heading-color); }
.nod-row { margin: 1.6em 0 1em; display: flex; align-items: center; }
button, input[type="submit"], a.btn { display: inline-block; margin: 0; padding: 5px 11px; background-color: var(--surface); color: var(--heading-color); font-family: inherit; font-size: 0.9em; line-height: 1.4; cursor: pointer; border: 1px solid var(--border); border-radius: var(--radius); text-decoration: none; }
button:hover, input[type="submit"]:hover, a.btn:hover { background-color: color-mix(in srgb, var(--surface), var(--accent) 16%); border-color: var(--accent); text-decoration: none; }
.nod-button { position: relative; display: inline-flex; align-items: center; justify-content: center; width: 30px; height: 30px; padding: 0; background: transparent; border: none; border-radius: 50%; }
.nod-button:hover { background-color: color-mix(in srgb, var(--accent) 14%, transparent); border-color: transparent; }
.nod-dot { width: 10px; height: 10px; border-radius: 50%; border: 2px solid var(--accent); background-color: transparent; display: block; transition: background-color 0.15s ease, transform 0.15s ease, box-shadow 0.15s ease; }
.nod-button:hover .nod-dot { transform: scale(1.18); }
.nod-button.nodded .nod-dot { background-color: var(--accent); box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 24%, transparent); }
.nod-button::after { content: attr(data-tooltip); position: absolute; left: 0; bottom: calc(100% + 7px); transform: translateY(2px); background-color: var(--surface); color: var(--heading-color); border: 1px solid var(--border); font-size: 0.78em; line-height: 1.2; padding: 4px 8px; border-radius: var(--radius); white-space: nowrap; pointer-events: none; opacity: 0; transition: opacity 0.08s ease, transform 0.08s ease; }
.nod-button:hover::after, .nod-button:focus-visible::after { opacity: 1; transform: translateY(0); }
.discover-filters { font-size: 0.9em; color: var(--muted); margin: 0.8em 0 1.2em; }
.discover-filters summary { cursor: pointer; }
.discover-filters a { margin-right: 10px; }
.post-meta { font-size: 0.92em; color: var(--muted); margin: -0.4em 0 1.4em; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.post-nav { display: flex; justify-content: space-between; gap: 16px; margin-top: 2em; padding-top: 1em; border-top: 1px solid var(--border); font-size: 0.92em; }
.search-bar { display: flex; gap: 8px; margin: 1em 0; }
.search-bar input[type="search"] { flex: 1; background-color: var(--surface); color: var(--text-color); border: 1px solid var(--border); border-radius: var(--radius); padding: 6px 10px; font-family: inherit; font-size: 0.95em; }
.badge { font-size: 0.78em; padding: 1px 6px; border-radius: var(--radius); background: var(--surface); color: var(--muted); margin-left: 6px; }
.badge.pin { color: var(--accent); }
.message { border-left: 3px solid var(--info); background-color: color-mix(in srgb, var(--info) var(--tint), transparent); padding: 8px 12px; margin: 12px 0; font-size: 0.92em; }
.message.error { border-color: var(--danger); background-color: color-mix(in srgb, var(--danger) var(--tint), transparent); }
.message.success { border-color: var(--accent); background-color: color-mix(in srgb, var(--accent) var(--tint), transparent); }
footer { padding: 28px 0 12px; text-align: center; font-size: 0.9em; color: var(--muted); margin-top: 2em; border-top: 1px solid var(--border); }
footer p { margin: 6px 0; }
"""

    admin_css = """
label { font-weight: bold; display: block; margin: 12px 0 4px; color: var(--heading-color); font-size: 0.92em; }
label.inline { display: inline-flex; align-items: center; gap: 6px; font-weight: normal; margin: 6px 14px 6px 0; cursor: pointer; }
textarea, input[type="text"], input[type="password"], input[type="url"], input[type="date"], input[type="email"], select {
  width: 100%; background-color: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
  line-height: 1.6; color: var(--text-color); padding: 9px 11px; font-family: inherit; font-size: 0.96em;
}
textarea.code-input { font-family: Consolas, Menlo, monospace; font-size: 0.92em; }
.editor-header { border-bottom: 1px solid var(--border); padding-bottom: 12px; margin-bottom: 12px; }
.editor-body { min-height: 420px; font-family: Consolas, Menlo, monospace; font-size: 0.96em; line-height: 1.65; }
.sticky-controls { position: sticky; top: 0; background-color: var(--background-color); padding: 8px 0; z-index: 10; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; border-bottom: 1px solid var(--border); margin-bottom: 12px; }
details.attributes { font-size: 0.92em; margin: 10px 0 14px; padding: 10px 12px; background: var(--surface); border-radius: var(--radius); border: 1px solid var(--border); }
details.attributes summary { cursor: pointer; font-weight: bold; color: var(--heading-color); }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
ul.post-list { list-style: none; padding: 0; margin: 1em 0; }
ul.post-list li { display: flex; flex-wrap: wrap; align-items: baseline; gap: 10px; padding: 10px 0; border-bottom: 1px solid var(--border); }
ul.post-list li .p-date { flex: 0 0 105px; }
ul.post-list li .p-title { flex: 1 1 220px; }
ul.post-list li .p-meta { font-size: 0.85em; color: var(--muted); }
.stat-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; margin: 1em 0 1.5em; }
.stat-card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 12px; }
.stat-card .num { font-size: 1.5em; font-weight: bold; color: var(--heading-color); font-family: Consolas, Menlo, monospace; }
.stat-card .lbl { font-size: 0.82em; color: var(--muted); }
.stat-lists { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 20px; margin-top: 1.2em; }
.stat-lists ul { list-style: none; padding: 0; margin: 0.5em 0; }
.stat-lists li { display: flex; justify-content: space-between; gap: 10px; padding: 6px 0; border-bottom: 1px solid var(--border); font-size: 0.92em; }
.preview-box { border: 1px dashed var(--accent); padding: 16px 20px; margin: 16px 0; border-radius: var(--radius); }
.theme-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 10px; margin: 12px 0; }
.theme-option { background: var(--surface); border: 1px solid var(--border); padding: 10px 12px; border-radius: var(--radius); }
.swatch-row { display: flex; gap: 6px; margin-top: 6px; }
.swatch { width: 18px; height: 18px; border-radius: 2px; border: 1px solid var(--border); display: inline-block; }
button.primary, input[type="submit"].primary, a.btn.primary { background-color: var(--accent); color: #fff; border-color: var(--accent); font-weight: bold; }
button.danger { color: var(--danger); border-color: var(--danger); }
""" if include_admin else ""

    base_css = (
        base_css.replace("__FOX_REST__", rest_css)
        .replace("__FOX_BLINK__", blink_css)
        .replace("__FOX_HOVER__", hover_css)
    )
    combined = root_css + "\n" + base_css + "\n" + admin_css
    cleaned = sanitize_css(custom_css)
    if cleaned.strip():
        combined += "\n/* Custom Blog CSS */\n" + cleaned.strip() + "\n"
    return combined
