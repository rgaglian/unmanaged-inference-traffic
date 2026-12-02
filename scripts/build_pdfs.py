#!/usr/bin/env python3
"""Build the summary PDF and the slide deck from the project README.

The README is the only source of wording. This script typesets that wording.
It does not add findings, numbers, or names that are not in the file.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from reportlab.lib.colors import Color, HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
)

PAPER = HexColor("#f6f3ee")
INK = HexColor("#1c1915")
MUTED = HexColor("#5e584e")
ACCENT = HexColor("#0c5c56")
RULE = HexColor("#d9d2c6")
CREAM = HexColor("#f6f1e7")
INK_DEEP = HexColor("#142421")
COPPER = HexColor("#c4552a")

SLIDE_SIZE = (13.333 * inch, 7.5 * inch)
SHORT_LEADIN = 90

LINK_OR_EMPH = re.compile(
    r"\[([^\]]+)\]\(([^)]+)\)|\*\*([^*]+)\*\*|\*([^*]+)\*|`([^`]+)`"
)


@dataclass
class Heading:
    level: int
    text: str


@dataclass
class ParagraphBlock:
    text: str


@dataclass
class BulletList:
    items: list[str]


@dataclass
class Slide:
    body: str
    kicker: str | None = None
    urls: tuple[str, ...] = ()
    title: bool = False


@dataclass
class Fonts:
    sans: str = "Sans"
    sans_semi: str = "Sans-Semi"
    sans_bold: str = "Sans-Bold"
    body: str = "Body"


FONTS = Fonts()


def find_font(*names: str) -> str | None:
    roots = [
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
        Path.home() / ".fonts",
        Path.home() / ".local/share/fonts",
    ]
    for root in roots:
        if not root.is_dir():
            continue
        for name in names:
            matches = sorted(root.rglob(name))
            if matches:
                return str(matches[0])
    return None


def register_fonts() -> None:
    sans = find_font("Inter-Regular.ttf", "LiberationSans-Regular.ttf")
    sans_semi = find_font("Inter-SemiBold.ttf", "Inter-Bold.ttf", "LiberationSans-Bold.ttf")
    sans_bold = find_font("Inter-Bold.ttf", "LiberationSans-Bold.ttf")
    sans_italic = find_font("Inter-Italic.ttf", "LiberationSans-Italic.ttf")
    sans_bold_italic = find_font("Inter-BoldItalic.ttf", "LiberationSans-BoldItalic.ttf")
    serif = find_font("LiberationSerif-Regular.ttf", "Inter-Regular.ttf")
    serif_bold = find_font("LiberationSerif-Bold.ttf", "Inter-Bold.ttf")
    serif_italic = find_font("LiberationSerif-Italic.ttf", "Inter-Italic.ttf")
    serif_bold_italic = find_font("LiberationSerif-BoldItalic.ttf", "Inter-BoldItalic.ttf")
    required = {
        "sans": sans,
        "sans semibold": sans_semi,
        "sans bold": sans_bold,
        "sans italic": sans_italic,
        "sans bold italic": sans_bold_italic,
        "serif": serif,
        "serif bold": serif_bold,
        "serif italic": serif_italic,
        "serif bold italic": serif_bold_italic,
    }
    missing = [name for name, path in required.items() if not path]
    if missing:
        raise SystemExit("missing fonts: " + ", ".join(missing))

    pdfmetrics.registerFont(TTFont("Sans", sans))
    pdfmetrics.registerFont(TTFont("Sans-Semi", sans_semi))
    pdfmetrics.registerFont(TTFont("Sans-Bold", sans_bold))
    pdfmetrics.registerFont(TTFont("Sans-Italic", sans_italic))
    pdfmetrics.registerFont(TTFont("Sans-BoldItalic", sans_bold_italic))
    registerFontFamily(
        "Sans",
        normal="Sans",
        bold="Sans-Bold",
        italic="Sans-Italic",
        boldItalic="Sans-BoldItalic",
    )
    pdfmetrics.registerFont(TTFont("Body", serif))
    pdfmetrics.registerFont(TTFont("Body-Bold", serif_bold))
    pdfmetrics.registerFont(TTFont("Body-Italic", serif_italic))
    pdfmetrics.registerFont(TTFont("Body-BoldItalic", serif_bold_italic))
    registerFontFamily(
        "Body",
        normal="Body",
        bold="Body-Bold",
        italic="Body-Italic",
        boldItalic="Body-BoldItalic",
    )


def parse_blocks(markdown: str) -> list[Heading | ParagraphBlock | BulletList]:
    blocks: list[Heading | ParagraphBlock | BulletList] = []
    paragraph: list[str] = []
    items: list[str] = []

    def flush_paragraph() -> None:
        nonlocal paragraph
        if paragraph:
            blocks.append(ParagraphBlock(" ".join(paragraph)))
            paragraph = []

    def flush_items() -> None:
        nonlocal items
        if items:
            blocks.append(BulletList(items))
            items = []

    for raw in markdown.splitlines():
        line = raw.rstrip()
        if not line.strip():
            flush_paragraph()
            flush_items()
            continue
        if line.startswith("#"):
            flush_paragraph()
            flush_items()
            marks = len(line) - len(line.lstrip("#"))
            blocks.append(Heading(marks, line[marks:].strip()))
            continue
        if line.startswith("- "):
            flush_paragraph()
            items.append(line[2:].strip())
            continue
        if items and (raw.startswith(" ") or raw.startswith("\t")):
            items[-1] = (items[-1] + " " + line.strip()).strip()
            continue
        flush_items()
        paragraph.append(line.strip())
    flush_paragraph()
    flush_items()
    return blocks


def xml_escape(text: str, quotes: bool = False) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if quotes:
        text = text.replace('"', "&quot;")
    return text


def parse_inline(markdown: str) -> tuple[str, tuple[str, ...]]:
    """Visible wording, plus http(s) URLs in the order they appear."""
    urls: list[str] = []
    parts: list[str] = []
    position = 0
    for match in LINK_OR_EMPH.finditer(markdown):
        parts.append(markdown[position : match.start()])
        if match.group(1) is not None:
            label, url = match.group(1), match.group(2).strip()
            parts.append(label)
            if url.startswith(("http://", "https://")):
                urls.append(url)
        elif match.group(3) is not None:
            parts.append(match.group(3))
        elif match.group(4) is not None:
            parts.append(match.group(4))
        else:
            parts.append(match.group(5))
        position = match.end()
    parts.append(markdown[position:])
    text = re.sub(r"\s+", " ", "".join(parts)).strip()
    seen: set[str] = set()
    unique: list[str] = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            unique.append(url)
    return text, tuple(unique)


def inline_to_markup(markdown: str) -> str:
    parts: list[str] = []
    position = 0
    for match in LINK_OR_EMPH.finditer(markdown):
        parts.append(xml_escape(markdown[position : match.start()]))
        if match.group(1) is not None:
            label, url = match.group(1), match.group(2).strip()
            label_xml = xml_escape(label)
            if url.startswith(("http://", "https://")):
                href = xml_escape(url, quotes=True)
                parts.append(f'<link href="{href}" color="#0c5c56">{label_xml}</link>')
            else:
                parts.append(label_xml)
        elif match.group(3) is not None:
            parts.append(f"<b>{xml_escape(match.group(3))}</b>")
        elif match.group(4) is not None:
            parts.append(f"<i>{xml_escape(match.group(4))}</i>")
        else:
            parts.append(xml_escape(match.group(5)))
        position = match.end()
    parts.append(xml_escape(markdown[position:]))
    return "".join(parts)


def split_sentences(markdown: str) -> list[str]:
    """Split on sentence endings without breaking version numbers or links."""
    protected: list[str] = []

    def hold(match: re.Match[str]) -> str:
        protected.append(match.group(0))
        return f"\x00{len(protected) - 1}\x00"

    safe = re.sub(r"\[[^\]]+\]\([^)]+\)", hold, markdown)
    pieces = re.split(r"(?<=[.?!])['\"\)\]]*\s+", safe)
    sentences: list[str] = []
    for piece in pieces:
        piece = piece.strip()
        if not piece:
            continue
        piece = re.sub(r"\x00(\d+)\x00", lambda m: protected[int(m.group(1))], piece)
        sentences.append(piece.strip())
    return sentences or [markdown.strip()]


def emphasis_phrase(markdown: str) -> str | None:
    match = re.search(r"\*([^*]+)\*", markdown)
    if not match:
        return None
    return re.sub(r"\s+", " ", match.group(1)).strip() or None


def slides_from_blocks(blocks: list[Heading | ParagraphBlock | BulletList]) -> list[Slide]:
    slides: list[Slide] = []
    title: str | None = None
    heading: str | None = None
    pending_kicker: str | None = None

    for index, block in enumerate(blocks):
        nxt = blocks[index + 1] if index + 1 < len(blocks) else None
        if isinstance(block, Heading):
            text, _urls = parse_inline(block.text)
            if block.level == 1:
                if title is not None:
                    raise SystemExit("README has more than one level-1 heading")
                title = text
                slides.append(Slide(body=text, title=True))
            else:
                heading = text
                pending_kicker = None
            continue
        if isinstance(block, ParagraphBlock):
            leads_list = isinstance(nxt, BulletList) and block.text.rstrip().endswith(":")
            plain, urls = parse_inline(block.text)
            if leads_list and len(plain) <= SHORT_LEADIN:
                pending_kicker = plain[:-1].rstrip()
                continue
            for sentence in split_sentences(block.text):
                sentence_plain, sentence_urls = parse_inline(sentence)
                if sentence_plain:
                    slides.append(
                        Slide(body=sentence_plain, kicker=heading, urls=sentence_urls)
                    )
            if leads_list:
                pending_kicker = emphasis_phrase(block.text) or heading
            else:
                pending_kicker = None
            continue
        kicker = pending_kicker or heading
        for item in block.items:
            plain, urls = parse_inline(item)
            if plain:
                slides.append(Slide(body=plain, kicker=kicker, urls=urls))
        pending_kicker = None

    if not title:
        raise SystemExit("README has no level-1 heading to use as the title")
    if len(slides) < 2:
        raise SystemExit("README did not produce any content slides")
    return slides


def covered_units(blocks: list[Heading | ParagraphBlock | BulletList]) -> list[str]:
    """Wording that must survive into both PDFs, taken only from the README."""
    units: list[str] = []
    for block in blocks:
        if isinstance(block, Heading):
            text, _urls = parse_inline(block.text)
            units.append(text)
        elif isinstance(block, ParagraphBlock):
            for sentence in split_sentences(block.text):
                text, _urls = parse_inline(sentence)
                units.append(text.rstrip(":").strip())
        else:
            for item in block.items:
                text, _urls = parse_inline(item)
                units.append(text)
    return [unit for unit in units if unit]


def assert_coverage(blocks: list[Heading | ParagraphBlock | BulletList], slides: list[Slide], summary_text: str) -> None:
    slide_blob = "\n".join(
        " ".join(part for part in (slide.kicker, slide.body, " ".join(slide.urls)) if part)
        for slide in slides
    )
    missing_slides = [unit for unit in covered_units(blocks) if unit not in slide_blob]
    missing_summary = [unit for unit in covered_units(blocks) if unit not in summary_text]
    if missing_slides or missing_summary:
        lines = ["README wording missing from a PDF:"]
        for unit in missing_slides:
            lines.append("  slides: " + unit)
        for unit in missing_summary:
            lines.append("  summary: " + unit)
        raise SystemExit("\n".join(lines))


def wrap_text(text: str, font: str, size: float, max_width: float) -> list[str]:
    lines: list[str] = []
    current = ""

    def pieces(word: str) -> list[str]:
        if pdfmetrics.stringWidth(word, font, size) <= max_width:
            return [word]
        chunks: list[str] = []
        buf = ""
        for char in word:
            trial = buf + char
            if buf and pdfmetrics.stringWidth(trial, font, size) > max_width:
                chunks.append(buf)
                buf = char
            else:
                buf = trial
        if buf:
            chunks.append(buf)
        return chunks

    for word in text.split():
        for piece in pieces(word):
            trial = piece if not current else current + " " + piece
            if current and pdfmetrics.stringWidth(trial, font, size) > max_width:
                lines.append(current)
                current = piece
            else:
                current = trial
    if current:
        lines.append(current)
    return lines or [""]


def fit_block(text: str, font: str, max_width: float, max_height: float, start: float) -> tuple[float, float, list[str]]:
    size = start
    minimum = 12
    while size >= minimum:
        leading = size * 1.28
        lines = wrap_text(text, font, size, max_width)
        if len(lines) * leading <= max_height:
            return size, leading, lines
        size -= 0.5
    leading = minimum * 1.22
    return minimum, leading, wrap_text(text, font, minimum, max_width)


class OutlineEntry(Flowable):
    def __init__(self, key: str, title: str, level: int):
        super().__init__()
        self.key = key
        self.title = title
        self.level = level

    def wrap(self, avail_width: float, avail_height: float) -> tuple[float, float]:
        return (0, 0)

    def draw(self) -> None:
        self.canv.bookmarkHorizontal(self.key, 0, 0)
        self.canv.addOutlineEntry(self.title, self.key, self.level, 0)


class ShortRule(Flowable):
    def __init__(self, color: Color, length: float = 42, thickness: float = 2):
        super().__init__()
        self.color = color
        self.length = length
        self.thickness = thickness
        self.height = 12

    def wrap(self, avail_width: float, avail_height: float) -> tuple[float, float]:
        self.width = avail_width
        return (avail_width, self.height)

    def draw(self) -> None:
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.thickness)
        self.canv.setLineCap(1)
        self.canv.line(0, 5, self.length, 5)


def draw_summary_page(pdf: canvas.Canvas, doc: BaseDocTemplate) -> None:
    width, height = A4
    pdf.saveState()
    pdf.setFillColor(PAPER)
    pdf.rect(0, 0, width, height, fill=1, stroke=0)
    pdf.setFillColor(ACCENT)
    pdf.rect(0, height - 8, width, 8, fill=1, stroke=0)
    pdf.setFillColor(MUTED)
    pdf.setFont("Sans", 8)
    title = getattr(doc, "doc_title", "")
    pdf.drawString(18 * mm, 9 * mm, title)
    pdf.drawRightString(width - 18 * mm, 9 * mm, str(doc.page))
    pdf.restoreState()


def summary_story(blocks: list[Heading | ParagraphBlock | BulletList], title: str) -> tuple[list, str]:
    title_style = ParagraphStyle(
        "title",
        fontName="Sans-Semi",
        fontSize=26,
        leading=31,
        textColor=INK,
        spaceAfter=2,
    )
    heading_style = ParagraphStyle(
        "heading",
        fontName="Sans-Semi",
        fontSize=13,
        leading=17,
        textColor=ACCENT,
        spaceBefore=14,
        spaceAfter=4,
        keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "body",
        fontName="Body",
        fontSize=11,
        leading=15.5,
        textColor=INK,
        spaceAfter=8,
    )
    bullet_style = ParagraphStyle(
        "bullet",
        parent=body_style,
        leftIndent=14,
        bulletIndent=0,
        bulletFontName="Sans",
        bulletFontSize=10,
        bulletColor=ACCENT,
        spaceBefore=1,
        spaceAfter=3,
    )
    story: list = []
    plain_parts: list[str] = [title]
    story.append(Spacer(1, 4))
    story.append(Paragraph(xml_escape(title), title_style))
    story.append(ShortRule(ACCENT))
    outline_n = 0
    for index, block in enumerate(blocks):
        nxt = blocks[index + 1] if index + 1 < len(blocks) else None
        if isinstance(block, Heading):
            if block.level == 1:
                continue
            text, _urls = parse_inline(block.text)
            plain_parts.append(text)
            outline_n += 1
            entry = OutlineEntry(f"h{outline_n}", text, 0)
            story.append(entry)
            story.append(Paragraph(inline_to_markup(block.text), heading_style))
            continue
        if isinstance(block, ParagraphBlock):
            text, _urls = parse_inline(block.text)
            plain_parts.append(text)
            leads_list = isinstance(nxt, BulletList) and block.text.rstrip().endswith(":")
            style = body_style
            if leads_list:
                style = ParagraphStyle(
                    f"lead{index}",
                    parent=body_style,
                    keepWithNext=True,
                    spaceAfter=3,
                )
            story.append(Paragraph(inline_to_markup(block.text), style))
            continue
        for item in block.items:
            text, _urls = parse_inline(item)
            plain_parts.append(text)
            story.append(Paragraph(inline_to_markup(item), bullet_style, bulletText="•"))
    return story, "\n".join(plain_parts)


def write_summary(path: Path, blocks: list[Heading | ParagraphBlock | BulletList], title: str) -> tuple[int, str]:
    story, plain = summary_story(blocks, title)
    frame = Frame(
        18 * mm,
        16 * mm,
        A4[0] - 36 * mm,
        A4[1] - 32 * mm,
        showBoundary=0,
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    doc = BaseDocTemplate(
        str(path),
        pagesize=A4,
        title=title,
        author="",
    )
    doc.doc_title = title
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=draw_summary_page)])
    doc.build(story)
    return doc.page, plain


def start_size(text: str) -> float:
    length = len(text)
    if length < 70:
        return 34
    if length < 140:
        return 28
    if length < 260:
        return 22
    if length < 420:
        return 18
    return 15


def draw_content_slide(pdf: canvas.Canvas, slide: Slide, number: int) -> None:
    width, height = SLIDE_SIZE
    pdf.setFillColor(PAPER)
    pdf.rect(0, 0, width, height, fill=1, stroke=0)
    pdf.setFillColor(ACCENT)
    pdf.rect(0, 0, 0.1 * inch, height, fill=1, stroke=0)

    left = 0.78 * inch
    content_w = width - left - 0.68 * inch
    footer_y = 0.40 * inch

    url_size = 9
    url_leading = 12
    url_lines: list[tuple[str, str]] = []
    for url in slide.urls:
        for line in wrap_text(url, "Sans", url_size, content_w):
            url_lines.append((line, url))
    url_block = len(url_lines) * url_leading

    area_bottom = footer_y + (url_block + 0.28 * inch if url_lines else 0.36 * inch)
    area_top = height - 0.58 * inch
    available = area_top - area_bottom

    kicker_size = 12
    kicker_leading = 16
    kicker_lines = wrap_text(slide.kicker, "Sans-Semi", kicker_size, content_w) if slide.kicker else []
    kicker_block = len(kicker_lines) * kicker_leading
    font = "Sans-Semi" if len(slide.body) < 240 else "Sans"
    # Leave room for the kicker, the short rule, and a gap that clears the body.
    rule_block = (6 + 8 + start_size(slide.body) * 0.78) if kicker_lines else 0
    body_room = max(available - kicker_block - rule_block, 72)
    size, leading, lines = fit_block(slide.body, font, content_w, body_room, start_size(slide.body))
    rule_to_body = (8 + size * 0.82) if kicker_lines else 0
    stack = kicker_block + (6 + rule_to_body if kicker_lines else 0) + len(lines) * leading

    # Baselines run downward. Start the stack at the top of the area, and
    # center it when the idea does not fill the slide.
    if stack < available * 0.78:
        first_baseline = area_bottom + (available + stack) / 2 - kicker_size
    else:
        first_baseline = area_top - (kicker_size if kicker_lines else size)
    y = first_baseline

    if kicker_lines:
        pdf.setFillColor(ACCENT)
        pdf.setFont("Sans-Semi", kicker_size)
        for line in kicker_lines:
            pdf.drawString(left, y, line)
            y -= kicker_leading
        y -= 6
        pdf.setStrokeColor(ACCENT)
        pdf.setLineWidth(1.5)
        pdf.setLineCap(1)
        pdf.line(left, y, left + 36, y)
        y -= rule_to_body

    pdf.setFillColor(INK)
    pdf.setFont(font, size)
    for line in lines:
        pdf.drawString(left, y, line)
        y -= leading

    if url_lines:
        link_y = area_bottom - 0.16 * inch - url_leading
        pdf.setFillColor(ACCENT)
        pdf.setFont("Sans", url_size)
        for line, url in url_lines:
            pdf.drawString(left, link_y, line)
            text_width = pdfmetrics.stringWidth(line, "Sans", url_size)
            pdf.linkURL(
                url,
                (left, link_y - 2, min(left + text_width, width - 0.4 * inch), link_y + url_size),
                relative=0,
                thickness=0,
            )
            link_y -= url_leading

    pdf.setFillColor(MUTED)
    pdf.setFont("Sans", 10)
    pdf.drawRightString(width - 0.48 * inch, footer_y, f"{number:02d}")


def draw_title_slide(pdf: canvas.Canvas, title: str) -> None:
    width, height = SLIDE_SIZE
    pdf.setFillColor(INK_DEEP)
    pdf.rect(0, 0, width, height, fill=1, stroke=0)
    pdf.setFillColor(COPPER)
    pdf.rect(0, 0, 0.12 * inch, height, fill=1, stroke=0)
    left = 0.9 * inch
    max_w = width - 1.7 * inch
    size, leading, lines = fit_block(title, "Sans-Semi", max_w, height * 0.62, 52)
    block_h = len(lines) * leading
    y = (height + block_h) / 2 - leading * 0.15
    pdf.setFillColor(CREAM)
    pdf.setFont("Sans-Semi", size)
    for line in lines:
        pdf.drawString(left, y, line)
        y -= leading
    pdf.setFillColor(HexColor("#8fcec6"))
    pdf.setFont("Sans", 11)
    pdf.drawRightString(width - 0.5 * inch, 0.42 * inch, "01")


def write_slides(path: Path, slides: list[Slide], title: str) -> int:
    pdf = canvas.Canvas(str(path), pagesize=SLIDE_SIZE)
    pdf.setTitle(title)
    for index, slide in enumerate(slides, start=1):
        if slide.title:
            draw_title_slide(pdf, slide.body)
        else:
            draw_content_slide(pdf, slide, index)
        pdf.showPage()
    pdf.save()
    return len(slides)


def write_atomic(path: Path, writer) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        writer(temporary)
        temporary.replace(path)
    except Exception:
        if temporary.exists():
            temporary.unlink()
        raise


def page_count(path: Path) -> int:
    data = path.read_bytes()
    return len(re.findall(rb"/Type\s*/Page(?!s)", data))


def build(readme: Path, summary: Path, slides_path: Path) -> None:
    markdown = readme.read_text(encoding="utf-8")
    if not markdown.strip():
        raise SystemExit(f"{readme} is empty")
    register_fonts()
    blocks = parse_blocks(markdown)
    slides = slides_from_blocks(blocks)
    title = next(slide.body for slide in slides if slide.title)

    summary_pages = 0
    summary_plain = ""

    def write_summary_file(path: Path) -> None:
        nonlocal summary_pages, summary_plain
        summary_pages, summary_plain = write_summary(path, blocks, title)

    slide_pages = 0

    def write_slide_file(path: Path) -> None:
        nonlocal slide_pages
        slide_pages = write_slides(path, slides, title)

    # Coverage uses the text that will be drawn. Build the summary story once
    # up front so a missing sentence fails before either file is replaced.
    _story, summary_plain = summary_story(blocks, title)
    assert_coverage(blocks, slides, summary_plain)

    write_atomic(summary, write_summary_file)
    write_atomic(slides_path, write_slide_file)

    summary_pages = page_count(summary)
    slide_pages = page_count(slides_path)
    if summary_pages < 1 or summary.stat().st_size == 0:
        raise SystemExit(f"summary PDF is empty: {summary}")
    if slide_pages != len(slides) or slides_path.stat().st_size == 0:
        raise SystemExit(
            f"slide PDF has {slide_pages} pages for {len(slides)} slides: {slides_path}"
        )
    print(f"summary: {summary} ({summary_pages} pages)")
    print(f"slides: {slides_path} ({slide_pages} slides)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build PDFs from the project README.")
    parser.add_argument("--readme", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--slides", type=Path, required=True)
    args = parser.parse_args(argv)
    if not args.readme.is_file():
        raise SystemExit(f"README not found: {args.readme}")
    build(args.readme, args.summary, args.slides)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        sys.exit(0)
