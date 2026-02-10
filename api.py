from typing import List, Dict
from orm import put_stores, put_deals
import requests

BASE_URL = "https://www.cheapshark.com/api/1.0/"
OUT_PATH = "stores"


def sync_stores():
    """
    Синхронизирует все магазины и сохраняет их в БД.
    """
    request = requests.get(f"{BASE_URL}/stores")
    for store in request.json():
        put_stores(store['storeName'], store['storeID'])
    return request.json()


def sync_deals(store_id: str):
    """
    Синхронизирует все сделки магазина по store_id и сохраняет их в БД.
    """
    params = {
        "storeID": store_id,
        "onSale": 1
    }
    response = requests.get(f"{BASE_URL}/deals", params=params)
    response.raise_for_status()

    deals = response.json()
    for deal in deals:
        put_deals(
            dealID=deal['dealID'],
            internalName=deal['title'],
            salePrice=deal['salePrice'],
            normalPrice=deal['normalPrice'],
            dealRating=deal['dealRating'],
            store_id=store_id
        )
    return deals