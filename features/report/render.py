"""The report as one self-contained HTML page: inline style sheet, inline shapes, no scripts, no fonts or pictures from
the internet, a print style sheet so "Print to PDF" gives clean A4 / Letter pages. Colours and type come from
``core.theme`` (the light palette, whatever mode the app is in: paper is white). Every text passes through the masker.
"""
from __future__ import annotations

import html
import time

from core import language, paths, theme
from core.verdict import Status, word

from . import texts

FONT_STACK = '"IBM Plex Sans", "Segoe UI", "Helvetica Neue", Arial, sans-serif'
FONT_DATA = '"IBM Plex Mono", Consolas, Menlo, monospace'


def _icon(name: str) -> str:
    """A Lucide shape as inline SVG, drawn in the surrounding text colour; '' when the file is missing."""
    try:
        svg = (paths.assets_dir() / 'icons' / f'{name}.svg').read_text(encoding='utf-8')
    except OSError:
        return ''
    start = svg.index('<svg')
    svg = svg[start:]
    svg = svg.replace(' xmlns="http://www.w3.org/2000/svg"', '')       # inline in HTML it needs no namespace address
    return svg.replace('<svg', '<svg class="ic" aria-hidden="true"', 1)


def _style() -> str:
    c, s = theme.LIGHT_COLOURS, theme.LIGHT_STATUS
    rules = [
        f'*{{box-sizing:border-box}}',
        f'html{{color-scheme:light}}',
        f'body{{margin:0;background:{c["paper"]};color:{c["ink"]};font:14px/1.5 {FONT_STACK}}}',
        f'main{{max-width:880px;margin:0 auto;padding:32px}}',
        f'h1{{font-size:26px;line-height:1.25;font-weight:600;margin:0 0 4px}}',
        f'h2{{font-size:17px;font-weight:600;margin:0}}',
        f'p{{margin:0}}',
        f'.muted{{color:{c["ink_muted"]}}}',
        f'.small{{font-size:12px}}',
        f'.mono{{font-family:{FONT_DATA}}}',
        f'header{{border-bottom:2px solid {c["ink"]};padding-bottom:16px;margin-bottom:24px}}',
        f'.facts{{display:flex;flex-wrap:wrap;gap:4px 24px;margin-top:12px}}',
        f'.facts span b{{font-weight:500;color:{c["ink_muted"]};margin-right:6px}}',
        f'.verdict{{display:flex;gap:12px;align-items:flex-start;margin:0 0 24px}}',
        f'.verdict .ic{{width:26px;height:26px;flex:none;margin-top:3px}}',
        f'.verdict .big{{font-size:22px;line-height:1.3;font-weight:600}}',
        f'section{{margin:0 0 24px;break-inside:avoid;page-break-inside:avoid}}',
        f'.head{{display:flex;align-items:center;gap:12px;border-bottom:1px solid {c["rule_strong"]};padding-bottom:8px}}',
        f'.head h2{{flex:1}}',
        f'.badge{{display:inline-flex;align-items:center;gap:6px;border-radius:{theme.RADIUS["badge"]}px;padding:2px 8px;'
        f'font-size:12px;font-weight:500;white-space:nowrap;-webkit-print-color-adjust:exact;print-color-adjust:exact}}',
        f'.badge .ic{{width:14px;height:14px}}',
        f'.ic{{stroke:currentColor;fill:none;stroke-width:{theme.STROKE};stroke-linecap:round;stroke-linejoin:round}}',
        f'table{{width:100%;min-width:560px;border-collapse:collapse;table-layout:fixed}}',
        f'.scroll{{overflow-x:auto}}',
        f'th{{text-align:left;font-size:12px;font-weight:500;color:{c["ink_muted"]};padding:6px 12px 6px 0}}',
        f'td{{vertical-align:top;padding:8px 12px 8px 0;border-top:1px solid {c["rule"]}}}',
        f'td.n{{white-space:nowrap}}',
        f'td.v{{font-weight:500;font-variant-numeric:tabular-nums}}',
        f'.gone{{color:{c["ink_muted"]}}}',
        f'footer{{border-top:1px solid {c["rule_strong"]};padding-top:12px;margin-top:32px}}',
        f'.private{{font-style:italic;color:{c["ink_muted"]}}}',
    ]
    for key, look in s.items():
        rules.append(f'.badge.{key}{{color:{look["fg"]};background:{look["tint"]}}}')
        rules.append(f'.verdict.{key} .ic{{color:{look["fg"]}}}')
    rules.append('@page{margin:16mm}')
    rules.append(f'@media print{{body{{background:#fff;font-size:11pt}}main{{max-width:none;padding:0}}'
                 f'a{{color:inherit}}tr{{break-inside:avoid}}h2{{break-after:avoid}}table{{min-width:0}}.scroll{{overflow:visible}}}}')
    return '\n'.join(rules)


