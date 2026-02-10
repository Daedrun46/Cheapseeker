import os
from sqlalchemy.exc import IntegrityError
from models import Store, db, User, Deal
import requests


def init_db():
    """
    Создаёт БД и таблицы, если они не существуют.
    Безопасно вызывать сколько угодно раз.
    """
    db.connect(reuse_if_open=True)
    db.create_tables([Store, Deal, User], safe=True)
    db.close()


def put_stores(name: str, store_id: int):
    store, created = Store.get_or_create(
        external_id=store_id,
        defaults={"name": name}
    )

    if not created and store.name != name:
        store.name = name
        store.save()

    return store

def get_store():
    ...


def get_stores_list():
    return [ {"storeName": store.name, "storeID": store.external_id }for store in Store.select() ]

def get_deals_by_store(store_id: str) -> list[dict]:
    deals_list = []
    store = Store.get(Store.external_id == store_id)
    for deal in store.deals:  # теперь это работает
        deals_list.append({
            "title": deal.internalName,
            "dealID": deal.dealID,
            "salePrice": deal.salePrice,
            "normalPrice": deal.normalPrice,
            "dealRating": deal.dealRating,
            "url": f"https://www.cheapshark.com/redirect?dealID={deal.dealID}"
        })
    return deals_list

def put_deals(dealID, internalName, salePrice, normalPrice, dealRating, store_id):
    store = Store.get(Store.external_id == store_id)
    deal, created = Deal.get_or_create(
        dealID=dealID,
        defaults={
            "internalName": internalName,
            "salePrice": salePrice,
            "normalPrice": normalPrice,
            "dealRating": dealRating,
            "store": store
        }
    )

    if not created:
        # обновляем данные, если изменились
        deal.internalName = internalName
        deal.salePrice = salePrice
        deal.normalPrice = normalPrice
        deal.dealRating = dealRating
        deal.store = store
        deal.save()

    return deal
