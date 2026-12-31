import pandas as pd
import streamlit as st

st.set_page_config(page_title="Jind Business Finder", layout="wide")
df = pd.read_csv("jind_businesses.csv")
st.title("Jind Business Finder")
st.caption(f"Which businesses need a website? Google Maps data via SerpApi, fetched {df['fetched_on'].iloc[0]}.")

chosen = st.sidebar.multiselect("Category", sorted(df["category"].unique()), placeholder="All categories")
if chosen:
    df = df[df["category"].isin(chosen)]
need = df[df["has_website"] == "No"]
leads = need.dropna(subset=["phone"]).nlargest(20, "lead_score")

a, b, c, d = st.columns(4)
a.metric("Organisations", len(df))
b.metric("Without website", len(need))
c.metric("Need website", f"{len(need) / len(df):.0%}")
d.metric("Have phone", int(df["phone"].notna().sum()))

st.subheader("Map (red = needs a website)")
st.map(df.assign(color=df["has_website"].map({"No": "#E5484D", "Yes": "#1FB89A"})),
       latitude="latitude", longitude="longitude", color="color", size=60)

share = df.groupby("category")["has_website"].apply(lambda s: (s == "No").mean() * 100).sort_values(ascending=False)
left, right = st.columns(2)
left.subheader("Organisations by category")
left.bar_chart(df["category"].value_counts(), horizontal=True)
right.subheader("% without website")
right.bar_chart(share.round(1), horizontal=True, color="#E5484D")

st.subheader("Key Insights")
st.markdown(f"""- {len(need)} of {len(df)} organisations ({len(need) / len(df):.0%}) have no website of their own.
- Highest gap: **{share.index[0]}** ({share.iloc[0]:.0f}% without a website).
- Lowest gap: **{share.index[-1]}** ({share.iloc[-1]:.0f}%).
- {int(need['phone'].notna().sum())} of those without a website can be contacted by phone.""")

st.subheader("Top 20 companies to contact")
st.dataframe(leads[["name", "category", "phone", "address", "rating", "reviews", "lead_score"]], hide_index=True)
st.caption("Score = 10 × ln(1 + reviews) + 5 × rating + 20 if a phone number is listed. "
           "A missing website on Google Maps does not prove the business has none.")
