"""Ingestion + extraction on generated documents (digital PDF, spreadsheet), then validation."""
import pytest
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from dpr_sentinel.extraction import llm
from dpr_sentinel.extraction.span_verify import locate
from dpr_sentinel.ingestion.classifier import classify


def _grid(data):
    t = Table(data)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))
    return t


@pytest.fixture
def schedule_pdf(tmp_path):
    path = tmp_path / "Schedule_B_structures.pdf"
    ss = getSampleStyleSheet()
    rows = [["Structure No", "Type of Structure", "Existing Chainage", "Design Chainage", "Span Arrangement",
             "Total Length (m)"]]
    for i, ch in enumerate([118200, 120950, 122400], 1):
        rows.append([f"MNB-{i}", "Minor Bridge", f"{(ch - 16670) // 1000}+{(ch - 16670) % 1000:03d}",
                     f"{ch // 1000}+{ch % 1000:03d}", "3 x 10.0", "30.0"])
    rows.append(["MNB-4", "Minor Bridge", "112+100", "128+770", "2 x 12.0", "24.0"])
    summary = [["Type of Structure", "Nos"], ["Minor Bridge", "3"], ["Major Bridge", "0"]]
    story = [Paragraph("Schedule B - List of Structures", ss["Heading1"]),
             Paragraph("The project highway has 3 minor bridges. Traffic surveys were conducted from 7 to 14 "
                       "March 2026 and the 7-day average is reported. Sagbara Chokdi at Ch. 123+410 is a major "
                       "junction.", ss["BodyText"]),
             Spacer(1, 12), _grid(rows), Spacer(1, 18), Paragraph("Abstract of structures", ss["Heading2"]),
             _grid(summary)]
    SimpleDocTemplate(str(path), pagesize=A4).build(story)
    return path


@pytest.fixture
def sections_xlsx(tmp_path):
    path = tmp_path / "project_sections.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Sections"
    ws.append(["Section", "Existing Chainage", None, "Design Chainage", None, "Length (km)", "District",
               "Lane configuration"])
    ws.append([None, "From", "To", "From", "To", None, None, None])
    ws.append(["S1", "100+000", "117+050", "116+670", "134+000", 17.330, "Narmada", "2-lane with paved shoulder"])
    ws.append(["S2", "117+050", "133+900", "134+000", "150+500", 16.400, "Narmada", "2-lane with paved shoulder"])
    ws.append(["Total", None, None, None, None, 33.830, None, None])
    wb.save(path)
    return path


def test_classifier():
    assert classify("Schedule_B.pdf", "existing chainage design chainage") == "schedule"
    assert classify("Traffic_Survey_Report.pdf", "PCU AADT classified volume count") == "traffic_report"


def test_pdf_ingest_extract_validate(svc, schedule_pdf):
    p = svc.create_project("pdf test")
    res = svc.upload_document(p["id"], schedule_pdf, schedule_pdf.name, use_llm=False)
    assert res["doc_class"] == "schedule"
    assert res["ingestion"]["pages_with_text_layer"] == 1
    kinds = res["extraction"]["records_by_kind"]
    assert kinds.get("structure") == 4
    assert kinds.get("structure_summary", 0) >= 2          # table rows + text statement
    assert kinds.get("traffic_survey") == 1 and kinds.get("named_place") == 1

    structs = svc.records(p["id"], "structure")
    s1 = next(r for r in structs if r.data["structure_id"] == "MNB-1")
    assert s1.data["design_ch_m"] == 118200 and s1.data["type"] == "minor_bridge"
    prov = s1.prov("design_ch_m")
    assert prov.page == 1 and prov.bbox and prov.raw_text == "118+200"    # traceable to the cell

    run = svc.run(p["id"])
    counts = [o for o in run.observations if o.check_id == "RECON.STRUCTURE_COUNT"]
    assert counts and "stated 3, structure schedule lists 4" in counts[0].statement
    assert counts[0].evidence[0].page == 1
    assert any(o.check_id == "R-TRF-02" for o in run.observations)
    page = svc.page(res["document_id"], 1)
    assert "minor bridges" in page["text"] and page["words"]


def test_xlsx_two_row_header_and_totals(svc, sections_xlsx):
    p = svc.create_project("xlsx test")
    svc.upload_document(p["id"], sections_xlsx, sections_xlsx.name)
    secs = svc.records(p["id"], "section")
    assert len(secs) == 2
    s1 = next(r for r in secs if r.data["section_id"] == "S1")
    assert s1.data["existing_from_m"] == 100000 and s1.data["design_to_m"] == 134000
    assert s1.data["stated_length_m"] == 17330 and s1.data["lane_config"] == "2L+PS"
    totals = svc.records(p["id"], "stated_total")
    assert totals and totals[0].data["value"] == 33830
    run = svc.run(p["id"])
    # S2 states 16.400 km but its design chainages span 16.500 km
    bad = [o for o in run.observations if o.check_id == "ARITH.LENGTH_VS_CHAINAGE"]
    assert bad and "16400" in bad[0].statement.replace(".0", "")


