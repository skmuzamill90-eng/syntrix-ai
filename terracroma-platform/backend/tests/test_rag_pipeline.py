"""End-to-End Integration Tests for SYNTRIX Generative AI + RAG Backend."""
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

# Ensure backend/ is on sys.path and use isolated temp storage for tests
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

TMP_STORAGE = Path(tempfile.mkdtemp(prefix="syntrix_test_"))
base_url = make_url(dotenv_values(BACKEND_DIR / ".env")["DATABASE_URL"])
os.environ["DATABASE_URL"] = base_url.set(database="syntrix_test").render_as_string(
    hide_password=False
)
os.environ["STORAGE_DIR"] = str(TMP_STORAGE)
os.environ["UPLOAD_DIR"] = str(TMP_STORAGE / "uploads")
os.environ["FAISS_INDEX_DIR"] = str(TMP_STORAGE / "faiss_index")
os.environ["REPORT_DIR"] = str(TMP_STORAGE / "reports")

from app.core.config import settings

settings.DATABASE_URL = os.environ["DATABASE_URL"]
settings.STORAGE_DIR = TMP_STORAGE
settings.UPLOAD_DIR = TMP_STORAGE / "uploads"
settings.FAISS_INDEX_DIR = TMP_STORAGE / "faiss_index"
settings.REPORT_DIR = TMP_STORAGE / "reports"
settings.ensure_dirs()

from docx import Document as DocxDocument
from fastapi.testclient import TestClient
import numpy as np
from PIL import Image, ImageDraw
from pypdf import PdfReader
from reportlab.pdfgen import canvas

from app.main import app
from app.core.database import get_raw_conn
from app.services.embedding_service import _fallback_embed_text


