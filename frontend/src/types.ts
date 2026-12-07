export type TabType = 'market' | 'foreclosure';
export type ViewMode = 'search' | 'favorites';

export interface ListingFilterParams {
  tab: TabType;
  market_subtype?: 'all' | 'secondhand' | 'new_built';
  keyword?: string;
  city?: string;
  districts?: string[];
  mrt_line?: string;
  mrt_station?: string;
  near_mrt_only?: boolean;
  property_types?: string[];
  min_price_wan?: number;
  max_price_wan?: number;
  min_unit_price_wan?: number;
  max_unit_price_wan?: number;
  rooms?: number[];
  bathrooms?: number[];
  min_area_ping?: number;
  max_area_ping?: number;
  min_floor?: number;
  max_floor?: number;
  floor_presets?: string[];
  age_ranges?: string[];
  listed_within_days?: number;
  decorations?: string[];
  source_roles?: string[];
  has_parking?: boolean;
  has_balcony?: boolean;
  parking_types?: string[];
  // Below-market investor filter
  bargain_mode: 'wan' | 'pct';
  min_below_market_wan?: number;
  max_below_market_wan?: number;
  min_below_market_pct?: number;
  min_investment_score?: number;
  exclude_special_risks?: boolean;
  confidence_levels?: string[];
  // Foreclosure-specific
  auction_rounds?: number[];
  handover_statuses?: string[];
  exclude_fractional?: boolean;
  court_name?: string;
  auction_date_from?: string;
  auction_date_to?: string;
  // Sort & pagination
  sort_by: string;
  page: number;
  page_size: number;
}

export interface ValuationDetails {
  parking_note?: string;
  used_parking_price_wan?: number;
  floor_note?: string;
  decoration_note?: string;
  comp_count?: number;
  comp_ids?: number[];
  score_breakdown?: {
    discount_pts: number;
    spread_pts: number;
    confidence_pts: number;
    liquidity_pts: number;
    risk_penalty: number;
  };
  risk_flags?: string[];
}

export interface Listing {
  id: number;
  external_id: string;
  market_type: 'secondhand' | 'new_built' | 'foreclosure';
  title: string;
  city: string;
  district: string;
  community_name: string;
  address: string;
  mrt_line: string;
  mrt_station: string;
  mrt_distance_m: number;
  property_type: string;
  total_price_wan: number;
  original_price_wan: number;
  total_area_ping: number;
  parking_area_ping: number;
  parking_price_wan: number;
  house_area_ping: number;
  raw_unit_price_wan: number;
  house_unit_price_wan: number;
  rooms: number;
  living_rooms: number;
  bathrooms: number;
  floor: number;
  total_floors: number;
  floor_label: string;
  age_years: number;
  decoration: string;
  source_role: string;
  has_parking: boolean;
  parking_type: string;
  has_balcony: boolean;
  risk_flags: string[];
  tags: string[];
  description: string;
  image_url: string;
  source_url: string;
  source_name: string;
  // Foreclosure
  auction_round: number;
  handover_status: string;
  is_fractional: boolean;
  court_name: string;
  case_number: string;
  deposit_wan: number;
  auction_date: string;
  days_until_auction: number | null;
  // Valuation
  market_unit_price_wan: number;
  adjusted_market_unit_price_wan: number;
  floor_adjustment_pct: number;
  decoration_adjustment_wan: number;
  below_market_wan: number;
  below_market_pct: number;
  potential_spread_wan: number;
  investment_score: number;
  valuation_confidence: 'high' | 'medium' | 'low';
  valuation_basis: string;
  valuation_details: ValuationDetails;
  listed_at: string;
  updated_at: string;
  is_favorite: boolean;
  favorite_note?: string;
  saved_price_wan?: number;
  price_diff_since_saved?: number;
}

export interface LvrRecord {
  id: number;
  city: string;
  district: string;
  community_name: string;
  address: string;
  property_type: string;
  transaction_date: string;
  total_price_wan: number;
  total_area_ping: number;
  parking_price_wan: number;
  parking_area_ping: number;
  house_area_ping: number;
  unit_price_wan: number;
  floor: number;
  total_floors: number;
  age_years: number;
  rooms: number;
  bathrooms: number;
  has_parking: number;
  note: string;
  is_special_trade: number;
}

export interface PriceHistoryItem {
  id: number;
  listing_id: number;
  price_wan: number;
  unit_price_wan: number;
  auction_round: number;
  event_label: string;
  recorded_at: string;
}

export interface ListingDetailResponse {
  listing: Listing;
  comps: LvrRecord[];
  excluded_special_trades: LvrRecord[];
  price_history: PriceHistoryItem[];
}

export interface SearchResponse {
  total: number;
  page: number;
  page_size: number;
  summary: {
    bargain_5w_count: number;
    bargain_10w_count: number;
    max_below_wan: number;
    max_spread_wan: number;
  };
  items: Listing[];
}

export interface WatchRule {
  id: number;
  name: string;
  tab: TabType;
  filters: Partial<ListingFilterParams>;
  is_enabled: boolean;
  sound_enabled: boolean;
  browser_notify: boolean;
  last_triggered_at: string;
  trigger_count: number;
  created_at: string;
}

export interface PushNotification {
  id: number;
  rule_id: number;
  rule_name: string;
  listing_id: number;
  event_type: 'new_bargain' | 'price_drop' | 'next_round';
  title: string;
  message: string;
  price_wan: number;
  prev_price_wan: number;
  below_market_wan: number;
  below_market_pct: number;
  potential_spread_wan: number;
  investment_score: number;
  sound_enabled?: boolean;
  browser_notify?: boolean;
  is_read: boolean;
  created_at: string;
}

export interface SystemStats {
  market_count: number;
  foreclosure_count: number;
  lvr_count: number;
  favorites_count: number;
  active_rules_count: number;
  unread_notifications_count: number;
}

export interface AiAnalysisReport {
  powered_by: string;
  verdict: string;
  suggested_bid_range_wan: [number, number];
  summary: string;
  risk_checklist: string[];
  negotiation_script: string;
}
