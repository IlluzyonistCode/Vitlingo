import { useState, useEffect } from 'react';
import { useRouter } from 'next/router';
import AppLayout from '../components/layout/AppLayout';
import { useStore } from '../store';
import { useRequireAuth } from '../hooks/useRequireAuth';
import api from '../utils/api';
import toast from 'react-hot-toast';
import { BookOpen, Clock, Wand2 } from 'lucide-react';
import styles from '../styles/vocab.module.css';

function toDateOnly(value) {
    if (!value) return '';

    const d = new Date(value);

    if (isNaN(d.getTime())) return String(value).slice(0, 10);

    return d.toISOString().slice(0, 10);
}

export default function VocabPage() {
    const router = useRouter();

    const { user } = useRequireAuth();

    const [words, setWords] = useState([]);
    const [dueOnly, setDueOnly] = useState(false);
    const [entryType, setEntryType] = useState('word');
    const [loading, setLoading] = useState(true);
    const [translatingId, setTranslatingId] = useState(null);

    useEffect(() => {
        setLoading(true);

        api.get('/vocab/', { params: { due: dueOnly ? '1' : undefined, type: entryType } })
            .then(r => setWords(r.data))
            .catch(() => {})
            .finally(() => setLoading(false))
    }, [dueOnly, entryType]);

    const today = toDateOnly(new Date());

    const settings = useStore(s => s.settings);

    const retranslate = async word => {
        const key = settings ? .openrouter_key;
        const model = settings ? .openrouter_model || 'deepseek/deepseek-v4-flash';
        const lang = settings ? .native_lang || 'ru';

        if (!key) {
            toast.error('Add your OpenRouter key in Settings first');

            router.push('/settings');

            return;
        }

        setTranslatingId(word.id);

        try {
            const r = await api.post(`/vocab/${word.id}/translate-ai`, { key, model, lang });

            setWords(ws => ws.map(w => w.id === word.id ? { ...w, word_native: r.data.word_native } : w));

            toast.success('Translated');
        } catch (err) {
            toast.error(err.response ? .data ? .error || 'Translation failed');
        } finally {
            setTranslatingId(null);
        }
    }

    return (
        <AppLayout>
      <div className={styles.root}>
        <div className={styles.header}>
          <h1 className={styles.title}>Vocabulary</h1>
          <div className={styles.typeTabs}>
            <button
              className={`${styles.typeTab} ${entryType === 'word' ? styles.typeTabActive : ''}`}
              onClick={() => setEntryType('word')}
            >
              Words
            </button>
            <button
              className={`${styles.typeTab} ${entryType === 'phrase' ? styles.typeTabActive : ''}`}
              onClick={() => setEntryType('phrase')}
            >
              Phrases
            </button>
          </div>
          <button
            className={`${styles.filterBtn} ${dueOnly ? styles.filterActive : ''}`}
            onClick={() => setDueOnly(v => !v)}
          >
            <Clock size={13} /> Due today only
          </button>
          <button className={styles.trainBtn} onClick={() => router.push('/train')}>
            Train →
          </button>
        </div>

        {loading ? (
          <div className={styles.loading}>Loading...</div>
        ) : words.length === 0 ? (
          <div className={styles.empty}>
            <BookOpen size={32} />
            <p>No {entryType === 'phrase' ? 'phrases' : 'words'} yet.</p>
            <p className={styles.emptyHint}>
              Mark tracks as listened — {entryType === 'phrase' ? 'phrases' : 'words'} will be extracted automatically.
            </p>
          </div>
        ) : (
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>{entryType === 'phrase' ? 'Turkish line' : 'Turkish'}</th>
                  <th>Translation</th>
                  <th>Track</th>
                  <th>Next review</th>
                  <th>Reps</th>
                  <th>EF</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {words.map(w => {
                  const reviewDate = toDateOnly(w.next_review);
                  const isDue = reviewDate <= today;

                  return (
                    <tr key={w.id} className={isDue ? styles.due : ''}>
                      <td className={styles.wordTr}>{w.word_tr}</td>
                      <td className={styles.wordNative}>{w.word_native}</td>
                      <td className={styles.track}>{w.artist} — {w.title}</td>
                      <td className={`${styles.date} ${isDue ? styles.dateRed : ''}`}>
                        {reviewDate}
                      </td>
                      <td className={styles.mono}>{w.repetitions}</td>
                      <td className={styles.mono}>{Number(w.ease_factor).toFixed(1)}</td>
                      <td>
                        <button
                          className={styles.aiBtn}
                          onClick={() => retranslate(w)}
                          disabled={translatingId === w.id}
                          title='Re-translate with AI'
                        >
                          <Wand2 size={13} className={translatingId === w.id ? styles.spin : ''} />
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </AppLayout>
    );
}
