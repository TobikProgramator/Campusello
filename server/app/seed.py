from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from .models import BudgetLimit, Category, RecurringBill, Transaction, User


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
    """Shared templates (user_id NULL). Users never see these directly; each gets an editable copy."""
    for name, kind, color in CATEGORIES:
        is_fixed = (color == "amber")
        category = db.scalar(select(Category).where(Category.name == name, Category.user_id.is_(None)))
        if category is None:
            db.add(Category(name=name, kind=kind, color=color, is_fixed=is_fixed))
        else:
            category.is_fixed = is_fixed
    db.flush()
    db.commit()


def adopt_default_categories(db: Session, user: User) -> None:
    """Give the user their own copy of each shared default and point their data at the copies.

    The first run copies every template. Later runs only copy templates the user's data still
    references, so a default the user deleted does not come back.
    """
    templates = db.scalars(select(Category).where(Category.user_id.is_(None))).all()
    own = {
        (category.name, category.kind): category
        for category in db.scalars(select(Category).where(Category.user_id == user.id))
    }
    for template in templates:
        referenced = any(
            db.scalar(select(model.id).where(model.user_id == user.id, model.category_id == template.id).limit(1))
            for model in (Transaction, BudgetLimit, RecurringBill)
        )
        copy = own.get((template.name, template.kind))
        if copy is None:
            if user.categories_seeded and not referenced:
                continue
            copy = Category(
                name=template.name,
                kind=template.kind,
                color=template.color,
                is_fixed=template.is_fixed,
                user_id=user.id,
            )
            db.add(copy)
            db.flush()
            own[(copy.name, copy.kind)] = copy
        if not referenced:
            continue
        for model in (Transaction, RecurringBill):
            db.execute(
                update(model)
                .where(model.user_id == user.id, model.category_id == template.id)
                .values(category_id=copy.id)
            )
        # One budget per (user, category): if the copy already has one, the template's is the duplicate
        if db.scalar(select(BudgetLimit.id).where(BudgetLimit.user_id == user.id, BudgetLimit.category_id == copy.id)):
            db.execute(delete(BudgetLimit).where(BudgetLimit.user_id == user.id, BudgetLimit.category_id == template.id))
        else:
            db.execute(
                update(BudgetLimit)
                .where(BudgetLimit.user_id == user.id, BudgetLimit.category_id == template.id)
                .values(category_id=copy.id)
            )
    user.categories_seeded = True
    db.commit()


def adopt_default_categories_for_all(db: Session) -> None:
    for user in db.scalars(select(User)).all():
        adopt_default_categories(db, user)


def seed_user_defaults(db: Session, user_id: int, include_bills: bool = True) -> None:
    """New users start without mock transactions, budget caps, or recurring bills, but with their own default categories."""
    user = db.get(User, user_id)
    if user is not None:
        adopt_default_categories(db, user)
