import os
import json
import glob
import pandas as pd
from datetime import datetime
from sqlalchemy import create_engine, text
import urllib.parse

# 1. Database Connection Configuration
DB_USER = "root"
DB_PASSWORD = os.getenv('password')
DB_HOST = "localhost"
DB_PORT = "3306"
DB_NAME = "nse_analytics"

encoded_password = urllib.parse.quote_plus(DB_PASSWORD)
DB_URI = f"mysql+pymysql://{DB_USER}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DB_URI)

def parse_date_safely(date_str):
    """Cleans string timestamps like '01-Jun-2026 16:00:00' into standard YYYY-MM-DD."""
    cleaned = date_str.split(" ")[0].strip()
    return datetime.strptime(cleaned, "%d-%b-%Y").date()

def extract_date_from_filename(filename):
    """Extracts date from standard filename format (e.g., 'advance_analysis_2026-06-10.json')."""
    try:
        base = os.path.basename(filename)
        date_part = base.split("_")[-1].replace(".json", "")
        return datetime.strptime(date_part, "%Y-%m-%d").date()
    except Exception:
        return datetime.today().date()

def load_stock_prices():
    """Combines Advance and Decline data day-by-day and upserts cleanly into MySQL."""
    advance_files = glob.glob("data/raw/ADVANCE/*.json")
    decline_files = glob.glob("data/raw/DECLINE/*.json")
    
    all_dates = set()
    for f in advance_files: all_dates.add(extract_date_from_filename(f))
    for f in decline_files: all_dates.add(extract_date_from_filename(f))
        
    for t_date in sorted(all_dates):
        date_str = t_date.strftime("%Y-%m-%d")
        combined_records = []
        
        adv_match = glob.glob(f"data/raw/ADVANCE/*_{date_str}.json")
        if adv_match:
            with open(adv_match[0], "r", encoding="utf-8") as f:
                content = json.load(f)
                for item in content.get("advance", {}).get("data", []):
                    item["trade_date"] = t_date
                    combined_records.append(item)
                    
        dec_match = glob.glob(f"data/raw/DECLINE/*_{date_str}.json")
        if dec_match:
            with open(dec_match[0], "r", encoding="utf-8") as f:
                content = json.load(f)
                for item in content.get("decline", {}).get("data", []):
                    item["trade_date"] = t_date
                    combined_records.append(item)
                    
        if combined_records:
            df = pd.DataFrame(combined_records)
            df.rename(columns={
                "change": "abs_change", 
                "basePrice": "base_price", 
                "previousClose": "previous_close", 
                "lastPrice": "last_price", 
                "totalTradedVolume": "total_traded_volume", 
                "issuedCap": "issued_cap", 
                "totalTradedValue": "total_traded_value", 
                "totalMarketCap": "total_market_cap", 
                "marketType": "market_type"
            }, inplace=True, errors="ignore")
            
            columns_to_keep = ["trade_date", "symbol", "series", "identifier", "market_type", "pchange", "abs_change", "previous_close", "last_price", "total_traded_volume", "issued_cap", "total_traded_value", "total_market_cap"]
            df = df[[col for col in columns_to_keep if col in df.columns]]
            df.drop_duplicates(subset=["trade_date", "symbol", "series"], inplace=True)
            
            with engine.begin() as conn:
                conn.execute(text(f"DELETE FROM daily_stock_prices WHERE trade_date = '{date_str}'"))
            
            df.to_sql("daily_stock_prices", con=engine, if_exists="append", index=False)
            print(f"✔ Cleanly upserted {len(df)} combined stock records for date: {date_str}")

