from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email_google: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    nombre: Mapped[str] = mapped_column(String(255), nullable=False)
    rol: Mapped[str] = mapped_column(String(32), nullable=False, default="operador")
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Vehiculo(Base):
    __tablename__ = "vehiculos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    placa: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    propietario: Mapped[str] = mapped_column(String(255), nullable=False)
    categoria: Mapped[str] = mapped_column(String(32), nullable=False)
    ejes: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    saldo: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False, default=0.0)
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Caseta(Base):
    __tablename__ = "casetas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    ubicacion: Mapped[str] = mapped_column(String(255), nullable=False)


class Tarifa(Base):
    __tablename__ = "tarifas"
    __table_args__ = (UniqueConstraint("categoria", "ejes", name="uq_tarifa_categoria_ejes"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    categoria: Mapped[str] = mapped_column(String(32), nullable=False)
    ejes: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    monto: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)


class Paso(Base):
    __tablename__ = "pasos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    placa_leida: Mapped[str] = mapped_column(String(32), nullable=False)
    placa_normalizada: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    confianza_ocr: Mapped[float] = mapped_column(Numeric(5, 4), nullable=False, default=0.0)
    categoria_detectada: Mapped[str] = mapped_column(String(32), nullable=False)
    ejes_detectados: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    pasajeros: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    monto: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False, default=0.0)
    caseta_id: Mapped[int] = mapped_column(Integer, ForeignKey("casetas.id"), nullable=False)
    usuario_id: Mapped[int] = mapped_column(Integer, ForeignKey("usuarios.id"), nullable=False)
    imagen_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    estado: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    caseta: Mapped["Caseta"] = relationship("Caseta")
    usuario: Mapped["Usuario"] = relationship("Usuario")
    alertas: Mapped[list["Alerta"]] = relationship("Alerta", back_populates="paso", cascade="all, delete-orphan")


class Alerta(Base):
    __tablename__ = "alertas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    paso_id: Mapped[int] = mapped_column(Integer, ForeignKey("pasos.id", ondelete="CASCADE"), nullable=False)
    tipo: Mapped[str] = mapped_column(String(40), nullable=False)
    atendida: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    paso: Mapped["Paso"] = relationship("Paso", back_populates="alertas")
