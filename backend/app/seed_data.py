import json
import random
from datetime import datetime, timedelta
import sqlite3

from .valuation import evaluate_listing

# Curated realistic Taiwan communities across 6 municipalities + Hsinchu
COMMUNITIES = [
    # 台中市 (matching user's 591 screenshot focus!)
    {"city": "台中市", "district": "北屯區", "name": "昂峰惟美", "type": "電梯大樓", "base_unit": 54.5, "age": 3.5, "total_floors": 15, "lat": 24.1835, "lng": 120.7012, "mrt_line": "綠線", "mrt_station": "文心崇德站", "mrt_dist": 480, "addr": "台中市北屯區崇德六路"},
    {"city": "台中市", "district": "西屯區", "name": "達麗創世紀", "type": "電梯大樓", "base_unit": 61.0, "age": 2.0, "total_floors": 15, "lat": 24.1812, "lng": 120.6518, "mrt_line": "綠線", "mrt_station": "文華高中站", "mrt_dist": 650, "addr": "台中市西屯區中平路"},
    {"city": "台中市", "district": "西屯區", "name": "佳茂世紀之頂", "type": "電梯大樓", "base_unit": 48.5, "age": 12.0, "total_floors": 24, "lat": 24.1642, "lng": 120.6425, "mrt_line": "綠線", "mrt_station": "市政府站", "mrt_dist": 520, "addr": "台中市西屯區市政北二路"},
    {"city": "台中市", "district": "南屯區", "name": "惠宇大聚", "type": "電梯大樓", "base_unit": 59.0, "age": 5.0, "total_floors": 15, "lat": 24.1425, "lng": 120.6382, "mrt_line": "綠線", "mrt_station": "南屯站", "mrt_dist": 720, "addr": "台中市南屯區向心南路"},
    {"city": "台中市", "district": "大里區", "name": "聚合發大美", "type": "電梯大樓", "base_unit": 37.5, "age": 7.0, "total_floors": 15, "lat": 24.1021, "lng": 120.6845, "mrt_line": "", "mrt_station": "", "mrt_dist": 3500, "addr": "台中市大里區德芳南路"},
    {"city": "台中市", "district": "北區", "name": "科博雙星", "type": "華廈", "base_unit": 39.0, "age": 22.0, "total_floors": 10, "lat": 24.1568, "lng": 120.6684, "mrt_line": "綠線", "mrt_station": "文心中清站", "mrt_dist": 950, "addr": "台中市北區健行路"},
    {"city": "台中市", "district": "太平區", "name": "總太聚作", "type": "電梯大樓", "base_unit": 34.5, "age": 3.0, "total_floors": 15, "lat": 24.1545, "lng": 120.7318, "mrt_line": "", "mrt_station": "", "mrt_dist": 4200, "addr": "台中市太平區環太東路"},
    {"city": "台中市", "district": "豐原區", "name": "富宇豐禾", "type": "透天厝", "base_unit": 32.0, "age": 9.0, "total_floors": 4, "lat": 24.2485, "lng": 120.7192, "mrt_line": "", "mrt_station": "", "mrt_dist": 3800, "addr": "台中市豐原區豐原大道"},
    # 台北市
    {"city": "台北市", "district": "大安區", "name": "敦南御所", "type": "電梯大樓", "base_unit": 136.0, "age": 9.0, "total_floors": 19, "lat": 25.0332, "lng": 121.5491, "mrt_line": "板南線", "mrt_station": "忠孝敦化站", "mrt_dist": 380, "addr": "台北市大安區敦化南路一段"},
    {"city": "台北市", "district": "信義區", "name": "信義謙石", "type": "電梯大樓", "base_unit": 122.0, "age": 11.0, "total_floors": 14, "lat": 25.0365, "lng": 121.5685, "mrt_line": "淡水信義線", "mrt_station": "象山站", "mrt_dist": 450, "addr": "台北市信義區松德路"},
    {"city": "台北市", "district": "內湖區", "name": "長虹天璽", "type": "電梯大樓", "base_unit": 92.0, "age": 8.0, "total_floors": 28, "lat": 25.0825, "lng": 121.5732, "mrt_line": "文湖線", "mrt_station": "港墘站", "mrt_dist": 410, "addr": "台北市內湖區內湖路一段"},
    {"city": "台北市", "district": "文山區", "name": "靜心文匯", "type": "公寓", "base_unit": 64.0, "age": 34.0, "total_floors": 5, "lat": 24.9985, "lng": 121.5462, "mrt_line": "松山新店線", "mrt_station": "萬隆站", "mrt_dist": 520, "addr": "台北市文山區興隆路二段"},
    # 新北市
    {"city": "新北市", "district": "板橋區", "name": "新巨蛋", "type": "電梯大樓", "base_unit": 86.0, "age": 15.0, "total_floors": 46, "lat": 25.0232, "lng": 121.4685, "mrt_line": "板南線", "mrt_station": "新埔站", "mrt_dist": 120, "addr": "新北市板橋區文化路一段"},
    {"city": "新北市", "district": "新店區", "name": "央北波爾多", "type": "電梯大樓", "base_unit": 74.0, "age": 3.0, "total_floors": 15, "lat": 24.9788, "lng": 121.5315, "mrt_line": "環狀線", "mrt_station": "十四張站", "mrt_dist": 550, "addr": "新北市新店區央北二路"},
    {"city": "新北市", "district": "林口區", "name": "森聯摩天41", "type": "電梯大樓", "base_unit": 58.0, "age": 4.0, "total_floors": 41, "lat": 25.0725, "lng": 121.3665, "mrt_line": "機場捷運", "mrt_station": "林口站", "mrt_dist": 620, "addr": "新北市林口區文化三路一段"},
    {"city": "新北市", "district": "中和區", "name": "冠德中和", "type": "華廈", "base_unit": 62.0, "age": 18.0, "total_floors": 11, "lat": 24.9992, "lng": 121.4982, "mrt_line": "中和新蘆線", "mrt_station": "景安站", "mrt_dist": 490, "addr": "新北市中和區景平路"},
    # 桃園市
    {"city": "桃園市", "district": "中壢區", "name": "威均青塘園", "type": "電梯大樓", "base_unit": 52.0, "age": 2.5, "total_floors": 22, "lat": 25.0021, "lng": 121.2052, "mrt_line": "機場捷運", "mrt_station": "桃園體育園區站", "mrt_dist": 480, "addr": "桃園市中壢區文德路"},
    {"city": "桃園市", "district": "桃園區", "name": "昭揚君鼎", "type": "電梯大樓", "base_unit": 46.0, "age": 6.0, "total_floors": 24, "lat": 25.0168, "lng": 121.2985, "mrt_line": "", "mrt_station": "", "mrt_dist": 2200, "addr": "桃園市桃園區中正路"},
    # 新竹縣市
    {"city": "新竹縣", "district": "竹北市", "name": "惠宇謙里", "type": "電梯大樓", "base_unit": 72.0, "age": 4.0, "total_floors": 15, "lat": 24.8125, "lng": 121.0315, "mrt_line": "", "mrt_station": "", "mrt_dist": 1200, "addr": "新竹縣竹北市高鐵東二路"},
    {"city": "新竹市", "district": "東區", "name": "富宇君鼎", "type": "電梯大樓", "base_unit": 66.0, "age": 8.0, "total_floors": 22, "lat": 24.7912, "lng": 121.0082, "mrt_line": "", "mrt_station": "", "mrt_dist": 1800, "addr": "新竹市東區慈雲路"},
    # 台南市
    {"city": "台南市", "district": "安平區", "name": "興富發愛琴海", "type": "電梯大樓", "base_unit": 36.5, "age": 2.0, "total_floors": 34, "lat": 22.9912, "lng": 120.1682, "mrt_line": "", "mrt_station": "", "mrt_dist": 5000, "addr": "台南市安平區國平南路"},
    {"city": "台南市", "district": "東區", "name": "平實世界", "type": "電梯大樓", "base_unit": 48.0, "age": 3.0, "total_floors": 15, "lat": 22.9945, "lng": 120.2345, "mrt_line": "", "mrt_station": "", "mrt_dist": 4500, "addr": "台南市東區中華東路一段"},
    # 高雄市
    {"city": "高雄市", "district": "鼓山區", "name": "京城美術皇居", "type": "電梯大樓", "base_unit": 49.0, "age": 6.0, "total_floors": 29, "lat": 22.6562, "lng": 120.2895, "mrt_line": "輕軌", "mrt_station": "美術館站", "mrt_dist": 350, "addr": "高雄市鼓山區美術東四路"},
    {"city": "高雄市", "district": "左營區", "name": "城揚高鐵之心", "type": "電梯大樓", "base_unit": 43.0, "age": 4.0, "total_floors": 15, "lat": 22.6875, "lng": 120.3075, "mrt_line": "紅線", "mrt_station": "左營站", "mrt_dist": 420, "addr": "高雄市左營區高鐵路"},
    {"city": "高雄市", "district": "三民區", "name": "河堤美墅", "type": "別墅", "base_unit": 41.0, "age": 14.0, "total_floors": 4, "lat": 22.6612, "lng": 120.3125, "mrt_line": "紅線", "mrt_station": "巨蛋站", "mrt_dist": 1100, "addr": "高雄市三民區明哲路"},
]

