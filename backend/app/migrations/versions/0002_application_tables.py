"""Profiles, device history, diagnostics, firmware, downloads and settings."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def _text(name: str, **kwargs) -> sa.Column:
    kwargs.setdefault("nullable", False)
    return sa.Column(name, sa.Text, **kwargs)


def upgrade() -> None:
    # Rebuild: the original table only allowed 'success' and 'failure'.
    op.rename_table("operations", "operations_old")
    op.create_table(
        "operations",
        sa.Column("id", sa.Integer, primary_key=True),
        _text("created_at"),
        _text("kind"),
        _text("status"),
        _text("detail", server_default=""),
        _text("risk", server_default="read-only"),
        sa.CheckConstraint("status IN ('success', 'failure', 'blocked')"),
    )
    op.execute(
        "INSERT INTO operations (id, created_at, kind, status, detail) "
        "SELECT id, created_at, kind, status, detail FROM operations_old"
    )
    op.drop_table("operations_old")

    profiles = op.create_table(
        "device_profiles", _text("model", primary_key=True), _text("manufacturer"), _text("name")
    )
    op.bulk_insert(profiles, [{"model": "CPH2591", "manufacturer": "OPPO", "name": "OPPO A18"}])
    op.create_table(
        "device_history",
        _text("device_key", primary_key=True),
        _text("serial_hint", nullable=True),
        _text("manufacturer", nullable=True),
        _text("model", nullable=True),
        _text("connection"),
        _text("first_seen"),
        _text("last_seen"),
    )
    op.create_table(
        "diagnostic_results", sa.Column("id", sa.Integer, primary_key=True), _text("created_at"), _text("report")
    )
    op.create_table(
        "firmware",
        sa.Column("id", sa.Integer, primary_key=True),
        *[_text(n) for n in ("manufacturer", "model", "region", "build", "android_version", "package_type",
                             "source_url", "file_name")],
        sa.Column("size_bytes", sa.BigInteger),
        _text("sha256", nullable=True),
        _text("trust"),
        _text("verification"),
        _text("local_path", nullable=True),
        _text("added_at"),
    )
    op.create_table(
        "downloads",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("firmware_id", sa.Integer, sa.ForeignKey("firmware.id", ondelete="CASCADE"), nullable=False),
        _text("state"),
        sa.Column("bytes_done", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("total_bytes", sa.BigInteger),
        _text("path"),
        _text("etag", nullable=True),
        _text("error", server_default=""),
        _text("created_at"),
        _text("updated_at"),
    )
    op.create_table("settings", _text("key", primary_key=True), _text("value"))
