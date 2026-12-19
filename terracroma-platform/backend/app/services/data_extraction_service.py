"""Structured Data Extraction Service for Mining, Geological, Safety, and Equipment Fields."""
import json
import re
from app.core.database import DatabaseSession
from datetime import datetime
from typing import Any, Dict, List, Optional


UNIT_MULTIPLIERS_TO_MT = {
    "mt": 1.0,
    "million tonnes": 1.0,
    "million tons": 1.0,
    "thousand tonnes": 0.001,
    "thousand tons": 0.001,
    "000 tonnes": 0.001,
    "000 tons": 0.001,
    "lt": 0.1,
    "lakh tonnes": 0.1,
    "lakh tons": 0.1,
    "kt": 0.001,
    "tonnes": 1e-6,
    "tons": 1e-6,
    "t": 1e-6,
}


def normalize_to_mt(value: Optional[float], unit: str) -> tuple[Optional[float], str]:
    if value is None:
        return None, "MT"
    u = (unit or "MT").strip().lower()
    mult = UNIT_MULTIPLIERS_TO_MT.get(u, 1.0)
    return round(value * mult, 4), "MT"


def extract_company_production_table(seg: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract current-year target/actual rows from company physical-performance tables."""
    text = seg.get("raw_text") or ""
    if "physical performance" not in text.lower():
        return []

    company_match = re.search(
        r"\b([A-Z][A-Za-z&.'-]*(?:\s+[A-Z][A-Za-z&.'-]*)*\s+"
        r"(?:Limited|Corporation|Company)(?:\s*\([A-Z0-9]+\))?)",
        text,
    )
    if not company_match:
        return []

    records: List[Dict[str, Any]] = []
    for table in seg.get("tables") or []:
        if len(table) < 3 or len(table[0]) != len(table[1]):
            continue
        headers = [" ".join(str(cell or "").split()).lower() for cell in table[0]]
        target_col = next(
            (i for i, header in enumerate(headers) if "target" in header and re.search(r"\bcy\s*20\d{2}\b", header)),
            None,
        )
        actual_col = next(
            (i for i, header in enumerate(headers) if "actual" in header and re.search(r"\bcy\s*20\d{2}\b", header)),
            None,
        )
        if target_col is None or actual_col is None:
            continue

        target_year = re.search(r"\bcy\s*(20\d{2})\b", headers[target_col])
        actual_year = re.search(r"\bcy\s*(20\d{2})\b", headers[actual_col])
        if not target_year or not actual_year or target_year.group(1) != actual_year.group(1):
            continue

        for row in table[2:]:
            if len(row) <= max(target_col, actual_col):
                continue
            label = " ".join(str(row[0] or "").split())
            normalized_label = label.lower()
            if "production" not in normalized_label and "metal in concentrate" not in normalized_label:
                continue

            target = _parse_float(row[target_col])
            actual = _parse_float(row[actual_col])
            if target is None and actual is None:
                continue

            if re.search(r"(?:'|�)?\s*000\s+ton", normalized_label):
                unit = "thousand tonnes"
            elif "lakh ton" in normalized_label:
                unit = "lakh tonnes"
            elif "million ton" in normalized_label:
                unit = "million tonnes"
            else:
                unit = "tonnes"

            metric_name = re.sub(r"\s*\([^)]*\)", "", label).strip().lstrip("* ").strip()
            records.append({
                "mine_name": f"{company_match.group(1).strip()} - {metric_name}",
                "financial_year": target_year.group(1),
                "target_production": target,
                "actual_production": actual,
                "unit": unit,
                "page_number": seg.get("page_number", 1),
                "sheet_name": seg.get("sheet_name"),
                "source_excerpt": " | ".join(str(cell or "").strip() for cell in row)[:350],
            })
    return records


def extract_structured_records(
    conn: DatabaseSession,
    document_id: int,
    segments: List[Dict[str, Any]],
    default_mine: Optional[str] = None,
    default_fy: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Extract structured mining, geological, safety, and equipment records from segments."""
    extracted: List[Dict[str, Any]] = []
    now = datetime.utcnow().isoformat()

    for seg in segments:
        page_num = seg.get("page_number", 1)
        sheet_name = seg.get("sheet_name")
        text = seg.get("raw_text") or ""

        # 1. Try structured table rows first (CSV/XLSX/PDF tables)
        for tbl in seg.get("tables") or []:
            if len(tbl) < 2:
                continue
            headers = [h.strip().lower() for h in tbl[0]]
            if any("mine" in h or "production" in h or "actual" in h for h in headers):
                for row in tbl[1:]:
                    if len(row) != len(headers):
                        continue
                    row_map = dict(zip(headers, row))
                    mine_val = _pick(row_map, ["mine", "mine name", "mine_name", "project"]) or default_mine or "Unknown Mine"
                    fy_val = _pick(row_map, ["year", "fy", "financial year", "financial_year"]) or default_fy or "Unknown"
                    target_val = _parse_float(_pick(row_map, ["target", "target production", "target_production", "target (mt)"]))
                    actual_val = _parse_float(_pick(row_map, ["actual", "production", "actual production", "actual_production", "production (mt)"]))
                    unit_val = _pick(row_map, ["unit", "units"]) or "MT"
                    ob_val = _parse_float(_pick(row_map, ["overburden", "ob", "overburden removal"]))
                    sr_val = _parse_float(_pick(row_map, ["stripping ratio", "sr", "stripping_ratio"]))
                    grade_val = _pick(row_map, ["grade", "coal grade", "coal_grade"])

                    if target_val is not None or actual_val is not None:
                        rec = _insert_record(
                            conn,
                            document_id=document_id,
                            mine_name=mine_val,
                            financial_year=fy_val,
                            target=target_val,
                            actual=actual_val,
                            unit=unit_val,
                            ob=ob_val,
                            sr=sr_val,
                            grade=grade_val,
                            geo={},
                            safety={},
                            equip={},
                            page_num=page_num,
                            sheet_name=sheet_name,
                            excerpt=" | ".join(row)[:350],
                            now=now,
                        )
                        extracted.append(rec)

        for table_record in extract_company_production_table(seg):
            rec = _insert_record(
                conn,
                document_id=document_id,
                mine_name=table_record["mine_name"],
                financial_year=table_record["financial_year"],
                target=table_record["target_production"],
                actual=table_record["actual_production"],
                unit=table_record["unit"],
                ob=None,
                sr=None,
                grade=None,
                geo={},
                safety={},
                equip={},
                page_num=table_record["page_number"],
                sheet_name=table_record["sheet_name"],
                excerpt=table_record["source_excerpt"],
                now=now,
            )
            extracted.append(rec)

        # 2. Regex extraction from narrative text
        mine_matches = re.findall(r"(Mine\s+[A-Z0-9][A-Za-z0-9\-]*|[A-Z][a-zA-Z]+\s+(?:OCP|UG|Mine|Colliery))", text)
        fy_matches = re.findall(r"(?:FY\s*)?(20\d{2}(?:-\d{2,4})?)", text)
        prod_match = re.search(
            r"(?:actual\s+production|coal\s+production|produced|production(?:\s+was|\s*[:=]))\s*(?:of\s*)?([0-9]+(?:\.[0-9]+)?)\s*(MT|Million\s+Tonnes|LT|Lakh\s+Tonnes|kt|tonnes)",
            text,
            re.IGNORECASE,
        )
        target_match = re.search(
            r"(?:target(?:\s+production)?(?:\s+(?:was|of)|\s*[:=]))\s*([0-9]+(?:\.[0-9]+)?)\s*(MT|Million\s+Tonnes|LT|Lakh\s+Tonnes|kt|tonnes)?",
            text,
            re.IGNORECASE,
        )
        sr_match = re.search(r"stripping\s+ratio(?:\s+of|\s*[:=])\s*([0-9]+(?:\.[0-9]+)?)", text, re.IGNORECASE)
        grade_match = re.search(r"(?:coal\s+grade|grade)\s*[:=]?\s*(G-?\d{1,2})", text, re.IGNORECASE)
        seam_match = re.search(r"(?:seam\s+thickness|seam)\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?\s*m)", text, re.IGNORECASE)
        ltifr_match = re.search(r"(?:LTIFR|fatality|lost\s+time\s+injury)\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)", text, re.IGNORECASE)

        if (prod_match or target_match) and not any(r["page_number"] == page_num for r in extracted):
            mine_val = default_mine or (mine_matches[0] if mine_matches else "Unknown Mine")
            fy_val = default_fy or (fy_matches[0] if fy_matches else "Unknown")
            actual_val = float(prod_match.group(1)) if prod_match else None
            unit_val = prod_match.group(2) if prod_match else "MT"
            target_val = float(target_match.group(1)) if target_match else None
            sr_val = float(sr_match.group(1)) if sr_match else None
            grade_val = grade_match.group(1).upper() if grade_match else None
            geo = {"seam_thickness": seam_match.group(1)} if seam_match else {}
            safety = {"ltifr_or_incidents": float(ltifr_match.group(1))} if ltifr_match else {}

            rec = _insert_record(
                conn,
                document_id=document_id,
                mine_name=mine_val,
                financial_year=fy_val,
                target=target_val,
                actual=actual_val,
                unit=unit_val,
                ob=None,
                sr=sr_val,
                grade=grade_val,
                geo=geo,
                safety=safety,
                equip={},
                page_num=page_num,
                sheet_name=sheet_name,
                excerpt=text[:350],
                now=now,
            )
            extracted.append(rec)

    conn.commit()
    return extracted


def _pick(row_map: Dict[str, str], keys: List[str]) -> Optional[str]:
    for k in keys:
        if k in row_map and row_map[k] != "":
            return row_map[k]
    return None


def _parse_float(val: Optional[str]) -> Optional[float]:
    if val is None:
        return None
    cleaned = re.sub(r"[^0-9.\-]", "", str(val))
    try:
        return float(cleaned) if cleaned else None
    except ValueError:
        return None


def _insert_record(
    conn: DatabaseSession,
    document_id: int,
    mine_name: str,
    financial_year: str,
    target: Optional[float],
    actual: Optional[float],
    unit: str,
    ob: Optional[float],
    sr: Optional[float],
    grade: Optional[str],
    geo: Dict[str, Any],
    safety: Dict[str, Any],
    equip: Dict[str, Any],
    page_num: int,
    sheet_name: Optional[str],
    excerpt: str,
    now: str,
) -> Dict[str, Any]:
    cur = conn.execute(
        """
        INSERT INTO extracted_records (
            document_id, mine_name, financial_year, metric_type,
            target_production, actual_production, unit, overburden_removal,
            stripping_ratio, coal_grade, geological_params_json, safety_info_json,
            equipment_info_json, page_number, sheet_name, source_excerpt,
            validation_status, created_at
        ) VALUES (?, ?, ?, 'production', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
        """,
        (
            document_id,
            mine_name.strip(),
            str(financial_year).strip(),
            target,
            actual,
            unit.strip(),
            ob,
            sr,
            grade,
            json.dumps(geo),
            json.dumps(safety),
            json.dumps(equip),
            page_num,
            sheet_name,
            excerpt,
            now,
        ),
    )
    return {
        "id": cur.lastrowid,
        "document_id": document_id,
        "mine_name": mine_name.strip(),
        "financial_year": str(financial_year).strip(),
        "target_production": target,
        "actual_production": actual,
        "unit": unit.strip(),
        "page_number": page_num,
        "sheet_name": sheet_name,
    }
