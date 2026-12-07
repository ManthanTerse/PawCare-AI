"""
Tiny MongoDB data layer with a Flask-SQLAlchemy-like API.

The app was first written for PostgreSQL. The platform provides MongoDB
(MONGO_URL + DB_NAME), so this module keeps the familiar calls working:

    User.query.filter_by(username="x").first()
    Prediction.query.filter_by(user_id=1).order_by(Prediction.created_at.desc()).limit(5).all()
    db.session.add(obj); db.session.commit(); db.session.delete(obj); db.session.get(Pet, 3)

Documents keep small integer ids (1, 2, 3 ...) from a counters collection, so
URLs such as /history/12 stay the same. No Mongo ObjectId leaves this module.
"""

from flask import current_app, g, has_app_context
from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument


db = None  # the MongoDatabase instance (set in MongoDatabase.__init__)


class Field:
    """A document attribute with an optional default (value or callable)."""

    def __init__(self, default=None):
        self.default = default

    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, obj, owner=None):
        if obj is None:
            return self
        if self.name not in obj.__dict__:
            obj.__dict__[self.name] = self.default() if callable(self.default) else self.default
        return obj.__dict__[self.name]

    def __set__(self, obj, value):
        obj.__dict__[self.name] = value

    def desc(self):
        return (self.name, DESCENDING)

    def asc(self):
        return (self.name, ASCENDING)


class Query:
    def __init__(self, model, filters=None, sort=None, limit=0):
        self.model, self.filters, self.sort, self._limit = model, dict(filters or {}), list(sort or []), limit

    def filter_by(self, **conditions):
        return Query(self.model, {**self.filters, **conditions}, self.sort, self._limit)

    def order_by(self, *specs):
        sort = [spec.asc() if isinstance(spec, Field) else spec for spec in specs]
        return Query(self.model, self.filters, sort, self._limit)

    def limit(self, count):
        return Query(self.model, self.filters, self.sort, count)

    def _cursor(self):
        cursor = self.model.collection().find(self.filters, {"_id": 0})
        if self.sort:
            cursor = cursor.sort(self.sort)
        if self._limit:
            cursor = cursor.limit(self._limit)
        return cursor

    def all(self):
        return [self.model.from_document(document) for document in self._cursor()]

    def first(self):
        found = self.limit(1).all()
        return found[0] if found else None

    def count(self):
        return self.model.collection().count_documents(self.filters)

    def update(self, values):
        return self.model.collection().update_many(self.filters, {"$set": values}).modified_count


class QueryDescriptor:
    def __get__(self, obj, owner):
        return Query(owner)


class Document:
    """Base class: subclasses set `collection_name` and declare Field attributes."""

    collection_name = None
    query = QueryDescriptor()
    id = Field()

    def __init__(self, **values):
        for name, value in values.items():
            setattr(self, name, value)

    @classmethod
    def fields(cls):
        names = []
        for klass in reversed(cls.__mro__):
            names += [name for name, value in vars(klass).items() if isinstance(value, Field) and name not in names]
        return names

    @classmethod
    def collection(cls):
        return db.database[cls.collection_name]

    @classmethod
    def from_document(cls, document):
        obj = cls(**{name: value for name, value in document.items() if name in cls.fields()})
        obj._loaded = obj.to_document()   # snapshot -> commit() only writes changed fields
        db.session.track(obj)
        return obj

    def to_document(self):
        return {name: getattr(self, name) for name in self.fields()}

    def save(self):
        loaded = self.__dict__.get("_loaded")
        if self.id is None or loaded is None:      # new document
            if self.id is None:
                self.id = db.next_id(self.collection_name)
            self.collection().replace_one({"id": self.id}, self.to_document(), upsert=True)
        else:                                      # existing document: $set only what changed
            current = self.to_document()
            changed = {name: value for name, value in current.items() if loaded.get(name) != value}
            if changed:
                self.collection().update_one({"id": self.id}, {"$set": changed})
        self._loaded = self.to_document()


class Session:
    """Remembers added / loaded objects of the current request and saves them on commit()."""

    def _objects(self):
        if not has_app_context():
            return []
        if "_mongo_objects" not in g:
            g._mongo_objects = []
        return g._mongo_objects

    def track(self, obj):
        objects = self._objects()
        if all(existing is not obj for existing in objects):
            objects.append(obj)

    def add(self, obj):
        self.track(obj)

    def commit(self):
        for obj in list(self._objects()):
            obj.save()

    def delete(self, obj):
        if obj.id is not None:
            obj.collection().delete_one({"id": obj.id})
        objects = self._objects()
        objects[:] = [existing for existing in objects if existing is not obj]

    def get(self, model, object_id):
        try:
            return model.query.filter_by(id=int(object_id)).first()
        except (TypeError, ValueError):
            return None

    def remove(self):
        if has_app_context():
            g.pop("_mongo_objects", None)

    rollback = remove


class MongoDatabase:
    """`db` object: connection, session, id counters and index creation."""

    def __init__(self):
        global db
        self.session = Session()
        self.models = []
        db = self

    def init_app(self, app):
        client = MongoClient(app.config["MONGO_URL"], tz_aware=True, serverSelectionTimeoutMS=10000)
        app.extensions["mongo_database"] = client[app.config["DB_NAME"]]
        app.teardown_appcontext(lambda exception: self.session.remove())

    @property
    def database(self):
        return current_app.extensions["mongo_database"]

    def register(self, model):
        self.models.append(model)
        return model

    def next_id(self, name):
        counter = self.database["counters"].find_one_and_update(
            {"_id": name}, {"$inc": {"value": 1}}, upsert=True, return_document=ReturnDocument.AFTER)
        return int(counter["value"])

    def create_all(self):
        for model in self.models:
            model.collection().create_index("id", unique=True)
            for index in getattr(model, "indexes", []):
                model.collection().create_index(index)

    def drop_all(self):
        """Tests only: never allowed outside TESTING so production data is safe."""
        if not current_app.config.get("TESTING"):
            raise RuntimeError("drop_all() is only allowed in tests")
        for model in self.models:
            model.collection().drop()
        self.database["counters"].drop()
