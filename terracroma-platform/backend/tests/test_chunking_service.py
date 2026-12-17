import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

def test_table_chunk_keeps_numeric_value_with_hierarchical_headers_and_row_reference():
    from app.services.chunking_service import chunk_segments

    chunks = chunk_segments(
        document_id=12,
        segments=[{
            "page_number": 45,
            "raw_text": "",
            "tables": [[
                ["Product", "Actual for previous two years", "", "Target for 2025"],
                ["", "CY 2023", "CY 2024", ""],
                ["Ore Production (000 Tonnes)", "3837", "3538", "4315"],
            ]],
        }],
        chunk_size=80,
    )

    assert len(chunks) == 1
    content = chunks[0]["content"]
    assert "Product: Ore Production (000 Tonnes)" in content
    assert "Actual for previous two years / CY 2023: 3837" in content
    assert "Actual for previous two years / CY 2024: 3538" in content
    assert chunks[0]["page_number"] == 45
    assert chunks[0]["row_ref"] == "Table 1, row 3"
