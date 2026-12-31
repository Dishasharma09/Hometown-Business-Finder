# Jind Home Town Business Finder

Week 2, ReadyNest Corp Winter Internship 2026-27 (Data Analytics).

**Website:** https://dishasharma09.github.io/Hometown-Business-Finder/Jind_Website/

**Live app:** https://hometown-business-finder.streamlit.app/

Which businesses in Jind, Haryana need a website? Google Maps listings fetched through SerpApi on 2026-12-31.

## Key findings
- 142 of 215 listings (66%) have no website of their own.
- Highest gap: restaurants (89%). Lowest: schools (35%).
- Median reviews are 98 with a website and 30 without. This is an association, not proof of cause.
- 33 businesses have a 4.5+ rating and 50+ reviews but no website.
- 122 businesses without a website have a phone number.

## Features
Overview, insights, map, market gaps, lead tracker, pitch builder, visit planner and downloads.

## Repository structure
    app.py                  Streamlit dashboard
    fetch_data.py           Data collection and cleaning
    jind_businesses.csv     Clean data
    requirements.txt
    Documentation/          Planning, data dictionary, cleaning, metrics
    Notebooks/              Initial data check
    Reports/                Data check report and final report

## Run
    pip install -r requirements.txt
    streamlit run app.py

## Limitations
- Real Google Maps data, but not every business in Jind (about 20 results per search).
- A missing website on the listing does not prove the business has none.
