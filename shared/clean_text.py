import re

MAX_CHARS = 4000

_HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
_URL = re.compile(r"https?://\S+")
_HEX = re.compile(r"\b0x[0-9a-f]+\b", re.I)
_LONG_NUM = re.compile(r"\b\d{4,}\b")
_SPACE = re.compile(r"\s+")


def clean_text(title, body=None):
    text = f"{title or ''}\n{body or ''}"
    text = _HTML_COMMENT.sub(" ", text)
    text = _URL.sub(" url ", text)
    text = _HEX.sub(" hexaddr ", text)
    text = _LONG_NUM.sub(" num ", text)
    return _SPACE.sub(" ", text).strip()[:MAX_CHARS]