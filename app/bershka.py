"""Bershka stok kontrolü: ürün sayfasını tarayıcıda açar, sitenin kendi itxrest JSON yanıtlarını okur."""
import os
import re
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright


def find_product(node, product_id):
    """JSON içinde id'si eşleşen ürünleri bulur (önerilen ürünleri dışarıda bırakır)."""
    if isinstance(node, dict):
        if str(node.get("id")) == product_id:
            yield node
        for value in node.values():
            yield from find_product(value, product_id)
    elif isinstance(node, list):
        for value in node:
            yield from find_product(value, product_id)


def find_colors(node):
    if isinstance(node, dict):
        for color in node.get("colors") or []:
            if isinstance(color, dict) and color.get("sizes"):
                yield color
        for value in node.values():
            yield from find_colors(value)
    elif isinstance(node, list):
        for value in node:
            yield from find_colors(value)


def size_status(payloads, product_id, size, color_id=None):
    """True: stokta, False: tükenmiş, None: beden/ürün verisi bulunamadı."""
    status = None
    for payload in payloads:
        for product in find_product(payload, product_id):
            for color in find_colors(product):
                if color_id and str(color.get("id")) != color_id:
                    continue
                for item in color["sizes"]:
                    if str(item.get("name", "")).strip().upper() != size.strip().upper():
                        continue
                    visibility = item.get("visibilityValue")
                    if visibility == "SHOW" and item.get("isBuyable", True):
                        return True
                    status = False
    return status


def check_bershka(product):
    url = product["url"]
    match = re.search(r"c0p(\d+)", url)
    if not match:
        raise ValueError("Bershka linkinde ürün numarası (c0p...) bulunamadı")
    product_id = match.group(1)
    color_id = parse_qs(urlparse(url).query).get("colorId", [None])[0]
    responses = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=os.getenv("HEADLESS", "1") != "0")
        try:
            page = browser.new_page(locale="tr-TR")
            page.on("response", lambda r: responses.append(r) if "/itxrest/" in r.url else None)
            page_response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(12000)

            payloads = []
            for response in responses:
                try:
                    payloads.append(response.json())
                except Exception:
                    pass
            http_status = page_response.status if page_response else None
        finally:
            browser.close()

    in_stock = size_status(payloads, product_id, product["size"], color_id)
    if in_stock is None:
        raise RuntimeError(
            f"Beden verisi okunamadı (HTTP {http_status}, {len(payloads)} JSON yanıtı). "
            "Site engellemiş, beden yanlış yazılmış ya da sitenin yapısı değişmiş olabilir."
        )

    return {"name": product["name"], "url": url, "size": product["size"], "instock": in_stock}
