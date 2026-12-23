"""Escaping helpers. All RSS/user/AI text is untrusted."""
import html
from urllib.parse import urlparse

def escape_html(text) -> str:
    return html.escape(str(text or ""), quote=True)

def safe_url(url) -> str:
    """Return url only for http/https, else '#' (blocks javascript: etc.)."""
    try:
        p = urlparse(str(url or ""))
        return str(url) if p.scheme in ("http", "https") and p.netloc else "#"
    except Exception:
        return "#"

def headline_link(headline, url) -> str:
    return f'<a href="{escape_html(safe_url(url))}" target="_blank" rel="noopener noreferrer">{escape_html(headline)}</a>'
