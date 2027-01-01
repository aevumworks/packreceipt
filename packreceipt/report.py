"""A self-contained, bilingual HTML report; no external requests or file links."""

import base64
import hashlib
from html import escape
from importlib.resources import files
import unicodedata
from collections.abc import Iterator

from . import __version__
from .core import STATUSES

WORDS = {
    "en": {
        "html_lang": "en", "title": "Folder receipt", "print": "Print / PDF",
        "compare": "Version comparison", "verify": "Delivery verification",
        "same": "Folders match", "different": "Changes to review", "failed": "Delivery does not match",
        "before": "Expected" , "after": "Received", "old": "Before", "new": "After",
        "files": "files", "search": "Search file paths", "placeholder": "Find a file or folder…",
        "all": "All", "all_listed": "All listed", "compact": "Unchanged files omitted from this HTML report: {count:,}. Summary counts still cover every file.", "changes": "Changes", "shown": "shown", "of": "of",
        "none": "No files match this filter.", "bytes": "bytes", "size": "Size", "path": "Path",
        "details": "Show file details", "missing": "Not present",
        "modified": "Modified", "moved": "Same-content move", "added": "Added", "removed": "Removed", "unchanged": "Unchanged",
        "limit": "Checks relative paths and file bytes. Does not check empty folders, metadata, quality or sender identity.",
        "move_note": "Same-content moves pair only one unmatched old path with one unmatched new path. Matching bytes do not prove a rename occurred; any path change fails delivery verification.",
        "ambiguous": "Repeated content has multiple possible path matches. Those files remain added / removed.",
        "ambiguous_groups": "Repeated-content review groups", "group": "Group",
        "group_scope": "Each group lists possible old and new paths, not confirmed pairs. Search and filters below apply only to the file list.",
        "created": "Report time (UTC)", "empty": "Both folders contain no regular files.",
        "path_escapes": r"Control characters and bidi controls in paths are shown as literal escapes (e.g. \r, \n, \t, \u202e). Search can use those spellings. JSON retains the original paths.",
    },
    "zh": {
        "html_lang": "zh-CN", "title": "文件夹交付核对", "print": "打印 / PDF",
        "compare": "版本比较", "verify": "接收核验",
        "same": "文件一致", "different": "有变化，待核对", "failed": "交付不一致",
        "before": "预期交付", "after": "实际收到", "old": "上一版", "new": "当前版",
        "files": "个文件", "search": "搜索文件路径", "placeholder": "查找文件或文件夹…",
        "all": "全部", "all_listed": "全部列出的文件", "compact": "本 HTML 报告未列出 {count:,} 个相同文件；汇总统计仍覆盖全部文件。", "changes": "仅变化", "shown": "显示", "of": "/",
        "none": "没有符合筛选的文件。", "bytes": "字节", "size": "大小", "path": "路径",
        "details": "展开文件明细", "missing": "无此文件",
        "modified": "内容修改", "moved": "同内容移位", "added": "新增", "removed": "移除", "unchanged": "相同",
        "limit": "核对相对路径和文件字节，不检查空目录、元数据、作品质量或发送者身份。",
        "move_note": "同内容移位只配对未匹配路径中唯一的一对相同字节文件，不能证明实际发生过改名；接收核验中，路径变化仍算不一致。",
        "ambiguous": "存在重复内容的多种路径配对，相关文件保留为新增或移除。",
        "ambiguous_groups": "重复内容复核组", "group": "组",
        "group_scope": "每组列出待复核的旧路径和新路径，不是确认配对。下方搜索和筛选仅作用于文件列表。",
        "created": "报告时间（UTC）", "empty": "两个目录均无普通文件。",
        "path_escapes": r"路径中的控制字符及双向文字控制符以可见转义显示（例如 \r、\n、\t、\u202e）；可用转义形式搜索，JSON 保留原始路径。",
    },
}


