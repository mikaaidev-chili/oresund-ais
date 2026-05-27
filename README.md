# Who's in the Øresund — and why you shouldn't believe them

A small Streamlit demo about **AIS**, the system every ship uses to broadcast
its identity and position across the strait between **Malmö** and
**Copenhagen** — one of the busiest stretches of water in the world.

The twist, and the reason this lives under *glacier data*: **AIS has no
authentication.** A vessel transmits whatever MMSI (identity), position, and
speed it wants, over open VHF, and everyone downstream just trusts it. So a
feed of ship positions is a feed of *claims*, not facts. This app maps what
the ships claim, then sanity-checks them to show why you should doubt the feed.

> **Identification is not authentication.** That's the whole lesson, and it
> applies far beyond ships.

**Live app:** _(add your Streamlit URL here after deploying)_
**Write-up:** _(link your glacierdata.eu lab note here)_

---

## Run locally

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
streamlit run streamlit_app.py
```

Opens at <http://localhost:8501>.

---

## Deploy on Streamlit Community Cloud

1. Push this folder to a **public** GitHub repo (e.g. `oresund-ais`).
2. <https://share.streamlit.io> → sign in **with GitHub** → **Create app**.
3. Repository = `your-username/oresund-ais`, branch = `main`,
   main file path = `streamlit_app.py`.
4. **Deploy.** Every push to `main` redeploys automatically.

---

## What it does

- Reads AIS records into a tidy `pandas` frame.
- Maps each vessel's **claimed** position (cyan = plausible, red = suspect).
- Shows the mix of vessel types, and the **flag state decoded from each MMSI**
  (itself just another unverified claim).
- Runs four basic plausibility checks and explains each flagged record:
  1. **Impossible speed** — nothing here does 40+ knots.
  2. **Duplicate identity** — the same MMSI reported in two places at once.
  3. **Implausible position** — outside the strait it claims to be in
     (including the classic `0°,0°` "null island").
  4. **Invalid MMSI prefix** — a malformed identity whose country code
     doesn't decode.

The checks are deliberately simple. They don't *prove* spoofing — they prove
the feed is **unauthenticated**, so every record needs verifying before trust.

---

## ⚠️ About the data

`data/oresund_sample.csv` is a small, hand-made snapshot with a few anomalies
baked in on purpose (an impossible 58-knot cargo ship, a duplicated identity, a
ship reported inland, a null-island position, two malformed MMSIs). It lets the
app run offline and makes the "why you shouldn't believe them" section light up
out of the box. The vessel names are illustrative.

### To use live data

Replace the body of `load_ais()` in `streamlit_app.py` with a real feed:

- **aisstream.io** — free websocket feed (needs a free API key).
- **Danish Maritime Authority** — downloadable open AIS datasets
  (<https://web.ais.dk>).
- **Digitraffic Marine** — free AIS API covering the Baltic.

Keep the anomaly checks — live feeds contain far more noise (and the occasional
genuine spoof) than this tidy sample. Always respect each source's terms and
rate limits.

---

## License

MIT — do what you like, no warranty. The sample data carries no claims about
real vessels.
