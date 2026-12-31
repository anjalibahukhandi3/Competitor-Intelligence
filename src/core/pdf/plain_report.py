"""PDF layout drawn with reportlab alone, for computers without Pango.

``PDFReportGenerator`` uses it when WeasyPrint cannot run.
"""

from io import BytesIO
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

from src.core.pdf.content import ABOUT, Block, build_content
from src.domains.reports.models import Report

INK, BLUE, GREY, LINE, PANEL = map(HexColor, ("#10172E", "#1934B8", "#525C78", "#CFD6EA", "#EAEEFA"))
#: Share of the page width for each column, by the number of columns.
_COLUMNS = {2: [0.23, 0.77], 3: [0.33, 0.27, 0.4], 4: [0.23, 0.2, 0.17, 0.4]}


def _fonts() -> tuple[str, str]:
    for directory, normal, bold in [
        ("/usr/share/fonts/truetype/dejavu", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
        ("C:/Windows/Fonts", "arial.ttf", "arialbd.ttf"),
    ]:
        if all((Path(directory) / f).exists() for f in (normal, bold)):
            for name, file in [("Body", normal), ("Heading", bold)]:
                if name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(name, str(Path(directory) / file)))
            return "Body", "Heading"
    return "Helvetica", "Helvetica-Bold"


def _paragraph(
    text: str, font: str, size: float = 10, color: Any = INK, before: float = 0, after: float = 4,
    *, bullet: str | None = None, keep: bool = False,
) -> Paragraph:
    style = ParagraphStyle(
        "report",
        fontName=font,
        fontSize=size,
        leading=size * 1.42,
        textColor=color,
        spaceBefore=before,
        spaceAfter=after,
        leftIndent=16 if bullet else 0,
        bulletFontName=font,
        bulletFontSize=size,
        keepWithNext=keep,
        splitLongWords=True,
    )
    return Paragraph(escape(text), style, bulletText=bullet)


class PlainReportRenderer:
    """Draws the sections of ``build_content`` without a cover or coloured boxes."""

    def write(self, report: Report, file_path: Path, changes: list[Any] | None = None) -> None:
        """Writes the finished PDF to ``file_path``."""
        content = build_content(report, changes)
        self.regular, self.bold = _fonts()
        story: list[Any] = [
            _paragraph(content.company, self.bold, 26, BLUE, after=6),
            _paragraph("  ·  ".join(filter(None, (content.website, content.date))), self.regular, 9, GREY),
        ]
        for section in content.sections:
            story.append(_paragraph(section.title, self.bold, 15, before=16, after=5, keep=True))
            for block in section.blocks:
                if block.title:
                    story.append(_paragraph(block.title, self.bold, before=6, after=3, keep=True))
                story += self._draw(block)
        story.append(_paragraph(ABOUT, self.regular, 9, GREY, before=16))

        def page(canvas: Any, doc: Any) -> None:
            canvas.saveState()
            canvas.setStrokeColor(LINE)
            canvas.line(50, 46, A4[0] - 50, 46)
            canvas.setFillColor(GREY)
            canvas.setFont(self.regular, 8)
            canvas.drawString(50, 32, f"{content.company}, competitor report")
            canvas.drawRightString(A4[0] - 50, 32, f"Page {doc.page}")
            canvas.restoreState()

        buffer = BytesIO()
        SimpleDocTemplate(
            buffer,
            pagesize=A4,
            title=f"{content.company}: competitor report",
            leftMargin=44,
            rightMargin=44,
            topMargin=48,
            bottomMargin=56,
        ).build(story, onFirstPage=page, onLaterPages=page)
        file_path.write_bytes(buffer.getvalue())

    def _draw(self, block: Block) -> list[Any]:
        regular, bold = self.regular, self.bold
        match block.kind:
            case "text":
                return [_paragraph(text, regular, after=6) for text in block.items]
            case "note":
                return [_paragraph(text, regular, 9, GREY) for text in block.items]
            case "list":
                return [_paragraph(text, regular, bullet="•", after=3) for text in block.items]
            case "steps":
                return [
                    part
                    for number, (title, text) in enumerate(block.items, 1)
                    for part in (
                        _paragraph(title or text, bold if title else regular, bullet=f"{number}.",
                                   after=2, keep=bool(title and text)),
                        # An empty bullet keeps the text in line with its title.
                        *([_paragraph(text, regular, bullet=" ", after=7)] if title and text else []),
                    )
                ]
            case "facts":
                rows = [
                    [_paragraph(label, regular, color=GREY), _paragraph(value, regular)]
                    for label, value in block.items
                ]
                return [self._table(rows, [0.33, 0.67], [("LEFTPADDING", (0, 0), (0, -1), 0)])]
            case "table":
                rows = [[_paragraph(column, bold, 9) for column in block.columns]]
                for first, *rest in block.items:
                    rows.append([_paragraph(first, bold, 9)] + [self._cell(cell) for cell in rest])
                return [self._table(rows, _COLUMNS[len(block.columns)], [
                    ("BACKGROUND", (0, 0), (-1, 0), PANEL),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.6, LINE),
                ], repeatRows=1)]
            case "cards":
                parts = []
                for card in block.items:
                    lines = [
                        (card.meta, 9, GREY),
                        (card.text, 10, INK),
                        (f"Before: {card.before}" if card.before else "", 10, INK),
                        (f"{'After' if card.before else 'Added'}: {card.after}" if card.after else "", 10, INK),
                    ]
                    lines = [line for line in lines if line[0]]
                    parts.append(_paragraph(card.title, bold, before=5, after=2, keep=bool(lines)))
                    parts += [_paragraph(text, regular, size, color, after=3) for text, size, color in lines]
                return parts
            case "swot":
                return [
                    part
                    for heading, _, points in block.items
                    for part in (
                        _paragraph(heading, bold, before=6, after=3, keep=True),
                        *(_paragraph(point, regular, bullet="•", after=3) for point in points),
                    )
                ]
        raise ValueError(f"Unknown block kind: {block.kind}")

    def _cell(self, cell: str | list[str]) -> list[Paragraph]:
        if isinstance(cell, list) and cell:
            return [_paragraph(text, self.regular, 9, bullet="•", after=1) for text in cell]
        return [_paragraph(cell or "Not stated", self.regular, 9)]

    @staticmethod
    def _table(rows: list[Any], shares: list[float], style: list[Any], **options: Any) -> Table:
        width = A4[0] - 100
        return Table(
            rows,
            colWidths=[share * width for share in shares],
            style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), *style]),
            spaceBefore=3,
            spaceAfter=7,
            # Only a row that may not fit on one page is split, as a split row is harder to read.
            splitInRow=int(any(len(cell) > 15 for row in rows for cell in row if isinstance(cell, list))),
            **options,
        )
