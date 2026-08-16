import requests

SEARCH_URL = 'https://www.googleapis.com/youtube/v3/search'


def search_youtube(query, api_key):
    if not api_key:
        print(f'[yt_search] no YouTube API key provided, cannot search for query: {query}')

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
            reason = _extract_api_error(r)
            
            print(f'[yt_search] API failed ({r.status_code}) on query "{query}": {reason}')

            return

        items = r.json().get('items', [])

        if not items:
            print(f'[yt_search] API returned 0 items for query: {query}')

            return

        return items[0]['id']['videoId']
    except requests.exceptions.RequestException as e:
        print(f'[yt_search] request failed for query "{query}": {e}')
    except Exception as e:
        print(f'[yt_search] unexpected error for query "{query}": {e}')

def _extract_api_error(response):
    try:
        data = response.json()
        err = data.get('error', {})
        reason = err.get('errors', [{}])[0].get('reason', '')
        message = err.get('message', '')

        return f'{reason}: {message}' if reason else message or 'no error body'
    except:
        return response.text[:300]
