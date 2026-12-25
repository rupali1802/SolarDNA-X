"""
User management -- ADMIN only (§27).
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import hash_password
from app.models.user import User, Role, RoleName
from app.models.audit import AuditLog
from app.schemas.user import UserCreate, UserOut, UserPhoneUpdate
from app.api.deps import require_admin

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=List[UserOut])
def list_users(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    users = db.query(User).order_by(User.created_at.desc()).all()
    return [UserOut.from_orm_user(u) for u in users]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    role = db.query(Role).filter(Role.name == RoleName(payload.role)).first()
    if not role:
        role = Role(name=RoleName(payload.role))
        db.add(role)
        db.flush()

    user = User(full_name=payload.full_name, email=payload.email,
                phone_number=payload.phone_number,
                hashed_password=hash_password(payload.password), role_id=role.id, is_active=True)
    db.add(user)
    db.flush()
    db.add(AuditLog(user_id=admin.id, action="CREATE_USER", object_type="user", object_id=str(user.id),
                     details={"email": user.email, "role": payload.role, "phone_number": payload.phone_number}))
    db.commit()
    db.refresh(user)
    return UserOut.from_orm_user(user)


@router.patch("/{user_id}/phone", response_model=UserOut)
def update_user_phone(user_id: int, payload: UserPhoneUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.phone_number = payload.phone_number
    db.add(AuditLog(user_id=admin.id, action="UPDATE_USER_PHONE", object_type="user", object_id=str(user_id),
                     details={"phone_number": payload.phone_number}))
    db.commit()
    db.refresh(user)
    return UserOut.from_orm_user(user)


@router.patch("/{user_id}/deactivate", response_model=UserOut)
def deactivate_user(user_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    db.add(AuditLog(user_id=admin.id, action="DEACTIVATE_USER", object_type="user", object_id=str(user_id)))
    db.commit()
    db.refresh(user)
    return UserOut.from_orm_user(user)
