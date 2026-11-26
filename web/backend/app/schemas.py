from datetime import datetime
from pydantic import BaseModel, Field


class GoogleAuthRequest(BaseModel):
    id_token: str


class UsuarioOut(BaseModel):
    id: int
    email_google: str
    nombre: str
    rol: str
    activo: bool

    class Config:
        from_attributes = True


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioOut


class VehiculoBase(BaseModel):
    placa: str = Field(..., min_length=4, max_length=16)
    propietario: str = Field(..., min_length=2, max_length=255)
    categoria: str = Field(..., pattern="^(moto|auto|minibus|camion|bus)$")
    ejes: int = Field(default=2, ge=2, le=10)
    saldo: float = Field(default=0.0, ge=0.0)
    activo: bool = True


class VehiculoCreate(VehiculoBase):
    pass


class VehiculoUpdate(BaseModel):
    propietario: str | None = None
    categoria: str | None = Field(default=None, pattern="^(moto|auto|minibus|camion|bus)$")
    ejes: int | None = Field(default=None, ge=2, le=10)
    saldo: float | None = Field(default=None, ge=0.0)
    activo: bool | None = None


class VehiculoOut(VehiculoBase):
    id: int
    created_at: datetime | None = None

    class Config:
        from_attributes = True


class UsuarioCreate(BaseModel):
    email_google: str
    nombre: str
    rol: str = Field(default="operador", pattern="^(admin|operador)$")
    activo: bool = True


class PlacaConsultaRequest(BaseModel):
    placa: str


class AgenteChatRequest(BaseModel):
    mensaje: str = ""
    imagen_b64: str | None = None
