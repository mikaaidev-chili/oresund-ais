"""
Who's in the Øresund — and why you shouldn't believe them
=========================================================

A small Streamlit demo that reads AIS (ship-tracking) messages for the strait
between Malmö (Sweden) and Copenhagen (Denmark), maps them, and then
deliberately sanity-checks them.

The point is a data-security one: AIS has **no authentication**. Every vessel
broadcasts whatever identity (its MMSI number), position, and speed it likes,
over open VHF radio, and everyone downstream just trusts it. In the real world
this gets exploited — vessels "go dark", spoof positions, or transmit a false
identity. So a feed of ship positions is a feed of *claims*, not facts.

This app shows both: what the ships claim, and several reasons to doubt them.

DATA
----
Runs offline from `data/oresund_sample.csv` (a small, hand-made snapshot with
a few deliberate anomalies baked in). For live data, see the notes at the
bottom of this file.
"""

from __future__ import annotations

import pandas as pd
import altair as alt
import streamlit as st

# --- glacier palette (matches glacierdata.eu) ----------------------------
GLACIER_DEEP = "#1e3a5f"
ICE_CYAN = "#0ea5e9"
FLAG_RED = "#dc2626"

# The Øresund strait, roughly. Anything outside this box is implausible for
# a vessel that claims to be here.
BOUNDS = {"lat_min": 55.45, "lat_max": 55.75, "lon_min": 12.55, "lon_max": 13.05}

MAX_PLAUSIBLE_KNOTS = 40          # nothing in this strait does 40+ knots
DUPLICATE_SPREAD_DEG = 0.10       # same MMSI > ~6 nm apart at once = impossible

# Maritime Identification Digits → flag state (first 3 digits of an MMSI).
# A small subset, enough to decode this sample and spot invalid prefixes.
MID = {
    "265": "Sweden", "266": "Sweden",
    "219": "Denmark", "220": "Denmark",
    "257": "Norway", "258": "Norway", "259": "Norway",
    "211": "Germany", "218": "Germany",
    "244": "Netherlands", "245": "Netherlands", "246": "Netherlands",
    "230": "Finland",
    "261": "Poland",
    "351": "Panama", "352": "Panama", "353": "Panama", "354": "Panama",
    "356": "Panama", "357": "Panama",
    "538": "Marshall Islands",
    "636": "Liberia", "637": "Liberia",
    "477": "Hong Kong",
}

st.set_page_config(
    page_title="Øresund AIS — trust vs. truth",
    page_icon="🚢",
    layout="centered",
)


def flag_state(mmsi: str) -> str:
    """Decode the flag (country) from an MMSI's first three digits."""
    return MID.get(str(mmsi)[:3], "Unknown / invalid prefix")


@st.cache_data
def load_ais() -> pd.DataFrame:
    """Load AIS records from the bundled sample.

    `mmsi` is read as a string so leading zeros (which signal an invalid
    identity) survive. Replace this function's body with a live feed for a
    production app — see the notes at the bottom of this file.
    """
    df = pd.read_csv(
        "data/oresund_sample.csv",
        dtype={"mmsi": str},
        parse_dates=["timestamp"],
    )
    df["flag"] = df["mmsi"].map(flag_state)
    return df