def test_span_locate_number_formats():
    assert locate(24760, "Total length 24,760 m") is not None
    assert locate(123456, "Cost Rs 1,23,456 lakh") is not None
    assert locate(350, "3,507 vehicles / 1350 PCU") is None


def test_llm_refuses_remote_endpoint(monkeypatch):
    monkeypatch.setattr(llm.settings, "llm_enabled", True)
    monkeypatch.setattr(llm.settings, "llm_endpoint", "https://api.example.com/v1/generate")
    with pytest.raises(llm.LLMUnavailable):
        llm._call("hello")


def test_llm_values_must_be_in_source(monkeypatch):
    text = "The project has 20 minor bridges and 2 major bridges."
    fake = ('[{"kind": "structure_summary", "data": {"type": "minor_bridge", "stated_count": 20}, '
            '"quote": "The project has 20 minor bridges and 2 major bridges."},'
            '{"kind": "structure_summary", "data": {"type": "box_culvert", "stated_count": 14}, '
            '"quote": "The project has 20 minor bridges and 2 major bridges."},'
            '{"kind": "clearance", "data": {"name": "Wildlife Clearance"}, "quote": "Wildlife clearance obtained."}]')
    monkeypatch.setattr(llm, "_call", lambda prompt, timeout=120: fake)
    accepted, rejected = llm.propose_narrative_facts(text, 1, "d", "doc.pdf")
    assert [r.data["stated_count"] for r in accepted] == [20]
    assert len(rejected) == 2      # invented count, and a quote that is not in the page


from dpr_sentinel.ingestion.ocr import find_tesseract

@pytest.mark.skipif(find_tesseract() is None, reason="tesseract not installed")
def test_scanned_page_goes_through_ocr(tmp_path, svc):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1700, 500), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 44)
    except OSError:
        font = ImageFont.load_default()
    d.text((60, 80), "The project road has 20 minor bridges.", fill="black", font=font)
    d.text((60, 200), "Forest Clearance has been applied for.", fill="black", font=font)
    path = tmp_path / "scanned_report.pdf"
    img.save(path, "PDF", resolution=150)
    p = svc.create_project("ocr")
    res = svc.upload_document(p["id"], path, path.name)
    assert res["ingestion"]["pages_ocr"] == 1
    summ = svc.records(p["id"], "structure_summary")
    assert summ and summ[0].data["stated_count"] == 20 and summ[0].provenance.confidence < 1.0
    assert svc.records(p["id"], "clearance")[0].data["name"] == "Forest Clearance"


def test_scanned_page_goes_through_ocr_mocked(tmp_path, svc, monkeypatch):
    from PIL import Image
    from dpr_sentinel.ingestion import readers as readers_module

    img = Image.new("RGB", (600, 200), "white")
    path = tmp_path / "scanned_report.pdf"
    img.save(path, "PDF", resolution=150)

    def fake_ocr(_image, scale, engine=None, lang=None):
        text = "The project road has 20 minor bridges.\nForest Clearance has been applied for."
        words = [{"text": "20", "x0": 10.0, "top": 10.0, "x1": 25.0, "bottom": 20.0, "conf": 0.92}]
        return text, words, 0.92

    monkeypatch.setattr(readers_module, "ocr_page_image", fake_ocr)
    p = svc.create_project("ocr-mock")
    res = svc.upload_document(p["id"], path, path.name)
    assert res["ingestion"]["pages_ocr"] == 1
    summ = svc.records(p["id"], "structure_summary")
    assert summ and summ[0].data["stated_count"] == 20 and summ[0].provenance.confidence < 1.0
    assert svc.records(p["id"], "clearance")[0].data["name"] == "Forest Clearance"


def test_multi_document_pdf_and_xlsx_e2e_export(svc, schedule_pdf, tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Peak hour traffic"
    ws.append(["Location", "Direction", "Period", "Vehicles", "PCU"])
    ws.append(["Dediyapada Bypass", "UP", "peak hour", 3530, 1050])
    xlsx_path = tmp_path / "Traffic_report.xlsx"
    wb.save(xlsx_path)

    p = svc.create_project("Multi-doc E2E")
    r_pdf = svc.upload_document(p["id"], schedule_pdf, schedule_pdf.name, use_llm=False)
    r_xlsx = svc.upload_document(p["id"], xlsx_path, xlsx_path.name, doc_class="traffic_report", use_llm=False)
    assert r_pdf["extraction"]["records_by_kind"] and r_xlsx["extraction"]["records_by_kind"]

    run = svc.run(p["id"])
    checks = {o.check_id for o in run.observations}
    assert {"RECON.STRUCTURE_COUNT", "R-TRF-01"} <= checks

    pdf_bytes, _, _ = svc.export(p["id"], run.run_id, "pdf")
    xlsx_bytes, _, _ = svc.export(p["id"], run.run_id, "xlsx")
    assert pdf_bytes.startswith(b"%PDF") and xlsx_bytes.startswith(b"PK")
