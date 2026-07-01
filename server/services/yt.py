import re

def extract_yt_id(url):
    if not url:
        return

    patterns = [
        r'(?:music\.)?youtube\.com/watch\?(?:.*&)?v=([A-Za-z0-9_-]{11})',
        r'youtu\.be/([A-Za-z0-9_-]{11})',
        r'(?:m\.)?youtube\.com/embed/([A-Za-z0-9_-]{11})',
        r'music\.youtube\.com/embed/([A-Za-z0-9_-]{11})'
    ]

    for p in patterns:
        m = re.search(p, url)

        if m:
            return m.group(1)

    if re.match(r'^[A-Za-z0-9_-]{11}$', url):
        return url