class Page:
    def __init__(self, report, masker):
        self.report, self.m = report, masker

    def e(self, value) -> str:
        return html.escape(self.m.text(value), quote=True)

    def badge(self, status: Status | None) -> str:
        if status is None:
            return f'<span class="muted">–</span>'
        look = theme.LIGHT_STATUS[status.value]
        return f'<span class="badge {status.value}">{_icon(look["icon"])}{html.escape(word(status))}</span>'

    def value(self, item) -> str:
        if item.private:
            shown = self.m.private(item.value, texts.HIDDEN)
            cls = 'private' if self.m.hide else 'mono'
            return f'<span class="{cls}">{html.escape(shown)}</span>'
        return self.e(item.value)

    def facts(self) -> str:
        parts = [f'<span><b>{self.e(i.name)}</b>{self.value(i)}</span>' for i in self.report.computer]
        return '<div class="facts small">' + ''.join(parts) + '</div>'

    def section(self, section) -> str:
        head = (f'<div class="head"><h2>{self.e(section.title)}</h2>'
                f'{self.head_badge(section)}</div>')
        parts = [head]
        meta = ' · '.join(p for p in (section.headline, section.when) if p)
        if meta:
            parts.append(f'<p class="muted" style="margin:8px 0 4px">{self.e(meta)}</p>')
        if section.items:
            rows = []
            for item in section.items:
                notes = ' '.join(p for p in (item.note, texts.HEALTHY_RANGE.format(range=item.healthy)
                                             if item.healthy else '') if p)
                value = self.value(item)
                gone = ' class="n v gone"' if item.value == texts.NOT_MEASURED else ' class="v"'
                rows.append(f'<tr><td class="n">{self.badge(item.status)}</td><td>{self.e(item.name)}</td>'
                            f'<td{gone}>{value}</td><td class="small muted">{self.e(notes)}</td></tr>')
            heads = ''.join(f'<th>{html.escape(h)}</th>' for h in texts.TABLE_HEADS.values())
            cols = '<colgroup><col style="width:118px"><col style="width:27%"><col style="width:36%"><col></colgroup>'
            parts.append(f'<div class="scroll"><table>{cols}<thead><tr>{heads}</tr></thead><tbody>{"".join(rows)}</tbody>'
                         f'</table></div>')
        return '<section>' + ''.join(parts) + '</section>'

    def head_badge(self, section) -> str:
        if not section.measured:
            return self.not_measured_badge()
        return self.badge(section.status) if section.status is not None else ''

    @staticmethod
    def not_measured_badge() -> str:
        look = theme.LIGHT_STATUS['limited']
        return f'<span class="badge limited">{_icon(look["icon"])}{html.escape(texts.NOT_MEASURED)}</span>'

    def build(self) -> str:
        r = self.report
        when = time.strftime('%Y-%m-%d %H:%M', time.localtime(r.when))
        look = r.verdict.status.value
        shape = _icon(theme.LIGHT_STATUS[look]['icon'])
        footer = texts.FOOTER_HIDDEN if r.hide else texts.FOOTER_SHOWN
        body = [
            f'<header><h1>{html.escape(texts.DOC_TITLE)}</h1>',
            f'<p class="muted">{html.escape(texts.GENERATED.format(when=when))}</p>', self.facts(), '</header>',
            f'<div class="verdict {look}">{shape}<div><p class="big">{self.e(r.verdict.text)}</p>'
            f'<p class="muted">{self.e(r.summary)}</p></div></div>',
            *(self.section(s) for s in r.sections),
            f'<footer class="small muted"><p>{html.escape(footer)}</p>'
            f'<p>{html.escape(texts.PRINT_HINT)}</p></footer>',
        ]
        return ('<!DOCTYPE html>\n'
                f'<html lang="{"es-MX" if language.current() == language.SPANISH else "en"}">\n<head>\n'
                '<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
                '<meta name="referrer" content="no-referrer">\n'
                f'<title>{html.escape(texts.DOC_TITLE)} · {when}</title>\n<style>\n{_style()}\n</style>\n</head>\n'
                f'<body><main>\n{chr(10).join(body)}\n</main></body>\n</html>\n')


def document(report, masker) -> str:
    return Page(report, masker).build()