def integrity(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


def path_text(value: str) -> str:
    """Preserve control-character distinctions through the HTML parser."""
    # Printable text cannot contain the escaped control, line/paragraph
    # separator or bidi-format characters. Keep the exact slow path for
    # all other input, including non-printable characters passed through.
    if value.isprintable():
        return value
    escapes = {"\r": r"\r", "\n": r"\n", "\t": r"\t"}
    bidi = {0x061c, 0x200e, 0x200f, *range(0x202a, 0x202f), *range(0x2066, 0x206a)}
    return "".join(escapes[ch] if ch in escapes else f"\\u{ord(ch):04x}"
                   if unicodedata.category(ch) in {"Cc", "Zl", "Zp"} or ord(ch) in bidi
                   else ch for ch in value)


def size_text(size: int) -> str:
    if size < 1024:
        return f"{size:,} B"
    units = ("KiB", "MiB", "GiB", "TiB")
    number = float(size)
    for unit in units:
        number /= 1024
        if number < 1024 or unit == units[-1]:
            return f"{number:,.1f} {unit}"
    raise AssertionError("unreachable")


def iter_render(result: dict, lang: str = "en", *, changes_only: bool = False) -> Iterator[str]:
    """Yield the same report in bounded row chunks; callers can spool it."""
    w = WORDS[lang]
    css = files("packreceipt").joinpath("report.css").read_text(encoding="utf-8")
    js = files("packreceipt").joinpath("report.js").read_text(encoding="utf-8")
    mode = result["mode"]
    labels = (w["before"], w["after"]) if mode == "verify" else (w["old"], w["new"])
    heading = w["same"] if result["matches"] else w["failed"] if mode == "verify" else w["different"]
    counts = result["counts"]
    badge_class = "match" if result["matches"] else "review"
    full_total = len(result["files"])
    changes = full_total - counts["unchanged"]
    total = changes if changes_only else full_total
    all_label = w["all_listed"] if changes_only else w["all"]
    compact_note = (f'<p class="compact-note">{escape(w["compact"].format(count=counts["unchanged"]))}</p>'
                    if changes_only else "")
    noscript = ("JavaScript is disabled. All listed files are shown; search and filters need JavaScript."
                if changes_only else "JavaScript is disabled. All files are shown; search and filters need JavaScript.")
    stats = "".join(
        f'<div class="stat {kind}"><span class="stat-value">{counts[kind]}</span><span>{w[kind]}</span></div>'
        for kind in STATUSES
    )
    buttons = [f'<button class="filter active" type="button" data-filter="changes" aria-pressed="true">{w["changes"]} <span>{changes}</span></button>']
    buttons.append(f'<button class="filter" type="button" data-filter="all" aria-pressed="false">{all_label} <span>{total}</span></button>')
    for kind in STATUSES:
        if counts[kind] and not (changes_only and kind == "unchanged"):
            buttons.append(f'<button class="filter" type="button" data-filter="{kind}" aria-pressed="false">{w[kind]} <span>{counts[kind]}</span></button>')
    def row_chunks():
        for row in result["files"]:
            kind = row["status"]
            if changes_only and kind == "unchanged":
                continue
            before, after = row["before"], row["after"]
            path = (after or before)["path"]
            path_html = escape(path_text(path))
            old_path = f'<span class="old-path">{escape(path_text(before["path"]))}</span>' if kind == "moved" else ""
            delta = (f'{size_text(before["size"])} <span aria-hidden="true">→</span> {size_text(after["size"])}'
                     if kind == "modified" else size_text((after or before)["size"]))
            detail = []
            for index, item in enumerate((before, after)):
                values = (f'<dl><dt>{w["path"]}</dt><dd>{escape(path_text(item["path"]))}</dd>'
                          f'<dt>{w["size"]}</dt><dd>{item["size"]:,} {w["bytes"]}</dd>'
                          f'<dt>SHA-256</dt><dd class="digest">{item["sha256"]}</dd></dl>') if item else f'<p>{w["missing"]}</p>'
                detail.append(f'<section class="file-side"><h3>{labels[index]}</h3>{values}</section>')
            original_search = " ".join(path_text(item["path"]) for item in (before, after) if item)
            search = original_search.casefold()
            original_attr = (f' data-search-original="{escape(original_search, quote=True)}"'
                             if original_search != search else "")
            # File names are untrusted data: escape text and attributes, never interpolate into JS.
            yield f'''<details class="file-row {kind}" data-kind="{kind}" data-search="{escape(search, quote=True)}"{original_attr}>
<summary><span class="status">{w[kind]}</span><span class="file-path">{old_path}<span>{path_html}</span></span><span class="file-size">{delta}</span><span class="chevron" aria-hidden="true">+</span></summary>
<div class="file-details">{"".join(detail)}</div></details>'''
    sides = []
    for index, key in enumerate(("before", "after")):
        part = result[key]
        sides.append(f'<div class="folder"><span class="folder-label">{labels[index]}</span><strong>{escape(part["label"])}</strong><span>{part["file_count"]:,} {w["files"]} <span aria-hidden="true">·</span> {size_text(part["bytes"])}</span></div>')
    notes = [w["limit"]]
    if any(path_text(item["path"]) != item["path"] for row in result["files"]
           for item in (row["before"], row["after"]) if item):
        notes.append(w["path_escapes"])
    if "verified_manifest_sha256" in result:
        prefix = ("Required manifest SHA-256 matched exact input bytes: " if lang == "en"
                  else "指定清单 SHA-256 与实际输入字节一致：")
        notes.append(prefix + result["verified_manifest_sha256"])
    if counts["moved"]:
        notes.append(w["move_note"])
    if result["ambiguous_content_groups"]:
        notes.append(w["ambiguous"])
    if not full_total:
        notes.append(w["empty"])
    groups = []
    for index, group in enumerate(result["ambiguous_content_groups"], 1):
        columns = []
        for label, role in zip(labels, ("removed", "added")):
            paths = group[role]
            items = "".join(f"<li>{escape(path_text(path))}</li>" for path in paths)
            columns.append(f'<div><h3>{label} · {len(paths)}</h3><ul>{items}</ul></div>')
        groups.append(f'<details class="ambiguity-group"><summary>{w["group"]} {index} · '
                      f'{len(group["removed"])} / {len(group["added"])}</summary>'
                      f'<div class="ambiguity-body"><p class="digest">SHA-256: {escape(group["sha256"])}</p>'
                      f'<div class="ambiguity-paths">{"".join(columns)}</div></div></details>')
    group_panel = (f'<section class="ambiguity-panel"><h2>{w["ambiguous_groups"]} · {len(groups)}</h2>'
                   f'<p>{w["group_scope"]}</p>{"".join(groups)}</section>') if groups else ""
    # Exact CSP hashes allow only the shipped inline code and styling.
    policy = f"default-src 'none'; style-src 'sha256-{integrity(css)}'; script-src 'sha256-{integrity(js)}'; base-uri 'none'; form-action 'none'"
    yield f'''<!doctype html>
<html lang="{w["html_lang"]}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{escape(policy, quote=True)}">
<title>PackReceipt · {w["title"]}</title><style>{css}</style></head>
<body><header class="topbar"><a class="brand" href="#main"><span class="brand-mark" aria-hidden="true">P</span>PackReceipt</a><button id="print" type="button">{w["print"]}</button></header>
<main id="main"><section class="verdict {badge_class}"><p class="mode">{w[mode]}</p><h1>{heading}</h1><div class="folder-pair">{"".join(sides)}</div></section>
<section class="stats" aria-label="{w[mode]}">{stats}</section>
{group_panel}<section class="file-list">{compact_note}<div class="toolbar"><label class="search"><span>{w["search"]}</span><input id="search" type="search" placeholder="{w["placeholder"]}" autocomplete="off"></label><p id="visible-count" aria-live="polite" data-prefix="{w["shown"]}" data-of="{w["of"]}" data-total="{total}"></p></div>
<nav class="filters" aria-label="{w["title"]}">{"".join(buttons)}</nav>
<noscript><p>{noscript}</p></noscript>
<div id="rows">'''
    yield from row_chunks()
    yield f'''</div><p id="empty" hidden>{w["none"]}</p></section>
<footer><div class="notes">{"".join(f"<p>{escape(note)}</p>" for note in notes)}</div><p class="stamp">PackReceipt {__version__} <span aria-hidden="true">·</span> {w["created"]} {escape(result["created_at"])}</p></footer>
</main><script>{js}</script></body></html>'''


def render(result: dict, lang: str = "en", *, changes_only: bool = False) -> str:
    """Compatibility API returning the complete report as a string."""
    return "".join(iter_render(result, lang, changes_only=changes_only))
