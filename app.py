import io
from urllib.parse import quote

import altair as alt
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

st.markdown("""<style>
.block-container{padding-top:2.5rem;max-width:1300px}
.hero{background:linear-gradient(120deg,#0f172a,#1e3a8a 55%,#0f766e);border-radius:20px;padding:28px 32px;color:#fff;margin-bottom:14px}
.hero h2{color:#fff;margin:0;font-size:2.1rem}.hero p{color:#cbd5e1;margin:6px 0 0}
[data-testid="stMetric"]{background:linear-gradient(135deg,#1e3a8a,#0f766e);border-radius:16px;padding:16px;box-shadow:0 6px 18px rgba(15,23,42,.25);transition:transform .2s}
[data-testid="stMetric"]:hover{transform:translateY(-3px)}
[data-testid="stMetric"] *{color:#fff!important}
.stTabs [data-baseweb="tab"]{font-weight:600}
</style>""", unsafe_allow_html=True)

def csv_button(frame, name, key):
    st.download_button(f"⬇️ Download {name} (CSV)", frame.to_csv(index=False).encode("utf-8-sig"),
                       f"{name}.csv", "text/csv", key=key)

def chart(frame, x, y, color="#14b8a6"):
    base = alt.Chart(frame).encode(x=alt.X(f"{x}:Q"), y=alt.Y(f"{y}:N", sort="-x", title=None), tooltip=list(frame.columns))
    st.altair_chart(base.mark_bar(color=color, cornerRadiusEnd=6) + base.mark_text(align="left", dx=4, color="#64748b").encode(text=f"{x}:Q"))

data = load()
st.markdown(f"""<div class="hero"><h2>📍 Jind Home Town Business Finder</h2>
<p>Which companies in Jind need a website? {len(data)} Google Maps listings, fetched {data['fetched_on'].iloc[0]} via SerpApi.</p></div>""",
            unsafe_allow_html=True)

side = st.sidebar
side.header("Filters")
chosen = side.multiselect("Category", sorted(data["category"].unique()), placeholder="All categories")
search = side.text_input("Search by name")
min_rating = side.slider("Minimum rating (0 includes unrated)", 0.0, 5.0, 0.0, 0.5)
max_km = side.slider("Distance from city centre (km)", 1, 12, 12)
web_filter = side.radio("Website", ["All", "No website", "Has website"], horizontal=True)
phone_only = side.toggle("Only with phone number")
top_reviews = int(data["reviews"].max())
review_range = side.slider("Number of reviews", 0, top_reviews, (0, top_reviews))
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
df = df[df["reviews"].between(*review_range)]
if web_filter != "All":
    df = df[df["has_website"] == ("No" if web_filter == "No website" else "Yes")]
if phone_only:
    df = df[df["phone"].notna()]
if df.empty:
    st.info("No business matches these filters.")
    st.stop()

need = df[df["has_website"] == "No"]
leads = need.dropna(subset=["phone"]).sort_values("score", ascending=False)
for col, (label, value) in zip(st.columns(5), [
        ("Organisations", len(df)), ("Without website", len(need)), ("Gap", f"{len(need) / len(df):.0%}"),
        ("Callable leads", len(leads)), ("Average rating", f"{df['rating'].mean():.2f}" if df["rating"].notna().any() else "n/a")]):
    col.metric(label, value, border=True)

tab_home, tab_insight, tab_map, tab_market, tab_leads, tab_pitch, tab_visit, tab_data = st.tabs(
    ["🏠 Overview", "💡 Insights", "🗺️ Map", "📊 Market gaps", "🎯 Leads", "✉️ Pitch builder", "🚗 Visit planner", "⬇️ Data & reports"])

def gap_table(column):
    g = df.groupby(column, observed=True).agg(Businesses=("name", "size"), Without=("has_website", lambda s: int((s == "No").sum())))
    g["Gap_percent"] = (100 * g["Without"] / g["Businesses"]).round(1)
    return g.reset_index()

