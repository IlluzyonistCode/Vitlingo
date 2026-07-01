import requests
import json

OPENROUTER_URL = 'https://openrouter.ai/api/v1/chat/completions'

JSON_FORMAT_HINT = json.dumps({'correct': True, 'feedback': None})


def check_answer_with_ai(given, word_tr, word_native, mode, api_key, model):
    if mode == 'translate_to_tr':
        prompt = (
            f'The student was asked to translate this to Turkish: [{word_native}]\n'
            f'The correct answer is: [{word_tr}]\n'
            f'The student answered: [{given}]\n\n'
            f'Is the answer correct or acceptable (considering morphology, synonyms, spelling)? '
            f'Reply with JSON only, no markdown, in this exact shape: {JSON_FORMAT_HINT} — '
            f'set correct to true or false, and feedback to a short reason only when false.'
        )

    elif mode == 'translate_to_native':
        prompt = (
            f'The student was asked to translate this Turkish text: [{word_tr}]\n'
            f'The reference translation is: [{word_native}]\n'
            f'The student answered: [{given}]\n\n'
            f'Is the answer correct or acceptable in meaning? '
            f'Reply with JSON only, no markdown, in this exact shape: {JSON_FORMAT_HINT} — '
            f'set correct to true or false, and feedback to a short reason only when false.'
        )

    elif mode in {'cloze', 'dictation'}:
        prompt = (
            f'The correct Turkish word is: [{word_tr}]\n'
            f'The student typed: [{given}]\n\n'
            f'Is this correct, accepting minor typos and Turkish character variants '
            f'(i/ı, u/ü, o/ö, s/ş, c/ç, g/ğ)? '
            f'Reply with JSON only, no markdown, in this exact shape: {JSON_FORMAT_HINT} — '
            f'feedback should stay null either way.'
        )

    elif mode == 'construct':
        prompt = (
            f'The correct Turkish sentence is: [{word_tr}]\n'
            f'The student constructed: [{given}]\n\n'
            f'Is this equivalent or acceptable Turkish? '
            f'Reply with JSON only, no markdown, in this exact shape: {JSON_FORMAT_HINT} — '
            f'set correct to true or false, and feedback to a short note only when false.'
        )

    else:
        return {
            'correct': given.strip().lower() == word_native.strip().lower(),
            'feedback': None
        }

    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'HTTP-Referer': 'https://vitlingo.corruptor.pro'
    }

    body = {
        'model': model,
        'messages': [{'role': 'user', 'content': prompt}],
        'max_tokens': 100
    }

    try:
        r = requests.post(OPENROUTER_URL, headers=headers, json=body, timeout=15)
        r.raise_for_status()

        text = r.json()['choices'][0]['message']['content'].strip()
        text = text.replace('```json', '').replace('```', '').strip()

        return json.loads(text)
    except Exception as e:
        print(f'[ai_checker] OpenRouter call failed, falling back to exact match: {e}')

        exact = given.strip().lower() == word_tr.strip().lower()

        return {'correct': exact, 'feedback': 'AI check failed — exact match used'}
