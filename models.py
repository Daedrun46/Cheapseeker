from peewee import Model, CharField, IntegerField, SqliteDatabase, BooleanField, ForeignKeyField, FloatField
from datetime import datetime, timezone
from peewee import DateTimeField

db = SqliteDatabase("database.db")

class BaseModel(Model):
    class Meta:
        database = db

class User(BaseModel):
    telegram_id = IntegerField(unique=True)
    selected_store_id = IntegerField(null=True)


class Store(BaseModel):
    external_id = IntegerField(unique=True, index=True)
    name = CharField()
    is_active = BooleanField(default=True)

class Deal(BaseModel):
    dealID = CharField(unique=True)
    internalName = CharField()
    salePrice = FloatField()
    normalPrice = FloatField()
    dealRating = FloatField()
    store = ForeignKeyField(Store, backref='deals')
    last_updated = DateTimeField(default=lambda: datetime.now(timezone.utc))