findings = []
with tab_home:
    left, right = st.columns([1, 2])
    with left:
        st.subheader("Website: Yes / No")
        yn = df["has_website"].value_counts().rename_axis("Website").reset_index(name="Businesses")
        st.altair_chart(alt.Chart(yn).mark_arc(innerRadius=70, cornerRadius=6).encode(
            theta="Businesses:Q", tooltip=["Website", "Businesses"],
            color=alt.Color("Website:N", scale=alt.Scale(domain=["No", "Yes"], range=["#f43f5e", "#14b8a6"]))))
    with right:
        st.subheader("Rating vs popularity")
        st.altair_chart(alt.Chart(df[["name", "category", "rating", "reviews", "has_website"]].dropna()).mark_circle(size=90, opacity=.7).encode(
            x=alt.X("rating:Q", scale=alt.Scale(zero=False)), y=alt.Y("reviews:Q", scale=alt.Scale(type="symlog")),
            color=alt.Color("has_website:N", scale=alt.Scale(domain=["No", "Yes"], range=["#f43f5e", "#14b8a6"])),
            tooltip=["name", "category", "rating", "reviews", "has_website"]).interactive())
    st.subheader("🏆 Top 20 companies to contact")
    top20 = leads.head(20)[["name", "category", "address", "latitude", "longitude", "phone", "has_website", "rating", "reviews", "score"]]
    top20.insert(0, "rank", range(1, len(top20) + 1))
    st.dataframe(top20, hide_index=True, column_config={
        "score": st.column_config.ProgressColumn("Lead score", min_value=0, max_value=100, format="%.0f")})
    csv_button(top20, "top_20_leads", "top20")
    st.subheader("🧹 Data quality and cleaning")
    q = st.columns(4)
    q[0].metric("Clean organisations", len(data))
    q[1].metric("Duplicate place IDs", int(data["place_id"].duplicated().sum()))
    q[2].metric("Missing phone", int(data["phone"].isna().sum()))
    q[3].metric("Missing rating", int(data["rating"].isna().sum()))
    st.markdown("Duplicates removed by Google place ID and by name with phone; listings over 12 km from the centre dropped; "
                "social media and booking pages are not counted as a website.")