def find_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with a `reasons` column listing why each row is
    suspect (empty list = looks fine). Pure sanity checks — not real spoofing
    detection, just enough to show the feed is unauthenticated."""
    reasons: dict[int, list[str]] = {i: [] for i in df.index}

    # 1) Physically impossible speed.
    for i in df.index[df["sog"] > MAX_PLAUSIBLE_KNOTS]:
        reasons[i].append(f"impossible speed ({df.at[i, 'sog']:.0f} kn)")

    # 2) Same identity (MMSI) reported from far-apart positions at once.
    spread = df.groupby("mmsi").agg(
        lat_range=("lat", lambda s: s.max() - s.min()),
        lon_range=("lon", lambda s: s.max() - s.min()),
    )
    dup_mmsi = spread.index[
        (spread["lat_range"] > DUPLICATE_SPREAD_DEG)
        | (spread["lon_range"] > DUPLICATE_SPREAD_DEG)
    ]
    for i in df.index[df["mmsi"].isin(dup_mmsi)]:
        reasons[i].append("duplicate identity (same MMSI, two places)")

    # 3) Position outside the strait it claims to be in (incl. null island).
    oob = df[
        (df["lat"] < BOUNDS["lat_min"]) | (df["lat"] > BOUNDS["lat_max"])
        | (df["lon"] < BOUNDS["lon_min"]) | (df["lon"] > BOUNDS["lon_max"])
    ]
    for i in oob.index:
        reasons[i].append("implausible position (outside the strait)")

    # 4) Invalid / unassigned MMSI prefix — a malformed identity.
    for i in df.index[df["flag"] == "Unknown / invalid prefix"]:
        reasons[i].append("invalid MMSI prefix")

    out = df.copy()
    out["reasons"] = [", ".join(reasons[i]) for i in df.index]
    out["flagged"] = out["reasons"] != ""
    return out


# -------------------------------------------------------------------------
df = find_anomalies(load_ais())

st.title("🚢 Who's in the Øresund right now?")
st.caption(
    "Every vessel below is broadcasting its own identity and position over "
    "AIS — an open radio system with **no authentication**. This maps what "
    "they claim, then checks whether you should believe it."
)

# --- headline metrics ----------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Vessels", len(df))
c2.metric("Unique MMSIs", df["mmsi"].nunique())
c3.metric("Flag states", df.loc[~df["flagged"], "flag"].nunique())
c4.metric("Flagged", int(df["flagged"].sum()), delta="suspect", delta_color="inverse")

# --- map: what they claim ------------------------------------------------
st.subheader("What they claim")
map_df = df.assign(
    color=df["flagged"].map({True: FLAG_RED, False: ICE_CYAN}),
    size=df["flagged"].map({True: 90, False: 45}),
).rename(columns={"lat": "latitude", "lon": "longitude"})
# Drop null-island so it doesn't drag the map to the Atlantic.
map_df = map_df[(map_df["latitude"] != 0) | (map_df["longitude"] != 0)]
st.map(map_df, latitude="latitude", longitude="longitude", color="color", size="size")
st.caption("Cyan = looks plausible · red = failed a sanity check. "
           "(A vessel claiming position 0°,0° is hidden from the map.)")

# --- vessel mix ----------------------------------------------------------
col_a, col_b = st.columns(2)

with col_a:
    st.subheader("Vessel types")
    mix = df["ship_type"].value_counts().reset_index()
    mix.columns = ["ship_type", "count"]
    st.altair_chart(
        alt.Chart(mix).mark_bar(color=GLACIER_DEEP).encode(
            x=alt.X("count:Q", title=None),
            y=alt.Y("ship_type:N", sort="-x", title=None),
            tooltip=["ship_type", "count"],
        ).properties(height=260),
        width='stretch',
    )

with col_b:
    st.subheader("Flag states (from MMSI)")
    flags = df.loc[~df["flagged"], "flag"].value_counts().reset_index()
    flags.columns = ["flag", "count"]
    st.altair_chart(
        alt.Chart(flags).mark_bar(color=ICE_CYAN).encode(
            x=alt.X("count:Q", title=None),
            y=alt.Y("flag:N", sort="-x", title=None),
            tooltip=["flag", "count"],
        ).properties(height=260),
        width='stretch',
    )
st.caption("Flag state is decoded from the first three digits of each MMSI — "
           "itself just another unverified claim.")

# --- the twist -----------------------------------------------------------
st.subheader("Why you shouldn't believe them")
flagged = df[df["flagged"]]
if len(flagged):
    st.write(
        f"{len(flagged)} of {len(df)} records fail a basic plausibility check. "
        "None of this proves deliberate spoofing — but it proves the feed is "
        "*unauthenticated*, so every record needs sanity-checking before trust:"
    )
    st.dataframe(
        flagged[["mmsi", "name", "flag", "ship_type", "sog", "lat", "lon", "reasons"]],
        width='stretch',
        hide_index=True,
    )
else:
    st.info("No implausible records in this sample — which doesn't make the "
            "feed trustworthy. Absence of obvious lies is not authentication.")

st.divider()
st.markdown(
    "**Identification is not authentication.** AIS tells you what a vessel "
    "*says* it is — not what it *is*. The same gap shows up in plenty of data "
    "systems: a field is not trustworthy just because it's *present*."
)

# -------------------------------------------------------------------------
# LIVE DATA OPTIONS (swap into load_ais):
#   - aisstream.io                : free websocket feed, needs a free API key
#   - Danish Maritime Authority   : downloadable open AIS datasets (web.ais.dk)
#   - Digitraffic Marine          : free AIS API covering the Baltic
# Respect each source's terms and rate limits. Keep the anomaly checks — live
# feeds contain far more noise (and the occasional real spoof) than this sample.
# -------------------------------------------------------------------------
