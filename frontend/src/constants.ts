import type { ListingFilterParams, TabType } from './types';

export const CITY_DISTRICTS: Record<string, string[]> = {
  '不限': [],
  '台北市': ['大安區', '信義區', '內湖區', '文山區', '中山區', '松山區', '士林區', '北投區', '南港區', '中正區', '萬華區', '大同區'],
  '新北市': ['板橋區', '新店區', '林口區', '中和區', '永和區', '新莊區', '三重區', '淡水區', '汐止區', '土城區', '蘆洲區'],
  '台中市': ['北屯區', '西屯區', '大里區', '太平區', '南屯區', '豐原區', '北區', '西區', '南區', '東區', '烏日區', '沙鹿區'],
  '桃園市': ['中壢區', '桃園區', '龜山區', '八德區', '蘆竹區', '平鎮區', '楊梅區'],
  '新竹縣': ['竹北市', '竹東鎮', '新豐鄉', '湖口鄉'],
  '新竹市': ['東區', '北區', '香山區'],
  '台南市': ['安平區', '東區', '永康區', '北區', '安南區', '中西區', '善化區'],
  '高雄市': ['鼓山區', '左營區', '三民區', '苓雅區', '鳳山區', '楠梓區', '前鎮區', '新興區'],
};

export const MRT_LINES: Record<string, string[]> = {
  '板南線': ['忠孝敦化站', '新埔站'],
  '淡水信義線': ['象山站'],
  '文湖線': ['港墘站'],
  '松山新店線': ['萬隆站'],
  '環狀線': ['十四張站'],
  '中和新蘆線': ['景安站'],
  '機場捷運': ['林口站', '桃園體育園區站'],
  '綠線': ['文心崇德站', '文華高中站', '市政府站', '南屯站', '文心中清站'],
  '紅線': ['左營站', '巨蛋站'],
  '輕軌': ['美術館站'],
};

export const PROPERTY_TYPES = ['別墅', '透天厝', '公寓', '華廈', '電梯大樓'];

export const PRICE_PRESETS: { label: string; min?: number; max?: number }[] = [
  { label: '不限' },
  { label: '750萬以下', max: 750 },
  { label: '750-1000萬', min: 750, max: 1000 },
  { label: '1000-1250萬', min: 1000, max: 1250 },
  { label: '1250-1500萬', min: 1250, max: 1500 },
  { label: '1500-2000萬', min: 1500, max: 2000 },
  { label: '2000-3000萬', min: 2000, max: 3000 },
  { label: '3000萬以上', min: 3000 },
];

export const UNIT_PRICE_PRESETS: { label: string; min?: number; max?: number }[] = [
  { label: '不限' },
  { label: '30萬/坪以下', max: 30 },
  { label: '30-45萬/坪', min: 30, max: 45 },
  { label: '45-60萬/坪', min: 45, max: 60 },
  { label: '60-80萬/坪', min: 60, max: 80 },
  { label: '80-100萬/坪', min: 80, max: 100 },
  { label: '100萬/坪以上', min: 100 },
];

export const ROOM_OPTIONS = [
  { label: '1房', value: 1 },
  { label: '2房', value: 2 },
  { label: '3房', value: 3 },
  { label: '4房', value: 4 },
  { label: '5房及以上', value: 5 },
];

export const BATHROOM_OPTIONS = [
  { label: '1衛', value: 1 },
  { label: '2衛', value: 2 },
  { label: '3衛', value: 3 },
  { label: '3衛以上', value: 4 },
];

export const AREA_PRESETS: { label: string; min?: number; max?: number }[] = [
  { label: '10坪以下', max: 10 },
  { label: '10-20坪', min: 10, max: 20 },
  { label: '20-30坪', min: 20, max: 30 },
  { label: '30-40坪', min: 30, max: 40 },
  { label: '40-50坪', min: 40, max: 50 },
  { label: '50-60坪', min: 50, max: 60 },
  { label: '60-100坪', min: 60, max: 100 },
  { label: '100-150坪', min: 100, max: 150 },
  { label: '150-200坪', min: 150, max: 200 },
  { label: '200坪以上', min: 200 },
];

export const FLOOR_PRESETS = [
  { label: '1樓', value: '1F' },
  { label: '2-6樓', value: '2-6F' },
  { label: '6-12樓', value: '6-12F' },
  { label: '12樓以上', value: '12F+' },
  { label: '地下樓', value: 'basement' },
  { label: '整棟', value: 'whole' },
];

