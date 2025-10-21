-- Supabase Database Schema for Wyckoff Analysis
-- Run this SQL in Supabase Dashboard → SQL Editor

-- Create stocks table
CREATE TABLE IF NOT EXISTS stocks (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(10) UNIQUE NOT NULL,
    name VARCHAR(100),
    sector VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Create analysis_results table
CREATE TABLE IF NOT EXISTS analysis_results (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(10) NOT NULL,
    analysis_date DATE NOT NULL,
    wyckoff_phase VARCHAR(50),
    event_score DECIMAL(5,2),
    risk_level VARCHAR(20),
    tr_confidence DECIMAL(5,2),
    tr_low DECIMAL(10,2),
    tr_high DECIMAL(10,2),
    last_close DECIMAL(10,2),
    market_regime JSONB,
    recommendations JSONB,
    phase_history JSONB,
    analysis_data JSONB,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(symbol, analysis_date)
);

-- Create dashboard_data table
CREATE TABLE IF NOT EXISTS dashboard_data (
    id SERIAL PRIMARY KEY,
    data_type VARCHAR(50) NOT NULL,
    data_content JSONB NOT NULL,
    last_updated TIMESTAMP DEFAULT NOW(),
    UNIQUE(data_type)
);

-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_analysis_results_symbol ON analysis_results(symbol);
CREATE INDEX IF NOT EXISTS idx_analysis_results_date ON analysis_results(analysis_date);
CREATE INDEX IF NOT EXISTS idx_analysis_results_phase ON analysis_results(wyckoff_phase);
CREATE INDEX IF NOT EXISTS idx_dashboard_data_type ON dashboard_data(data_type);

-- Enable Row Level Security (RLS)
ALTER TABLE stocks ENABLE ROW LEVEL SECURITY;
ALTER TABLE analysis_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE dashboard_data ENABLE ROW LEVEL SECURITY;

-- Create RLS policies for public read access
CREATE POLICY "Allow public read access on stocks" ON stocks
    FOR SELECT USING (true);

CREATE POLICY "Allow public read access on analysis_results" ON analysis_results
    FOR SELECT USING (true);

CREATE POLICY "Allow public read access on dashboard_data" ON dashboard_data
    FOR SELECT USING (true);

-- Create RLS policies for service role full access
CREATE POLICY "Allow service role full access on stocks" ON stocks
    FOR ALL USING (auth.role() = 'service_role');

CREATE POLICY "Allow service role full access on analysis_results" ON analysis_results
    FOR ALL USING (auth.role() = 'service_role');

CREATE POLICY "Allow service role full access on dashboard_data" ON dashboard_data
    FOR ALL USING (auth.role() = 'service_role');

-- Insert sample stock data
INSERT INTO stocks (symbol, name, sector) VALUES
    ('VCB', 'Vietcombank', 'Banking'),
    ('VIC', 'Vingroup', 'Real Estate'),
    ('VHM', 'Vinhomes', 'Real Estate'),
    ('HPG', 'Hoa Phat Group', 'Steel'),
    ('MSN', 'Masan Group', 'Consumer Goods')
ON CONFLICT (symbol) DO NOTHING;

-- Create a function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create triggers to automatically update updated_at
CREATE TRIGGER update_stocks_updated_at BEFORE UPDATE ON stocks
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_analysis_results_updated_at BEFORE UPDATE ON analysis_results
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Grant necessary permissions
GRANT USAGE ON SCHEMA public TO anon, authenticated;
GRANT ALL ON ALL TABLES IN SCHEMA public TO anon, authenticated;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO anon, authenticated;

-- Success message
SELECT 'Wyckoff Analysis database schema created successfully!' as message;

