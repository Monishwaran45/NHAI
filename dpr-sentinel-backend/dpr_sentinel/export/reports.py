"""Export reviewed observations as JSON, XLSX and PDF.

Every export carries the machine-generated notice and each observation's
review status, so a report can never be mistaken for an officer's finding.
"""
from __future__ import annotations

import io
import json
from typing import Optional

from ..models import DISCLAIMER, Observation, RunResult


def _ev_text(o: Observation) -> str:
    """Group evidence values by source location: '[doc, p.4, table T, row 2] a: 1, b: 2'."""
    groups: dict[str, list[str]] = {}
    for e in o.evidence:
        loc = ", ".join(x for x in [e.document, f"p.{e.page}" if e.page else None,
                                    f"table {e.table}" if e.table else None,
                                    f"row {e.row}" if e.row is not None else None] if x)
        groups.setdefault(loc, []).append(f"{e.label}: {e.value}")
    return " | ".join((f"[{loc}] " if loc else "") + ", ".join(v) for loc, v in groups.items())


def _status(o: Observation) -> str:
    return o.status.value.replace("_", " ").capitalize()


def _filter(run: RunResult, statuses: Optional[list[str]]) -> list[Observation]:
    return [o for o in run.observations if not statuses or o.status.value in statuses]


def to_json(run: RunResult, statuses: Optional[list[str]] = None) -> bytes:
    payload = run.model_dump(mode="json")
    payload["observations"] = [o.model_dump(mode="json") for o in _filter(run, statuses)]
    return json.dumps(payload, indent=2).encode()


def to_xlsx(run: RunResult, project_name: str, statuses: Optional[list[str]] = None) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Observations"
    ws.append([f"DPR Sentinel - {project_name}"])
    ws.append([DISCLAIMER])
    ws.append([f"Run {run.run_id} | {run.created_at} | input {run.input_hash} | rules {run.rules_version}"])
    ws.append([])
    head = ["ID", "Severity", "Category", "Check", "Observation", "Evidence", "Requirement", "Suggested action",
            "Confidence", "Notes", "Status", "Officer remarks", "Reviewed by", "Reviewed at", "Fingerprint"]
    ws.append(head)
    hdr_row = ws.max_row
    fills = {"Critical": "F4CCCC", "Major": "FCE5CD", "Minor": "FFF2CC", "Advisory": "DDEBF7"}
    for o in _filter(run, statuses):
        ws.append([o.id, o.severity.value, o.category.value, o.check_id, o.statement, _ev_text(o),
                   o.requirement or "", o.suggested_action, round(o.confidence, 2), " ".join(o.notes),
                   _status(o), o.officer_remarks or "", o.reviewed_by or "", o.reviewed_at or "", o.fingerprint])
        ws.cell(ws.max_row, 2).fill = PatternFill("solid", fgColor=fills[o.severity.value])
    for c in ws[hdr_row]:
        c.font = Font(bold=True)
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"].font = Font(italic=True, color="C00000")
    widths = [7, 10, 14, 24, 60, 70, 40, 50, 10, 30, 14, 30, 14, 20, 18]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(hdr_row, i).column_letter].width = w
    for row in ws.iter_rows(min_row=hdr_row + 1):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = ws.cell(hdr_row + 1, 1)

    ps = wb.create_sheet("Passed checks")
    ps.append(["Check", "Category", "Statement"])
    for p in run.passed_checks:
        ps.append([p.check_id, p.category.value, p.statement])
    ps.column_dimensions["A"].width, ps.column_dimensions["C"].width = 28, 100

    sm = wb.create_sheet("Summary")
    for k, v in run.summary.items():
        sm.append([k, json.dumps(v) if isinstance(v, (dict, list)) else v])
    sm.column_dimensions["A"].width, sm.column_dimensions["B"].width = 30, 100
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def to_pdf(run: RunResult, project_name: str, statuses: Optional[list[str]] = None) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=12 * mm, bottomMargin=12 * mm, title=f"DPR Sentinel - {project_name}")
    ss = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=ss["BodyText"], fontSize=8, leading=10)
    passed_item = ParagraphStyle("passed_item", parent=small, spaceBefore=0, spaceAfter=2)
    warn = ParagraphStyle("warn", parent=ss["BodyText"], textColor=colors.HexColor("#C00000"), fontSize=10)

    def stamp(canvas, _doc):
        canvas.saveState()
        canvas.setFont("Helvetica-Oblique", 8)
        canvas.setFillColor(colors.HexColor("#C00000"))
        canvas.drawString(12 * mm, 6 * mm, DISCLAIMER)
        canvas.setFillColor(colors.grey)
        canvas.drawRightString(landscape(A4)[0] - 12 * mm, 6 * mm, f"Run {run.run_id} - page {_doc.page}")
        canvas.restoreState()

    story = [Paragraph(f"DPR Sentinel - Review observations: {escape(project_name)}", ss["Title"]),
             Paragraph(DISCLAIMER, warn),
             Paragraph(f"Run {run.run_id} | {run.created_at} | input hash {run.input_hash} | rule set "
                       f"{run.rules_version}", small),
             Paragraph("Observations by severity: " + ", ".join(f"{k} {v}" for k, v in run.summary["by_severity"].items()),
                       small), Spacer(1, 6)]
    data = [["ID", "Severity", "Observation", "Evidence", "Requirement / action", "Status"]]
    for o in _filter(run, statuses):
        req = (f"<b>Requirement:</b> {escape(o.requirement)}<br/>" if o.requirement else "") + \
              f"<b>Action:</b> {escape(o.suggested_action)}"
        status = escape(_status(o)) + (f"<br/>{escape(o.officer_remarks)}" if o.officer_remarks else "")
        notes = ("<br/><i>" + escape(" ".join(o.notes)) + "</i>") if o.notes else ""
        data.append([o.id, o.severity.value, Paragraph(escape(o.statement) + notes, small),
                     Paragraph(escape(_ev_text(o)), small), Paragraph(req, small), Paragraph(status, small)])
    sev_color = {"Critical": "#F4CCCC", "Major": "#FCE5CD", "Minor": "#FFF2CC", "Advisory": "#DDEBF7"}
    t = Table(data, colWidths=[14 * mm, 18 * mm, 70 * mm, 80 * mm, 70 * mm, 21 * mm], repeatRows=1)
    style = [("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8), ("FONT", (0, 1), (1, -1), "Helvetica", 8),
             ("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E7E6E6"))]
    for i, row in enumerate(data[1:], start=1):
        style.append(("BACKGROUND", (1, i), (1, i), colors.HexColor(sev_color[row[1]])))
    t.setStyle(TableStyle(style))
    story += [t, Spacer(1, 8), Paragraph("Checks that passed", ss["Heading2"])]
    for p in run.passed_checks:
        story.append(Paragraph(f"<b>{escape(p.check_id)}</b> - {escape(p.statement)}", passed_item))
    doc.build(story, onFirstPage=stamp, onLaterPages=stamp)
    return buf.getvalue()
