import logging
from pathlib import Path

log = logging.getLogger(__name__)

# Card dimensions (px at 2x device scale for sharpness)
_CARD_WIDTH = 900
_CARD_HEIGHT = 1200
_REPORT_WIDTH = 1200
_REPORT_HEIGHT = 1600


def _html_url(html_path: Path) -> str:
    return html_path.resolve().as_uri()


def render_html_to_jpg(
    html_path: Path,
    jpg_path: Path,
    width: int,
    height: int,
    scale: float = 2.0,
) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(
            viewport={"width": width, "height": height},
            device_scale_factor=scale,
        )
        page.goto(_html_url(html_path), wait_until="networkidle")
        page.screenshot(path=str(jpg_path), type="jpeg", quality=92, full_page=True)
        browser.close()

    log.info("Image saved: %s", jpg_path)


def render_card_to_jpg(html_path: Path, jpg_path: Path) -> None:
    render_html_to_jpg(html_path, jpg_path, _CARD_WIDTH, _CARD_HEIGHT)


def render_report_to_jpg(html_path: Path, jpg_path: Path) -> None:
    render_html_to_jpg(html_path, jpg_path, _REPORT_WIDTH, _REPORT_HEIGHT)