def load_large_deals():
    """Processes large block/bulk institution placements with strict column safety filters."""
    for file_path in glob.glob("data/raw/DEALS/*.json"):
        t_date = extract_date_from_filename(file_path)
        date_str = t_date.strftime("%Y-%m-%d")
        
        with open(file_path, "r", encoding="utf-8") as f:
            content = json.load(f)
            deals = content.get("BULK_DEALS_DATA", [])
            if not deals: continue
                
            df = pd.DataFrame(deals)
            df["deal_date"] = df["date"].apply(parse_date_safely)
            df.rename(columns={"buySell": "buy_sell", "clientName": "client_name", "name": "company_name", "qty": "quantity"}, inplace=True)
            
            # DEFENSIVE FILTER: Only transmit columns that are guaranteed to exist safely
            core_visual_columns = ["deal_date", "symbol", "company_name", "client_name", "buy_sell", "quantity", "watp"]
            df = df[[col for col in core_visual_columns if col in df.columns]]
            
            with engine.begin() as conn:
                conn.execute(text(f"DELETE FROM bulk_block_deals WHERE deal_date = '{date_str}'"))
                
            df.to_sql("bulk_block_deals", con=engine, if_exists="append", index=False)
            print(f"✔ Cleanly upserted {len(df)} institutional block deals for date: {date_str}")

def load_sectoral_indices():
    """Processes system indices day-by-day to back your heatmap."""
    for file_path in glob.glob("data/raw/SECTORAL/*.json"):
        t_date = extract_date_from_filename(file_path)
        date_str = t_date.strftime("%Y-%m-%d")
        
        with open(file_path, "r", encoding="utf-8") as f:
            content = json.load(f)
            data_list = content.get("data", [])
            if not data_list: continue
                
            df = pd.DataFrame(data_list)
            df["trade_date"] = t_date
            df.rename(columns={"index": "index_name", "indexSymbol": "index_symbol", "key": "index_key",
                               "last": "last_price", "percentChange": "percent_change", "open": "open_price",
                               "high": "high_price", "low": "low_price", "previousClose": "previous_close"}, inplace=True)
            
            selected_cols = ["trade_date", "index_name", "index_symbol", "index_key", "last_price", "percent_change", "open_price", "high_price", "low_price", "previous_close", "declines", "advances", "unchanged"]
            df = df[[col for col in selected_cols if col in df.columns]]
            df.drop_duplicates(subset=["trade_date", "index_symbol"], inplace=True)
            
            with engine.begin() as conn:
                conn.execute(text(f"DELETE FROM daily_index_prices WHERE trade_date = '{date_str}'"))
                
            df.to_sql("daily_index_prices", con=engine, if_exists="append", index=False)
            print(f"✔ Cleanly upserted {len(df)} index tracking rows for date: {date_str}")

def load_volume_gainers():
    """Processes 2-week volume breakouts with safety filtering."""
    for file_path in glob.glob("data/raw/VG/*.json"):
        t_date = extract_date_from_filename(file_path)
        date_str = t_date.strftime("%Y-%m-%d")
        
        with open(file_path, "r", encoding="utf-8") as f:
            content = json.load(f)
            data_list = content.get("data", [])
            if not data_list: continue
                
            df = pd.DataFrame(data_list)
            df["trade_date"] = t_date
            df.rename(columns={"companyName": "company_name", "week1AvgVolume": "week1_avg_volume",
                               "week1volChange": "week1_vol_change", "week2AvgVolume": "week2_avg_volume",
                               "week2volChange": "week2_vol_change", "pChange": "pchange"}, inplace=True)
            
            # DEFENSIVE FILTER: Keep only explicit schema elements
            volume_cols = ["trade_date", "symbol", "company_name", "volume", "week1_avg_volume", "week1_vol_change", "week2_avg_volume", "week2_vol_change", "ltp", "pchange", "turnover"]
            df = df[[col for col in volume_cols if col in df.columns]]
            df.drop_duplicates(subset=["trade_date", "symbol"], inplace=True)
            
            with engine.begin() as conn:
                conn.execute(text(f"DELETE FROM volume_gainers WHERE trade_date = '{date_str}'"))
                
            df.to_sql("volume_gainers", con=engine, if_exists="append", index=False)
            print(f"✔ Cleanly upserted {len(df)} heavy volume breakout listings for date: {date_str}")

if __name__ == "__main__":
    print("🚀 Initiating secure local daily-overwrite NSE data processing pipeline...")
    load_stock_prices()
    load_large_deals()
    load_sectoral_indices()
    load_volume_gainers()
    print("🏁 Pipeline processing complete. All historical data synchronized perfectly.")