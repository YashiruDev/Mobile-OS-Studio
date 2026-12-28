from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    def as_dict(self) -> dict:
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Operation(Base):
    __tablename__ = "operations"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[str]
    kind: Mapped[str]
    status: Mapped[str]
    detail: Mapped[str] = mapped_column(default="")
    risk: Mapped[str] = mapped_column(default="read-only")


class DeviceProfile(Base):
    __tablename__ = "device_profiles"
    model: Mapped[str] = mapped_column(String, primary_key=True)
    manufacturer: Mapped[str]
    name: Mapped[str]


class DeviceSeen(Base):
    __tablename__ = "device_history"
    device_key: Mapped[str] = mapped_column(primary_key=True)
    serial_hint: Mapped[str | None]
    manufacturer: Mapped[str | None]
    model: Mapped[str | None]
    connection: Mapped[str]
    first_seen: Mapped[str]
    last_seen: Mapped[str]


class DiagnosticResult(Base):
    __tablename__ = "diagnostic_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[str]
    report: Mapped[str]


class Firmware(Base):
    __tablename__ = "firmware"
    id: Mapped[int] = mapped_column(primary_key=True)
    manufacturer: Mapped[str]
    model: Mapped[str]
    region: Mapped[str]
    build: Mapped[str]
    android_version: Mapped[str]
    package_type: Mapped[str]
    source_url: Mapped[str]
    file_name: Mapped[str]
    size_bytes: Mapped[int | None]
    sha256: Mapped[str | None]
    trust: Mapped[str] = mapped_column(default="user-supplied")
    verification: Mapped[str] = mapped_column(default="not verified")
    local_path: Mapped[str | None]
    added_at: Mapped[str]


class Download(Base):
    __tablename__ = "downloads"
    id: Mapped[int] = mapped_column(primary_key=True)
    firmware_id: Mapped[int] = mapped_column(ForeignKey("firmware.id", ondelete="CASCADE"))
    state: Mapped[str]
    bytes_done: Mapped[int] = mapped_column(default=0)
    total_bytes: Mapped[int | None]
    path: Mapped[str]
    etag: Mapped[str | None]
    error: Mapped[str] = mapped_column(default="")
    created_at: Mapped[str]
    updated_at: Mapped[str]


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[str]
