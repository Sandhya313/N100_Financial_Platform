-- Nifty100 Financial Platform - Exploratory SQL Queries

-- 1. Verify total company count (Exit Criteria: must equal 92)
SELECT COUNT(*) AS total_companies FROM companies;

-- 2. Check row counts for all 12 tables in the database
SELECT 'companies' AS table_name, COUNT(*) AS row_count FROM companies
UNION ALL
SELECT 'sectors', COUNT(*) FROM sectors
UNION ALL
SELECT 'peer_groups', COUNT(*) FROM peer_groups
UNION ALL
SELECT 'profitandloss', COUNT(*) FROM profitandloss
UNION ALL
SELECT 'balancesheet', COUNT(*) FROM balancesheet
UNION ALL
SELECT 'cashflow', COUNT(*) FROM cashflow
UNION ALL
SELECT 'financial_ratios', COUNT(*) FROM financial_ratios
UNION ALL
SELECT 'market_cap', COUNT(*) FROM market_cap
UNION ALL
SELECT 'documents', COUNT(*) FROM documents
UNION ALL
SELECT 'prosandcons', COUNT(*) FROM prosandcons
UNION ALL
SELECT 'analysis', COUNT(*) FROM analysis
UNION ALL
SELECT 'stock_prices', COUNT(*) FROM stock_prices;

-- 3. Top 10 companies by book value
SELECT id, company_name, book_value 
FROM companies 
ORDER BY book_value DESC 
LIMIT 10;

-- 4. Find the company with the highest operating profit in 2024
SELECT company_id, operating_profit 
FROM profitandloss 
WHERE year = 2024 
ORDER BY operating_profit DESC 
LIMIT 1;

-- 5. Sector-wise total index weight and company count
SELECT broad_sector, COUNT(company_id) AS company_count, SUM(index_weight_pct) AS total_weight
FROM sectors
GROUP BY broad_sector
ORDER BY total_weight DESC;

-- 6. Check for foreign key integrity issues (should return 0 rows)
-- In SQLite, we can also check using PRAGMA foreign_key_check;
SELECT 'FK check in profitandloss' AS test, COUNT(*) AS violations FROM profitandloss WHERE company_id NOT IN (SELECT id FROM companies)
UNION ALL
SELECT 'FK check in balancesheet', COUNT(*) FROM balancesheet WHERE company_id NOT IN (SELECT id FROM companies)
UNION ALL
SELECT 'FK check in cashflow', COUNT(*) FROM cashflow WHERE company_id NOT IN (SELECT id FROM companies)
UNION ALL
SELECT 'FK check in sectors', COUNT(*) FROM sectors WHERE company_id NOT IN (SELECT id FROM companies);

-- 7. Find companies with less than 5 years of profit & loss coverage (corresponds to DQ-15)
SELECT company_id, COUNT(DISTINCT year) AS years_count
FROM profitandloss
GROUP BY company_id
HAVING years_count < 5;

-- 8. Average debt-to-equity ratio by broad sector for the latest year (2024)
SELECT s.broad_sector, ROUND(AVG(fr.debt_to_equity), 2) AS avg_debt_to_equity
FROM sectors s
JOIN financial_ratios fr ON s.company_id = fr.company_id
WHERE fr.year = 2024
GROUP BY s.broad_sector
ORDER BY avg_debt_to_equity DESC;

-- 9. Average index weight and company count by market capitalization category
SELECT market_cap_category, COUNT(company_id) AS company_count, ROUND(AVG(index_weight_pct), 2) AS avg_weight
FROM sectors
GROUP BY market_cap_category
ORDER BY avg_weight DESC;

-- 10. List top 5 companies by Compounded Sales Growth (from analysis table)
-- Note: analysis table holds formatted text metrics like '10 Years: 15%' or '5 Years: 18%'
SELECT company_id, compounded_sales_growth, compounded_profit_growth, roe
FROM analysis
ORDER BY company_id
LIMIT 5;
