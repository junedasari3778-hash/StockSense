# Viva Q&A (short answers)
- Why not real-time prices? Exchange data redistribution needs a licence;
  we label demo/delayed data honestly instead of faking "live".
- How does matching avoid false positives? Word boundaries, longest-alias
  overlap suppression, acronym gating for risky aliases, confidence scores.
- Why lexicon sentiment, not ML? Transparent and explainable for a college
  project; every score lists firing terms. ML is future scope with labelled data.
- What does confidence mean? Article count + source diversity + match
  quality; one headline caps at 35%.
- Why "news tone" not "profitable"? Headline tone cannot support a profit
  claim; validation needs >=10 days history and shows association, not prediction.
- How is ingestion safe? Staging + dedupe + single-transaction publish;
  failed fetches keep last-known-good.
- How are users isolated? user_id on watchlists/alerts/portfolio/screens;
  PBKDF2-hashed passwords; ownership checks on watchlist operations.
- Where do fundamentals come from? Lawful CSV imports with as-of dates;
  unavailable is shown rather than fabricated.
- How does it scale? Security master + cached/sampled screening now;
  batch data service + API layer is the documented next step.
- Is this investment advice? No: analysis and evidence only, no calls/targets.
