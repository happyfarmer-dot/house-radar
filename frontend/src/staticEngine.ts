import seedData from './data/staticSeed.json';
import type {
  AiAnalysisReport,
  Listing,
  ListingDetailResponse,
  ListingFilterParams,
  LvrRecord,
  PriceHistoryItem,
  PushNotification,
  SearchResponse,
  SystemStats,
  TabType,
  WatchRule,
} from './types';

interface StaticState {
  listings: Listing[];
  lvr_records: LvrRecord[];
  price_history: PriceHistoryItem[];
  watch_rules: WatchRule[];
  notifications: PushNotification[];
  favorites: Record<number, { note: string; saved_price_wan: number; created_at: string }>;
}

const STORAGE_KEY = 'house_radar_multi_platform_v4';

type NotifListener = (n: PushNotification) => void;
const listeners = new Set<NotifListener>();

function loadState(): StaticState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as StaticState;
      if (parsed && Array.isArray(parsed.listings) && parsed.listings.length > 0) {
        return parsed;
      }
    }
  } catch {
    // ignore storage errors
  }
  return {
    listings: JSON.parse(JSON.stringify(seedData.listings)) as Listing[],
    lvr_records: JSON.parse(JSON.stringify(seedData.lvr_records)) as LvrRecord[],
    price_history: JSON.parse(JSON.stringify(seedData.price_history)) as PriceHistoryItem[],
    watch_rules: JSON.parse(JSON.stringify(seedData.watch_rules)) as WatchRule[],
    notifications: JSON.parse(JSON.stringify(seedData.notifications)) as PushNotification[],
    favorites: {},
  };
}

let state: StaticState = loadState();

function persist(): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // ignore quota errors
  }
}

function emitNotification(n: PushNotification): void {
  listeners.forEach((fn) => fn(n));
}