with tab_insight:
    def section(title, column, labels, key):
        st.subheader(title)
        g = gap_table(column)
        g[column] = g[column].astype(str)
        chart(g, "Gap_percent", column, "#f43f5e")
        solid = g[g["Businesses"] >= 5]
        if len(solid) > 1:
            hi, lo = solid.loc[solid["Gap_percent"].idxmax()], solid.loc[solid["Gap_percent"].idxmin()]
            text = (f"{labels}: the website gap is highest for {hi[column]} ({hi['Gap_percent']:.0f}% of {hi['Businesses']}) "
                    f"and lowest for {lo[column]} ({lo['Gap_percent']:.0f}% of {lo['Businesses']}).")
            st.info(text)
            findings.append(text)
        else:
            st.caption("Too few businesses in this selection to compare (at least 5 per group needed).")
        csv_button(g, key, key)

    df = df.assign(
        rating_band=pd.cut(df["rating"], [0, 4, 4.5, 4.8, 5], labels=["Up to 4.0", "4.1 to 4.5", "4.6 to 4.8", "4.9 to 5.0"]),
        review_band=pd.cut(df["reviews"], [-1, 10, 50, 200, np.inf], labels=["0-10", "11-50", "51-200", "200+"]),
        distance_band=pd.cut(df["distance_km"], [-1, 2, 5, 12], labels=["0-2 km", "2-5 km", "5-12 km"]))
    left, right = st.columns(2)
    with left:
        section("By category", "category", "By category", "gap_by_category")
        section("By rating", "rating_band", "By rating", "gap_by_rating")
    with right:
        section("By popularity (reviews)", "review_band", "By review count", "gap_by_reviews")
        section("By distance from centre", "distance_band", "By distance", "gap_by_distance")

    st.subheader("Category × rating: where is the gap?")
    heat = df.dropna(subset=["rating_band"]).assign(gap=lambda x: (x["has_website"] == "No") * 100).groupby(
        ["category", "rating_band"], observed=True).agg(gap=("gap", "mean"), businesses=("name", "size")).reset_index()
    heat["rating_band"] = heat["rating_band"].astype(str)
    st.altair_chart(alt.Chart(heat).mark_rect(cornerRadius=4).encode(
        x=alt.X("rating_band:N", title="Rating"), y=alt.Y("category:N", title=None),
        color=alt.Color("gap:Q", title="% without", scale=alt.Scale(scheme="redyellowgreen", reverse=True)),
        tooltip=["category", "rating_band", alt.Tooltip("gap:Q", format=".0f"), "businesses"]))
    st.caption("Hover to see how many businesses are in each cell; small cells are less reliable.")
    csv_button(heat.round(1), "category_rating_gap", "heat")
    st.subheader("With website vs without")
    compare = df.groupby("has_website").agg(Businesses=("name", "size"), Median_reviews=("reviews", "median"),
                                            Average_rating=("rating", "mean"), With_phone=("phone", "count")).round(2).reset_index()
    st.dataframe(compare, hide_index=True)
    csv_button(compare, "website_comparison", "cmp")
    if len(compare) == 2:
        med = compare.set_index("has_website")["Median_reviews"]
        findings.append(f"Median reviews: {med['Yes']:.0f} with a website, {med['No']:.0f} without. This is an association, not proof of cause.")
        st.info(findings[-1])
    hidden = df[(df["has_website"] == "No") & (df["rating"] >= 4.5) & (df["reviews"] >= 50)].sort_values("reviews", ascending=False)
    st.subheader(f"💎 Hidden gems: {len(hidden)} popular, highly rated, no website")
    gems = hidden[["name", "category", "rating", "reviews", "phone", "address"]]
    st.dataframe(gems, hide_index=True)
    csv_button(gems, "hidden_gems", "gems")
    findings.append(f"{len(hidden)} businesses have a 4.5+ rating and 50+ reviews but no website.")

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
    csv_button(market.reset_index().round(1), "opportunity_by_category", "opp")
    st.caption("Opportunity combines the website gap with typical popularity (median reviews). 100 = strongest.")
    st.markdown(f"- Start with **{market.index[0]}**: {market['Gap'].iloc[0]:.0f}% have no website.\n"
                f"- {len(need)} of {len(df)} businesses have no website of their own.")
    st.subheader("Website health")
    st.bar_chart(df["website_status"].value_counts(), horizontal=True)
    csv_button(df[["name", "category", "website", "website_status"]], "website_health", "health")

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
        csv_button(pd.DataFrame(route)[["name", "category", "phone", "address", "maps_link"]], "visit_route", "route")
        st.caption("Top leads ordered by nearest next stop from the city centre.")

with tab_pitch:
    if len(leads):
        st.download_button("⬇️ Download this message", message, "pitch.txt", key="pitch")

with tab_data:
    clean = df.drop(columns=["rating_band", "review_band", "distance_band", "mobile"])
    st.write(f"{len(clean)} businesses match the current filters.")
    st.dataframe(clean, hide_index=True)
    csv_button(clean, "filtered_businesses", "all")
    book = io.BytesIO()
    with pd.ExcelWriter(book, engine="openpyxl") as writer:
        clean.to_excel(writer, sheet_name="Businesses", index=False)
        leads[["name", "category", "phone", "score", "address"]].to_excel(writer, sheet_name="Leads", index=False)
        gap_table("category").to_excel(writer, sheet_name="Category gaps", index=False)
        pd.DataFrame({"Finding": findings}).to_excel(writer, sheet_name="Insights", index=False)
    st.download_button("⬇️ Full Excel report", book.getvalue(), "jind_report.xlsx", key="xlsx")
    report = "# Jind Business Finder: Insight Report\n\n" + "\n".join(f"- {f}" for f in findings)
    st.download_button("⬇️ Insight report (text)", report, "jind_insights.md", key="md")