export const AGE_RANGES = [
  { label: '5年以下', value: '0-5' },
  { label: '5-10年', value: '5-10' },
  { label: '10-20年', value: '10-20' },
  { label: '20-30年', value: '20-30' },
  { label: '30-40年', value: '30-40' },
  { label: '40年以上', value: '40+' },
];

export const LISTED_TIME_OPTIONS = [
  { label: '1天內', value: 1 },
  { label: '3天內', value: 3 },
  { label: '7天內', value: 7 },
  { label: '15天內', value: 15 },
];

export const DECORATION_OPTIONS = ['尚未裝潢', '簡易裝潢', '中檔裝潢', '高檔裝潢'];
export const SOURCE_ROLE_OPTIONS = ['屋主', '代理人', '仲介'];
export const PARKING_TYPE_OPTIONS = ['平面式', '機械式', '平面+機械', '其他'];

export const AUCTION_ROUND_OPTIONS = [
  { label: '一拍', value: 1 },
  { label: '二拍', value: 2 },
  { label: '三拍', value: 3 },
  { label: '應買／特拍', value: 4 },
];

export const HANDOVER_OPTIONS = ['點交', '不點交', '部分點交'];

export const COURT_OPTIONS = [
  '臺灣臺北地方法院',
  '臺灣新北地方法院',
  '臺灣臺中地方法院',
  '臺灣桃園地方法院',
  '臺灣新竹地方法院',
  '臺灣臺南地方法院',
  '臺灣高雄地方法院',
];

export const BARGAIN_QUICK_CHIPS = [
  { label: '全部物件', min: undefined },
  { label: '低於實登 3萬+/坪', min: 3 },
  { label: '低於實登 5萬+/坪', min: 5 },
  { label: '低於實登 10萬+/坪', min: 10 },
  { label: '低於實登 15萬+/坪', min: 15 },
  { label: '低於實登 20萬+/坪', min: 20 },
  { label: '低於實登 25萬+/坪', min: 25 },
];

export const BARGAIN_PCT_CHIPS = [
  { label: '全部物件', min: undefined },
  { label: '低於行情 10%+', min: 10 },
  { label: '低於行情 15%+', min: 15 },
  { label: '低於行情 20%+', min: 20 },
  { label: '低於行情 25%+', min: 25 },
  { label: '低於行情 30%+', min: 30 },
];

export const SORT_OPTIONS_MARKET = [
  { label: '每坪低於行情最多', value: 'below_market_desc' },
  { label: '低於行情折數最深 (%)', value: 'below_pct_desc' },
  { label: '預估潛在價差總額最高', value: 'spread_desc' },
  { label: '投資評分最高', value: 'score_desc' },
  { label: '最新上架', value: 'newest' },
  { label: '總價由低到高', value: 'price_asc' },
  { label: '總價由高到低', value: 'price_desc' },
  { label: '純屋單價由低到高', value: 'unit_price_asc' },
];

export const SORT_OPTIONS_FORECLOSURE = [
  { label: '每坪低於行情最多', value: 'below_market_desc' },
  { label: '開標日期最近', value: 'auction_date_asc' },
  { label: '低於行情折數最深 (%)', value: 'below_pct_desc' },
  { label: '預估潛在價差總額最高', value: 'spread_desc' },
  { label: '投資評分最高', value: 'score_desc' },
  { label: '底價由低到高', value: 'price_asc' },
];

export function createDefaultFilters(tab: TabType): ListingFilterParams {
  return {
    tab,
    market_subtype: 'all',
    keyword: '',
    city: '不限',
    districts: [],
    property_types: [],
    rooms: [],
    bathrooms: [],
    floor_presets: [],
    age_ranges: [],
    decorations: [],
    source_roles: [],
    parking_types: [],
    bargain_mode: 'wan',
    min_below_market_wan: undefined,
    max_below_market_wan: undefined,
    min_below_market_pct: undefined,
    exclude_special_risks: false,
    confidence_levels: [],
    auction_rounds: [],
    handover_statuses: [],
    exclude_fractional: false,
    sort_by: 'below_market_desc',
    page: 1,
    page_size: 24,
  };
}
