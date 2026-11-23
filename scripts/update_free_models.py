#!/usr/bin/env python3
"""Discover SiliconFlow models with zero input and output token prices."""

from __future__ import annotations

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

MODEL_LIST_URL = "https://www.siliconflow.cn/models"
REQUEST_TIMEOUT = 30
MAX_CATALOG_PAGES = 30
WORKERS = 4
USER_AGENT = "Mozilla/5.0 (compatible; SiliconFlowFreeModelMonitor/1.0; +https://github.com/)"
OUTPUT_FILE = Path(__file__).resolve().parents[1] / "free_models.json"

PRICE_LABEL = re.compile(r"(?:输入|input)\s*tokens?|(?:输出|output)\s*tokens?", re.IGNORECASE)
CURRENCY_PRICE = re.compile(r"[¥￥]\s*([0-9]+(?:\.[0-9]+)?)")


def fetch(url: str) -> str:
    response = requests.get(
        url,
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    response.encoding = response.apparent_encoding or "utf-8"
    return response.text


def _canonical_model_url(href: str, base_url: str) -> tuple[str, str] | None:
    absolute_url = urljoin(base_url, href)
    parsed = urlparse(absolute_url)
    prefix = "/models/"
    if not parsed.path.startswith(prefix):
        return None

    model_id = unquote(parsed.path[len(prefix):].strip("/"))
    if not model_id or "/" not in model_id:
        return None

    canonical_url = f"{parsed.scheme}://{parsed.netloc}{prefix}{parsed.path[len(prefix):]}"
    return model_id, canonical_url


def discover_catalog(html: str, page_url: str) -> tuple[dict[str, str], set[str]]:
    """Return model-id-to-detail-URL mappings and discoverable catalog pages."""
    soup = BeautifulSoup(html, "html.parser")
    models: dict[str, str] = {}
    catalog_pages: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        model = _canonical_model_url(href, page_url)
        if model:
            model_id, detail_url = model
            models[model_id] = detail_url
            continue

        absolute_url = urljoin(page_url, href)
        parsed = urlparse(absolute_url)
        if parsed.path.rstrip("/") == "/models" and parsed.query:
            if re.search(r"(?:^|&)(?:page|p|pageNo|pageNum|currentPage)=\d+", parsed.query):
                catalog_pages.add(absolute_url)

    return models, catalog_pages


def collect_models() -> dict[str, str]:
    pending = [MODEL_LIST_URL]
    visited: set[str] = set()
    models: dict[str, str] = {}

    while pending and len(visited) < MAX_CATALOG_PAGES:
        page_url = pending.pop(0)
        if page_url in visited:
            continue
        visited.add(page_url)

        html = fetch(page_url)
        page_models, next_pages = discover_catalog(html, page_url)
        models.update(page_models)
        pending.extend(sorted(next_pages - visited - set(pending)))

    if not models:
        raise RuntimeError("No model detail links were found on the SiliconFlow models page.")

    return models


def _is_zero_price(value: str) -> bool:
    normalized = value.strip().lower()
    if "免费" in normalized or re.search(r"\bfree\b", normalized):
        return True

    prices = CURRENCY_PRICE.findall(value)
    return bool(prices) and all(float(price) == 0 for price in prices)


def _table_price_rows(soup: BeautifulSoup) -> tuple[list[str], list[str]]:
    input_prices: list[str] = []
    output_prices: list[str] = []

    for row in soup.find_all("tr"):
        cells = [cell.get_text(" ", strip=True) for cell in row.find_all(["th", "td"])]
        if len(cells) < 2:
            continue
        label = cells[0].lower().replace(" ", "")
        price = " ".join(cells[1:])
        if "输入tokens" in label or "inputtokens" in label:
            input_prices.append(price)
        elif "输出tokens" in label or "outputtokens" in label:
            output_prices.append(price)

    return input_prices, output_prices


def _text_price_rows(text: str) -> tuple[list[str], list[str]]:
    start = text.find("在线推理价格")
    if start < 0:
        start = text.lower().find("inference pricing")
    if start < 0:
        return [], []

    section = text[start:]
    end_markers = [section.find(marker) for marker in ("规格与能力", "服务方式", "API 调用示例")]
    end_markers = [position for position in end_markers if position >= 0]
    if end_markers:
        section = section[:min(end_markers)]

    matches = list(PRICE_LABEL.finditer(section))
    input_prices: list[str] = []
    output_prices: list[str] = []

    for index, match in enumerate(matches):
        next_start = matches[index + 1].start() if index + 1 < len(matches) else len(section)
        price_text = section[match.end():next_start]
        label = match.group(0).lower()
        if label.startswith("输入") or label.startswith("input"):
            input_prices.append(price_text)
        else:
            output_prices.append(price_text)

    return input_prices, output_prices


def has_zero_input_and_output_prices(html: str) -> bool:
    soup = BeautifulSoup(html, "html.parser")
    input_prices, output_prices = _table_price_rows(soup)

    if not input_prices or not output_prices:
        text = soup.get_text(" ", strip=True)
        input_prices, output_prices = _text_price_rows(text)

    return (
        bool(input_prices)
        and bool(output_prices)
        and all(_is_zero_price(price) for price in input_prices)
        and all(_is_zero_price(price) for price in output_prices)
    )


def get_free_model_ids(models: dict[str, str]) -> list[str]:
    free_models: list[str] = []

    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = {
            executor.submit(fetch, detail_url): model_id
            for model_id, detail_url in models.items()
        }
        for future in as_completed(futures):
            model_id = futures[future]
            html = future.result()
            if has_zero_input_and_output_prices(html):
                free_models.append(model_id)

    return sorted(free_models, key=str.casefold)


def main() -> int:
    try:
        models = collect_models()
        free_models = get_free_model_ids(models)
        OUTPUT_FILE.write_text(
            json.dumps(free_models, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"Discovered {len(models)} models; {len(free_models)} have zero input/output prices.")
        print(f"Updated: {OUTPUT_FILE}")
        return 0
    except Exception as exc:  # Keep the previous JSON intact on any failed scan.
        print(f"Scan failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
