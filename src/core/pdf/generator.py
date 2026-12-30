"""PDF Report Generator — WeasyPrint & Jinja2 PDF compiler for competitive analysis.

Clean Architecture boundary
----------------------------
This core module renders HTML templates using Jinja2 and converts them into
professional consulting-style PDF documents via WeasyPrint.

Design decisions
----------------
- ``content`` decides what a report says and in which order. Both layouts draw
  that, so the templates here hold no wording of their own.
- WeasyPrint is imported lazily inside generate_pdf() to keep module-level
  startup safe in environments where GTK/Pango C-libraries are absent.
  This also allows tests to patch ``src.core.pdf.generator.HTML`` cleanly.
- When WeasyPrint cannot run (e.g. Pango is missing on Windows) the simpler
  layout in ``plain_report`` is written with reportlab and an error is logged. If that
  fails too, PDFGenerationError is raised: a blank PDF is never saved.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import structlog
from jinja2 import Environment, FileSystemLoader

from src.core.pdf.content import ABOUT, build_content
from src.core.pdf.plain_report import PlainReportRenderer
from src.domains.reports.models import Report
from src.exceptions import AppException

logger = structlog.get_logger(__name__)

TEMPLATES_DIR = Path(__file__).parent / "templates"
DEFAULT_OUTPUT_DIR = Path("storage") / "reports"

# Module-level alias so tests can patch ``src.core.pdf.generator.HTML``
# without needing to import weasyprint at module load time.
HTML: Any = None


def _try_load_weasyprint() -> Any:
    """Attempt to import weasyprint.HTML, returning None on failure."""
    try:
        from weasyprint import HTML as _HTML  # noqa: PLC0415
        return _HTML
    except (ImportError, OSError):
        return None


class PDFGenerationError(AppException):
    """Raised when no readable PDF could be produced for a report."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=500)


class PDFReportGenerator:
    """Generates professional PDF reports from Report ORM models."""

    def __init__(self, templates_dir: Path | str | None = None) -> None:
        self.templates_dir = Path(templates_dir) if templates_dir else TEMPLATES_DIR
        self.env = Environment(
            loader=FileSystemLoader(str(self.templates_dir)),
            autoescape=True,
        )
        self._css_path = self.templates_dir / "styles.css"

    def _load_css(self) -> str:
        if self._css_path.exists():
            return self._css_path.read_text(encoding="utf-8")
        return ""

    def generate_html(self, report: Report, changes: list[Any] | None = None) -> str:
        """Renders HTML string for the report using Jinja2 templates."""
        return self.env.get_template("base.html").render(
            report=build_content(report, changes), about=ABOUT, css_content=self._load_css()
        )

    def generate_pdf(
        self,
        report: Report,
        output_dir: Path | str | None = None,
        changes: list[Any] | None = None,
    ) -> str:
        """Converts Report into a PDF file and returns the saved file path.

        Parameters
        ----------
        report:
            The Report ORM object containing AI analysis results.
        output_dir:
            Directory where PDF report files are stored. Defaults to ``storage/reports``.
        changes:
            Optional list of ``ChangeEvent`` rows (or any object exposing the
            same attributes) detected by the existing change-detection
            pipeline, listed under "What changed on their website".

        Returns
        -------
        str
            File path string to the generated PDF document (forward-slash delimited).

        Raises
        ------
        PDFGenerationError
            The report has no summary, or no renderer could produce a PDF.
        """
        if not (report.summary or "").strip():
            raise PDFGenerationError(f"Report {report.id} has no summary to publish")

        out_dir = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
        out_dir.mkdir(parents=True, exist_ok=True)

        filename = f"report_{report.id}.pdf"
        file_path = out_dir / filename
        # Written under a temporary name first, so a failed run never leaves a
        # broken file behind or damages an existing PDF.
        temp_path = out_dir / f"{filename}.tmp"

        html_content = self.generate_html(report, changes=changes)

        # Lazy import — allows test patching of ``src.core.pdf.generator.HTML``
        # and avoids crashing the module on environments without GTK C-libraries.
        weasyprint_html = _try_load_weasyprint()

        try:
            try:
                if weasyprint_html is None:
                    raise OSError("WeasyPrint could not load (is Pango installed?)")
                weasyprint_html(string=html_content).write_pdf(target=str(temp_path))
                logger.info("PDF report generated via WeasyPrint", pdf_path=str(file_path))
            except Exception as exc:  # noqa: BLE001 - any failure falls back to the plain layout
                logger.error(
                    "WeasyPrint failed — writing the simpler layout",
                    report_id=report.id,
                    error=str(exc),
                )
                PlainReportRenderer().write(report, temp_path, changes)
            temp_path.replace(file_path)
        except Exception as exc:
            raise PDFGenerationError(
                f"Could not generate a PDF for report {report.id}: {exc}"
            ) from exc
        finally:
            temp_path.unlink(missing_ok=True)

        return str(file_path).replace("\\", "/")
