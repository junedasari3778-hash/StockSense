"""
pdf_report.py — Generate downloadable PDF stock reports using ReportLab
"""
import io
from datetime import datetime

def generate_report(ticker, summary, news_rows, financial_ratios, api_key=""):
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    except ImportError:
        return None

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                            rightMargin=2*cm, leftMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()
    navy  = colors.HexColor('#0A1628')
    green = colors.HexColor('#00C853')
    red   = colors.HexColor('#FF3D3D')
    gray  = colors.HexColor('#8B9BB4')

    T  = lambda txt, sty: Paragraph(txt, sty)
    SP = lambda h=0.3: Spacer(1, h*cm)

    title_s = ParagraphStyle('t', parent=styles['Heading1'], fontSize=22, textColor=navy, spaceAfter=4)
    h2_s    = ParagraphStyle('h', parent=styles['Heading2'], fontSize=13, textColor=navy, spaceBefore=12, spaceAfter=5)
    body_s  = ParagraphStyle('b', parent=styles['Normal'],   fontSize=10.5, leading=15, textColor=colors.HexColor('#222'))
    muted_s = ParagraphStyle('m', parent=styles['Normal'],   fontSize=8.5,  textColor=gray, italic=True)

    story = []
    story.append(T(f"📈 {ticker} — Stock Analysis Report", title_s))
    story.append(T(f"Generated {datetime.now().strftime('%d %B %Y, %I:%M %p')} | Indian Stock Market Analyzer", muted_s))
    story.append(HRFlowable(width="100%", thickness=2, color=navy, spaceAfter=10))

    _, pos, neg, neu, score, conclusion, alert, updated = summary
    score = score or 50
    conc_color = green if conclusion == "Profitable" else red if conclusion == "Not Profitable" else colors.grey

    story.append(T("Sentiment Summary", h2_s))
    sent_rows = [["Metric","Value"],["Sentiment Score",f"{score}/100"],
                 ["Conclusion",conclusion],["Positive News",str(pos)],
                 ["Negative News",str(neg)],["Neutral News",str(neu)],
                 ["Alert","⚠️ Spike Detected" if alert else "✅ Normal"]]
    t = Table(sent_rows, colWidths=[8*cm, 8*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0), navy),('TEXTCOLOR',(0,0),(-1,0),colors.white),
        ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),10),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F5F7FA')]),
        ('GRID',(0,0),(-1,-1),0.5,colors.HexColor('#DEE2E6')),('PADDING',(0,0),(-1,-1),7),
        ('TEXTCOLOR',(1,2),(1,2),conc_color),('FONTNAME',(1,2),(1,2),'Helvetica-Bold'),
    ]))
    story.append(t); story.append(SP())

    if financial_ratios:
        story.append(T("Financial Ratios", h2_s))
        ratio_rows = [["Metric","Value"]] + [[k,v] for k,v in financial_ratios.items() if v != "N/A"]
        if len(ratio_rows) > 1:
            rt = Table(ratio_rows, colWidths=[8*cm, 8*cm])
            rt.setStyle(TableStyle([
                ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#1565C0')),
                ('TEXTCOLOR',(0,0),(-1,0),colors.white),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),
                ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F5F7FA')]),
                ('GRID',(0,0),(-1,-1),0.5,colors.HexColor('#DEE2E6')),
                ('FONTSIZE',(0,0),(-1,-1),10),('PADDING',(0,0),(-1,-1),7),
            ]))
            story.append(rt); story.append(SP())

    if api_key and news_rows:
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=api_key)
            heads = "\n".join(f"- {r[0]}" for r in news_rows[:8])
            msg = client.messages.create(
                model="claude-haiku-4-5-20251001", max_tokens=250,
                messages=[{"role":"user","content":
                    f"Write a 4-sentence investment analysis for {ticker} (Indian NSE stock).\n"
                    f"Sentiment: {score}/100, Conclusion: {conclusion}\nNews:\n{heads}"}])
            story.append(T("AI Analysis", h2_s))
            story.append(T(msg.content[0].text, body_s)); story.append(SP())
        except: pass

    if news_rows:
        story.append(T("Recent News Headlines", h2_s))
        for headline, sentiment, _, _, _, _ in news_rows[:12]:
            clr = '#155724' if sentiment=='Positive' else '#721c24' if sentiment=='Negative' else '#555'
            story.append(T(f"• [{sentiment}] {headline[:110]}{'...' if len(headline)>110 else ''}",
                           ParagraphStyle('n', parent=styles['Normal'],
                                          textColor=colors.HexColor(clr), fontSize=9, spaceAfter=3, leading=13)))

    story.append(SP(0.8)); story.append(HRFlowable(width="100%", thickness=1, color=gray))
    story.append(SP(0.2))
    story.append(T("⚠️ DISCLAIMER: Educational purposes only. Not financial advice. "
                   "Conclusion is based on news sentiment only. "
                   "Consult a SEBI-registered advisor before investing.", muted_s))
    doc.build(story)
    buffer.seek(0)
    return buffer