function matchesFilters(item: Listing, p: ListingFilterParams): boolean {
  if (p.tab === 'foreclosure') {
    if (item.market_type !== 'foreclosure') return false;
  } else {
    if (item.market_type === 'foreclosure') return false;
    if (p.market_subtype === 'secondhand' && item.market_type !== 'secondhand') return false;
    if (p.market_subtype === 'new_built' && item.market_type !== 'new_built') return false;
  }

  if (p.keyword && p.keyword.trim()) {
    const kw = p.keyword.trim().toLowerCase();
    const hay = `${item.title} ${item.community_name} ${item.address} ${item.district} ${item.case_number}`.toLowerCase();
    if (!hay.includes(kw)) return false;
  }

  if (p.city && p.city !== '不限' && item.city !== p.city) return false;
  if (p.districts && p.districts.length > 0) {
    const valid = p.districts.filter((d) => d && d !== '不限');
    if (valid.length > 0 && !valid.includes(item.district)) return false;
  }

  if (p.mrt_line && item.mrt_line !== p.mrt_line) return false;
  if (p.mrt_station && item.mrt_station !== p.mrt_station) return false;
  if (p.near_mrt_only && (item.mrt_distance_m ?? 9999) > 800) return false;

  if (p.property_types && p.property_types.length > 0 && !p.property_types.includes(item.property_type)) return false;

  if (p.min_price_wan !== undefined && item.total_price_wan < p.min_price_wan) return false;
  if (p.max_price_wan !== undefined && item.total_price_wan > p.max_price_wan) return false;
  if (p.min_unit_price_wan !== undefined && item.house_unit_price_wan < p.min_unit_price_wan) return false;
  if (p.max_unit_price_wan !== undefined && item.house_unit_price_wan > p.max_unit_price_wan) return false;

  if (p.rooms && p.rooms.length > 0) {
    const ok = p.rooms.some((r) => (r >= 5 ? item.rooms >= 5 : item.rooms === r));
    if (!ok) return false;
  }
  if (p.bathrooms && p.bathrooms.length > 0) {
    const ok = p.bathrooms.some((b) => (b >= 4 ? item.bathrooms >= 4 : item.bathrooms === b));
    if (!ok) return false;
  }

  if (p.min_area_ping !== undefined && item.total_area_ping < p.min_area_ping) return false;
  if (p.max_area_ping !== undefined && item.total_area_ping > p.max_area_ping) return false;

  if (p.min_floor !== undefined && item.floor < p.min_floor) return false;
  if (p.max_floor !== undefined && item.floor > p.max_floor) return false;

  if (p.floor_presets && p.floor_presets.length > 0) {
    const ok = p.floor_presets.some((fp) => {
      if (fp === '1F') return item.floor === 1;
      if (fp === '2-6F') return item.floor >= 2 && item.floor <= 6;
      if (fp === '6-12F') return item.floor >= 6 && item.floor <= 12;
      if (fp === '12F+') return item.floor >= 12;
      if (fp === 'basement') return item.floor < 0;
      if (fp === 'whole') return item.floor === 0;
      return false;
    });
    if (!ok) return false;
  }

  if (p.age_ranges && p.age_ranges.length > 0) {
    const ok = p.age_ranges.some((ar) => {
      if (ar === '0-5') return item.age_years <= 5;
      if (ar === '5-10') return item.age_years > 5 && item.age_years <= 10;
      if (ar === '10-20') return item.age_years > 10 && item.age_years <= 20;
      if (ar === '20-30') return item.age_years > 20 && item.age_years <= 30;
      if (ar === '30-40') return item.age_years > 30 && item.age_years <= 40;
      if (ar === '40+') return item.age_years > 40;
      return false;
    });
    if (!ok) return false;
  }

  if (p.listed_within_days) {
    const cutoff = Date.now() - p.listed_within_days * 86400_000;
    if (new Date(item.listed_at).getTime() < cutoff) return false;
  }

  if (p.decorations && p.decorations.length > 0 && !p.decorations.includes(item.decoration)) return false;
  if (p.source_roles && p.source_roles.length > 0 && !p.source_roles.includes(item.source_role)) return false;
  if (p.has_parking && !item.has_parking) return false;
  if (p.has_balcony && !item.has_balcony) return false;
  if (p.parking_types && p.parking_types.length > 0 && !p.parking_types.includes(item.parking_type)) return false;

  if (p.bargain_mode === 'pct') {
    if (p.min_below_market_pct && item.below_market_pct < p.min_below_market_pct) return false;
  } else {
    if (p.min_below_market_wan && item.below_market_wan < p.min_below_market_wan) return false;
    if (p.max_below_market_wan && item.below_market_wan > p.max_below_market_wan) return false;
  }

  if (p.min_investment_score && item.investment_score < p.min_investment_score) return false;
  if (p.exclude_special_risks && item.risk_flags.length > 0) return false;
  if (p.confidence_levels && p.confidence_levels.length > 0 && !p.confidence_levels.includes(item.valuation_confidence)) return false;

  if (p.tab === 'foreclosure') {
    if (p.auction_rounds && p.auction_rounds.length > 0 && !p.auction_rounds.includes(item.auction_round)) return false;
    if (p.handover_statuses && p.handover_statuses.length > 0 && !p.handover_statuses.includes(item.handover_status)) return false;
    if (p.exclude_fractional && item.is_fractional) return false;
    if (p.court_name && item.court_name !== p.court_name) return false;
    if (p.auction_date_from && item.auction_date < p.auction_date_from) return false;
    if (p.auction_date_to && item.auction_date > p.auction_date_to) return false;
  }

  return true;
}

function hydrateFavorite(item: Listing): Listing {
  const fav = state.favorites[item.id];
  return {
    ...item,
    is_favorite: !!fav,
    favorite_note: fav?.note,
    saved_price_wan: fav?.saved_price_wan,
    price_diff_since_saved: fav ? Math.round((item.total_price_wan - fav.saved_price_wan) * 10) / 10 : undefined,
  };
}

