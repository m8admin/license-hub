from pydantic import BaseModel, Field
from typing import Optional
from datetime import date as Date
from enum import Enum


class LicenseType(str, Enum):
    subscription = "subscription"
    perpetual = "perpetual"
    volume = "volume"


class BillingTerm(str, Enum):
    monthly = "monthly"
    annual = "annual"
    one_time = "one_time"
    other = "other"


class SeatUnit(str, Enum):
    user = "user"
    device = "device"
    site = "site"


class AssetStatus(str, Enum):
    active = "active"
    expired = "expired"
    cancelled = "cancelled"


class PriceType(str, Enum):
    purchased = "purchased"
    list = "list"
    reseller_quote = "reseller_quote"
    store_page = "store_page"


class AssignedToType(str, Enum):
    user = "user"
    desktop = "desktop"


class VendorCreate(BaseModel):
    name: str
    website: Optional[str] = None
    currency: str = "USD"
    notes: Optional[str] = None


class ProviderCreate(BaseModel):
    name: str
    website: Optional[str] = None
    region: Optional[str] = None
    notes: Optional[str] = None


class ProductCreate(BaseModel):
    vendor_id: int
    name: str
    category: Optional[str] = None
    notes: Optional[str] = None


class PlanCreate(BaseModel):
    product_id: int
    name: str
    license_type: LicenseType
    billing_term: BillingTerm
    seat_unit: SeatUnit = SeatUnit.user
    notes: Optional[str] = None


class LicenseAssetCreate(BaseModel):
    plan_id: int
    seats_total: int = Field(gt=0, default=1)
    purchase_date: Optional[Date] = None
    renewal_date: Optional[Date] = None
    auto_renew: bool = False
    purchased_price: Optional[float] = None
    currency: str = "USD"
    installment_months: int = Field(default=1, ge=1, le=24)
    provider_id: Optional[int] = None
    source_url: Optional[str] = None
    contract_ref: Optional[str] = None
    status: AssetStatus = AssetStatus.active
    notes: Optional[str] = None


class LicenseAssetUpdate(BaseModel):
    seats_total: Optional[int] = Field(default=None, gt=0)
    purchase_date: Optional[Date] = None
    renewal_date: Optional[Date] = None
    auto_renew: Optional[bool] = None
    purchased_price: Optional[float] = None
    currency: Optional[str] = None
    installment_months: Optional[int] = Field(default=None, ge=1, le=24)
    provider_id: Optional[int] = None
    source_url: Optional[str] = None
    contract_ref: Optional[str] = None
    status: Optional[AssetStatus] = None
    notes: Optional[str] = None


class PriceObservationCreate(BaseModel):
    plan_id: int
    price: float = Field(gt=0)
    currency: str = "USD"
    price_type: PriceType
    provider_id: Optional[int] = None
    source_url: Optional[str] = None
    observed_date: Date
    notes: Optional[str] = None


class AssignmentCreate(BaseModel):
    license_asset_id: int
    assigned_to_type: AssignedToType
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    desktop_name: Optional[str] = None
    department: Optional[str] = None
    assigned_date: Date
    notes: Optional[str] = None


class PinRequest(BaseModel):
    pin: str


class TokenResponse(BaseModel):
    token: str
    expires_in: int
