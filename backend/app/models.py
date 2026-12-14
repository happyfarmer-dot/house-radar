from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ListingFilterParams(BaseModel):
    tab: str = "market"  # market | foreclosure
    market_subtype: Optional[str] = None  # all | secondhand | new_built
    keyword: Optional[str] = None
    city: Optional[str] = None
    districts: Optional[List[str]] = None
    mrt_line: Optional[str] = None
    mrt_station: Optional[str] = None
    near_mrt_only: Optional[bool] = False
    property_types: Optional[List[str]] = None
    min_price_wan: Optional[float] = None
    max_price_wan: Optional[float] = None
    min_unit_price_wan: Optional[float] = None
    max_unit_price_wan: Optional[float] = None
    rooms: Optional[List[int]] = None  # 1,2,3,4,5 (5 means 5+)
    bathrooms: Optional[List[int]] = None  # 1,2,3,4 (4 means 3+)
    min_area_ping: Optional[float] = None
    max_area_ping: Optional[float] = None
    min_floor: Optional[int] = None
    max_floor: Optional[int] = None
    floor_presets: Optional[List[str]] = None  # 1F, 2-6F, 6-12F, 12F+, basement, whole
    age_ranges: Optional[List[str]] = None  # 0-5, 5-10, 10-20, 20-30, 30-40, 40+
    listed_within_days: Optional[int] = None  # 1, 3, 7, 15
    decorations: Optional[List[str]] = None
    source_roles: Optional[List[str]] = None
    has_parking: Optional[bool] = None
    has_balcony: Optional[bool] = None
    parking_types: Optional[List[str]] = None
    # Below-market investor filters
    bargain_mode: str = "wan"  # wan | pct
    min_below_market_wan: Optional[float] = None
    max_below_market_wan: Optional[float] = None
    min_below_market_pct: Optional[float] = None
    min_investment_score: Optional[int] = None
    exclude_special_risks: Optional[bool] = False
    price_drop_only: Optional[bool] = False
    confidence_levels: Optional[List[str]] = None  # high, medium, low
    # Foreclosure-specific filters
    auction_rounds: Optional[List[int]] = None  # 1, 2, 3, 4
    handover_statuses: Optional[List[str]] = None  # 點交, 不點交, 部分點交
    exclude_fractional: Optional[bool] = False
    court_name: Optional[str] = None
    auction_date_from: Optional[str] = None
    auction_date_to: Optional[str] = None
    # Sort & Pagination
    sort_by: str = "below_market_desc"
    page: int = 1
    page_size: int = 24


class WatchRuleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    tab: str = "market"
    filters: Dict[str, Any]
    is_enabled: bool = True
    sound_enabled: bool = True
    browser_notify: bool = True


class WatchRuleUpdate(BaseModel):
    name: Optional[str] = None
    filters: Optional[Dict[str, Any]] = None
    is_enabled: Optional[bool] = None
    sound_enabled: Optional[bool] = None
    browser_notify: Optional[bool] = None


class FavoriteToggleRequest(BaseModel):
    note: Optional[str] = ""


class WebhookListingItem(BaseModel):
    external_id: Optional[str] = None
    market_type: str = "secondhand"  # secondhand | new_built | foreclosure
    title: str
    city: str
    district: str
    community_name: str = ""
    address: str = ""
    mrt_line: str = ""
    mrt_station: str = ""
    mrt_distance_m: int = 9999
    lat: float = 0.0
    lng: float = 0.0
    property_type: str = "電梯大樓"
    total_price_wan: float
    original_price_wan: Optional[float] = None
    total_area_ping: float
    parking_area_ping: float = 0.0
    parking_price_wan: float = 0.0
    rooms: int = 3
    living_rooms: int = 2
    bathrooms: int = 2
    floor: int = 5
    total_floors: int = 12
    floor_label: Optional[str] = None
    age_years: float = 10.0
    decoration: str = "簡易裝潢"
    source_role: str = "仲介"
    has_parking: bool = False
    parking_type: str = "無"
    has_balcony: bool = True
    risk_flags: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    description: str = ""
    image_url: str = ""
    source_url: str = ""
    source_name: str = "外部Webhook匯入"
    # Foreclosure fields
    auction_round: int = 0
    handover_status: str = ""
    is_fractional: bool = False
    court_name: str = ""
    case_number: str = ""
    deposit_wan: float = 0.0
    auction_date: str = ""


class WebhookIngestRequest(BaseModel):
    listings: List[WebhookListingItem]


class SimulateEventRequest(BaseModel):
    event_type: str = "new_bargain"  # new_bargain | price_drop | next_round | new_foreclosure
    city: Optional[str] = None
    target_below_wan: Optional[float] = None
    listing_id: Optional[int] = None
