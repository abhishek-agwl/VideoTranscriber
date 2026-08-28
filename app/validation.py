from __future__ import annotations
from urllib.parse import urlparse, urlunparse
import re

SUPPORTED = {"youtube": ("youtube.com", "youtu.be"), "instagram": ("instagram.com",), "facebook": ("facebook.com", "fb.watch"), "tiktok": ("tiktok.com",), "x": ("x.com", "twitter.com"), "bilibili": ("bilibili.com", "b23.tv")}
class ValidationError(ValueError): pass

def platform_for_url(value: str) -> str | None:
    try:
        parsed = urlparse(value.strip())
        host = (parsed.hostname or "").lower()
    except ValueError: return None
    if parsed.scheme not in ("http", "https"): return None
    for name, domains in SUPPORTED.items():
        if any(host == d or host.endswith("." + d) for d in domains): return name
    if re.search(r"\.(mp4|mov|m4v|webm|mp3|wav|m4a|aac|ogg)(?:$|[?#])", parsed.path, re.I): return "direct media"
    return None

def normalise_urls(values: list[str]) -> list[str]:
    cleaned, seen = [], set()
    for raw in values:
        if not isinstance(raw, str): raise ValidationError("Each video URL must be text.")
        url = raw.strip()
        if not url: continue
        if not platform_for_url(url): raise ValidationError("Use a supported social-video link or a direct MP3/MP4 media URL.")
        # Remove fragments only; query parameters can be required by short links.
        p = urlparse(url); url = urlunparse((p.scheme, p.netloc, p.path, p.params, p.query, ""))
        if url not in seen: cleaned.append(url); seen.add(url)
    if not cleaned: raise ValidationError("Add at least one video URL.")
    if len(cleaned) > 5: raise ValidationError("You can process up to 5 videos at a time.")
    return cleaned