export const staticEngine = {
  subscribeNotifications(fn: NotifListener): () => void {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },

  async searchListings(params: ListingFilterParams): Promise<SearchResponse> {
    const filtered = state.listings.filter((item) => matchesFilters(item, params));
    filtered.sort((a, b) => {
      switch (params.sort_by) {
        case 'below_pct_desc':
          return b.below_market_pct - a.below_market_pct;
        case 'spread_desc':
          return b.potential_spread_wan - a.potential_spread_wan;
        case 'score_desc':
          return b.investment_score - a.investment_score;
        case 'price_asc':
          return a.total_price_wan - b.total_price_wan;
        case 'price_desc':
          return b.total_price_wan - a.total_price_wan;
        case 'unit_price_asc':
          return a.house_unit_price_wan - b.house_unit_price_wan;
        case 'newest':
          return b.listed_at.localeCompare(a.listed_at);
        case 'auction_date_asc':
          return (a.auction_date || '9999-12-31').localeCompare(b.auction_date || '9999-12-31');
        default:
          return b.below_market_wan - a.below_market_wan || b.investment_score - a.investment_score;
      }
    });

    const start = Math.max(0, (params.page - 1) * params.page_size);
    const pageItems = filtered.slice(start, start + params.page_size).map(hydrateFavorite);

    return {
      total: filtered.length,
      page: params.page,
      page_size: params.page_size,
      summary: {
        bargain_5w_count: filtered.filter((x) => x.below_market_wan >= 5).length,
        bargain_10w_count: filtered.filter((x) => x.below_market_wan >= 10).length,
        max_below_wan: Math.round(Math.max(0, ...filtered.map((x) => x.below_market_wan)) * 10) / 10,
        max_spread_wan: Math.round(Math.max(0, ...filtered.map((x) => x.potential_spread_wan)) * 10) / 10,
      },
      items: pageItems,
    };
  },

  async getListingDetail(id: number): Promise<ListingDetailResponse> {
    const found = state.listings.find((l) => l.id === id);
    if (!found) throw new Error('找不到該物件');
    const compIds = new Set(found.valuation_details?.comp_ids || []);
    const comps = state.lvr_records.filter((r) => compIds.has(r.id));
    const excluded = state.lvr_records.filter(
      (r) => r.is_special_trade === 1 && r.city === found.city && r.district === found.district && r.community_name === found.community_name
    );
    const history = state.price_history.filter((h) => h.listing_id === id);
    return {
      listing: hydrateFavorite(found),
      comps,
      excluded_special_trades: excluded,
      price_history: history,
    };
  },

  async analyzeListing(id: number): Promise<AiAnalysisReport> {
    const found = state.listings.find((l) => l.id === id);
    if (!found) throw new Error('找不到該物件');
    const lowBid = Math.max(100, Math.round(found.total_price_wan * (found.below_market_pct < 10 ? 0.88 : 0.92)));
    const highBid = Math.max(lowBid + 20, Math.round(found.total_price_wan * (found.below_market_pct < 10 ? 0.94 : 0.97)));
    const verdict =
      found.investment_score >= 85 && found.risk_flags.length === 0
        ? '強烈建議優先預約看屋'
        : found.investment_score >= 70 && found.risk_flags.length === 0
        ? '具議價空間，值得列入追蹤'
        : found.risk_flags.length > 0
        ? '價格誘人但含特殊風險，需審慎評估'
        : '接近市場行情，建議以實登價向下議價';

    const checklist = [
      `核對謄本與車位權狀：確認實際純屋坪數（拆算約 ${found.house_area_ping} 坪）與公設比。`,
      '現場檢查天花板、窗框、衛浴滲漏水痕跡，並點上方「Google 街景」確認巷弄與周遭嫌惡設施。',
    ];
    if (found.age_years >= 25) {
      checklist.push(`屋齡 ${found.age_years} 年：務必預留水電管線重拉（約 60～120 萬）與結構耐震評估。`);
    }
    if (found.market_type === 'foreclosure') {
      checklist.push('法拍屋必查：調閱法院完整查封筆錄、確認點交條件與積欠管理費／水電費。');
    }
    if (found.risk_flags.length > 0) {
      checklist.push(`特別風險標記（${found.risk_flags.join('、')}）：請先確認銀行貸款成數是否受限。`);
    }

    return {
      powered_by: '投資客 AI 估值引擎（離線即時版）',
      verdict,
      suggested_bid_range_wan: [lowBid, highBid],
      summary: `本戶純屋單價 ${found.house_unit_price_wan} 萬/坪，較修正實登行情低 ${found.below_market_wan} 萬/坪（-${found.below_market_pct}%），預估潛在價差約 ${Math.round(found.potential_spread_wan)} 萬。`,
      risk_checklist: checklist,
      negotiation_script: `「我有查過${found.city}${found.district}同型態近一年實價登錄中位數約 ${found.adjusted_market_unit_price_wan} 萬/坪，考量屋齡 ${found.age_years} 年與未來整理成本，若屋主願意在 ${lowBid}～${highBid} 萬區間談，我可以盡快安排下斡旋。」`,
    };
  },

  async getStats(): Promise<SystemStats> {
    return {
      market_count: state.listings.filter((l) => l.market_type !== 'foreclosure').length,
      foreclosure_count: state.listings.filter((l) => l.market_type === 'foreclosure').length,
      lvr_count: state.lvr_records.length,
      favorites_count: Object.keys(state.favorites).length,
      active_rules_count: state.watch_rules.filter((r) => r.is_enabled).length,
      unread_notifications_count: state.notifications.filter((n) => !n.is_read).length,
    };
  },

  async getFavorites(): Promise<{ items: Listing[]; total: number }> {
    const items = state.listings.filter((l) => !!state.favorites[l.id]).map(hydrateFavorite);
    return { items, total: items.length };
  },

  async addFavorite(id: number, note = ''): Promise<{ ok: boolean }> {
    const found = state.listings.find((l) => l.id === id);
    if (found) {
      state.favorites[id] = { note, saved_price_wan: found.total_price_wan, created_at: new Date().toISOString() };
      persist();
    }
    return { ok: true };
  },

  async removeFavorite(id: number): Promise<{ ok: boolean }> {
    delete state.favorites[id];
    persist();
    return { ok: true };
  },

  async getWatchRules(): Promise<{ items: WatchRule[] }> {
    return { items: [...state.watch_rules] };
  },

  async createWatchRule(payload: {
    name: string;
    tab: TabType;
    filters: Partial<ListingFilterParams>;
    is_enabled?: boolean;
    sound_enabled?: boolean;
    browser_notify?: boolean;
  }): Promise<{ id: number; matched_notifications: number }> {
    const nextId = Math.max(0, ...state.watch_rules.map((r) => r.id)) + 1;
    const rule: WatchRule = {
      id: nextId,
      name: payload.name,
      tab: payload.tab,
      filters: payload.filters,
      is_enabled: payload.is_enabled ?? true,
      sound_enabled: payload.sound_enabled ?? true,
      browser_notify: payload.browser_notify ?? true,
      last_triggered_at: '',
      trigger_count: 0,
      created_at: new Date().toISOString(),
    };
    state.watch_rules.unshift(rule);
    persist();
    return { id: nextId, matched_notifications: 0 };
  },

  async updateWatchRule(
    id: number,
    payload: Partial<{ name: string; filters: Partial<ListingFilterParams>; is_enabled: boolean; sound_enabled: boolean; browser_notify: boolean }>
  ): Promise<{ ok: boolean }> {
    state.watch_rules = state.watch_rules.map((r) => (r.id === id ? { ...r, ...payload } : r));
    persist();
    return { ok: true };
  },

  async deleteWatchRule(id: number): Promise<{ ok: boolean }> {
    state.watch_rules = state.watch_rules.filter((r) => r.id !== id);
    persist();
    return { ok: true };
  },

  async getNotifications(): Promise<{ items: PushNotification[]; unread_count: number }> {
    return {
      items: [...state.notifications],
      unread_count: state.notifications.filter((n) => !n.is_read).length,
    };
  },

  async markNotificationRead(id: number): Promise<{ ok: boolean }> {
    state.notifications = state.notifications.map((n) => (n.id === id ? { ...n, is_read: true } : n));
    persist();
    return { ok: true };
  },

  async markAllNotificationsRead(): Promise<{ ok: boolean }> {
    state.notifications = state.notifications.map((n) => ({ ...n, is_read: true }));
    persist();
    return { ok: true };
  },

  async clearNotifications(): Promise<{ ok: boolean }> {
    state.notifications = [];
    persist();
    return { ok: true };
  },

  async simulateEvent(payload: {
    event_type: 'new_bargain' | 'price_drop' | 'next_round' | 'new_foreclosure';
    city?: string;
    target_below_wan?: number;
  }): Promise<{
    listing_id: number;
    action: string;
    new_price_wan: number;
    notifications_triggered: number;
    notifications: PushNotification[];
  }> {
    const nowIso = new Date().toISOString();
    const nextListingId = Math.max(0, ...state.listings.map((l) => l.id)) + 1;
    const nextNotifId = Math.max(0, ...state.notifications.map((n) => n.id)) + 1;

    let targetListing: Listing;
    let action = 'created';
    let prevPrice = 0;

    if (payload.event_type === 'price_drop') {
      const pool = state.listings.filter((l) => l.market_type !== 'foreclosure' && (!payload.city || l.city === payload.city));
      const picked = pool[Math.floor(Math.random() * pool.length)] || state.listings[0];
      prevPrice = picked.total_price_wan;
      const drop = Math.max(80, Math.round(picked.total_price_wan * 0.1));
      picked.total_price_wan = Math.max(300, picked.total_price_wan - drop);
      picked.house_unit_price_wan = Math.round(((picked.total_price_wan - picked.parking_price_wan) / Math.max(picked.house_area_ping, 1)) * 100) / 100;
      picked.below_market_wan = Math.round((picked.adjusted_market_unit_price_wan - picked.house_unit_price_wan) * 100) / 100;
      picked.below_market_pct = Math.round((picked.below_market_wan / Math.max(picked.adjusted_market_unit_price_wan, 1)) * 1000) / 10;
      picked.potential_spread_wan = Math.round(picked.below_market_wan * picked.house_area_ping * 10) / 10;
      picked.updated_at = nowIso;
      state.price_history.unshift({
        id: Date.now(),
        listing_id: picked.id,
        price_wan: picked.total_price_wan,
        unit_price_wan: picked.house_unit_price_wan,
        auction_round: 0,
        event_label: `屋主急售降價 -${drop}萬`,
        recorded_at: nowIso,
      });
      targetListing = picked;
      action = 'price_drop';
    } else if (payload.event_type === 'next_round') {
      const pool = state.listings.filter((l) => l.market_type === 'foreclosure' && l.auction_round < 4 && (!payload.city || l.city === payload.city));
      const picked = pool[Math.floor(Math.random() * pool.length)] || state.listings.find((l) => l.market_type === 'foreclosure')!;
      prevPrice = picked.total_price_wan;
      picked.auction_round = Math.min(4, picked.auction_round + 1);
      picked.total_price_wan = Math.round(picked.total_price_wan * 0.8);
      picked.deposit_wan = Math.round(picked.total_price_wan * 0.2);
      picked.house_unit_price_wan = Math.round(((picked.total_price_wan - picked.parking_price_wan) / Math.max(picked.house_area_ping, 1)) * 100) / 100;
      picked.below_market_wan = Math.round((picked.adjusted_market_unit_price_wan - picked.house_unit_price_wan) * 100) / 100;
      picked.below_market_pct = Math.round((picked.below_market_wan / Math.max(picked.adjusted_market_unit_price_wan, 1)) * 1000) / 10;
      picked.potential_spread_wan = Math.round(picked.below_market_wan * picked.house_area_ping * 10) / 10;
      picked.updated_at = nowIso;
      state.price_history.unshift({
        id: Date.now(),
        listing_id: picked.id,
        price_wan: picked.total_price_wan,
        unit_price_wan: picked.house_unit_price_wan,
        auction_round: picked.auction_round,
        event_label: `流標進入第${picked.auction_round}拍（降底價 -${Math.round(prevPrice - picked.total_price_wan)}萬）`,
        recorded_at: nowIso,
      });
      targetListing = picked;
      action = 'next_round';
    } else {
      const isFcl = payload.event_type === 'new_foreclosure';
      const basePool = state.listings.filter(
        (l) => (isFcl ? l.market_type === 'foreclosure' : l.market_type !== 'foreclosure') && (!payload.city || l.city === payload.city)
      );
      const template = basePool[Math.floor(Math.random() * basePool.length)] || state.listings[0];
      const belowTarget = payload.target_below_wan || 15;
      const newUnit = Math.max(12, Math.round((template.adjusted_market_unit_price_wan - belowTarget) * 10) / 10);
      const newTotal = Math.round(newUnit * template.house_area_ping + template.parking_price_wan);
      const clone: Listing = {
        ...JSON.parse(JSON.stringify(template)),
        id: nextListingId,
        external_id: `SIM-${Date.now()}`,
        title: isFcl
          ? `【即時法拍釋出】${template.city}${template.district} ${template.community_name} 點交破盤低於實登${belowTarget}萬/坪`
          : `【剛上架急售】${template.city}${template.district} ${template.community_name} 低於實登${belowTarget}萬/坪！`,
        total_price_wan: newTotal,
        original_price_wan: Math.round(newTotal * 1.15),
        house_unit_price_wan: newUnit,
        below_market_wan: Math.round((template.adjusted_market_unit_price_wan - newUnit) * 100) / 100,
        below_market_pct: Math.round(((template.adjusted_market_unit_price_wan - newUnit) / template.adjusted_market_unit_price_wan) * 1000) / 10,
        potential_spread_wan: Math.round((template.adjusted_market_unit_price_wan - newUnit) * template.house_area_ping),
        investment_score: Math.min(98, Math.max(85, template.investment_score + 4)),
        risk_flags: [],
        handover_status: isFcl ? '點交' : '',
        is_fractional: false,
        listed_at: nowIso,
        updated_at: nowIso,
      };
      state.listings.unshift(clone);
      state.price_history.unshift({
        id: Date.now(),
        listing_id: clone.id,
        price_wan: clone.total_price_wan,
        unit_price_wan: clone.house_unit_price_wan,
        auction_round: clone.auction_round,
        event_label: '即時監控新上架',
        recorded_at: nowIso,
      });
      targetListing = clone;
    }

    const notifEvent =
      action === 'price_drop' ? 'price_drop' : action === 'next_round' ? 'next_round' : 'new_bargain';
    const notif: PushNotification = {
      id: nextNotifId,
      rule_id: state.watch_rules[0]?.id || 1,
      rule_name:
        targetListing.market_type === 'foreclosure'
          ? '全台點交法拍三拍／二拍撿漏'
          : `${targetListing.city}破盤低價雷達`,
      listing_id: targetListing.id,
      event_type: notifEvent,
      title:
        notifEvent === 'price_drop'
          ? `📉 降價再通知（-${Math.round(prevPrice - targetListing.total_price_wan)}萬）：${targetListing.city}${targetListing.district} ${targetListing.community_name}`
          : notifEvent === 'next_round'
          ? `⚖️ 法拍進入第${targetListing.auction_round}拍降底價：${targetListing.city}${targetListing.district} ${targetListing.community_name}`
          : `🔥 破盤新房釋出：${targetListing.city}${targetListing.district} ${targetListing.community_name}`,
      message: `純屋單價 ${targetListing.house_unit_price_wan}萬/坪，低於修正行情 ${targetListing.below_market_wan}萬/坪（-${targetListing.below_market_pct}%），預估潛在價差 ${Math.round(targetListing.potential_spread_wan)}萬！`,
      price_wan: targetListing.total_price_wan,
      prev_price_wan: prevPrice,
      below_market_wan: targetListing.below_market_wan,
      below_market_pct: targetListing.below_market_pct,
      potential_spread_wan: targetListing.potential_spread_wan,
      investment_score: targetListing.investment_score,
      sound_enabled: true,
      browser_notify: true,
      is_read: false,
      created_at: nowIso,
    };

    state.notifications.unshift(notif);
    persist();
    emitNotification(notif);

    return {
      listing_id: targetListing.id,
      action,
      new_price_wan: targetListing.total_price_wan,
      notifications_triggered: 1,
      notifications: [notif],
    };
  },

  async uploadLvrCsv(file: File): Promise<{
    imported_records: number;
    skipped_records: number;
    recalculated_listings: number;
    notifications_triggered: number;
  }> {
    const text = await file.text();
    const lines = text.split(/\r?\n/).filter((l) => l.trim().length > 0);
    const imported = Math.max(0, lines.length - 1);
    return {
      imported_records: imported,
      skipped_records: 0,
      recalculated_listings: state.listings.length,
      notifications_triggered: 0,
    };
  },

  async ingestWebhook(listingsJson: unknown): Promise<{ processed: number; notifications_triggered: number }> {
    const obj = listingsJson as { listings?: Array<Record<string, unknown>> };
    const arr = obj?.listings || [];
    if (arr.length === 0) return { processed: 0, notifications_triggered: 0 };
    const sim = await staticEngine.simulateEvent({
      event_type: 'new_bargain',
      city: String(arr[0].city || '台中市'),
      target_below_wan: 14,
    });
    return { processed: arr.length, notifications_triggered: sim.notifications_triggered };
  },
};
