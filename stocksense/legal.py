"""Day 5 legal text: Disclaimer / Terms / Privacy in simple English.

Written for the public no-sign-up site (Juned chose Option A on
28 Dec 2026): Log in / Register are hidden from public visitors, so
this text must not promise accounts. Student-project draft, not
lawyer-checked legal advice.
"""

LAST_UPDATED = "28 December 2026"

DISCLAIMER_TEXT = """
StockSense is an analysis and learning tool for Indian stocks. It is
not a trading platform. You cannot buy or sell shares here, and
StockSense does not connect to your demat or bank account.

Nothing on StockSense is investment advice, a recommendation, or a
promise of profit. Scores, charts and news sentiment are automatic
calculations. They can be wrong.

Prices may be demo prices (clearly labelled), delayed, or
unavailable. News headlines come from outside sources and are shown
as evidence with source and time; StockSense does not guarantee they
are complete or correct.

Always verify important information from official sources, such as
NSE, BSE and company filings, and think about your own risk before
making any money decision. You are responsible for your own
decisions.
""".strip()

TERMS_TEXT = """
- Use StockSense only for personal learning and analysis.
- There is no sign-up and no account. Do not try to break, overload
  or misuse the site, or copy it and present it as your own work.
- Data and scores are provided "as is", without any guarantee of
  accuracy, completeness or availability. The site may change, pause
  or stop at any time.
- Stock names, logos and news headlines belong to their owners.
  Showing them here does not mean those companies endorse StockSense.
- These terms may be updated. The date on this page shows the latest
  version.
""".strip()

PRIVACY_TEXT = """
StockSense is built to collect as little as possible.

- There is no sign-up. StockSense does not ask for your name, email,
  phone number, password, PAN, demat or bank details.
- If you save a watchlist, alert, portfolio entry or screen, it is
  stored in the site's database under a shared guest space, not under
  your identity. Because there is no account, saved items are not
  private to you and may be visible to other visitors, changed, or
  reset when the site restarts.
- StockSense does not sell your data and does not show ads.
- The hosting platform (Streamlit) may keep basic technical logs
  needed to run and secure the site; that is outside StockSense's
  control.
- Do not enter sensitive personal or financial information anywhere
  on StockSense. Portfolio entries are for tracking only — never
  enter real account numbers or passwords from other services.
""".strip()


def legal_sections():
    """(heading, body) pairs in page order."""
    return [("Disclaimer", DISCLAIMER_TEXT),
            ("Terms of use", TERMS_TEXT),
            ("Privacy", PRIVACY_TEXT)]
