"""A reviewable snapshot of public PubChem structure identifiers."""
import json
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parents[1] / 'data' / 'catalog.json'


def load_catalog() -> list[dict]:
    return json.loads(CATALOG_PATH.read_text(encoding='utf-8'))
