import { useState, useEffect } from 'react';
import { useRouter } from 'next/router';
import AppLayout from '../components/layout/AppLayout';
import { useRequireAuth } from '../hooks/useRequireAuth';
import toast from 'react-hot-toast';
import { Eye, EyeOff } from 'lucide-react';
import styles from '../styles/settings.module.css';

const MODELS = [
  'deepseek/deepseek-v4-flash',
  'openai/gpt-4o-mini',
  'openai/gpt-4o',
  'anthropic/claude-haiku',
  'anthropic/claude-sonnet-4-5',
  'google/gemini-flash-1.5',
  'google/gemini-pro-1.5',
  'mistralai/mistral-7b-instruct',
  'openrouter/free'
];

export default function SettingsPage() {
  const router = useRouter();

  const { user } = useRequireAuth();

  const [orKey, setOrKey] = useState('');
  const [orModel, setOrModel] = useState('deepseek/deepseek-v4-flash');
  const [musixmatchKey, setMusixmatchKey] = useState('');
  const [youtubeKey, setYoutubeKey] = useState('');
  const [nativeLang, setNativeLang] = useState('ru');
  const [showKey, setShowKey] = useState(false);

  useEffect(() => {
    setOrKey(localStorage.getItem('vl_or_key') || '');
    setOrModel(localStorage.getItem('vl_or_model') || 'deepseek/deepseek-v4-flash');
    setMusixmatchKey(localStorage.getItem('vl_musixmatch_key') || '');
    setYoutubeKey(localStorage.getItem('vl_youtube_key') || '');
    setNativeLang(localStorage.getItem('vl_native_lang') || 'ru');
  }, []);

  const save = () => {
    localStorage.setItem('vl_or_key', orKey);
    localStorage.setItem('vl_or_model', orModel);
    localStorage.setItem('vl_musixmatch_key', musixmatchKey);
    localStorage.setItem('vl_youtube_key', youtubeKey);
    localStorage.setItem('vl_native_lang', nativeLang);

    toast.success('Settings saved');
  };

  return (
    <AppLayout>
      <div className={styles.root}>
        <h1 className={styles.title}>Settings</h1>

        <section className={styles.section}>
          <div className={styles.sectionTitle}>AI / Translation</div>
          <div className={styles.sectionDesc}>
            Used for AI translations and checking training answers.
            Your key is stored locally in the browser only — never sent to Vitlingo servers.
          </div>

          <div className={styles.field}>
            <label className={styles.label}>OpenRouter API key</label>
            <div className={styles.keyRow}>
              <input
                className={styles.input}
                type={showKey ? 'text' : 'password'}
                value={orKey}
                onChange={e => setOrKey(e.target.value)}
                placeholder='sk-or-...'
              />
              <button className={styles.eyeBtn} onClick={() => setShowKey(v => !v)}>
                {showKey ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </div>
            <div className={styles.hint}>
              Get your key at{' '}
              <a href='https://openrouter.ai/keys' target='_blank' rel='noreferrer' className={styles.link}>
                openrouter.ai/keys
              </a>
            </div>
          </div>

          <div className={styles.field}>
            <label className={styles.label}>Model</label>
            <select
              className={styles.select}
              value={orModel}
              onChange={e => setOrModel(e.target.value)}
            >
              {MODELS.map(m => <option key={m} value={m}>{m}</option>)}
            </select>
            <div className={styles.hint}>
              Free models are marked :free. Paid models give better translation quality.
            </div>
          </div>
        </section>

        <section className={styles.section}>
          <div className={styles.sectionTitle}>Lyrics sources</div>
          <div className={styles.sectionDesc}>
            Both keys are optional — lyrics and YouTube links are found
            through free scraping by default. These are only used as
            extra fallback sources. Stored locally in the browser only.
          </div>

          <div className={styles.field}>
            <label className={styles.label}>Musixmatch API key</label>
            <div className={styles.keyRow}>
              <input
                className={styles.input}
                type={showKey ? 'text' : 'password'}
                value={musixmatchKey}
                onChange={e => setMusixmatchKey(e.target.value)}
                placeholder='Optional'
              />
              <button className={styles.eyeBtn} onClick={() => setShowKey(v => !v)}>
                {showKey ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </div>
            <div className={styles.hint}>
              Get your key at{' '}
              <a href='https://developer.musixmatch.com' target='_blank' rel='noreferrer' className={styles.link}>
                developer.musixmatch.com
              </a>
            </div>
          </div>

          <div className={styles.field}>
            <label className={styles.label}>YouTube Data API key</label>
            <div className={styles.keyRow}>
              <input
                className={styles.input}
                type={showKey ? 'text' : 'password'}
                value={youtubeKey}
                onChange={e => setYoutubeKey(e.target.value)}
                placeholder='Optional'
              />
              <button className={styles.eyeBtn} onClick={() => setShowKey(v => !v)}>
                {showKey ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </div>
            <div className={styles.hint}>
              Get your key at{' '}
              <a href='https://console.cloud.google.com/apis/credentials' target='_blank' rel='noreferrer' className={styles.link}>
                console.cloud.google.com
              </a>
              {' '}— enable the YouTube Data API v3 first.
            </div>
          </div>
        </section>

        <section className={styles.section}>
          <div className={styles.sectionTitle}>Language</div>

          <div className={styles.field}>
            <label className={styles.label}>Native language (for translations)</label>
            <select
              className={styles.select}
              value={nativeLang}
              onChange={e => setNativeLang(e.target.value)}
            >
              <option value='ru'>Russian</option>
              <option value='en'>English</option>
              <option value='de'>German</option>
              <option value='fr'>French</option>
              <option value='es'>Spanish</option>
            </select>
          </div>
        </section>

        <button className={styles.saveBtn} onClick={save}>Save settings</button>
      </div>
    </AppLayout>
  );
}
