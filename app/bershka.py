"""Bershka stok kontrolü (geçici hata ayıklama sürümü)."""
import os
import re
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright

DEBUG_DONE = False


def find_product(node, product_id):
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
    status = None
    for payload in payloads:
        for product in find_product(payload, product_id):
            for color in find_colors(product):
                if color_id and str(color.get("id")) != color_id:
                    continue
                for item in color["sizes"]:
                    if str(item.get("name", "")).strip().upper() != size.strip().upper():
                        continue
                    if item.get("visibilityValue") == "SHOW" and item.get("isBuyable", True):
                        return True
                    status = False
    return status


def describe(node, ids, lines):
    if isinstance(node, dict):
        if "id" in node:
            ids = ids + [node["id"]]
        sizes = node.get("sizes")
        if isinstance(sizes, list) and sizes and isinstance(sizes[0], dict):
            lines.append(f"ids={ids[-4:]} alanlar={list(sizes[0])[:12]} "
                         f"ornek={[(s.get('name'), s.get('visibilityValue')) for s in sizes[:5]]}")
        for value in node.values():
            describe(value, ids, lines)
    elif isinstance(node, list):
        for value in node:
            describe(value, ids, lines)


def check_bershka(product):
    global DEBUG_DONE
    url = product["url"]
    product_id = re.search(r"c0p(\d+)", url).group(1)
    color_id = parse_qs(urlparse(url).query).get("colorId", [None])[0]
    responses = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=os.getenv("HEADLESS", "1") != "0")
        try:
            page = browser.new_page(locale="tr-TR")
            page.on("response", lambda r: responses.append(r) if "/itxrest/" in r.url else None)
            page_response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(12000)

            payloads, urls = [], []
            for response in responses:
                try:
                    payloads.append(response.json())
                    urls.append(response.url.split("?")[0])
                except Exception:
                    pass
            http_status = page_response.status if page_response else None
        finally:
            browser.close()

    in_stock = size_status(payloads, product_id, product["size"], color_id)
    if in_stock is None:
        if not DEBUG_DONE:
            DEBUG_DONE = True
            print("--- DEBUG", product_id, color_id)
            for address, payload in zip(urls, payloads):
                lines = []
                describe(payload, [], lines)
                print(address.split("/itxrest/")[1])
                for line in lines[:3]:
                    print("    ", line)
            print("--- DEBUG SON")
        raise RuntimeError(f"Beden verisi okunamadı (HTTP {http_status}, {len(payloads)} JSON yanıtı)")

    return {"name": product["name"], "url": url, "size": product["size"], "instock": in_stock}
