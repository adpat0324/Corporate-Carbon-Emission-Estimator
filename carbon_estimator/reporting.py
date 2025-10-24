"""Reporting utilities for generating downloadable artefacts."""
from __future__ import annotations

from typing import Dict

import pandas as pd

try:
    from fpdf import FPDF
except ImportError:  # pragma: no cover - optional dependency
    FPDF = None  # type: ignore


def build_summary_pdf(summary_tables: Dict[str, pd.DataFrame]) -> bytes:
    """Generate a PDF summary report and return its bytes."""

    if FPDF is None:
        raise RuntimeError(
            "FPDF is required for PDF generation. Install `fpdf2` to enable this feature."
        )

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Corporate Carbon Emission Summary", ln=True, align="C")

    pdf.set_font("Helvetica", size=12)
    pdf.ln(5)

    for section, table in summary_tables.items():
        pdf.set_font("Helvetica", "B", 14)
        pdf.cell(0, 8, section.replace("_", " ").title(), ln=True)
        pdf.set_font("Helvetica", size=10)

        headers = list(table.columns)
        pdf.cell(0, 6, " | ".join(headers), ln=True)
        pdf.set_font("Helvetica", size=9)
        for _, row in table.iterrows():
            row_values = [
                f"{value:.2f}" if isinstance(value, (int, float)) else str(value)
                for value in row
            ]
            pdf.cell(0, 5, " | ".join(row_values), ln=True)
        pdf.ln(4)

    pdf_bytes = pdf.output(dest="S").encode("latin1")
    return pdf_bytes
