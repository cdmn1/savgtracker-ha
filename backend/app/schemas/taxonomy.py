import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class TaxonomyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class RegionRead(TaxonomyRead):
    pass


class RegionCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=100)
    sort_order: int = 0


class RegionUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=1, max_length=32)
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


class SystemCreate(BaseModel):
    parent_id: Optional[uuid.UUID] = None
    region_id: Optional[uuid.UUID] = None
    code: Optional[str] = Field(default=None, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    description: Optional[str] = None
    sort_order: int = 0


class SystemUpdate(BaseModel):
    parent_id: Optional[uuid.UUID] = None
    region_id: Optional[uuid.UUID] = None
    code: Optional[str] = Field(default=None, max_length=80)
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = None
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


class SystemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    parent_id: Optional[uuid.UUID]
    region_id: Optional[uuid.UUID]
    code: Optional[str]
    name: str
    description: Optional[str]
    sort_order: int
    is_active: bool


class MediaFormatCreate(BaseModel):
    code: str = Field(min_length=1, max_length=60)
    name: str = Field(min_length=1, max_length=100)
    sort_order: int = 0


class MediaFormatUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=1, max_length=60)
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


class ItemTypeCreate(BaseModel):
    parent_id: Optional[uuid.UUID] = None
    code: str = Field(min_length=1, max_length=60)
    name: str = Field(min_length=1, max_length=100)
    sort_order: int = 0


class ItemTypeUpdate(BaseModel):
    parent_id: Optional[uuid.UUID] = None
    code: Optional[str] = Field(default=None, min_length=1, max_length=60)
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


class ItemTypeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    parent_id: Optional[uuid.UUID]
    code: str
    name: str
    sort_order: int
    is_active: bool
