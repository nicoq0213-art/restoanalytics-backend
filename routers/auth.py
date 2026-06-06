from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from database import get_db
import models
import auth as auth_utils
from pydantic import BaseModel

router = APIRouter(prefix="/auth", tags=["auth"])


class Token(BaseModel):
    access_token: str
    token_type: str
    rol: str
    username: str


@router.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(models.Usuario).filter(models.Usuario.username == form_data.username).first()
    if not user or not auth_utils.verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = auth_utils.create_access_token(data={"sub": user.username, "rol": user.rol})
    return {"access_token": token, "token_type": "bearer", "rol": user.rol, "username": user.username}


@router.get("/me")
def me(current_user: models.Usuario = Depends(auth_utils.get_current_user)):
    return {"id": current_user.id, "username": current_user.username, "rol": current_user.rol}
