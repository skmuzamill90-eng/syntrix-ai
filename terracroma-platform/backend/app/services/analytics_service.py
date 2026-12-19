"""Analytics & Predictive Insights Service using deterministic Python calculations."""
from app.core.database import DatabaseSession
from collections import defaultdict
from typing import Any, Dict, List

import numpy as np

from app.services.data_extraction_service import normalize_to_mt


def get_analytics_summary(conn: DatabaseSession) -> Dict[str, Any]:
    rows = [
        dict(r)
        for r in conn.execute(
            "SELECT mine_name, financial_year, target_production, actual_production, unit, stripping_ratio FROM extracted_records ORDER BY financial_year ASC"
        ).fetchall()
    ]

    by_mine_year: Dict[tuple[str, str], Dict[str, Any]] = {}
    for r in rows:
        mine = r["mine_name"]
        fy = r["financial_year"]
        if fy == "Unknown":
            continue
        act_mt, _ = normalize_to_mt(r["actual_production"], r["unit"])
        tgt_mt, _ = normalize_to_mt(r["target_production"], r["unit"])
        key = (mine, fy)
        if key not in by_mine_year:
            by_mine_year[key] = {
                "mine_name": mine,
                "financial_year": fy,
                "actual_mt": act_mt or 0.0,
                "target_mt": tgt_mt or 0.0,
                "stripping_ratio": r["stripping_ratio"],
            }

    records = sorted(by_mine_year.values(), key=lambda x: (x["financial_year"], x["mine_name"]))

    # Year-over-Year growth per mine
    mine_series: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for rec in records:
        mine_series[rec["mine_name"]].append(rec)

    yoy_growth: List[Dict[str, Any]] = []
    predictive_insights: List[Dict[str, Any]] = []

    for mine, series in mine_series.items():
        series.sort(key=lambda x: x["financial_year"])
        for i in range(1, len(series)):
            prev = series[i - 1]["actual_mt"]
            curr = series[i]["actual_mt"]
            pct = round(((curr - prev) / prev) * 100, 2) if prev > 0 else 0.0
            yoy_growth.append(
                {
                    "mine_name": mine,
                    "from_year": series[i - 1]["financial_year"],
                    "to_year": series[i]["financial_year"],
                    "growth_pct": pct,
                    "delta_mt": round(curr - prev, 2),
                }
            )

        # Predictive Insights (Linear trend on >= 2 historical points, explicitly labeled as AI prediction)
        if len(series) >= 2:
            x = np.arange(len(series), dtype=float)
            y = np.array([s["actual_mt"] for s in series], dtype=float)
            slope, intercept = np.polyfit(x, y, 1)
            next_pred = max(0.0, round(float(slope * len(series) + intercept), 2))
            direction = "increasing" if slope > 0.1 else ("declining" if slope < -0.1 else "stable")
            predictive_insights.append(
                {
                    "mine_name": mine,
                    "label": "AI Prediction / Statistical Trend (Not a Verified Fact)",
                    "trend_direction": direction,
                    "annual_slope_mt": round(float(slope), 2),
                    "projected_next_fy_mt": next_pred,
                    "summary": (
                        f"Based on {len(series)} historical periods, {mine} shows a {direction} production pattern "
                        f"(slope {round(float(slope), 2)} MT/yr; projected next period: {next_pred} MT)."
                    ),
                }
            )

    # Mine totals comparison
    mine_totals: List[Dict[str, Any]] = []
    for mine, series in mine_series.items():
        tot_act = round(sum(s["actual_mt"] for s in series), 2)
        tot_tgt = round(sum(s["target_mt"] for s in series), 2)
        achievement = round((tot_act / tot_tgt) * 100, 1) if tot_tgt > 0 else None
        mine_totals.append(
            {
                "mine_name": mine,
                "total_actual_mt": tot_act,
                "total_target_mt": tot_tgt,
                "target_achievement_pct": achievement,
                "years_count": len(series),
            }
        )

    doc_count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    chunk_count = conn.execute("SELECT COUNT(*) FROM chunk_metadata").fetchone()[0]
    conflict_count = conn.execute("SELECT COUNT(*) FROM data_conflicts WHERE status = 'open'").fetchone()[0]
    validation_count = conn.execute("SELECT COUNT(*) FROM validation_results WHERE resolved = 0").fetchone()[0]
    report_count = conn.execute("SELECT COUNT(*) FROM reports").fetchone()[0]

    return {
        "kpis": {
            "total_documents": doc_count,
            "total_chunks": chunk_count,
            "open_conflicts": conflict_count,
            "validation_warnings": validation_count,
            "generated_reports": report_count,
            "total_production_mt": round(sum(m["total_actual_mt"] for m in mine_totals), 2),
        },
        "production_series": records,
        "mine_comparison": mine_totals,
        "yoy_growth": yoy_growth,
        "predictive_insights": predictive_insights,
    }
