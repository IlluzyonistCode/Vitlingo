import { useState, useEffect } from 'react';
import { useRouter } from 'next/router';
import AppLayout from '../components/layout/AppLayout';
import { useRequireAuth } from '../hooks/useRequireAuth';
import api from '../utils/api';
import toast from 'react-hot-toast';
import { ChevronRight, X, Check, RefreshCw } from 'lucide-react';
import styles from '../styles/train.module.css';

const MODES = [
  {
    id: 'flashcard',
    label: 'Flashcards',
    desc: 'See a Turkish word — recall its meaning. SRS scheduling: only due cards.',
    hard: false
  },
  {
    id: 'translate_to_native',
    label: 'TR → Native',
    desc: 'Read a Turkish word or phrase, write the translation. AI-checked.',
    hard: true
  },
  {
    id: 'translate_to_tr',
    label: 'Native → TR',
    desc: 'Read in your language, write in Turkish. Morphology accepted. Hard.',
    hard: true
  },
  {
    id: 'cloze',
    label: 'Fill the Gap',
    desc: 'A lyric line with one word missing — type the correct word.',
    hard: true
  },
  {
    id: 'construct',
    label: 'Build the Line',
    desc: 'Shuffled words from a lyric — arrange them into the correct sentence.',
    hard: true
  },
  {
    id: 'dictation',
    label: 'Dictation',
    desc: 'Shown the native meaning — type the Turkish word from memory.',
    hard: true
  }
];

