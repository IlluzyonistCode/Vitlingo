import requests
import re
import json

SEARCH_URL = 'https://www.googleapis.com/youtube/v3/search'

SCRAPE_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Accept-Language': 'en-US,en;q=0.9',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
}


def search_youtube(query, api_key=None):
    video_id = _search_via_scrape(query)

    if video_id:
        return video_id

    return _search_via_official_api(query, api_key)

def _search_via_scrape(query):
    try:
        r = requests.get(
            'https://www.youtube.com/results',
            params={'search_query': query, 'sp': 'EgIQAQ%253D%253D'},
            headers=SCRAPE_HEADERS,
            timeout=8
        )

        if r.status_code == 429:
            print(f'[yt_search] rate limited (429) on query: {query}')

            return

        if r.status_code != 200:
            print(f'[yt_search] unexpected status {r.status_code} on query: {query}')

            return

        if 'consent.youtube.com' in r.url or 'Before you continue' in r.text:
            print(f'[yt_search] hit consent/captcha wall on query: {query}')

            return

        match = re.search(r'var ytInitialData = (\{.*?\});', r.text)

        if not match:
            print(f'[yt_search] no ytInitialData found on query: {query} (likely blocked or page changed)')

            return

        data = json.loads(match.group(1))
        video_id = _first_video_id(data)

        if not video_id:
            print(f'[yt_search] ytInitialData parsed but no videoRenderer found for: {query}')

        return video_id
    except requests.exceptions.RequestException as e:
        print(f'[yt_search] request failed for query "{query}": {e}')
    except Exception as e:
        print(f'[yt_search] unexpected error for query "{query}": {e}')

def _first_video_id(node):
    if isinstance(node, dict):
        if 'videoRenderer' in node:
            video_id = node['videoRenderer'].get('videoId')

            if video_id:
                return video_id

        for value in node.values():
            found = _first_video_id(value)

            if found:
                return found

    elif isinstance(node, list):
        for item in node:
            found = _first_video_id(item)

            if found:
                return found

def _search_via_official_api(query, api_key):
    if not api_key:
        return

    try:
        r = requests.get(
            SEARCH_URL,
            params={
                'part': 'snippet',
                'q': query,
                'type': 'video',
                'videoCategoryId': '10',
                'maxResults': 1,
                'key': api_key
            },
            timeout=8
        )

        if r.status_code != 200:
            return

        items = r.json().get('items', [])

        if not items:
            return

        return items[0]['id']['videoId']
    except Exception:
        pass
