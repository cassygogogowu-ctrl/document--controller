from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class DocumentBase(BaseModel):
    file_name: str
    product_id: Optional[str] = None

class DocumentUpdate(BaseModel):
    file_name: str
    product_id: Optional[str] = None

class DocumentOut(DocumentBase):
    id: int
    original_filename: str
    file_size: int
    file_url: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