export default function TrainPage() {
  const router = useRouter();
  
  const { user } = useRequireAuth();

  const [dueCount, setDueCount] = useState(0);
  const [playlists, setPlaylists] = useState([]);
  const [mode, setMode] = useState('flashcard');
  const [playlistId, setPlaylistId] = useState('');
  const [count, setCount] = useState(20);
  const [session, setSession] = useState(null);
  const [taskIdx, setTaskIdx] = useState(0);
  const [answer, setAnswer] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [sessionDone, setSessionDone] = useState(false);
  const [score, setScore] = useState(0);
  const [openrouterKey, setOpenrouterKey] = useState('');
  const [aiModel, setAiModel] = useState('deepseek/deepseek-v4-flash');
  const [constructSelected, setConstructSelected] = useState([]);
  const [flipped, setFlipped] = useState(false);

  useEffect(() => {
    api.get('/vocab/due-count').then(r => setDueCount(r.data.count)).catch(() => {});
    api.get('/tracks/playlists').then(r => setPlaylists(r.data)).catch(() => {});

    const k = localStorage.getItem('vl_or_key');
    const m = localStorage.getItem('vl_or_model');

    if (k) setOpenrouterKey(k);

    if (m) setAiModel(m);
  }, []);

  const startSession = async () => {
    setLoading(true);

    try {
      const r = await api.post('/train/session/start', {
        mode,
        playlist_id: playlistId || null,
        count
      });

      setSession(r.data);
      setTaskIdx(0);
      setAnswer('');
      setResult(null);
      setScore(0);
      setSessionDone(false);
      setConstructSelected([]);
      setFlipped(false);
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to start session');
    } finally {
      setLoading(false);
    }
  }

  const currentTask = session?.tasks[taskIdx];
  const needsAi = ['translate_to_tr', 'translate_to_native', 'cloze', 'construct', 'dictation'].includes(mode);

  const submitAnswer = async (given) => {
    if (!currentTask) return;

    setLoading(true);

    try {
      const payload = {
        vocab_id: currentTask.vocab_id,
        given: given || answer,
        mode
      };

      if (needsAi && openrouterKey) {
        payload.key = openrouterKey;
        payload.model = aiModel;
      }

      const r = await api.post(`/train/session/${session.session_id}/answer`, payload);

      setResult(r.data);

      if (r.data.correct) setScore(s => s + 1);
    } catch {
      toast.error('Failed to submit answer');
    } finally {
      setLoading(false);
    }
  }

  const next = async () => {
    const nextIdx = taskIdx + 1;

    if (nextIdx >= session.tasks.length) {
      await api.post(`/train/session/${session.session_id}/finish`);

      setSessionDone(true);
    } else {
      setTaskIdx(nextIdx);
      setAnswer('');
      setResult(null);
      setConstructSelected([]);
      setFlipped(false);
    }
  }

  const handleConstruct = word => {
    setConstructSelected(prev => {
      if (prev.includes(word)) return prev.filter(w => w !== word);

      return [...prev, word];
    })
  }

  const submitConstruct = () => submitAnswer(constructSelected.join(' '));

  useEffect(() => {
    if (!session || sessionDone || currentTask?.mode !== 'flashcard') return;

    const handleKey = e => {
      if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;

      if (result) {
        if (e.code === 'Space' || e.key === 'Enter') {
          e.preventDefault();
          
          next();
        }

        return;
      }

      if (e.code === 'Space') {
        e.preventDefault();

        setFlipped(f => !f);

        return;
      }

      if (!flipped) return;

      if (e.key === 'ArrowLeft' || e.key === '0') {
        e.preventDefault();

        submitAnswer('__wrong__');
      } else if (e.key === 'ArrowRight' || e.key === '1') {
        e.preventDefault();

        submitAnswer(currentTask.word_native);
      }
    };

    window.addEventListener('keydown', handleKey);

    return () => window.removeEventListener('keydown', handleKey);
  }, [session, sessionDone, currentTask, flipped, result, taskIdx]);

  if (sessionDone) {
    const total = session.tasks.length;

    const pct = Math.round(score / total * 100);

    return (
      <AppLayout>
        <div className={styles.done}>
          <div className={styles.doneCard}>
            <div className={styles.doneEmoji}>{pct >= 80 ? '🔥' : pct >= 50 ? '💪' : '📚'}</div>
            <h2 className={styles.doneTitle}>Session complete</h2>
            <div className={styles.doneStat}>{score} / {total} correct — {pct}%</div>
            <div className={styles.doneBtns}>
              <button className={styles.btnPrimary} onClick={startSession}>Train again</button>
              <button
                className={styles.btnSecondary}
                onClick={() => {
                  setSession(null);
                  setSessionDone(false);
                  setTaskIdx(0);
                  setResult(null);
                  setAnswer('');
                  setConstructSelected([]);
                  setFlipped(false);
                }}
              >
                Back to modes
              </button>
            </div>
          </div>
        </div>
      </AppLayout>
    );
  }

  if (session) {
    const task = currentTask;
    const progress = ((taskIdx) / session.tasks.length) * 100;

    return (
      <AppLayout>
        <div className={styles.sessionRoot}>
          <div className={styles.sessionHeader}>
            <button className={styles.quitBtn} onClick={() => setSession(null)}><X size={15} /></button>
            <div className={styles.progressBarWrap}>
              <div className={styles.progressBar} style={{ width: `${progress}%` }} />
            </div>
            <span className={styles.progressText}>{taskIdx + 1} / {session.tasks.length}</span>
            <span className={styles.scoreChip}>{score} ✓</span>
          </div>

          <div className={styles.taskCard}>
            <div className={styles.modeTag}>{MODES.find(m => m.id === mode)?.label}</div>

            {task.mode === 'construct' ? (
              <>
                <div className={styles.prompt}>{task.prompt}</div>
                <div className={styles.constructArea}>
                  <div className={styles.constructResult}>
                    {constructSelected.length > 0
                      ? constructSelected.join(' ')
                      : <span className={styles.placeholder}>Tap words below to build the sentence</span>
                    }
                  </div>
                  <div className={styles.wordBank}>
                    {(task.words || []).map((w, i) => (
                      <button
                        key={i}
                        className={`${styles.wordChip} ${constructSelected.includes(w) ? styles.chipUsed : ''}`}
                        onClick={() => !result && handleConstruct(w)}
                        disabled={!!result}
                      >
                        {w}
                      </button>
                    ))}
                  </div>
                  {!result && (
                    <button
                      className={styles.checkBtn}
                      onClick={submitConstruct}
                      disabled={loading || constructSelected.length === 0}
                    >
                      Check
                    </button>
                  )}
                </div>
              </>
            ) : task.mode === 'flashcard' ? (
              <>
                <div
                  className={styles.flashCardWrap}
                  onClick={() => !result && setFlipped(f => !f)}
                >
                  <div className={`${styles.flashCard} ${flipped ? styles.flashCardFlipped : ''}`}>
                    <div className={styles.flashFace}>
                      <div className={styles.flashWord}>{task.prompt}</div>
                      {!flipped && <div className={styles.flashHint}>Tap or press Space to flip</div>}
                    </div>
                    <div className={`${styles.flashFace} ${styles.flashFaceBack}`}>
                      <div className={styles.flashNative}>{task.word_native}</div>
                    </div>
                  </div>
                </div>
                {flipped && !result && (
                  <>
                    <div className={styles.flashBtns}>
                      <button className={styles.btnWrong} onClick={() => submitAnswer('__wrong__')}>
                        Did not know <span className={styles.kbd}>←</span>
                      </button>
                      <button className={styles.btnRight} onClick={() => submitAnswer(task.word_native)}>
                        Knew it <span className={styles.kbd}>→</span>
                      </button>
                    </div>
                    <div className={styles.flashKbdHint}>
                      or press <span className={styles.kbd}>0</span> / <span className={styles.kbd}>1</span>
                    </div>
                  </>
                )}
              </>
            ) : (
              <>
                <div className={styles.prompt}>{task.prompt}</div>
                {task.mode === 'cloze' && (
                  <div className={styles.clozeHint}>
                    Missing word: <span className={styles.blank}>___</span>
                  </div>
                )}
                {!result && (
                  <div className={styles.answerRow}>
                    <input
                      className={styles.answerInput}
                      value={answer}
                      onChange={e => setAnswer(e.target.value)}
                      onKeyDown={e => e.key === 'Enter' && !loading && submitAnswer()}
                      placeholder='Your answer...'
                      autoFocus
                    />
                    <button
                      className={styles.checkBtn}
                      onClick={() => submitAnswer()}
                      disabled={loading || !answer.trim()}
                    >
                      {loading ? <RefreshCw size={14} className={styles.spin} /> : 'Check'}
                    </button>
                  </div>
                )}
              </>
            )}

            {result && (
              <div className={`${styles.resultBox} ${result.correct ? styles.resultOk : styles.resultBad}`}>
                <div className={styles.resultIcon}>
                  {result.correct ? <Check size={18} /> : <X size={18} />}
                </div>
                <div className={styles.resultContent}>
                  {result.correct ? (
                    <span className={styles.resultText}>Correct!</span>
                  ) : (
                    <>
                      <span className={styles.resultText}>
                        Correct answer: <strong>{result.expected}</strong>
                      </span>
                      {result.feedback && (
                        <span className={styles.resultFeedback}>{result.feedback}</span>
                      )}
                    </>
                  )}
                </div>
                <button className={styles.nextBtn} onClick={next} autoFocus>
                  {taskIdx + 1 >= session.tasks.length ? 'Finish' : 'Next →'}
                </button>
              </div>
            )}
          </div>

          {needsAi && !openrouterKey && (
            <div className={styles.aiWarning}>
              ⚠ No OpenRouter key — answers will be checked by exact match only.{' '}
              <span className={styles.aiLink} onClick={() => router.push('/settings')}>Add key in Settings →</span>
            </div>
          )}
        </div>
      </AppLayout>
    );
  }

  return (
    <AppLayout>
      <div className={styles.root}>
        <div className={styles.header}>
          <h1 className={styles.pageTitle}>Train</h1>
          {dueCount > 0 && (
            <div className={styles.dueBadge}>
              <span className={styles.dueDot} />
              {dueCount} cards due for review
            </div>
          )}
        </div>

        <div className={styles.modesGrid}>
          {MODES.map(m => (
            <button
              key={m.id}
              className={`${styles.modeCard} ${mode === m.id ? styles.modeActive : ''}`}
              onClick={() => setMode(m.id)}
            >
              <div className={styles.modeName}>
                {m.label}
                {m.hard && <span className={styles.hardTag}>Hard</span>}
              </div>
              <div className={styles.modeDesc}>{m.desc}</div>
            </button>
          ))}
        </div>

        <div className={styles.config}>
          <div className={styles.configRow}>
            <label className={styles.configLabel}>Source</label>
            <select
              className={styles.select}
              value={playlistId}
              onChange={e => setPlaylistId(e.target.value)}
            >
              <option value=''>All listened tracks</option>
              {playlists.map(pl => <option key={pl.id} value={pl.id}>{pl.name}</option>)}
            </select>
          </div>
          <div className={styles.configRow}>
            <label className={styles.configLabel}>Cards per session</label>
            <input
              className={styles.numberInput}
              type='number'
              min={5}
              max={100}
              value={count}
              onChange={e => setCount(Number(e.target.value))}
            />
          </div>
        </div>

        <button
          className={styles.startBtn}
          onClick={startSession}
          disabled={loading}
        >
          {loading ? 'Starting...' : 'Start session'}
          <ChevronRight size={16} />
        </button>
      </div>
    </AppLayout>
  );
}
