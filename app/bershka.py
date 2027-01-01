"""Bershka stok kontrolü: ürün detayını sayfanın içinden itxrest adresinden ister."""
import os
import re
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright

DETAIL = re.compile(r"/itxrest/.+/product/\d+/detail")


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


def size_status(payload, size, color_id=None):
    """True: stokta, False: tükenmiş, None: beden/renk bulunamadı."""
    status = None
    for color in find_colors(payload):
        if color_id and str(color.get("id")) != color_id:
            continue
        for item in color["sizes"]:
            if str(item.get("name", "")).strip().upper() != size.strip().upper():
                continue
            if item.get("visibilityValue") == "SHOW" and item.get("isBuyable", True):
                return True
            status = False
    return status


def check_bershka(product):
    url = product["url"]
    product_id = re.search(r"c0p(\d+)", url).group(1)
    color_id = parse_qs(urlparse(url).query).get("colorId", [None])[0]
    found = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=os.getenv("HEADLESS", "1") != "0")
        try:
            page = browser.new_page(locale="tr-TR")
            page.on("request", lambda r: found.append(r.url) if DETAIL.search(r.url) else None)
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(12000)
            if not found:
                raise RuntimeError("Sayfada ürün detay adresi görülmedi")

            # Görülen adreste yalnızca ürün numarasını değiştir
            address = re.sub(r"/product/\d+/detail", f"/product/{product_id}/detail", found[0])
            result = page.evaluate(
                "async u => { const r = await fetch(u); "
                "return {status: r.status, body: await r.text()}; }",
                address,
            )
            if result["status"] != 200:
                raise RuntimeError(f"Ürün detayı alınamadı (HTTP {result['status']})")
            payload = page.evaluate("t => JSON.parse(t)", result["body"])
        finally:
            browser.close()

    in_stock = size_status(payload, product["size"], color_id)
    if in_stock is None:
        seen = [(c.get("id"), [s.get("name") for s in c["sizes"]]) for c in find_colors(payload)]
        raise RuntimeError(f"Beden/renk bulunamadı. Gelen renk ve bedenler: {seen}")

    return {"name": product["name"], "url": url, "size": product["size"], "instock": in_stock}
