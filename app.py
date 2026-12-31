from urllib.parse import quote

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

st.set_page_config(page_title="Jind Business Finder", page_icon="📍", layout="wide")
CENTER = (29.3162, 76.3141)

@st.cache_data
def load():
    d = pd.read_csv("jind_businesses.csv", dtype={"phone": str})
    if "website_status" not in d:
        d["website_status"] = np.where(d["has_website"] == "Yes", "Listed (not checked)", "No website")
    d["maps_link"] = "https://www.google.com/maps/place/?q=place_id:" + d["place_id"].astype(str)
    digits = d["phone"].fillna("").str.replace(r"\D", "", regex=True).str.replace(r"^(91|0)(?=\d{10}$)", "", regex=True)
    d["mobile"] = digits.where(digits.str.fullmatch(r"[6-9]\d{9}"))
    return d

data = load()
st.title("📍 Jind Business Finder")
st.caption(f"Website opportunity analysis of {len(data)} Google Maps listings, fetched {data['fetched_on'].iloc[0]} via SerpApi.")

side = st.sidebar
side.header("Filters")
chosen = side.multiselect("Category", sorted(data["category"].unique()), placeholder="All categories")
search = side.text_input("Search by name")
min_rating = side.slider("Minimum rating (0 includes unrated)", 0.0, 5.0, 0.0, 0.5)
max_km = side.slider("Distance from city centre (km)", 1, 12, 12)
side.header("Lead score weights")
w_reviews = side.slider("Popularity (reviews)", 0, 100, 50)
w_rating = side.slider("Rating", 0, 100, 30)
w_contact = side.slider("Phone available", 0, 100, 20)

# Score 0-100, scaled against the whole data set so filters do not change it
total = max(w_reviews + w_rating + w_contact, 1)
data["score"] = (100 * (w_reviews * np.log1p(data["reviews"]) / np.log1p(data["reviews"].max())
                        + w_rating * data["rating"].fillna(0) / 5
                        + w_contact * data["phone"].notna()) / total).round(1)

df = data[data["distance_km"] <= max_km]
if chosen:
    df = df[df["category"].isin(chosen)]
if search:
    df = df[df["name"].str.contains(search, case=False, regex=False)]
if min_rating:
    df = df[df["rating"] >= min_rating]
if df.empty:
    st.info("No business matches these filters.")
    st.stop()

need = df[df["has_website"] == "No"]
leads = need.dropna(subset=["phone"]).sort_values("score", ascending=False)
for col, (label, value) in zip(st.columns(5), [
        ("Organisations", len(df)), ("Without website", len(need)), ("Gap", f"{len(need) / len(df):.0%}"),
        ("Callable leads", len(leads)), ("Average rating", f"{df['rating'].mean():.2f}" if df["rating"].notna().any() else "n/a")]):
    col.metric(label, value, border=True)

tab_map, tab_market, tab_leads, tab_pitch, tab_visit = st.tabs(
    ["🗺️ Map", "📊 Market gaps", "🎯 Leads", "✉️ Pitch builder", "🚗 Visit planner"])

with tab_map:
    points = df.assign(color=[[229, 72, 77, 190] if h == "No" else [31, 184, 154, 190] for h in df["has_website"]])
    st.pydeck_chart(pdk.Deck(
        map_style=None,
        initial_view_state=pdk.ViewState(latitude=CENTER[0], longitude=CENTER[1], zoom=12),
        layers=[pdk.Layer("ScatterplotLayer", points[["name", "category", "has_website", "rating", "longitude", "latitude", "color"]].fillna("-"),
                          get_position=["longitude", "latitude"], get_fill_color="color",
                          get_radius=60, radius_min_pixels=4, pickable=True)],
        tooltip={"text": "{name}\n{category} | rating {rating}\nWebsite: {has_website}"}))
    st.caption("Red: no website. Green: has a website. Hover a point for details.")

