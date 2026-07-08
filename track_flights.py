#!/usr/bin/env python3
"""Track cheapest one-way CPH -> KGL flights via SerpApi (Google Flights) and email a daily digest."""

import os
import smtplib
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import requests

# --- Config (override any of these via environment variables) ---
ORIGIN = os.environ.get("ORIGIN", "CPH")
DEST = os.environ.get("DEST", "KGL")
START_DATE = os.environ.get("START_DATE", "2026-08-01")
END_DATE = os.environ.get("END_DATE", "2026-08-10")
CURRENCY = os.environ.get("CURRENCY", "DKK")
GL = os.environ.get("GL", "dk")  # point of sale / country — matches Danish prices

# Only these carriers (IATA): Ethiopian, Qatar, Turkish, Kenya, RwandAir, EgyptAir
AIRLINES = os.environ.get("AIRLINES", "ET,QR,TK,KQ,WB,MS")

SERPAPI_KEY = os.environ["SERPAPI_KEY"]
SENDER = os.environ.get("SENDER")
RECIPIENT = os.environ.get("RECIPIENT")
SMTP_PASSWORD = os.environ["GMAIL_APP_PASSWORD"]

SERPAPI_URL = "https://serpapi.com/search"


def daterange(start_iso, end_iso):
    start = date.fromisoformat(start_iso)
    end = date.fromisoformat(end_iso)
    day = start
    while day <= end:
        yield day.isoformat()
        day += timedelta(days=1)


def fmt_duration(minutes):
    if not minutes:
        return "?"
    return f"{minutes // 60}h {minutes % 60:02d}m"


def search_day(outbound_date):
    """Return a list of itinerary dicts for a single departure date."""
    params = {
        "engine": "google_flights",
        "departure_id": ORIGIN,
        "arrival_id": DEST,
        "outbound_date": outbound_date,
        "type": "2",  # 2 = one-way
        "currency": CURRENCY,
        "include_airlines": AIRLINES,
        "hl": "en",
        "gl": GL,               # Danish point of sale
        "deep_search": "true",  # results identical to a real browser search (more accurate)
        "no_cache": "true",     # force a live fetch, never a cached response
        "api_key": SERPAPI_KEY,
    }
    resp = requests.get(SERPAPI_URL, params=params, timeout=60)
    resp.raise_for_status()
    data = resp.json()

    if data.get("error"):
        print(f"  ! SerpApi error for {outbound_date}: {data['error']}", file=sys.stderr)
        return []

    itineraries = []
    for entry in (data.get("best_flights") or []) + (data.get("other_flights") or []):
        legs = entry.get("flights", [])
        airlines = sorted({leg.get("airline", "?") for leg in legs})
        itineraries.append(
            {
                "date": outbound_date,
                "price": entry.get("price"),
                "duration": entry.get("total_duration"),
                "stops": max(len(legs) - 1, 0),
                "airlines": ", ".join(airlines),
            }
        )
    return [it for it in itineraries if it["price"] is not None]


def build_email(results, fetched_at):
    cheapest = min(results, key=lambda r: r["price"]) if results else None

    rows = []
    for r in sorted(results, key=lambda r: (r["date"], r["price"])):
        is_best = cheapest and r is cheapest
        style = ' style="background:#e8f5e9;font-weight:bold"' if is_best else ""
        rows.append(
            f"<tr{style}><td>{r['date']}</td>"
            f"<td>{r['price']:,} {CURRENCY}</td>"
            f"<td>{fmt_duration(r['duration'])}</td>"
            f"<td>{r['stops']}</td>"
            f"<td>{r['airlines']}</td></tr>"
        )

    if cheapest:
        headline = (
            f"Cheapest {ORIGIN}→{DEST}: <b>{cheapest['price']:,} {CURRENCY}</b> "
            f"on {cheapest['date']} ({fmt_duration(cheapest['duration'])}, "
            f"{cheapest['stops']} stop(s), {cheapest['airlines']})"
        )
    else:
        headline = "No flights found for the selected carriers and dates."

    html = f"""\
    <html><body style="font-family:sans-serif">
      <h2>Flight digest: {ORIGIN} → {DEST}</h2>
      <p>{headline}</p>
      <table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse">
        <tr style="background:#f0f0f0"><th>Date</th><th>Price</th><th>Duration</th><th>Stops</th><th>Airlines</th></tr>
        {''.join(rows)}
      </table>
      <p style="color:#888;font-size:12px">Fetched {fetched_at}. Prices from Google Flights via SerpApi (Danish point of sale). They change fast — book quickly if you see a good one.</p>
    </body></html>"""

    subject = (
        f"{ORIGIN}→{DEST} cheapest: {cheapest['price']:,} {CURRENCY} ({cheapest['date']})"
        if cheapest
        else f"{ORIGIN}→{DEST}: no flights found"
    )
    return subject, html


def send_email(subject, html):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = SENDER
    msg["To"] = RECIPIENT
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(SENDER, SMTP_PASSWORD)
        server.sendmail(SENDER, [RECIPIENT], msg.as_string())


def main():
    results = []
    for day in daterange(START_DATE, END_DATE):
        print(f"Searching {ORIGIN}->{DEST} on {day} ...")
        found = search_day(day)
        print(f"  {len(found)} itinerary(ies)")
        results.extend(found)

    fetched_at = datetime.now(ZoneInfo("Europe/Copenhagen")).strftime("%Y-%m-%d %H:%M %Z")
    subject, html = build_email(results, fetched_at)
    send_email(subject, html)
    print(f"Sent: {subject}")


if __name__ == "__main__":
    main()
