from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import BudgetLimit, Category, RecurringBill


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
        category = db.scalar(select(Category).where(Category.name == name))
        if category is None:
            category = Category(name=name, kind=kind, color=color)
            db.add(category)
        categories[name] = category
    db.flush()

    db.commit()


def seed_user_defaults(db: Session, user_id: int, include_bills: bool = True) -> None:
    categories = {
        category.name: category
        for category in db.scalars(select(Category)).all()
    }
    budget_defaults = {"Menza & Obědy": 4000, "Potraviny": 2500, "Párty & Volný čas": 2000}
    for name, amount in budget_defaults.items():
        category = categories[name]
        if db.scalar(
            select(BudgetLimit.id).where(
                BudgetLimit.user_id == user_id, BudgetLimit.category_id == category.id
            )
        ) is None:
            db.add(BudgetLimit(user_id=user_id, category_id=category.id, monthly_limit=amount))
    if include_bills:
        db.add_all(
            [
                RecurringBill(user_id=user_id, name="Koleje / Nájem", amount=4500, due_day=1),
                RecurringBill(user_id=user_id, name="Lítačka / ISIC", amount=550, due_day=5),
                RecurringBill(user_id=user_id, name="Spotify / iCloud", amount=180, due_day=15),
            ]
        )
    db.commit()
