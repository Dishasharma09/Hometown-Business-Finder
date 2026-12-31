"""Fetch live Google Maps businesses in Jind through SerpApi, then clean them."""
import os
from datetime import date
from getpass import getpass

import numpy as np
import pandas as pd
import requests

CENTER = (29.3162, 76.3141)  # Jind city
RADIUS_KM = 12
CATEGORIES = ["schools", "colleges", "coaching institutes", "hospitals", "clinics", "hotels",
              "restaurants", "gyms", "clothing stores", "electronics stores",
              "furniture stores", "car dealers"]  # one search each

def fetch(key):
    rows = []
    for category in CATEGORIES:
        params = {"engine": "google_maps", "type": "search", "q": f"{category} in Jind, Haryana",
                  "ll": f"@{CENTER[0]},{CENTER[1]},13z", "hl": "en", "api_key": key}
        data = requests.get("https://serpapi.com/search.json", params=params, timeout=60).json()
        if "error" in data:
            print(category, "->", data["error"])
            continue
        found = data.get("local_results", [])
        print(f"{category}: {len(found)}")
        for p in found:
            gps = p.get("gps_coordinates", {})
            rows.append({"place_id": p.get("place_id"), "name": p.get("title"), "category": category,
                         "address": p.get("address"), "phone": p.get("phone"), "website": p.get("website"),
                         "latitude": gps.get("latitude"), "longitude": gps.get("longitude"),
                         "rating": p.get("rating"), "reviews": p.get("reviews")})
    return pd.DataFrame(rows)

def clean(df):
    print("Raw rows:", len(df))
    df = df.dropna(subset=["name", "latitude", "longitude"]).copy()
    for c in ["name", "address", "phone", "website"]:
        df[c] = df[c].astype("string").str.strip()
    df = df.drop_duplicates(subset="place_id")
    key = df["name"].str.lower().str.replace(r"\W", "", regex=True)
    df = df[~(key + df["phone"].fillna(df["address"]).fillna("")).duplicated()]
    lat, lon = np.radians(df["latitude"]), np.radians(df["longitude"])
    lat0, lon0 = np.radians(CENTER)
    a = np.sin((lat - lat0) / 2) ** 2 + np.cos(lat0) * np.cos(lat) * np.sin((lon - lon0) / 2) ** 2
    df["distance_km"] = (12742 * np.arcsin(np.sqrt(a))).round(1)
    df = df[df["distance_km"] <= RADIUS_KM].copy()
    # A social media or directory page is not the business's own website
    own = df["website"].notna() & ~df["website"].fillna("").str.contains(
        "facebook|instagram|justdial|wa\\.me|youtube|indiamart|oyorooms|goibibo|makemytrip|booking\\.com|agoda", case=False)
    df["has_website"] = np.where(own, "Yes", "No")
    df["reviews"] = df["reviews"].fillna(0).astype(int)
    # Lead score: popular, well rated and reachable
    df["lead_score"] = (np.log1p(df["reviews"]) * 10 + df["rating"].fillna(0) * 5
                        + df["phone"].notna() * 20).round(1)
    df["fetched_on"] = date.today().isoformat()
    print("Clean rows:", len(df))
    return df.sort_values("lead_score", ascending=False)

if __name__ == "__main__":
    key = os.getenv("SERPAPI_KEY") or getpass("SerpApi key (hidden): ")
    raw = fetch(key)
    if raw.empty:
        raise SystemExit("No data received. Check the key and the messages above.")
    clean(raw).to_csv("jind_businesses.csv", index=False)
    print("Saved jind_businesses.csv")
