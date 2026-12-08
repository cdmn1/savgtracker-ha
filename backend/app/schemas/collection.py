import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.collection import ContentStatus, RelationshipKind, TrackerStatus


CONDITION_PATTERN = r"^(Sealed|Mint|Very good|Good|Reasonable|Poor|Terrible)$"


class ContentComponent(str, Enum):
    BOX = "box"
    MANUAL = "manual"
    MANUAL_PT = "manual_pt"
    OBI = "obi"
    MEDIA = "media"
    SLEEVE = "sleeve"
    REGISTRATION_CARD = "registration_card"
    FLYER_CATALOG = "flyer_catalog"


class EntryContentUpdate(BaseModel):
    component_key: ContentComponent
    status: ContentStatus
    description: Optional[str] = None


class EntryContentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    component_key: str
    status: ContentStatus
    description: Optional[str]
    sort_order: int


class MediaFormatSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str


class CollectionEntryCreate(BaseModel):
    entry_number: Optional[int] = Field(default=None, ge=1)
    condition: Optional[str] = Field(default=None, pattern=CONDITION_PATTERN)
    display_name: str = Field(min_length=1)
    friendly_name: Optional[str] = None
    item_type_id: uuid.UUID
    system_id: Optional[uuid.UUID] = None
    region_id: Optional[uuid.UUID] = None
    catalogue_release_id: Optional[uuid.UUID] = None
    related_entry_id: Optional[uuid.UUID] = None
    relationship_kind: Optional[RelationshipKind] = None
    product_code: Optional[str] = Field(default=None, max_length=120)
    barcode: Optional[str] = Field(default=None, max_length=80)
    release_year: Optional[int] = Field(default=None, ge=1950, le=2200)
    publisher: Optional[str] = None
    developer: Optional[str] = None
    genre: Optional[str] = None
    description: Optional[str] = None
    condition_notes: Optional[str] = None
    purchase_price: Optional[Decimal] = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    purchase_currency: Optional[str] = Field(default=None, pattern=r"^[A-Z]{3}$")
    purchase_date: Optional[date] = None
    vendor: Optional[str] = None
    vendor_comments: Optional[str] = None
    comments: Optional[str] = None
    last_audited_at: Optional[date] = None
    pricecharting_status: TrackerStatus = TrackerStatus.NA
    pricecharting_url: Optional[str] = None
    media_format_ids: list[uuid.UUID] = Field(default_factory=list)


class CollectionEntryUpdate(BaseModel):
    entry_number: Optional[int] = Field(default=None, ge=1)
    condition: Optional[str] = Field(default=None, pattern=r"^(Sealed|Mint|Very good|Good|Reasonable|Poor|Terrible)$")
    display_name: Optional[str] = Field(default=None, min_length=1)
    friendly_name: Optional[str] = None
    item_type_id: Optional[uuid.UUID] = None
    system_id: Optional[uuid.UUID] = None
    region_id: Optional[uuid.UUID] = None
    catalogue_release_id: Optional[uuid.UUID] = None
    related_entry_id: Optional[uuid.UUID] = None
    relationship_kind: Optional[RelationshipKind] = None
    product_code: Optional[str] = Field(default=None, max_length=120)
    barcode: Optional[str] = Field(default=None, max_length=80)
    release_year: Optional[int] = Field(default=None, ge=1950, le=2200)
    publisher: Optional[str] = None
    developer: Optional[str] = None
    genre: Optional[str] = None
    description: Optional[str] = None
    condition_notes: Optional[str] = None
    purchase_price: Optional[Decimal] = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    purchase_currency: Optional[str] = Field(default=None, pattern=r"^[A-Z]{3}$")
    purchase_date: Optional[date] = None
    vendor: Optional[str] = None
    vendor_comments: Optional[str] = None
    comments: Optional[str] = None
    last_audited_at: Optional[date] = None
    pricecharting_status: Optional[TrackerStatus] = None
    pricecharting_url: Optional[str] = None
    media_format_ids: Optional[list[uuid.UUID]] = None


class CollectionEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    entry_number: int
    condition: Optional[str]
    display_name: str
    friendly_name: Optional[str]
    item_type_id: uuid.UUID
    system_id: Optional[uuid.UUID]
    region_id: Optional[uuid.UUID]
    catalogue_release_id: Optional[uuid.UUID]
    related_entry_id: Optional[uuid.UUID]
    relationship_kind: Optional[RelationshipKind]
    product_code: Optional[str]
    barcode: Optional[str]
    release_year: Optional[int]
    publisher: Optional[str]
    developer: Optional[str]
    genre: Optional[str]
    description: Optional[str]
    condition_notes: Optional[str]
    purchase_price: Optional[Decimal]
    purchase_currency: Optional[str]
    purchase_date: Optional[date]
    vendor: Optional[str]
    vendor_comments: Optional[str]
    comments: Optional[str]
    last_audited_at: Optional[date]
    pricecharting_status: TrackerStatus
    pricecharting_url: Optional[str]
    created_at: datetime
    updated_at: datetime
    contents: list[EntryContentRead] = Field(default_factory=list)
    media_formats: list[MediaFormatSummary] = Field(default_factory=list)


class AuditCreate(BaseModel):
    notes: Optional[str] = None


class AuditRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    audited_at: datetime
    notes: Optional[str]
