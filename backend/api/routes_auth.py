"""Authentication routes: register, login, me."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.api.deps import get_current_user
from backend.config import settings
from backend.database import get_db
from backend.models import CollectorProfile, RecyclerProfile, User
from backend.schemas import LanguageIn, LoginIn, RegisterIn, UserOut
from backend.security import create_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def user_out(db: Session, user: User) -> dict:
    data = {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "display_name": user.display_name,
        "language": user.language,
        "is_demo": user.is_demo,
        "collector_profile": None,
        "recycler_profile": None,
    }
    profile = None
    if user.role in ("collector", "shop_owner"):
        profile = db.query(CollectorProfile).filter(CollectorProfile.user_id == user.id).first()
        if profile:
            data["collector_profile"] = {
                "centre_name": profile.centre_name,
                "location_label": profile.location_label,
            }
    elif user.role == "recycler":
        profile = db.query(RecyclerProfile).filter(RecyclerProfile.user_id == user.id).first()
        if profile:
            data["recycler_profile"] = {
                "company_name": profile.company_name,
                "verification_status": profile.verification_status,
                "categories_handled": profile.categories_handled or [],
            }
    return data


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    if not settings.allow_registration:
        raise HTTPException(status_code=403, detail="Registration is disabled on this server")
    if payload.role not in ("collector", "recycler"):
        raise HTTPException(
            status_code=403,
            detail="Only collector and recycler accounts can self-register; shop owner and admin accounts are provisioned by an administrator",
        )
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=409, detail="Username already exists")

    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=payload.role,
        display_name=payload.display_name,
        phone=payload.phone,
        language=payload.language or settings.default_language,
        is_demo=False,
    )
    db.add(user)
    db.flush()

    if payload.role == "collector":
        db.add(CollectorProfile(user_id=user.id, default_language=user.language))
    else:
        db.add(
            RecyclerProfile(
                user_id=user.id,
                company_name=payload.company_name or payload.display_name,
                categories_handled=[],
                verification_status="pending",
                verification_notes="Self-registered; awaiting administrator verification.",
            )
        )
    db.commit()
    db.refresh(user)
    return user_out(db, user)


@router.post("/login")
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    user.last_login_at = utcnow()
    db.commit()
    token = create_token(user.id, settings.secret_key, settings.token_exp_hours)
    return {"access_token": token, "token_type": "bearer", "user": user_out(db, user)}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return user_out(db, user)


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: LanguageIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.language = payload.language
    profile = None
    if user.role in ("collector", "shop_owner"):
        profile = db.query(CollectorProfile).filter(CollectorProfile.user_id == user.id).first()
    if profile:
        profile.default_language = payload.language
    db.commit()
    db.refresh(user)
    return user_out(db, user)
