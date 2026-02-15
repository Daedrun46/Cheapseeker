from models import Store, db, User, Deal
from datetime import datetime, timezone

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


def get_stores_list():
    return [ {"storeName": store.name, "storeID": store.external_id }for store in Store.select() ]

def put_deals(dealID, internalName, salePrice, normalPrice, dealRating, store_id):
    store = Store.get_or_none(Store.external_id == store_id)
    if not store:
        raise ValueError(f"Магазин с id {store_id} не найден в БД")

    deal, created = Deal.get_or_create(
        dealID=dealID,
        defaults={
            "internalName": internalName,
            "salePrice": float(salePrice),
            "normalPrice": float(normalPrice),
            "dealRating": float(dealRating),
            "store": store,
            "last_updated": datetime.now(timezone.utc)
        }
    )

    if not created:
        updated = False
        for field, value in {
            "internalName": internalName,
            "salePrice": float(salePrice),
            "normalPrice": float(normalPrice),
            "dealRating": float(dealRating),
            "store": store
        }.items():
            if getattr(deal, field) != value:
                setattr(deal, field, value)
                updated = True
        if updated:
            deal.last_updated = datetime.now(timezone.utc)
            deal.save()

    return deal
