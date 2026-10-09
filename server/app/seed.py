from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Category


CATEGORIES = [
    ("Brigáda (DPP/DPČ)", "income", "emerald"),
    ("Kapesné od rodičů", "income", "emerald"),
    ("Stipendium", "income", "emerald"),
    ("Nájem / Kolej", "expense", "amber"),
    ("Lítačka (MHD)", "expense", "amber"),
    ("ISIC & Školní pomůcky", "expense", "amber"),
    ("Paušál & Předplatné", "expense", "amber"),
    ("Menza & Obědy", "expense", "rose"),
    ("Potraviny", "expense", "rose"),
    ("Párty & Volný čas", "expense", "rose"),
    ("Cestování", "expense", "rose"),
]


def seed_categories(db: Session) -> None:
    categories = {}
    for name, kind, color in CATEGORIES:
        is_fixed = (color == "amber")
        category = db.scalar(select(Category).where(Category.name == name))
        if category is None:
            category = Category(name=name, kind=kind, color=color, is_fixed=is_fixed)
            db.add(category)
        else:
            category.is_fixed = is_fixed
        categories[name] = category
    db.flush()
    db.commit()


def seed_user_defaults(db: Session, user_id: int, include_bills: bool = True) -> None:
    """New users start without mock transactions, budget caps, or recurring bills."""
    pass

