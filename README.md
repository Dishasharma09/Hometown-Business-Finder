# Jind Business Finder

Week 2, ReadyNest Winter Internship 2026-27 (Data Analytics).

Which businesses in Jind, Haryana need a website? Google Maps listings were fetched through SerpApi, cleaned with Pandas and shown in a Streamlit dashboard.

## Method
1. `fetch_data.py` runs one Google Maps search for each of 12 categories.
2. Cleaning: duplicates removed, results more than 12 km from the city centre dropped, social media and booking pages not counted as a website.
3. Lead score = 10 x ln(1 + reviews) + 5 x rating + 20 if a phone number is listed.

## Run
    pip install -r requirements.txt
    streamlit run app.py

## Limitations
- This is real data fetched live from Google Maps, but it does not cover every business in Jind (about 20 results per search).
- A missing website on Google Maps does not prove the business has none.
- Categories come from the search used to find each place.
