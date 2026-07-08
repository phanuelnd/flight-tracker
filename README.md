# Flight tracker ✈️

A tiny daily job that checks the cheapest one-way flights btn two cities
on different airlines, then emails you a digest.

Prices come from Google Flights via SerpApi. No server — GitHub Actions runs it on a schedule.

## Run it locally

```bash
cp .env.example .env      # fill in your keys
pip install -r requirements.txt
set -a; source .env; set +a
python track_flights.py
```

You'll get an email at the recipient address with a table of prices, durations and stops,
cheapest one highlighted.

## Run it on GitHub

1. Push this repo to GitHub.
2. Go to **Settings → Secrets and variables → Actions** and add:
   `SERPAPI_KEY`, `GMAIL_APP_PASSWORD`, `SENDER`, `RECIPIENT`.
3. That's it — it runs daily at 06:00 UTC. To try it now, open the **Actions** tab and run
   *Flight digest* manually.

## Tweaking

Route, dates, currency and airlines all live in `.env` (see `.env.example`). Change and rerun.

Heads-up: `GMAIL_APP_PASSWORD` is a Gmail [App Password](https://myaccount.google.com/apppasswords)

Keep in mind that prices move fast, so treat the digest as a nudge, not a guarantee.
