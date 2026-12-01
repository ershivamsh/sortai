"""Idempotent demo seed: material-category catalogue + clearly labelled demo users.

Every seeded account has ``is_demo=True`` and its profile notes state that it is
fictional. Demo credentials are published in the README and nowhere else.
"""

from __future__ import annotations

from backend.models import CollectorProfile, MaterialCategory, RecyclerProfile, User
from backend.security import hash_password
from shared.taxonomy import CATEGORY_LIST

DEMO_PASSWORD = "demo1234"

DEMO_USERS = [
    # (username, role, display_name, profile_kwargs)
    ("admin_demo", "admin", "Demo Administrator", None),
    ("collector_demo", "collector", "Demo Collector (fictional)", {
        "centre_name": "Demo Collection Centre",
        "location_label": "Demo Ward, Demo City",
    }),
    ("shop_demo", "shop_owner", "Demo Scrap Shop (fictional)", {
        "centre_name": "Demo Scrap Shop",
        "location_label": "Demo Market, Demo City",
    }),
    ("recycler_demo", "recycler", "Demo Circuits Recycling (fictional)", {
        "company_name": "Demo Circuits Recycling (fictional)",
        "categories_handled": ["pcb", "cable", "copper_motor", "glass_plastic"],
        "verification_status": "verified",
        "verification_notes": (
            "Fictional demo account created for the academic prototype "
            "demonstration. Not a real authorised recycler."
        ),
    }),
    ("recycler_pending_demo", "recycler", "Pending Demo Recycler (fictional)", {
        "company_name": "Pending Demo Recycler (fictional)",
        "categories_handled": ["pcb"],
        "verification_status": "pending",
        "verification_notes": "Fictional demo account shown as Pending Verification.",
    }),
]


def seed_categories(db) -> int:
    if db.query(MaterialCategory).count() > 0:
        return 0
    for meta in CATEGORY_LIST:
        db.add(
            MaterialCategory(
                key=meta["key"],
                name=meta["name_en"],
                name_hi=meta["name_hi"],
                crate_number=meta["crate_number"],
                color_name=meta["color_name"],
                color_hex=meta["color_hex"],
                icon_key=meta["icon_key"],
                hazard_level=meta["hazard_level"],
                guidance_en=meta["guidance_en"],
                guidance_hi=meta["guidance_hi"],
                threshold_kg=meta["threshold_kg"],
                review_required=meta["review_required"],
            )
        )
    db.commit()
    return len(CATEGORY_LIST)


def seed_demo_users(db) -> int:
    if db.query(User).filter(User.is_demo.is_(True)).count() > 0:
        return 0
    created = 0
    for username, role, display_name, profile in DEMO_USERS:
        user = User(
            username=username,
            password_hash=hash_password(DEMO_PASSWORD),
            role=role,
            display_name=display_name,
            is_demo=True,
        )
        db.add(user)
        db.flush()
        if profile is None:
            pass
        elif role == "recycler":
            db.add(RecyclerProfile(user_id=user.id, **profile))
        else:
            db.add(CollectorProfile(user_id=user.id, **profile))
        created += 1
    db.commit()
    return created


def seed_if_empty(db) -> dict:
    cats = seed_categories(db)
    users = seed_demo_users(db)
    return {"categories_seeded": cats, "demo_users_seeded": users}


def main() -> None:
    from backend.database import SessionLocal, init_db

    init_db()
    db = SessionLocal()
    try:
        result = seed_if_empty(db)
        print("Seed complete:", result)
    finally:
        db.close()


if __name__ == "__main__":
    main()
