# Indian Stock Market News Sentiment Analyzer

A beginner-friendly, fully-Python project that analyzes recent Indian stock
market news, runs sentiment analysis, and gives a simple "Profitable /
Not Profitable" conclusion per stock — plus a feature showing how major
events (COVID-19, Union Budget, RBI rate changes) affected the Nifty 50.

Built with **Streamlit**, so the entire app — backend and frontend — is
written in Python. No HTML/CSS/JS files required.

## Project Structure

```
stock_analyzer/
├── app.py            # Main Streamlit dashboard (run this file)
├── config.py         # Stock list, RSS feeds, events — edit here to customize
├── db.py             # SQLite database functions
├── news_fetcher.py   # News fetching, cleaning, sentiment pipeline
├── stock_data.py      # Stock price fetching + event impact analysis
├── requirements.txt  # Python dependencies
└── README.md
```

## Setup (PyCharm or VSCode)

1. **Open the folder** `stock_analyzer` as a project in PyCharm or VSCode.

2. **Create a virtual environment** (recommended):
   - PyCharm: it usually offers to create one automatically when you open the project.
   - VSCode / terminal:
     ```
     python -m venv venv
     venv\Scripts\activate        (Windows)
     source venv/bin/activate     (Mac/Linux)
     ```

3. **Install dependencies:**
   ```
   pip install -r requirements.txt
   ```

4. **Run the app:**
   ```
   streamlit run app.py
   ```
   This opens the dashboard automatically in your browser at `http://localhost:8501`.

   (In PyCharm, you can also right-click `app.py` and "Run", but Streamlit apps
   must be launched via the `streamlit run` command — set this up as a
   terminal command inside PyCharm's built-in terminal.)

5. Click **"Refresh News & Run Analysis"** in the sidebar the first time you run it.
   This fetches the last 15 days of news, runs sentiment analysis, and populates
   the database (`stock_data.db`, created automatically in the project folder).

## How to Customize

- **Add more stocks**: edit `STOCK_KEYWORDS` in `config.py`.
- **Add more news sources**: edit `RSS_FEEDS` in `config.py`.
- **Add more historical events**: edit `MARKET_EVENTS` in `config.py`.
- **Change the news window**: edit `NEWS_WINDOW_DAYS` in `config.py` (default 15).

## How It Works (for your project report)

1. **Data Collection** — `news_fetcher.py` pulls headlines from free RSS feeds
   (Economic Times, Moneycontrol) published in the last 15 days. `stock_data.py`
   pulls historical prices via the free `yfinance` library.
2. **Preprocessing** — Headlines are cleaned (links/special characters removed)
   and matched to stock tickers using a keyword dictionary.
3. **Sentiment Analysis** — Each cleaned headline is scored using VADER
   (a lexicon-based sentiment tool well suited to short text like news titles)
   and classified Positive / Negative / Neutral.
4. **Conclusion Logic** — For each stock: if positive count > negative count →
   "Profitable"; if negative > positive → "Not Profitable"; otherwise "Neutral".
5. **Dashboard** — Streamlit displays a sortable, color-coded summary table,
   bar charts of sentiment counts, a per-stock search page with price trend
   and news list, and an event-impact page comparing the Nifty 50 before/after
   major market events.

## Disclaimer

This tool is for educational purposes only. The "Profitable / Not Profitable"
labels are based purely on recent news sentiment volume, not on financial
fundamentals, and should not be used for real investment decisions.
