from __future__ import annotations
import html, re
from dataclasses import dataclass

@dataclass
class Caption: start: str; end: str; text: str
def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", value))).strip()
def parse_subtitles(source: str) -> list[Caption]:
    source = source.replace("\r", "")
    blocks = re.split(r"\n\s*\n", source)
    out = []
    for block in blocks:
        lines = [x.strip() for x in block.split("\n") if x.strip() and not x.startswith("WEBVTT") and not x.startswith("NOTE")]
        time_index = next((i for i, x in enumerate(lines) if "-->" in x), None)
        if time_index is None: continue
        a, b = [x.strip().split(" ")[0] for x in lines[time_index].split("-->", 1)]
        text = _clean(" ".join(lines[time_index + 1:]))
        if text: out.append(Caption(a.replace(".", ","), b.replace(".", ","), text))
    return out
def transcript_and_srt(source: str) -> tuple[str, str]:
    captions = parse_subtitles(source); unique=[]
    for c in captions:
        if not unique or c.text != unique[-1].text: unique.append(c)
    text = " ".join(c.text for c in unique)
    srt = "\n\n".join(f"{i}\n{c.start} --> {c.end}\n{c.text}" for i,c in enumerate(unique, 1)) + ("\n" if unique else "")
    return text, srt