HOUSE_IMAGES = [
    "https://images.unsplash.com/photo-1600585154340-be6161a56a0c?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1600607687939-ce8a6c25118c?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1600566753376-12c8ab7fb75b?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1600585154526-990dced4db0d?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1512917774080-9991f1c4c750?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1600596542815-ffad4c1539a9?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=800&q=80",
]

COURTS = {
    "台北市": "臺灣臺北地方法院",
    "新北市": "臺灣新北地方法院",
    "台中市": "臺灣臺中地方法院",
    "桃園市": "臺灣桃園地方法院",
    "新竹縣": "臺灣新竹地方法院",
    "新竹市": "臺灣新竹地方法院",
    "台南市": "臺灣臺南地方法院",
    "高雄市": "臺灣高雄地方法院",
}


def seed_database_if_empty(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM listings").fetchone()[0]
    if count > 0:
        return

    rng = random.Random(20261206)
    now = datetime.now()

    # 1. Seed LVR records (6-10 per community + some special relative trades)
    for comm in COMMUNITIES:
        num_comps = rng.randint(6, 10)
        for i in range(num_comps):
            days_ago = rng.randint(15, 340)
            tx_date = (now - timedelta(days=days_ago)).strftime("%Y-%m-%d")
            is_special = 1 if i == num_comps - 1 and rng.random() < 0.35 else 0
            # Normal variance +-6%, special trade -28% (should be excluded by valuation engine!)
            if is_special:
                unit_p = round(comm["base_unit"] * 0.72, 2)
                note = "親友、員工、共有人或其他特殊關係間之交易"
            else:
                unit_p = round(comm["base_unit"] * rng.uniform(0.94, 1.06), 2)
                note = ""

            has_p = 1 if comm["type"] in ("電梯大樓", "華廈") and rng.random() < 0.75 else 0
            p_area = 9.2 if has_p else 0.0
            p_price = round(comm["base_unit"] * 3.1, 0) if has_p else 0.0
            h_area = round(rng.uniform(24.0, 52.0), 2)
            t_area = round(h_area + p_area, 2)
            t_price = round(unit_p * h_area + p_price, 0)
            floor = rng.randint(2, max(2, comm["total_floors"] - 1)) if comm["total_floors"] > 2 else 1

            conn.execute(
                """
                INSERT INTO lvr_records (
                    city, district, community_name, address, property_type,
                    transaction_date, total_price_wan, total_area_ping,
                    parking_price_wan, parking_area_ping, house_area_ping, unit_price_wan,
                    floor, total_floors, age_years, rooms, bathrooms, has_parking,
                    lat, lng, note, is_special_trade
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    comm["city"], comm["district"], comm["name"], f"{comm['addr']}{rng.randint(10, 280)}號",
                    comm["type"], tx_date, t_price, t_area, p_price, p_area, h_area, unit_p,
                    floor, comm["total_floors"], comm["age"], rng.choice([2, 3, 4]), rng.choice([1, 2]),
                    has_p, comm["lat"] + rng.uniform(-0.0005, 0.0005), comm["lng"] + rng.uniform(-0.0005, 0.0005),
                    note, is_special,
                ),
            )

    # 2. Seed Market Listings (Secondhand & New Built) - 36 rich listings covering bargains (1~30萬/坪 below) & normal market
    curated_market = [
        # Taichung bargains matching user's screenshot area
        (0, "secondhand", "社區最低價→3大房2衛平車 昂峰惟美急售屋主降價", 36.2, 9.0, 175, 0.76, 3, 2, 2, 8, "中檔裝潢", "屋主", "平面式", [], ["社區最低價", "急售降價", "近捷運"]),
        (1, "new_built", "全新交屋破盤價!! 達麗創世紀2房平車 遠低實登", 31.3, 8.8, 180, 0.80, 2, 2, 1, 10, "尚未裝潢", "代理人", "平面式", [], ["全新未住", "近捷運", "投資首選"]),
        (2, "secondhand", "誠售七期高樓層大坪數雙車位 佳茂世紀之頂降價380萬", 96.0, 18.0, 340, 0.78, 4, 2, 3, 18, "高檔裝潢", "仲介", "平面式", [], ["獨家專任", "高樓景觀", "近捷運"]),
        (3, "secondhand", "南屯惠宇大聚高樓3房平車 屋主移民忍痛割愛", 48.5, 9.5, 190, 0.81, 3, 2, 2, 11, "中檔裝潢", "屋主", "平面式", [], ["品牌建商", "雙面採光", "近捷運"]),
        (4, "secondhand", "大里德芳商圈 聚合發大美3房平車 低於實登5萬/坪", 41.2, 9.0, 150, 0.84, 3, 2, 2, 7, "簡易裝潢", "仲介", "平面式", [], ["低總價", "明星學區"]),
        (5, "secondhand", "北區科博雙星 精美3房 實登行情價出清", 32.8, 0.0, 0, 0.86, 3, 2, 2, 6, "中檔裝潢", "仲介", "無", [], ["生活機能佳"]),
        (6, "new_built", "太平總太聚作 視野戶2房車 建商保留戶釋出", 32.5, 8.5, 140, 0.88, 2, 1, 1, 12, "尚未裝潢", "代理人", "機械式", [], ["新成屋", "高樓層"]),
        (7, "secondhand", "豐原大道角間雙車透天 富宇豐禾屋主急售", 64.0, 0.0, 0, 0.77, 4, 2, 3, 0, "中檔裝潢", "屋主", "平面式", [], ["角間透天", "可停雙車"]),
        # Taipei super bargains (including 15~28萬/坪 below market!)
        (8, "secondhand", "大安區敦南御所 稀缺急售戶 每坪狂降24萬低於實登", 56.0, 10.5, 310, 0.80, 3, 2, 2, 14, "高檔裝潢", "屋主", "平面式", [], ["破盤急售", "豪宅社區", "近捷運"]),
        (9, "secondhand", "信義謙石 象山捷運站旁3房平車 屋主換屋大幅讓利", 49.5, 10.0, 290, 0.82, 3, 2, 2, 9, "中檔裝潢", "仲介", "平面式", [], ["近捷運", "屋主急售"]),
        (10, "secondhand", "內湖長虹天璽 景觀高樓大3房 每坪低於社區實登16萬", 62.0, 10.5, 260, 0.81, 3, 2, 2, 21, "中檔裝潢", "仲介", "平面式", [], ["景觀高樓", "近內科"]),
        (11, "secondhand", "文山區萬隆捷運3樓美寓 屋況佳免整理（含頂加注意）", 29.5, 0.0, 0, 0.82, 3, 2, 1, 3, "簡易裝潢", "屋主", "無", ["頂加"], ["近捷運", "低公設"]),
        # Special risk example in Taipei to showcase risk filter!
        (9, "secondhand", "信義區低價釋出3房（非自然身故／現況交屋）", 38.0, 0.0, 0, 0.62, 3, 2, 2, 4, "尚未裝潢", "仲介", "無", ["凶宅"], ["超低總價"]),
        # New Taipei
        (12, "secondhand", "板橋新埔捷運共構 新巨蛋高樓2房 破盤低於行情14萬/坪", 28.5, 0.0, 0, 0.83, 2, 1, 1, 32, "中檔裝潢", "屋主", "無", [], ["捷運共構", "收租自住佳"]),
        (13, "new_built", "新店央北波爾多 全新3房坡平車 屋主平轉急售", 44.2, 9.2, 220, 0.84, 3, 2, 2, 8, "尚未裝潢", "屋主", "平面式", [], ["平轉讓利", "重劃區"]),
        (14, "new_built", "林口森聯摩天41 雙衛浴大3房平車 低於實登9萬/坪", 54.0, 10.0, 210, 0.82, 3, 2, 2, 25, "尚未裝潢", "仲介", "平面式", [], ["地標建築", "高樓景觀"]),
        (15, "secondhand", "中和景安捷運華廈3房 屋主自售誠可議", 34.5, 0.0, 0, 0.87, 3, 2, 2, 6, "簡易裝潢", "屋主", "無", [], ["近捷運", "屋主自售"]),
        (15, "secondhand", "中和區地上權社區3房 總價超甜適合自住", 36.0, 8.5, 160, 0.68, 3, 2, 2, 7, "中檔裝潢", "仲介", "平面式", ["地上權"], ["低門檻"]),
        # Taoyuan
        (16, "new_built", "青埔威均青塘園 面公園3房平車 遠低實登10萬/坪", 46.8, 9.5, 190, 0.79, 3, 2, 2, 15, "尚未裝潢", "代理人", "平面式", [], ["公園第一排", "近機捷"]),
        (17, "secondhand", "桃園藝文特區 昭揚君鼎大3房雙車 急售降價180萬", 58.0, 16.0, 320, 0.83, 3, 2, 2, 14, "高檔裝潢", "仲介", "平面+機械", [], ["藝文特區", "精裝即可入住"]),
        # Hsinchu
        (18, "secondhand", "竹北高鐵特區 惠宇謙里3房平車 屋主急調資金破盤出清", 48.0, 9.5, 210, 0.79, 3, 2, 2, 9, "中檔裝潢", "屋主", "平面式", [], ["高鐵特區", "惠宇品質"]),
        (19, "secondhand", "新竹關埔 富宇君鼎高樓3房平車 竹科工程師首選", 45.5, 9.0, 200, 0.85, 3, 2, 2, 16, "中檔裝潢", "仲介", "平面式", [], ["近竹科", "明星學區"]),
        # Tainan
        (20, "new_built", "安平國平重劃區 愛琴海海景2房車 新成屋破盤價", 30.8, 8.2, 145, 0.80, 2, 1, 1, 22, "尚未裝潢", "代理人", "機械式", [], ["海景高樓", "新成屋"]),
        (21, "secondhand", "台南東區平實重劃區 3房平車 低於實登7萬/坪", 42.5, 9.0, 165, 0.83, 3, 2, 2, 10, "簡易裝潢", "仲介", "平面式", [], ["平實公園", "黃金地段"]),
        # Kaohsiung
        (22, "secondhand", "高雄美術館第一排 京城美術皇居大4房 降價破盤", 72.0, 11.0, 220, 0.78, 4, 2, 3, 19, "高檔裝潢", "仲介", "平面式", [], ["美術館", "近輕軌"]),
        (23, "secondhand", "左營高鐵生活圈 城揚高鐵之心3房平車 低於實登6萬/坪", 41.0, 9.0, 175, 0.84, 3, 2, 2, 11, "中檔裝潢", "屋主", "平面式", [], ["三鐵共構", "近捷運"]),
        (24, "secondhand", "三民河堤社區 稀有雙車別墅 屋主換大屋割愛", 68.0, 0.0, 0, 0.82, 5, 2, 4, 0, "中檔裝潢", "屋主", "平面式", [], ["河堤社區", "稀有別墅"]),
        # Normal / slightly above market listings for realistic contrast
        (0, "secondhand", "北屯昂峰惟美 精裝3房平車 屋況極佳", 37.0, 9.0, 175, 1.02, 3, 2, 2, 11, "高檔裝潢", "仲介", "平面式", [], ["近捷運", "拎包入住"]),
        (1, "new_built", "西屯達麗創世紀 視野3房平車 稀有釋出", 39.5, 9.0, 185, 0.99, 3, 2, 2, 13, "尚未裝潢", "仲介", "平面式", [], ["新成屋"]),
        (8, "secondhand", "大安敦南御所 頂樓露臺戶 頂級裝潢", 64.0, 10.5, 310, 1.03, 4, 2, 3, 19, "高檔裝潢", "仲介", "平面式", [], ["豪宅"]),
        (12, "secondhand", "板橋新巨蛋 捷運共構景觀套房 滿租中", 16.5, 0.0, 0, 0.96, 1, 1, 1, 28, "中檔裝潢", "仲介", "無", [], ["收租神器"]),
        (18, "secondhand", "竹北惠宇謙里 中高樓層朝南3房雙平車", 58.0, 18.0, 420, 0.97, 3, 2, 2, 12, "中檔裝潢", "仲介", "平面式", [], ["朝南帝王座向"]),
    ]

    for idx, item in enumerate(curated_market):
        (
            comm_idx, mtype, title, total_area, p_area, p_price, discount_mult,
            rooms, living, baths, floor, deco, role, p_type, risks, tags
        ) = item
        comm = COMMUNITIES[comm_idx]
        h_area = max(total_area - p_area, 1.0)
        target_h_unit = round(comm["base_unit"] * discount_mult, 2)
        total_price = round(target_h_unit * h_area + p_price, 0)
        orig_price = round(total_price * (1.08 if discount_mult < 0.85 else 1.0), 0)
        listed_dt = now - timedelta(hours=rng.randint(2, 240))
        floor_label = f"整棟{comm['total_floors']}F" if floor == 0 else f"{floor}F/{comm['total_floors']}F"

        listing_dict = {
            "external_id": f"MKT-2026-{1001 + idx}",
            "market_type": mtype,
            "title": title,
            "city": comm["city"],
            "district": comm["district"],
            "community_name": comm["name"],
            "address": f"{comm['addr']}{rng.randint(12, 260)}號",
            "mrt_line": comm["mrt_line"],
            "mrt_station": comm["mrt_station"],
            "mrt_distance_m": comm["mrt_dist"],
            "lat": comm["lat"],
            "lng": comm["lng"],
            "property_type": comm["type"],
            "total_price_wan": total_price,
            "original_price_wan": orig_price,
            "total_area_ping": total_area,
            "parking_area_ping": p_area,
            "parking_price_wan": p_price,
            "rooms": rooms,
            "living_rooms": living,
            "bathrooms": baths,
            "floor": floor,
            "total_floors": comm["total_floors"],
            "floor_label": floor_label,
            "age_years": comm["age"] if mtype == "secondhand" else min(comm["age"], 2.0),
            "decoration": deco,
            "source_role": role,
            "has_parking": 1 if p_type != "無" else 0,
            "parking_type": p_type,
            "has_balcony": 1 if rooms >= 2 else 0,
            "risk_flags": risks,
            "tags": tags,
            "description": f"{comm['city']}{comm['district']}「{comm['name']}」{floor_label}，{rooms}房{living}廳{baths}衛，{deco}。本系統已自動拆算車位並比對近12個月實價登錄行情，提供完整樓層與裝潢修正估價。",
            "image_url": HOUSE_IMAGES[idx % len(HOUSE_IMAGES)],
            "source_url": f"https://example.com/listing/MKT-2026-{1001 + idx}",
            "source_name": "591標準轉接" if role == "仲介" else "屋主直售管線",
            "auction_round": 0,
            "handover_status": "",
            "is_fractional": 0,
            "court_name": "",
            "case_number": "",
            "deposit_wan": 0.0,
            "auction_date": "",
        }
        val = evaluate_listing(conn, listing_dict)
        cur = conn.execute(
            """
            INSERT INTO listings (
                external_id, market_type, title, city, district, community_name, address,
                mrt_line, mrt_station, mrt_distance_m, lat, lng, property_type,
                total_price_wan, original_price_wan, total_area_ping, parking_area_ping,
                parking_price_wan, house_area_ping, raw_unit_price_wan, house_unit_price_wan,
                rooms, living_rooms, bathrooms, floor, total_floors, floor_label, age_years,
                decoration, source_role, has_parking, parking_type, has_balcony,
                risk_flags, tags, description, image_url, source_url, source_name,
                auction_round, handover_status, is_fractional, court_name, case_number,
                deposit_wan, auction_date,
                market_unit_price_wan, adjusted_market_unit_price_wan, floor_adjustment_pct,
                decoration_adjustment_wan, below_market_wan, below_market_pct,
                potential_spread_wan, investment_score, valuation_confidence, valuation_basis,
                valuation_details_json, listed_at, updated_at, is_active
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1
            )
            """,
            (
                listing_dict["external_id"], listing_dict["market_type"], listing_dict["title"],
                listing_dict["city"], listing_dict["district"], listing_dict["community_name"], listing_dict["address"],
                listing_dict["mrt_line"], listing_dict["mrt_station"], listing_dict["mrt_distance_m"],
                listing_dict["lat"], listing_dict["lng"], listing_dict["property_type"],
                listing_dict["total_price_wan"], listing_dict["original_price_wan"], listing_dict["total_area_ping"],
                listing_dict["parking_area_ping"], listing_dict["parking_price_wan"],
                val["house_area_ping"], val["raw_unit_price_wan"], val["house_unit_price_wan"],
                listing_dict["rooms"], listing_dict["living_rooms"], listing_dict["bathrooms"],
                listing_dict["floor"], listing_dict["total_floors"], listing_dict["floor_label"],
                listing_dict["age_years"], listing_dict["decoration"], listing_dict["source_role"],
                listing_dict["has_parking"], listing_dict["parking_type"], listing_dict["has_balcony"],
                json.dumps(risks, ensure_ascii=False), json.dumps(tags, ensure_ascii=False),
                listing_dict["description"], listing_dict["image_url"], listing_dict["source_url"], listing_dict["source_name"],
                0, "", 0, "", "", 0.0, "",
                val["market_unit_price_wan"], val["adjusted_market_unit_price_wan"], val["floor_adjustment_pct"],
                val["decoration_adjustment_wan"], val["below_market_wan"], val["below_market_pct"],
                val["potential_spread_wan"], val["investment_score"], val["valuation_confidence"],
                val["valuation_basis"], val["valuation_details_json"],
                listed_dt.isoformat(), listed_dt.isoformat(),
            ),
        )
        lid = cur.lastrowid
        # Initial price history
        if orig_price > total_price:
            first_dt = listed_dt - timedelta(days=5)
            conn.execute(
                "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, 0, ?, ?)",
                (lid, orig_price, round((orig_price - p_price) / h_area, 2), "首次上架開價", first_dt.isoformat()),
            )
            conn.execute(
                "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, 0, ?, ?)",
                (lid, total_price, val["house_unit_price_wan"], f"降價 -{int(orig_price - total_price)}萬", listed_dt.isoformat()),
            )
        else:
            conn.execute(
                "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, 0, ?, ?)",
                (lid, total_price, val["house_unit_price_wan"], "首次上架", listed_dt.isoformat()),
            )

    # 3. Seed Foreclosure Listings (法拍屋) - 14 rich listings across 1/2/3/應買, 點交/不點交/部分點交, full vs fractional
    curated_foreclosures = [
        (0, 2, "點交", 0, 38.5, 9.0, 170, 0.72, 3, 2, 2, 9, "北屯區 昂峰惟美 二拍點交！底價遠低實登13萬/坪", 11, ["點交空屋", "二拍破盤"]),
        (2, 3, "點交", 0, 74.0, 10.0, 190, 0.62, 4, 2, 2, 15, "西屯七期 佳茂世紀之頂 三拍點交大4房 價差破千萬", 6, ["三拍超殺", "點交"]),
        (3, 1, "點交", 0, 46.0, 9.0, 180, 0.84, 3, 2, 2, 10, "南屯惠宇大聚 一拍點交3房平車 品牌社區稀缺法拍", 18, ["一拍點交", "品牌建商"]),
        (4, 3, "部分點交", 0, 39.5, 8.8, 140, 0.65, 3, 2, 2, 5, "大里聚合發大美 三拍部分點交 門檻超低", 9, ["三拍", "低總價"]),
        (8, 2, "點交", 0, 52.0, 10.0, 300, 0.76, 3, 2, 2, 12, "大安區敦南御所 二拍點交豪宅 每坪低於行情逾28萬", 14, ["大安區點交", "二拍"]),
        (10, 3, "點交", 0, 55.0, 10.0, 250, 0.66, 3, 2, 2, 16, "內湖長虹天璽 三拍點交景觀戶 投資客必盯標的", 5, ["三拍點交", "高價差"]),
        (11, 4, "不點交", 1, 28.0, 0.0, 0, 0.52, 3, 2, 1, 4, "文山區萬隆美寓 應買程序（持分1/2・不點交）", 22, ["應買程序"]),
        (12, 2, "點交", 0, 30.0, 0.0, 0, 0.74, 2, 1, 1, 24, "板橋新巨蛋 二拍點交高樓2房 捷運共構極具流通性", 8, ["捷運共構", "二拍點交"]),
        (13, 2, "點交", 0, 42.0, 9.0, 210, 0.75, 3, 2, 2, 7, "新店央北波爾多 二拍點交新成屋法拍 屋況新免大修", 12, ["新屋法拍", "點交"]),
        (16, 3, "點交", 0, 45.0, 9.5, 185, 0.64, 3, 2, 2, 11, "桃園青埔 威均青塘園 三拍點交3房平車 破盤釋出", 4, ["三拍破盤", "近機捷"]),
        (18, 2, "點交", 0, 47.0, 9.5, 200, 0.73, 3, 2, 2, 10, "竹北高鐵 惠宇謙里 二拍點交 竹科熱門搶手社區", 10, ["二拍點交", "竹北高鐵"]),
        (20, 2, "不點交", 0, 31.5, 8.2, 140, 0.68, 2, 1, 1, 18, "台南安平 愛琴海海景戶 二拍不點交（租約排除中）", 15, ["海景戶"]),
        (22, 3, "點交", 0, 64.0, 10.5, 210, 0.63, 4, 2, 2, 14, "高雄美術館 京城美術皇居 三拍點交大4房 潛在價差驚人", 7, ["三拍點交", "美術館"]),
        (24, 2, "點交", 0, 62.0, 0.0, 0, 0.71, 4, 2, 3, 0, "高雄三民 河堤美墅 二拍點交稀有透天別墅", 19, ["別墅法拍", "點交"]),
    ]

    round_labels = {1: "一拍", 2: "二拍", 3: "三拍", 4: "應買"}
    for idx, fitem in enumerate(curated_foreclosures):
        (
            comm_idx, a_round, handover, is_frac, total_area, p_area, p_price,
            discount_mult, rooms, living, baths, floor, title, days_until, tags
        ) = fitem
        comm = COMMUNITIES[comm_idx]
        h_area = max(total_area - p_area, 1.0)
        target_h_unit = round(comm["base_unit"] * discount_mult, 2)
        total_price = round(target_h_unit * h_area + p_price, 0)
        # Estimate round-1 original base price (each round is ~0.8x)
        r1_price = round(total_price / (0.8 ** max(a_round - 1, 0)), 0)
        deposit = round(total_price * 0.2, 0)
        auction_date = (now + timedelta(days=days_until)).strftime("%Y-%m-%d")
        listed_dt = now - timedelta(hours=rng.randint(3, 168))
        floor_label = f"整棟{comm['total_floors']}F" if floor == 0 else f"{floor}F/{comm['total_floors']}F"

        risks = []
        if handover == "不點交":
            risks.append("不點交")
        if is_frac:
            risks.append("持分")

        court = COURTS.get(comm["city"], "臺灣地方法院")
        case_no = f"115年度司執字第{30210 + idx * 713}號"

        listing_dict = {
            "external_id": f"FCL-2026-{2001 + idx}",
            "market_type": "foreclosure",
            "title": title,
            "city": comm["city"],
            "district": comm["district"],
            "community_name": comm["name"],
            "address": f"{comm['addr']}{rng.randint(15, 290)}號",
            "mrt_line": comm["mrt_line"],
            "mrt_station": comm["mrt_station"],
            "mrt_distance_m": comm["mrt_dist"],
            "lat": comm["lat"],
            "lng": comm["lng"],
            "property_type": comm["type"],
            "total_price_wan": total_price,
            "original_price_wan": r1_price,
            "total_area_ping": total_area,
            "parking_area_ping": p_area,
            "parking_price_wan": p_price,
            "rooms": rooms,
            "living_rooms": living,
            "bathrooms": baths,
            "floor": floor,
            "total_floors": comm["total_floors"],
            "floor_label": floor_label,
            "age_years": comm["age"],
            "decoration": "尚未裝潢",
            "source_role": "法院",
            "has_parking": 1 if p_area > 0 else 0,
            "parking_type": "平面式" if p_area > 0 else "無",
            "has_balcony": 1,
            "risk_flags": risks,
            "tags": tags,
            "description": f"{court}公告法拍案件（案號：{case_no}），目前為「{round_labels[a_round]}」，點交狀態：{handover}，保證金 {int(deposit)} 萬，預計開標日 {auction_date}。",
            "image_url": HOUSE_IMAGES[(idx + 3) % len(HOUSE_IMAGES)],
            "source_url": f"https://aomp109.judicial.gov.tw/judbp/wkw/WHD1A02.htm?case={2001 + idx}",
            "source_name": "司法院法拍公開資料",
            "auction_round": a_round,
            "handover_status": handover,
            "is_fractional": is_frac,
            "court_name": court,
            "case_number": case_no,
            "deposit_wan": deposit,
            "auction_date": auction_date,
        }
        val = evaluate_listing(conn, listing_dict)
        cur = conn.execute(
            """
            INSERT INTO listings (
                external_id, market_type, title, city, district, community_name, address,
                mrt_line, mrt_station, mrt_distance_m, lat, lng, property_type,
                total_price_wan, original_price_wan, total_area_ping, parking_area_ping,
                parking_price_wan, house_area_ping, raw_unit_price_wan, house_unit_price_wan,
                rooms, living_rooms, bathrooms, floor, total_floors, floor_label, age_years,
                decoration, source_role, has_parking, parking_type, has_balcony,
                risk_flags, tags, description, image_url, source_url, source_name,
                auction_round, handover_status, is_fractional, court_name, case_number,
                deposit_wan, auction_date,
                market_unit_price_wan, adjusted_market_unit_price_wan, floor_adjustment_pct,
                decoration_adjustment_wan, below_market_wan, below_market_pct,
                potential_spread_wan, investment_score, valuation_confidence, valuation_basis,
                valuation_details_json, listed_at, updated_at, is_active
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1
            )
            """,
            (
                listing_dict["external_id"], listing_dict["market_type"], listing_dict["title"],
                listing_dict["city"], listing_dict["district"], listing_dict["community_name"], listing_dict["address"],
                listing_dict["mrt_line"], listing_dict["mrt_station"], listing_dict["mrt_distance_m"],
                listing_dict["lat"], listing_dict["lng"], listing_dict["property_type"],
                listing_dict["total_price_wan"], listing_dict["original_price_wan"], listing_dict["total_area_ping"],
                listing_dict["parking_area_ping"], listing_dict["parking_price_wan"],
                val["house_area_ping"], val["raw_unit_price_wan"], val["house_unit_price_wan"],
                listing_dict["rooms"], listing_dict["living_rooms"], listing_dict["bathrooms"],
                listing_dict["floor"], listing_dict["total_floors"], listing_dict["floor_label"],
                listing_dict["age_years"], listing_dict["decoration"], listing_dict["source_role"],
                listing_dict["has_parking"], listing_dict["parking_type"], listing_dict["has_balcony"],
                json.dumps(risks, ensure_ascii=False), json.dumps(tags, ensure_ascii=False),
                listing_dict["description"], listing_dict["image_url"], listing_dict["source_url"], listing_dict["source_name"],
                a_round, handover, is_frac, court, case_no, deposit, auction_date,
                val["market_unit_price_wan"], val["adjusted_market_unit_price_wan"], val["floor_adjustment_pct"],
                val["decoration_adjustment_wan"], val["below_market_wan"], val["below_market_pct"],
                val["potential_spread_wan"], val["investment_score"], val["valuation_confidence"],
                val["valuation_basis"], val["valuation_details_json"],
                listed_dt.isoformat(), listed_dt.isoformat(),
            ),
        )
        lid = cur.lastrowid
        # Build auction round history
        for r_step in range(1, a_round + 1):
            step_price = round(r1_price * (0.8 ** (r_step - 1)), 0)
            if r_step == a_round:
                step_price = total_price
            step_dt = listed_dt - timedelta(days=(a_round - r_step) * 28)
            conn.execute(
                "INSERT INTO price_history (listing_id, price_wan, unit_price_wan, auction_round, event_label, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
                (lid, step_price, round((step_price - p_price) / h_area, 2), r_step, f"{round_labels[r_step]}公告底價", step_dt.isoformat()),
            )

    # 4. Seed 2 default Watch Rules ("低價監控雷達") + 2 initial unread notifications
    default_rules = [
        (
            "台中破盤雷達（低於實登 8 萬/坪以上）",
            "market",
            json.dumps({
                "city": "台中市",
                "bargain_mode": "wan",
                "min_below_market_wan": 8,
                "exclude_special_risks": True,
            }, ensure_ascii=False),
        ),
        (
            "全台點交法拍三拍／二拍撿漏（低於行情 10 萬/坪）",
            "foreclosure",
            json.dumps({
                "bargain_mode": "wan",
                "min_below_market_wan": 10,
                "auction_rounds": [2, 3],
                "handover_statuses": ["點交"],
                "exclude_fractional": True,
            }, ensure_ascii=False),
        ),
    ]
    for name, tab, fjson in default_rules:
        conn.execute(
            "INSERT INTO watch_rules (name, tab, filters_json, is_enabled, sound_enabled, browser_notify, last_triggered_at, trigger_count, created_at) VALUES (?, ?, ?, 1, 1, 1, ?, 1, ?)",
            (name, tab, fjson, now.isoformat(), now.isoformat()),
        )

    # Seed 2 sample notifications pointing to top bargains
    top_mkt = conn.execute("SELECT * FROM listings WHERE market_type != 'foreclosure' ORDER BY below_market_wan DESC LIMIT 1").fetchone()
    top_fcl = conn.execute("SELECT * FROM listings WHERE market_type = 'foreclosure' AND handover_status = '點交' ORDER BY below_market_wan DESC LIMIT 1").fetchone()
    if top_mkt:
        conn.execute(
            """
            INSERT INTO notifications (rule_id, rule_name, listing_id, event_type, title, message, price_wan, prev_price_wan, below_market_wan, below_market_pct, potential_spread_wan, investment_score, is_read, created_at)
            VALUES (1, ?, ?, 'new_bargain', ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                "台中破盤雷達（低於實登 8 萬/坪以上）",
                top_mkt["id"],
                f"🔥 破盤新上架：{top_mkt['city']}{top_mkt['district']} {top_mkt['community_name']}",
                f"純屋單價 {top_mkt['house_unit_price_wan']}萬/坪，低於修正行情 {top_mkt['below_market_wan']}萬/坪（-{top_mkt['below_market_pct']}%），預估潛在價差 {top_mkt['potential_spread_wan']}萬！",
                top_mkt["total_price_wan"], top_mkt["original_price_wan"],
                top_mkt["below_market_wan"], top_mkt["below_market_pct"],
                top_mkt["potential_spread_wan"], top_mkt["investment_score"],
                (now - timedelta(minutes=18)).isoformat(),
            ),
        )
        conn.execute(
            "INSERT OR IGNORE INTO rule_notified_listings (rule_id, listing_id, last_notified_price_wan, last_notified_round, notified_at) VALUES (1, ?, ?, 0, ?)",
            (top_mkt["id"], top_mkt["total_price_wan"], now.isoformat()),
        )

    if top_fcl:
        conn.execute(
            """
            INSERT INTO notifications (rule_id, rule_name, listing_id, event_type, title, message, price_wan, prev_price_wan, below_market_wan, below_market_pct, potential_spread_wan, investment_score, is_read, created_at)
            VALUES (2, ?, ?, 'next_round', ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                "全台點交法拍三拍／二拍撿漏（低於行情 10 萬/坪）",
                top_fcl["id"],
                f"⚖️ 法拍點交低價釋出：{top_fcl['city']}{top_fcl['district']} {top_fcl['community_name']}",
                f"底價 {int(top_fcl['total_price_wan'])}萬（{top_fcl['house_unit_price_wan']}萬/坪），低於實登行情 {top_fcl['below_market_wan']}萬/坪（-{top_fcl['below_market_pct']}%），投資評分 {top_fcl['investment_score']} 分。",
                top_fcl["total_price_wan"], top_fcl["original_price_wan"],
                top_fcl["below_market_wan"], top_fcl["below_market_pct"],
                top_fcl["potential_spread_wan"], top_fcl["investment_score"],
                (now - timedelta(minutes=6)).isoformat(),
            ),
        )
        conn.execute(
            "INSERT OR IGNORE INTO rule_notified_listings (rule_id, listing_id, last_notified_price_wan, last_notified_round, notified_at) VALUES (2, ?, ?, ?, ?)",
            (top_fcl["id"], top_fcl["total_price_wan"], top_fcl["auction_round"], now.isoformat()),
        )
