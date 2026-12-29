import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.taxonomy import MediaFormat


class ContentStatus(str, enum.Enum):
    YES = "yes"
    NO = "no"
    NA = "na"


class RelationshipKind(str, enum.Enum):
    DUPLICATE = "duplicate"
    VARIANT = "variant"
    BUNDLE = "bundle"


class TrackerStatus(str, enum.Enum):
    YES = "yes"
    NO = "no"
    NA = "na"


def enum_values(enum_type):
    return [member.value for member in enum_type]


entry_media_formats = Table(
    "entry_media_formats",
    Base.metadata,
    Column(
        "collection_entry_id",
        Uuid(as_uuid=True),
        ForeignKey("collection_entries.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "media_format_id",
        Uuid(as_uuid=True),
        ForeignKey("media_formats.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
)


class CollectionEntry(Base):
    __tablename__ = "collection_entries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entry_number: Mapped[int] = mapped_column(BigInteger, nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(Text)
    friendly_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    item_type_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("item_types.id", ondelete="RESTRICT")
    )
    system_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("systems.id", ondelete="RESTRICT"), nullable=True
    )
    region_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("regions.id", ondelete="RESTRICT"), nullable=True
    )
    # The catalogue table is mapped in a later module; the database FK remains authoritative.
    catalogue_release_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    related_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("collection_entries.id", ondelete="RESTRICT"), nullable=True
    )
    relationship_kind: Mapped[Optional[RelationshipKind]] = mapped_column(
        Enum(
            RelationshipKind,
            name="relationship_kind",
            values_callable=enum_values,
        ),
        nullable=True,
    )
    product_code: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    barcode: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    release_year: Mapped[Optional[int]] = mapped_column(SmallInteger, nullable=True)
    publisher: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    developer: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    genre: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    condition: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    condition_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    purchase_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    purchase_currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    purchase_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    vendor: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    vendor_comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_audited_at: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    pricecharting_status: Mapped[TrackerStatus] = mapped_column(
        Enum(TrackerStatus, name="tracker_status", values_callable=enum_values),
        default=TrackerStatus.NA,
        server_default="na",
    )
    pricecharting_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    item_type = relationship("ItemType")
    system = relationship("System")
    region = relationship("Region")
    contents: Mapped[list["EntryContent"]] = relationship(
        back_populates="entry",
        order_by="EntryContent.sort_order",
        passive_deletes=True,
    )
    media_formats: Mapped[list[MediaFormat]] = relationship(secondary=entry_media_formats)
    related_entry: Mapped[Optional["CollectionEntry"]] = relationship(
        remote_side="CollectionEntry.id",
        foreign_keys=[related_entry_id],
        back_populates="related_entries",
    )
    related_entries: Mapped[list["CollectionEntry"]] = relationship(
        foreign_keys=[related_entry_id],
        back_populates="related_entry",
    )
    audits: Mapped[list["AuditEvent"]] = relationship(
        back_populates="entry",
        order_by="AuditEvent.audited_at.desc()",
        cascade="all, delete-orphan",
    )


class EntryContent(Base):
    __tablename__ = "entry_contents"
    __table_args__ = (
        UniqueConstraint(
            "collection_entry_id",
            "component_key",
            name="entry_contents_component_unique",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    collection_entry_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("collection_entries.id", ondelete="CASCADE")
    )
    component_key: Mapped[str] = mapped_column(String(40))
    status: Mapped[ContentStatus] = mapped_column(
        Enum(ContentStatus, name="content_status", values_callable=enum_values),
        default=ContentStatus.NA,
        server_default="na",
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    entry: Mapped[CollectionEntry] = relationship(back_populates="contents")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    collection_entry_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("collection_entries.id", ondelete="CASCADE")
    )
    audited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    entry: Mapped[CollectionEntry] = relationship(back_populates="audits")
