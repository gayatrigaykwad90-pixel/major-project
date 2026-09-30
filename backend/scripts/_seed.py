from sqlalchemy import select
from sqlalchemy.orm import Session


def get_or_create(db: Session, model, defaults: dict | None = None, **lookup):
    instance = db.scalar(select(model).filter_by(**lookup))
    if instance is None:
        instance = model(**lookup, **(defaults or {}))
        db.add(instance)
        db.flush()
    elif defaults:
        for key, value in defaults.items():
            setattr(instance, key, value)
    return instance
