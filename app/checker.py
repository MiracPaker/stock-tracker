import json

from app.bershka import check_bershka
from app.zara import check_zara

CHECKERS = {"zara": check_zara, "bershka": check_bershka}


def check():
    with open("products.json", "r", encoding="utf-8") as file:
        products = json.load(file)

    results, errors = [], []

    for product in products:
        try:
            results.append(CHECKERS[product["site"]](product))
        except Exception as error:
            errors.append(f"{product.get('name')}: {error}")

    return results, errors