with tab_market:
    market = df.groupby("category").agg(Businesses=("name", "size"), Median_reviews=("reviews", "median"),
                                        Gap=("has_website", lambda s: (s == "No").mean() * 100))
    market["Opportunity"] = market["Gap"] / 100 * np.log1p(market["Median_reviews"])
    market["Opportunity"] = (100 * market["Opportunity"] / max(market["Opportunity"].max(), 0.001)).round()
    market = market.sort_values("Opportunity", ascending=False)
    st.subheader("Where is the biggest opportunity?")
    st.bar_chart(market["Opportunity"], horizontal=True, color="#E5484D", sort=False)
    st.dataframe(market.round(1))
    st.caption("Opportunity combines the website gap with typical popularity (median reviews). 100 = strongest.")
    st.markdown(f"- Start with **{market.index[0]}**: {market['Gap'].iloc[0]:.0f}% have no website.\n"
                f"- {len(need)} of {len(df)} businesses have no website of their own.")
    st.subheader("Website health")
    st.bar_chart(df["website_status"].value_counts(), horizontal=True)

with tab_leads:
    table = leads.assign(priority=pd.cut(leads["score"], [-1, 50, 70, 100], labels=["Cool", "Warm", "Hot"]).astype(str),
                         status="Not contacted", notes="")
    cols = ["priority", "score", "name", "category", "phone", "rating", "reviews", "maps_link", "status", "notes"]
    top = st.slider("Number of leads", 10, 100, 20, 10)
    edited = st.data_editor(
        table[cols].head(top), hide_index=True, disabled=cols[:-2],
        column_config={"maps_link": st.column_config.LinkColumn("Map", display_text="Open"),
                       "status": st.column_config.SelectboxColumn(options=["Not contacted", "Contacted", "Interested", "Not interested"])})
    st.download_button("Download lead list", edited.to_csv(index=False), "jind_leads.csv", "text/csv")
    st.caption("Status and notes are not saved on the server. Download the list to keep them.")

with tab_pitch:
    if leads.empty:
        st.info("No callable leads for these filters.")
    else:
        name = st.selectbox("Choose a business", leads["name"])
        row = leads[leads["name"] == name].iloc[0]
        proof = f" You have {int(row['reviews'])} Google reviews" if row["reviews"] else " You are listed on Google Maps"
        if row["reviews"] and pd.notna(row["rating"]):
            proof += f" and a {row['rating']} rating"
        message = st.text_area("Message (edit before sending)",
                               f"Hello {name},\n\n{proof.strip()}, but I could not find a website on your listing. "
                               "A simple website can show your services, timings and contact details. "
                               "May I share a sample?\n\nThank you", height=180)
        st.write(f"Phone: {row['phone']}")
        if pd.notna(row["mobile"]):
            st.link_button("Open in WhatsApp", f"https://wa.me/91{row['mobile']}?text={quote(message)}")
        rivals = df[(df["category"] == row["category"]) & (df["has_website"] == "Yes")]
        st.subheader("Nearby competitors with a website")
        if len(rivals):
            gap = np.hypot(rivals["latitude"] - row["latitude"], (rivals["longitude"] - row["longitude"]) * 0.87) * 111
            st.dataframe(rivals.assign(km=gap.round(1)).nsmallest(5, "km")[["name", "km", "rating", "website"]], hide_index=True)
        else:
            st.write("None in the current filter.")

with tab_visit:
    stops = st.slider("Businesses to visit", 3, 9, 5)
    remaining, route, here = leads.head(stops).copy(), [], CENTER
    while len(remaining):
        dist = np.hypot(remaining["latitude"] - here[0], (remaining["longitude"] - here[1]) * 0.87)
        nxt = remaining.loc[dist.idxmin()]
        route.append(nxt)
        here = (nxt["latitude"], nxt["longitude"])
        remaining = remaining.drop(dist.idxmin())
    if route:
        st.dataframe(pd.DataFrame(route)[["name", "category", "phone", "address"]].reset_index(drop=True))
        path = "/".join(f"{p['latitude']},{p['longitude']}" for p in route)
        st.link_button("Open route in Google Maps", f"https://www.google.com/maps/dir/{CENTER[0]},{CENTER[1]}/{path}")
        st.caption("Top leads ordered by nearest next stop from the city centre.")