def _make_sample_pdf(text_lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 780
    for line in text_lines:
        c.drawString(50, y, line)
        y -= 22
    c.showPage()
    c.save()
    return buf.getvalue()


def _make_sample_docx(paragraphs: list[str]) -> bytes:
    doc = DocxDocument()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_sample_png(text: str) -> bytes:
    img = Image.new("RGB", (900, 180), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((30, 60), text, fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _fast_test_embeddings(texts, batch_size=16):
    return np.vstack([_fallback_embed_text(text) for text in texts]).astype(np.float32)


class SYNTRIXEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        resp = cls.client.post("/api/auth/login", json={"email": "admin@syntrix.ai", "password": "Admin@123"})
        assert resp.status_code == 200, resp.text
        cls.token = resp.json()["access_token"]
        cls.headers = {"Authorization": f"Bearer {cls.token}"}
        cls.embedding_patch = patch("app.services.document_service.embed_texts", side_effect=_fast_test_embeddings)
        cls.embedding_patch.start()

    @classmethod
    def tearDownClass(cls):
        cls.embedding_patch.stop()

    def _wait_until_ready(self, document_id):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            response = self.client.get(f"/api/documents/{document_id}/status", headers=self.headers)
            self.assertEqual(response.status_code, 200, response.text)
            document = response.json()["document"]
            if document["status"] == "processed":
                return document
            if document["status"] == "failed":
                self.fail(f"Background document processing failed: {document['processing_error']}")
            time.sleep(0.05)
        self.fail(f"Document {document_id} did not become ready in time.")

    def test_01_health_and_auth(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")

        me = self.client.get("/api/auth/me", headers=self.headers)
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["role_name"], "admin")

    def test_02_upload_pdf_csv_docx_and_ocr_image(self):
        # 1. PDF for Mine A 2024
        pdf_bytes = _make_sample_pdf([
            "CMPDI Annual Geological & Production Report 2024",
            "Mine A (Gevra OCP) achieved actual production of 12.5 MT against target of 13.0 MT in 2024.",
            "Coal Grade: G11 | Stripping Ratio: 2.4 | Seam thickness: 18.5 m.",
            "Safety LTIFR: 0.12. Major geological challenge: water seepage in eastern fault zone.",
        ])
        r_pdf = self.client.post(
            "/api/documents/upload",
            headers=self.headers,
            files={"file": ("Annual_Report_2024.pdf", pdf_bytes, "application/pdf")},
            data={"mine_name": "Mine A", "financial_year": "2024", "category": "Production"},
        )
        self.assertEqual(r_pdf.status_code, 200, r_pdf.text)
        pdf_info = r_pdf.json()
        self.__class__.pdf_document_id = pdf_info["document_id"]
        self.assertEqual(pdf_info["status"], "uploaded")
        self._wait_until_ready(pdf_info["document_id"])
        listed = self.client.get("/api/documents", headers=self.headers).json()["documents"]
        processed_pdf = next(d for d in listed if d["id"] == pdf_info["document_id"])
        self.assertGreater(processed_pdf["chunk_count"], 0)
        self.assertGreaterEqual(processed_pdf["record_count"], 1)

        duplicate_pdf = self.client.post(
            "/api/documents/upload",
            headers=self.headers,
            files={"file": ("Renamed_Copy.pdf", pdf_bytes, "application/pdf")},
            data={"mine_name": "Mine A", "financial_year": "2024", "category": "Production"},
        )
        self.assertEqual(duplicate_pdf.status_code, 200, duplicate_pdf.text)
        self.assertTrue(duplicate_pdf.json()["duplicate"])
        self.assertEqual(duplicate_pdf.json()["document_id"], pdf_info["document_id"])
        preview = self.client.get(
            f"/api/documents/{pdf_info['document_id']}/pages?offset=0&limit=1",
            headers=self.headers,
        )
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(len(preview.json()["pages"]), 1)

        # 2. CSV for Mine A historical 2022-2023 + Mine B
        csv_content = (
            "Mine Name,Financial Year,Target (MT),Actual (MT),Unit,Coal Grade,Stripping Ratio\n"
            "Mine A,2022,11.0,10.8,MT,G11,2.2\n"
            "Mine A,2023,12.0,11.9,MT,G11,2.3\n"
            "Mine B,2024,9.5,9.8,MT,G10,1.9\n"
        ).encode("utf-8")
        r_csv = self.client.post(
            "/api/documents/upload",
            headers=self.headers,
            files={"file": ("Historical_Production.csv", csv_content, "text/csv")},
            data={"mine_name": "Mine A", "financial_year": "2023", "category": "Production"},
        )
        self.assertEqual(r_csv.status_code, 200, r_csv.text)
        self._wait_until_ready(r_csv.json()["document_id"])
        listed = self.client.get("/api/documents", headers=self.headers).json()["documents"]
        processed_csv = next(d for d in listed if d["id"] == r_csv.json()["document_id"])
        self.assertEqual(processed_csv["record_count"], 3)

        # 3. DOCX with conflicting Mine A 2024 figure (13.1 MT vs 12.5 MT)
        docx_bytes = _make_sample_docx([
            "Subsidiary Reconciliation Note FY 2024",
            "Mine A reported actual production of 13.1 MT in 2024 after washery adjustment.",
        ])
        r_docx = self.client.post(
            "/api/documents/upload",
            headers=self.headers,
            files={"file": ("Reconciliation_2024.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            data={"mine_name": "Mine A", "financial_year": "2024", "category": "Production"},
        )
        self.assertEqual(r_docx.status_code, 200, r_docx.text)
        self._wait_until_ready(r_docx.json()["document_id"])
        conflicts = self.client.get("/api/intelligence/conflicts?status=open", headers=self.headers).json()["conflicts"]
        self.assertGreaterEqual(len(conflicts), 1)

        # 4. Scanned PNG for Tesseract OCR
        png_bytes = _make_sample_png("Mine C geological survey borehole seam thickness 14 m")
        r_png = self.client.post(
            "/api/documents/upload",
            headers=self.headers,
            files={"file": ("Scanned_Survey.png", png_bytes, "image/png")},
            data={"mine_name": "Mine C", "financial_year": "2024", "category": "Geology"},
        )
        self.assertEqual(r_png.status_code, 200, r_png.text)
        self.assertEqual(r_png.json()["status"], "uploaded")
        processed_png = self._wait_until_ready(r_png.json()["document_id"])
        self.assertTrue(processed_png["ocr_applied"])

    def test_03_rag_search_and_grounded_qa(self):
        # Hybrid search
        s = self.client.post(
            "/api/rag/search",
            headers=self.headers,
            json={"query": "Mine A production 2024 geological challenge", "mine_name": "Mine A", "top_k": 5},
        )
        self.assertEqual(s.status_code, 200, s.text)
        self.assertGreater(len(s.json()["results"]), 0)

        # Grounded Q&A
        qa = self.client.post(
            "/api/rag/ask",
            headers=self.headers,
            json={"question": "What was the production of Mine A in 2024 and any geological challenges?", "mine_name": "Mine A"},
        )
        self.assertEqual(qa.status_code, 200, qa.text)
        data = qa.json()
        self.assertGreater(len(data["citations"]), 0)
        self.assertGreater(len(data["conflict_warnings"]), 0)
        self.assertIn(data["evidence_strength"], ["High", "Medium", "Low"])

        # Insufficient evidence check
        qa_missing = self.client.post(
            "/api/rag/ask",
            headers=self.headers,
            json={"question": "What is the uranium output of Mars Crater Mine X99 in 2099?", "mine_name": "Mars Crater Mine X99"},
        )
        self.assertEqual(qa_missing.status_code, 200)
        self.assertEqual(qa_missing.json()["evidence_strength"], "Insufficient")
        self.assertIn("Sufficient evidence could not be found", qa_missing.json()["answer"])

    def test_04_conflicts_validation_analytics_wordcloud(self):
        # Conflicts
        c_resp = self.client.get("/api/intelligence/conflicts?status=open", headers=self.headers)
        self.assertEqual(c_resp.status_code, 200)
        conflicts = c_resp.json()["conflicts"]
        self.assertGreaterEqual(len(conflicts), 1)
        cid = conflicts[0]["id"]
        res = self.client.post(
            f"/api/intelligence/conflicts/{cid}/resolve",
            headers=self.headers,
            json={"verified_value": "12.5 MT", "resolution_notes": "Verified against signed CMPDI Annual Report"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["resolved"])

        # Analytics & Predictive Insights
        an = self.client.get("/api/analytics/summary", headers=self.headers)
        self.assertEqual(an.status_code, 200)
        an_data = an.json()
        self.assertGreater(an_data["kpis"]["total_documents"], 0)
        self.assertGreater(len(an_data["predictive_insights"]), 0)

        # WordCloud & Topics
        wc = self.client.get("/api/analytics/wordcloud", headers=self.headers)
        self.assertEqual(wc.status_code, 200)
        self.assertGreater(len(wc.json()["word_cloud"]), 0)
        self.assertGreater(len(wc.json()["topics"]), 0)

    def test_05_automated_report_pdf_and_docx(self):
        source_tables = [[
            ["Product", "Actual for the previous two years", "", "Target for CY 2025", "Actual for the CY 2025", "Projection"],
            ["", "CY 2023", "CY 2024", "", "", ""],
            ["Ore Production (�000 Tonnes)", "3837", "3538", "4315", "3601", "1689"],
            ["* Metal in Concentrate (MIC) (Tonnes)", "25719", "27125", "34856", "25284", "16492"],
        ]]
        test_db = get_raw_conn()
        test_db.execute(
            "INSERT INTO extracted_text (document_id, page_number, extraction_method, raw_text, tables_json) "
            "VALUES (?, ?, 'test', ?, ?)",
            (
                self.pdf_document_id,
                2,
                "Hindustan Copper Limited (HCL)\nPhysical performance details of HCL are as under.",
                json.dumps(source_tables),
            ),
        )
        test_db.commit()
        test_db.close()

        with patch(
            "app.services.report_service.generate_grounded_response",
            return_value={"used_llm": False, "error": "GROQ_API_KEY_NOT_CONFIGURED", "text": None},
        ):
            rep = self.client.post(
                "/api/reports/generate",
                headers=self.headers,
                json={
                    "report_type": "Annual Production Report",
                    "source_document_id": self.pdf_document_id,
                    "parameters": ["production", "geology", "safety", "validation"],
                },
            )
        self.assertEqual(rep.status_code, 200, rep.text)
        rep_data = rep.json()
        self.assertIn("actual 12.5 million tonnes; target 13 million tonnes", rep_data["summary_text"])
        self.assertIn("Annual_Report_2024.pdf, Page 1", rep_data["summary_text"])
        self.assertIn("actual 3.601 million tonnes; target 4.315 million tonnes", rep_data["summary_text"])
        self.assertIn("Hindustan Copper Limited (HCL) - Ore Production", rep_data["summary_text"])
        self.assertGreater(rep_data["sources_count"], 0)
        rid = rep_data["id"]

        pdf_dl = self.client.get(f"/api/reports/{rid}/download?format=pdf", headers=self.headers)
        self.assertEqual(pdf_dl.status_code, 200)
        self.assertTrue(pdf_dl.content.startswith(b"%PDF"))
        report_text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(pdf_dl.content)).pages)
        self.assertIn("Verified Extracted Production Data", report_text)
        self.assertIn("12.5", report_text)
        self.assertIn("13", report_text)
        self.assertIn("3.601", report_text)
        self.assertIn("4.315", report_text)
        self.assertIn("Annual_Report_2024.pdf", report_text)

        docx_dl = self.client.get(f"/api/reports/{rid}/download?format=docx", headers=self.headers)
        self.assertEqual(docx_dl.status_code, 200)
        self.assertGreater(len(docx_dl.content), 1000)

    def test_06_failed_processing_can_be_retried(self):
        pdf_bytes = _make_sample_pdf([
            "Mine D production report",
            "Actual production was 8.2 MT against target of 9.0 MT.",
        ])
        with patch(
            "app.services.document_service.embed_texts",
            side_effect=RuntimeError("test embedding failure"),
        ):
            uploaded = self.client.post(
                "/api/documents/upload",
                headers=self.headers,
                files={"file": ("Retry_Report.pdf", pdf_bytes, "application/pdf")},
                data={"mine_name": "Mine D", "financial_year": "2024", "category": "Production"},
            )
            self.assertEqual(uploaded.status_code, 200, uploaded.text)
            deadline = time.monotonic() + 15
            document = None
            while time.monotonic() < deadline:
                status_response = self.client.get(
                    f"/api/documents/{uploaded.json()['document_id']}/status",
                    headers=self.headers,
                )
                document = status_response.json()["document"]
                if document["status"] == "failed":
                    break
                time.sleep(0.05)
            self.assertIsNotNone(document)
            self.assertEqual(document["status"], "failed")
            self.assertIn("test embedding failure", document["processing_error"])

        with patch(
            "app.services.document_service.embed_texts",
            side_effect=_fast_test_embeddings,
        ):
            retry = self.client.post(
                f"/api/documents/{uploaded.json()['document_id']}/retry",
                headers=self.headers,
            )
            self.assertEqual(retry.status_code, 200, retry.text)
            self.assertEqual(retry.json()["status"], "uploaded")
            retried_document = self._wait_until_ready(uploaded.json()["document_id"])
            self.assertEqual(retried_document["status"], "processed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
