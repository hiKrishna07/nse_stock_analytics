CREATE DATABASE IF NOT EXISTS nse_analytics;
USE nse_analytics;

-- 1. Table for Advance and Decline data
CREATE TABLE IF NOT EXISTS daily_stock_prices(
	trade_date DATE NOT NULL,
    symbol VARCHAR(50) NOT NULL,
    series VARCHAR(50) NOT NULL,
    identifier VARCHAR(100),
    market_type VARCHAR(5),
    pchange DECIMAL(8, 2),
    abs_change DECIMAL(12,2),
    previous_close DECIMAL(12,2),
    last_price DECIMAL(12,2),
    total_traded_volume DECIMAL(20,2),
    issued_cap BIGINT,
    total_traded_value DECIMAL(25,2),
    total_market_cap DECIMAL(25,2),
    PRIMARY KEY (trade_date, symbol, series)
);
-- 2. Table for Large Institutional Bulk/Block Deals 
CREATE TABLE IF NOT EXISTS bulk_block_deals (
    id INT AUTO_INCREMENT PRIMARY KEY,
    deal_date DATE NOT NULL,
    symbol VARCHAR(50) NOT NULL,
    company_name VARCHAR(255),
    client_name VARCHAR(255),
    buy_sell VARCHAR(10),
    quantity BIGINT,
    watp DECIMAL(12, 2),
    INDEX idx_deal_lookup (deal_date, symbol)
);
-- 3. Table for Broad and Sectoral Indices 
CREATE TABLE IF NOT EXISTS daily_index_prices (
    trade_date DATE NOT NULL,
    index_name VARCHAR(100) NOT NULL,
    index_symbol VARCHAR(100) NOT NULL,
    index_key VARCHAR(100),             -- Identifies 'SECTORAL INDICES' vs 'BROAD MARKET INDICES'
    last_price DECIMAL(12, 2),
    percent_change DECIMAL(8, 2),
    open_price DECIMAL(12, 2),
    high_price DECIMAL(12, 2),
    low_price DECIMAL(12, 2),
    previous_close DECIMAL(12, 2),
    declines INT,
    advances INT,
    unchanged INT,
    PRIMARY KEY (trade_date, index_symbol)
);
-- 4. Table for 2-Week High Volume Breakout Anomalies
CREATE TABLE IF NOT EXISTS volume_gainers (
    trade_date DATE NOT NULL,
    symbol VARCHAR(50) NOT NULL,
    company_name VARCHAR(255),
    volume BIGINT,
    week1_avg_volume DECIMAL(20, 2),
    week1_vol_change DECIMAL(12, 4),
    week2_avg_volume DECIMAL(20, 2),
    week2_vol_change DECIMAL(12, 4),
    ltp DECIMAL(12, 2),
    pchange DECIMAL(8, 2),
    turnover DECIMAL(25, 2),
    PRIMARY KEY (trade_date, symbol)
);