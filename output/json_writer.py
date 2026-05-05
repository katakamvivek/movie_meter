import json
import logging
from pathlib import Path

log = logging.getLogger(__name__)


def write_stats_json(stats: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Stats JSON written to %s", path)


def write_comparison_json(comparison: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(comparison, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Comparison JSON written to %s", path)
