"""
ai_chat.py — AI Chat and Morning Briefing using Claude API
"""

def get_ai_response(question, api_key, context_data=None):
    if not api_key:
        return "⚠️ Please enter your Anthropic API key in ⚙️ Settings in the sidebar to use AI Chat."
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        system = """You are an expert Indian stock market analyst.
You help users understand Nifty 50 and NSE stocks using sentiment, technicals, and price data.
Give clear, simple answers in 3-5 sentences. Use ₹ for prices. Reference NSE/BSE context.
Always end responses with: ⚠️ This is not financial advice — consult a SEBI-registered advisor."""
        ctx = ""
        if context_data:
            ctx = f"""
Stock context:
- Stock: {context_data.get('ticker','N/A')}
- Sentiment Score: {context_data.get('score','N/A')}/100
- Health Score: {context_data.get('health','N/A')}/100
- Conclusion: {context_data.get('conclusion','N/A')}
- Current Price: ₹{context_data.get('price','N/A')}
- Daily Change: {context_data.get('change','N/A')}%
- Positive News: {context_data.get('pos',0)} | Negative: {context_data.get('neg',0)}
- Recent headlines: {context_data.get('headlines','N/A')}
"""
        msg = client.messages.create(
            model="claude-sonnet-4-6", max_tokens=400,
            system=system,
            messages=[{"role":"user","content": ctx + "\nUser: " + question}])
        return msg.content[0].text
    except ImportError:
        return "❌ Run: pip install anthropic"
    except Exception as e:
        return f"❌ Error: {str(e)}"


def generate_morning_briefing(api_key, summaries, market_data, watchlist_tickers):
    if not api_key:
        return "⚠️ Anthropic API key required. Add it in ⚙️ Settings."
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        top3 = [(r[0], r[4] or 50) for r in sorted(summaries, key=lambda x: x[1], reverse=True)[:3]]
        bot3 = [(r[0], r[4] or 50) for r in sorted(summaries, key=lambda x: x[2], reverse=True)[:3]]
        nifty  = market_data.get("Nifty 50", {})
        sensex = market_data.get("Sensex", {})
        ctx = f"""
Market: Nifty 50 = ₹{nifty.get('price','N/A')} ({nifty.get('change',0):+.2f}%), Sensex = ₹{sensex.get('price','N/A')} ({sensex.get('change',0):+.2f}%)
Top positive stocks: {', '.join([f"{t}({s}/100)" for t,s in top3])}
Most negative stocks: {', '.join([f"{t}({s}/100)" for t,s in bot3])}
Watchlist stocks: {', '.join(watchlist_tickers) if watchlist_tickers else 'None saved'}
"""
        msg = client.messages.create(
            model="claude-sonnet-4-6", max_tokens=500,
            messages=[{"role":"user","content":
                ctx + "\nWrite a professional 5-sentence Indian stock market morning briefing. Cover market mood, top movers, one actionable insight, and end with a disclaimer."}])
        return msg.content[0].text
    except Exception as e:
        return f"❌ Could not generate briefing: {str(e)}"