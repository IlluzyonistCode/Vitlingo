import requests
import json

OPENROUTER_URL = 'https://openrouter.ai/api/v1/chat/completions'

LANG_NAMES = {
    'ru': 'Russian',
    'en': 'English',
    'de': 'German',
    'fr': 'French',
    'es': 'Spanish',
    'tr': 'Turkish'
}


class AiTranslationError(Exception):
    pass


def translate_with_ai(content_json, target_lang, api_key, model, source_lang='tr'):
    if isinstance(content_json, str):
        lines = json.loads(content_json)

    else:
        lines = content_json

    lang_name = LANG_NAMES.get(target_lang, target_lang)
    source_name = LANG_NAMES.get(source_lang, source_lang)

    original_text = '\n'.join(
        l['text'] if isinstance(l, dict) else str(l)
        for l in lines
    )

    prompt = (
        f'Translate the following {source_name} song lyrics to {lang_name}. '
        f'Preserve line breaks exactly. Return ONLY the translation, one line per original line, '
        f'no explanations, no numbering.\n\n{original_text}'
    )

    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'HTTP-Referer': 'https://vitlingo.corruptor.pro'
    }

    body = {
        'model': model,
        'messages': [{'role': 'user', 'content': prompt}],
        'max_tokens': 2048
    }

    r = requests.post(OPENROUTER_URL, headers=headers, json=body, timeout=30)

    if not r.ok:
        raise AiTranslationError(_extract_error_message(r))

    data = r.json()

    if 'choices' not in data or not data['choices']:
        raise AiTranslationError(_extract_error_message(r))

    translated_text = data['choices'][0]['message']['content'].strip()
    translated_lines = translated_text.split('\n')
    result = []

    for i, orig in enumerate(lines):
        orig_text = orig['text'] if isinstance(orig, dict) else str(orig)
        trans = translated_lines[i] if i < len(translated_lines) else ''

        result.append({'text': orig_text, 'translation': trans, 'time': orig.get('time') if isinstance(orig, dict) else None})

    return json.dumps(result)

def translate_word_with_ai(word, context_line, target_lang, api_key, model, source_lang='tr'):
    lang_name = LANG_NAMES.get(target_lang, target_lang)
    source_name = LANG_NAMES.get(source_lang, source_lang)
    context_snippet = _trim_context_around_word(context_line, word)

    if context_snippet:
        prompt = (
            f'Context snippet: "{context_snippet}"\n'
            f'What does the {source_name} word "{word}" mean in {lang_name}?\n'
            f'Give a short dictionary-style gloss of 1-4 words only — the '
            f'base meaning plus grammatical role if relevant (e.g. "hand (locative)"). '
            f'Reply with the gloss only, nothing else.'
        )

    else:
        prompt = (
            f'What does the {source_name} word "{word}" mean in {lang_name}?\n'
            f'Give a short dictionary-style gloss of 1-4 words only. '
            f'Reply with the gloss only, nothing else.'
        )

    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'HTTP-Referer': 'https://vitlingo.corruptor.pro'

    }
    body = {
        'model': model,
        'messages': [{'role': 'user', 'content': prompt}],
        'max_tokens': 60
    }

    r = requests.post(OPENROUTER_URL, headers=headers, json=body, timeout=20)

    if not r.ok:
        raise AiTranslationError(_extract_error_message(r))

    data = r.json()

    if 'choices' not in data or not data['choices']:
        raise AiTranslationError(_extract_error_message(r))

    gloss = data['choices'][0]['message']['content'].strip().strip('"').strip()

    return gloss

def _trim_context_around_word(context_line, word):
    if not context_line or not word:
        return ''

    words = context_line.split()
    lower_word = word.lower()
    idx = next((i for i, w in enumerate(words) if lower_word in w.lower()), None)

    if idx is None:
        return ''

    start = max(0, idx - 2)
    end = min(len(words), idx + 3)

    return ' '.join(words[start:end])

def translate_words_batch_with_ai(word_contexts, target_lang, api_key, model):
    lang_name = LANG_NAMES.get(target_lang, target_lang)

    numbered_items = '\n'.join(
        f'{i + 1}. word: "{word}" — in line: "{context}"'
        for i, (word, context) in enumerate(word_contexts)
    )

    prompt = (
        f'For each numbered Turkish word below, give a short {lang_name} '
        f'dictionary-style gloss (1-4 words, base meaning plus grammatical '
        f'role if relevant, e.g. "hand (locative)"). Use the lyric line only '
        f'as context to disambiguate — do not translate the whole line.\n\n'
        f'{numbered_items}\n\n'
        f'Reply with ONLY a JSON object mapping each number to its gloss, '
        f'like {{"1": "gloss one", "2": "gloss two"}}. No other text.'
    )

    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'HTTP-Referer': 'https://vitlingo.corruptor.pro'

    }

    body = {
        'model': model,
        'messages': [{'role': 'user', 'content': prompt}],
        'max_tokens': 60 * len(word_contexts) + 200
    }

    r = requests.post(OPENROUTER_URL, headers=headers, json=body, timeout=60)

    if not r.ok:
        raise AiTranslationError(_extract_error_message(r))

    raw_text = r.json()['choices'][0]['message']['content'].strip()
    raw_text = raw_text.replace('```json', '').replace('```', '').strip()

    try:
        index_to_gloss = json.loads(raw_text)
    except:
        raise AiTranslationError('Model did not return valid JSON for the word batch')

    result = {}

    for i, (word, _context) in enumerate(word_contexts):
        gloss = index_to_gloss.get(str(i + 1))

        if gloss:
            result[word] = gloss.strip()

    return result

def translate_phrases_batch_with_ai(phrases, target_lang, api_key, model):
    lang_name = LANG_NAMES.get(target_lang, target_lang)

    numbered_items = '\n'.join(
        f'{i + 1}. "{phrase}"'
        for i, phrase in enumerate(phrases)
    )

    prompt = (
        f'Translate each numbered Turkish lyric line below into natural {lang_name}.\n\n'
        f'{numbered_items}\n\n'
        f'Reply with ONLY a JSON object mapping each number to its translation, '
        f'like {{"1": "translation one", "2": "translation two"}}. No other text.'
    )

    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'HTTP-Referer': 'https://vitlingo.corruptor.pro'
    }

    body = {
        'model': model,
        'messages': [{'role': 'user', 'content': prompt}],
        'max_tokens': 80 * len(phrases) + 200
    }

    r = requests.post(OPENROUTER_URL, headers=headers, json=body, timeout=60)

    if not r.ok:
        raise AiTranslationError(_extract_error_message(r))

    raw_text = r.json()['choices'][0]['message']['content'].strip()
    raw_text = raw_text.replace('```json', '').replace('```', '').strip()

    try:
        index_to_translation = json.loads(raw_text)
    except:
        raise AiTranslationError('Model did not return valid JSON for the phrase batch')

    result = {}

    for i, phrase in enumerate(phrases):
        translation = index_to_translation.get(str(i + 1))

        if translation:
            result[phrase] = translation.strip()

    return result

def _extract_error_message(response):
    try:
        data = response.json()
        msg = data.get('error', {}).get('message', '')

        if msg:
            return f'OpenRouter error ({response.status_code}): {msg}'
    except:
        pass

    return f'OpenRouter request failed with status {response.status_code}'
