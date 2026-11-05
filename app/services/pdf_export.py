"""PDF export service for research reports."""

from __future__ import annotations

import io
from typing import Optional

from app.core.logging import get_logger

logger = get_logger(__name__)


def markdown_to_html(markdown_text: str) -> str:
    """Convert Markdown text to styled HTML for viewing or PDF rendering."""
    try:
        import markdown

        html_body = markdown.markdown(
            markdown_text,
            extensions=["tables", "fenced_code", "toc"],
        )
    except Exception:
        # Basic fallback if markdown module fails
        html_body = f"<pre>{markdown_text}</pre>"

    styled_html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
    body {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
        line-height: 1.6;
        color: #24292e;
        max-width: 800px;
        margin: 40px auto;
        padding: 0 20px;
    }}
    h1, h2, h3, h4 {{
        border-bottom: 1px solid #eaecef;
        padding-bottom: 0.3em;
        margin-top: 24px;
        margin-bottom: 16px;
    }}
    code {{
        background-color: rgba(27,31,35,0.05);
        border-radius: 3px;
        font-size: 85%;
        margin: 0;
        padding: 0.2em 0.4em;
    }}
    pre {{
        background-color: #f6f8fa;
        border-radius: 6px;
        font-size: 85%;
        line-height: 1.45;
        overflow: auto;
        padding: 16px;
    }}
    blockquote {{
        border-left: 0.25em solid #dfe2e5;
        color: #6a737d;
        padding: 0 1em;
        margin: 0 0 16px 0;
    }}
    ul, ol {{
        padding-left: 2em;
    }}
    a {{
        color: #0366d6;
        text-decoration: none;
    }}
</style>
</head>
<body>
{html_body}
</body>
</html>"""
    return styled_html


def markdown_to_pdf_bytes(markdown_text: str) -> Optional[bytes]:
    """Convert Markdown to PDF bytes.

    Attempts xhtml2pdf first. If unavailable, logs warning and returns None.
    """
    html_content = markdown_to_html(markdown_text)

    try:
        from xhtml2pdf import pisa

        pdf_buffer = io.BytesIO()
        pisa_status = pisa.CreatePDF(html_content, dest=pdf_buffer)
        if pisa_status.err:
            logger.error("xhtml2pdf rendering error: %s", pisa_status.err)
            return None
        return pdf_buffer.getvalue()
    except ImportError:
        logger.warning("xhtml2pdf not installed. PDF binary generation unavailable.")
        return None
    except Exception as e:
        logger.error("PDF generation exception: %s", e)
        return None
