"""
POST /api/v1/auth/login -- JWT issuance (§27, §28).
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import verify_password, create_access_token
from app.models.user import User
from app.models.audit import AuditLog
from app.schemas.user import LoginRequest, TokenResponse, UserOut, UserPhoneUpdate
from app.api.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        # Deliberately identical message for "no such user" and "wrong password" (§28)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")

    token = create_access_token(subject=str(user.id), role=user.role_name)
    db.add(AuditLog(user_id=user.id, action="LOGIN", object_type="user", object_id=str(user.id)))
    db.commit()

    return TokenResponse(
        access_token=token, role=user.role_name, full_name=user.full_name,
        user_id=user.id, phone_number=user.phone_number,
    )


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut.from_orm_user(current_user)


@router.patch("/me/phone", response_model=UserOut)
def update_my_phone(payload: UserPhoneUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    current_user.phone_number = payload.phone_number
    db.add(AuditLog(
        user_id=current_user.id, action="UPDATE_PHONE", object_type="user",
        object_id=str(current_user.id), details={"phone_number": payload.phone_number},
    ))
    db.commit()
    db.refresh(current_user)
    return UserOut.from_orm_user(current_user)
