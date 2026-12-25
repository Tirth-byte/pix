# Real Public Datasets Used on the Pix Website

All charts on this website use real, publicly released datasets with zero invented or interpolated values. All files downloaded on **2026-12-25**.

## 1. `nfhs5_tfr.csv` — Total Fertility Rate by State & UT (India)
- **Indicator:** `22. Total fertility rate (children per woman)` — NFHS-5 Total
- **Coverage:** 36 states & UTs (official India total: `2.0`)
- **Primary source:** National Family Health Survey-5 (NFHS-5), 2019–21, MoHFW & IIPS, Government of India
- **URL:** `https://raw.githubusercontent.com/pratapvardhan/NFHS-5/master/NFHS-5-States.csv`
- **Year / Unit:** 2019–21 · children per woman
- **Reuse:** Official Government of India survey summary statistics.

## 2. `nfhs5_women_literacy.csv` — Women's Literacy Rate by State & UT (India)
- **Indicator:** `14. Women who are literate4 (%)` — NFHS-5 Total
- **Coverage:** 36 states & UTs (official India total: `71.5%`)
- **Primary source:** National Family Health Survey-5 (NFHS-5), 2019–21, MoHFW & IIPS, Government of India
- **URL:** `https://raw.githubusercontent.com/pratapvardhan/NFHS-5/master/NFHS-5-States.csv`
- **Year / Unit:** 2019–21 · percent (%)
- **Reuse:** Official Government of India survey summary statistics.

## 3. `wb_gdp_2024.csv` — Top 12 Economies by GDP (current US$)
- **Indicator:** `NY.GDP.MKTP.CD`
- **Source:** World Bank Open Data API (`https://api.worldbank.org/v2/country/all/indicator/NY.GDP.MKTP.CD?format=json&date=2024`)
- **Year / Unit:** 2024 · current US dollars
- **License:** CC BY 4.0 (World Bank Open Data)

## 4. `wb_pop_2024.csv` — Top 12 Countries by Population
- **Indicator:** `SP.POP.TOTL`
- **Source:** World Bank Open Data API (`https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?format=json&date=2024`)
- **Year / Unit:** 2024 · people
- **License:** CC BY 4.0 (World Bank Open Data)

## 5. `wb_india_sectors_2024.csv` — India GDP Composition by Sector
- **Indicators:** `NV.AGR.TOTL.ZS` (Agriculture), `NV.IND.TOTL.ZS` (Industry), `NV.SRV.TOTL.ZS` (Services); `Net taxes & other` = `100 - sum(value added)` residual reconciling factor-cost value added to market-price GDP.
- **Source:** World Bank Open Data API (`https://api.worldbank.org/v2/country/IND/indicator/...`)
- **Year / Unit:** 2024 · percent of GDP (%)
- **License:** CC BY 4.0 (World Bank Open Data)
