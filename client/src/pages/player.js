import { useState, useEffect, useRef, useCallback } from 'react';
import { useRouter } from 'next/router';
import AppLayout from '../components/layout/AppLayout';
import { useStore } from '../store';
import { useRequireAuth } from '../hooks/useRequireAuth';
import api from '../utils/api';
import toast from 'react-hot-toast';
import {
    Play,
    Pause,
    SkipBack,
    SkipForward,
    Star,
    Heart,
    Check,
    RefreshCw,
    Wand2,
    BookOpen,
    Volume2,
    VolumeX,
    Keyboard
} from 'lucide-react';
import styles from '../styles/player.module.css';
import LyricLine from '../components/player/LyricLine';

export default function PlayerPage() {
    const router = useRouter();

    const { currentTrack, setCurrentTrack } = useStore();

    const saveSettings = useStore(s => s.saveSettings);

    const { user } = useRequireAuth();

    const ytRef = useRef(null);
    const origScrollRef = useRef(null);
    const transScrollRef = useRef(null);
    const syncingScroll = useRef(false);
    const ytReadyRef = useRef(false);
    const lineRefsOrig = useRef([]);
    const lastSyncedLineRef = useRef(null);

    const [lyrics, setLyrics] = useState([]);
    const [activeLine, setActiveLine] = useState(null);
    const [hoveredLine, setHoveredLine] = useState(null);
    const [selectedLang, setSelectedLang] = useState('ru');
    const [selectedSource, setSelectedSource] = useState(null);
    const [fetching, setFetching] = useState(false);
    const [translating, setTranslating] = useState(false);
    const [playing, setPlaying] = useState(false);
    const [speed, setSpeed] = useState(1);
    const [volume, setVolume] = useState(100);
    const [showShortcuts, setShowShortcuts] = useState(false);
    const wordCache = useRef({});
    const [, setCacheVersion] = useState(0);
    const bumpCacheVersion = useCallback(() => setCacheVersion(v => v + 1), []);
    const previousVolumeRef = useRef(100);
    const [ytReady, setYtReady] = useState(false);
    const [showAiPanel, setShowAiPanel] = useState(false);
    const [reExtracting, setReExtracting] = useState(false);

    const settings = useStore(s => s.settings);

    const openrouterKey = settings?.openrouter_key || '';
    const aiModel = settings?.openrouter_model || 'deepseek/deepseek-v4-flash';
    const musixmatchKey = settings?.musixmatch_key || undefined;

    const toLines = raw => {
        if (!raw) return [];

        if (Array.isArray(raw)) return raw;

        try {
          return JSON.parse(raw);
        } catch {
          return [];
        }
    }

    const ORIG_SOURCE_PREF = ['lrclib', 'musixmatch', 'genius', 'lyricstranslate', 'custom'];

    const origLyric = ORIG_SOURCE_PREF
        .map(src => lyrics.find(l => l.lang === 'tr' && l.source === src))
        .find(Boolean) || lyrics.find(l => l.lang === 'tr');

    const transLyric = lyrics.find(l => l.lang === selectedLang && l.source === selectedSource);

    const origLines = toLines(origLyric?.content);
    const transLines = toLines(transLyric?.content);

    const hasSync = origLyric?.source === 'lrclib' && origLines.some(l => typeof l === 'object' && typeof l.time === 'number');

    useEffect(() => {
        if (!settings) return;

        setSelectedLang(settings.native_lang || 'ru');
    }, [settings])

    useEffect(() => {
        if (!currentTrack) return;

        setLyrics([]);
        setActiveLine(null);
        
        lastSyncedLineRef.current = null;
        lineRefsOrig.current = [];

        api.get(`/lyrics/${currentTrack.id}`)
            .then(r => {
                setLyrics(r.data);
                autoSelectSource(r.data)
            })
            .catch(() => {});
    }, [currentTrack?.id]);

    useEffect(() => {
        const handleKeyDown = e => {
            const tag = document.activeElement?.tagName;

            const isTyping = tag === 'INPUT' || tag === 'TEXTAREA' || document.activeElement?.isContentEditable;

            if (isTyping) return;

            if (e.key === '?' || (e.shiftKey && e.key === '/')) {
                e.preventDefault();

                setShowShortcuts(v => !v);

                return;
            }

            if (!currentTrack?.yt_id) return;

            switch (e.key) {
                case ' ':
                    e.preventDefault();

                    togglePlay();

                    break;

                case 'ArrowLeft':
                    e.preventDefault();

                    seek(-5);

                    break;

                case 'ArrowRight':
                    e.preventDefault();

                    seek(5);

                    break;

                case 'ArrowUp':
                    e.preventDefault();

                    changeVolume(5);

                    break;

                case 'ArrowDown':
                    e.preventDefault();

                    changeVolume(-5);

                    break;

                case '[':
                    e.preventDefault();

                    changeSpeed(-1);

                    break;

                case ']':
                    e.preventDefault();

                    changeSpeed(1);

                    break;

                case 'm':
                case 'M':
                    e.preventDefault();

                    if (volume > 0) {
                        previousVolumeRef.current = volume;

                        changeVolume(-volume);
                    }
                    
                    else changeVolume(previousVolumeRef.current);

                    break;

                default:
                    break;
            }
        };

        window.addEventListener('keydown', handleKeyDown);

        return () => window.removeEventListener('keydown', handleKeyDown);
    }, [currentTrack, playing, volume, speed]);

    useEffect(() => {
        if (!currentTrack?.yt_id) return;

        const initPlayer = () => {
            if (ytRef.current) {
                ytRef.current.destroy();
                ytRef.current = null;
            }

            setYtReady(false);

            ytReadyRef.current = false;

            ytRef.current = new window.YT.Player('yt-player', {
                videoId: currentTrack.yt_id,
                playerVars: { autoplay: 0, controls: 1, modestbranding: 1, rel: 0 },
                events: {
                    onReady: () => {
                        ytReadyRef.current = true;

                        setYtReady(true);
                    },
                    onStateChange: e => setPlaying(e.data === window.YT.PlayerState.PLAYING)
                }
            });
        }

        if (window.YT && window.YT.Player) initPlayer();

        else {
            const prev = window.onYouTubeIframeAPIReady;

            window.onYouTubeIframeAPIReady = () => {
                if (prev) prev();

                initPlayer();
            }

            if (!document.querySelector('script[src*="youtube.com/iframe_api"]')) {
                const tag = document.createElement('script');
                tag.src = 'https://www.youtube.com/iframe_api';

                document.head.appendChild(tag);
            }
        }

        return () => {
            if (ytRef.current) {
                ytRef.current.destroy();
                ytRef.current = null;
            }

            ytReadyRef.current = false;

            setYtReady(false);
        }
    }, [currentTrack?.yt_id]);

    const autoSelectSource = useCallback(data => {
        if (!data.length) return;

        const pref = ['lyricstranslate', 'musixmatch', 'genius', 'ai', 'custom'];

        const savedLang = settings?.native_lang || 'ru';

        for (const src of pref) {
            const found = data.find(l => l.source === src && l.lang === savedLang);

            if (found) {
                setSelectedSource(found.source);
                setSelectedLang(found.lang);

                return;
            }
        }

        const nonTr = data.find(l => l.lang !== 'tr');

        if (nonTr) {
            setSelectedSource(nonTr.source);
            setSelectedLang(nonTr.lang);
        }
    }, []);

    useEffect(() => {
        if (!hasSync || !playing) return;

        const interval = setInterval(() => {
            if (!ytReadyRef.current || !ytRef.current) return;

            const time = ytRef.current.getCurrentTime();

            let idx = -1;

            for (let i = 0; i < origLines.length; i++) {
                const lineTime = typeof origLines[i] === 'object' ? origLines[i].time : null;

                if (lineTime == null) continue;

                if (lineTime <= time) idx = i;

                else break;
            }

            if (idx !== -1 && idx !== lastSyncedLineRef.current) {
                lastSyncedLineRef.current = idx;

                setActiveLine(idx);

                const el = lineRefsOrig.current[idx];

                if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
        }, 250);

        return () => clearInterval(interval);
    }, [hasSync, playing, origLines]);

    const handleLineClick = i => {
        setActiveLine(i);

        if (hasSync && ytReadyRef.current) {
            const line = origLines[i];
            const time = typeof line === 'object' ? line.time : null;

            if (time != null) {
                lastSyncedLineRef.current = i;

                ytRef.current.seekTo(time, true);
            }
        }
    }

    const fetchLyrics = async () => {
        setFetching(true);

        try {
            const r = await api.post(`/lyrics/${currentTrack.id}/fetch`, { lang: selectedLang, musixmatch_key: musixmatchKey });

            setLyrics(r.data);
            autoSelectSource(r.data);

            toast.success(`Found ${r.data.length} source(s)`);
        } catch {
            toast.error('Could not fetch lyrics');
        } finally {
            setFetching(false);
        }
    }

    const translateWithAi = async () => {
        if (!openrouterKey) {
          toast.error('Add your OpenRouter key in Settings');

          return;
        }

        setTranslating(true);

        try {
            const r = await api.post(`/lyrics/${currentTrack.id}/translate-ai`, {
                key: openrouterKey,
                model: aiModel,
                lang: selectedLang
            });

            setLyrics(prev => {
                const filtered = prev.filter(l => !(l.lang === r.data.lang && l.source === 'ai'));

                return [...filtered, r.data];
            });

            setSelectedSource('ai');

            toast.success('AI translation ready');
        } catch (err) {
            toast.error(err.response?.data?.error || 'AI translation failed');
        } finally {
            setTranslating(false);
        }
    }

    const markListened = async () => {
        if (currentTrack.is_listened) return;

        try {
            const nativeLang = settings?.native_lang || 'ru';

            const r = await api.patch(`/tracks/${currentTrack.id}`, {
                is_listened: true,
                openrouter_key: openrouterKey || undefined,
                model: aiModel,
                target_lang: nativeLang
            });

            setCurrentTrack({ ...currentTrack, ...r.data });

            if (r.data.vocab_will_extract) {
                const mode = openrouterKey ? 'AI-translated' : 'Wiktionary-based';

                toast.success(`Marked listened — extracting ${mode} vocabulary in the background`);
            }

            else toast('Marked listened — fetch lyrics first to extract vocabulary', { icon: '⚠️' });
        } catch {
            toast.error('Failed to update');
        }
    }

    const reExtractVocab = async () => {
        setReExtracting(true);

        try {
            const nativeLang = settings?.native_lang || 'ru';

            const r = await api.post(`/tracks/${currentTrack.id}/reextract-vocab`, {
                openrouter_key: openrouterKey || undefined,
                model: aiModel,
                target_lang: nativeLang
            });

            const mode = openrouterKey ? 'AI translation' : 'Wiktionary';

            toast.success(`Cleared ${r.data.deleted} old entries — re-extracting with ${mode} now`);
        } catch (err) {
            toast.error(err.response?.data?.error || 'Re-extraction failed');
        } finally {
            setReExtracting(false);
        }
    }

    const toggleFav = async () => {
        try {
            const r = await api.patch(`/tracks/${currentTrack.id}`, { is_favorite: !currentTrack.is_favorite });

            setCurrentTrack({ ...currentTrack, ...r.data });
        } catch {}
    }

    const setRating = async star => {
        const newRating = currentTrack.rating === star ? 0 : star;

        try {
            const r = await api.patch(`/tracks/${currentTrack.id}`, { rating: newRating });

            setCurrentTrack({ ...currentTrack, ...r.data });
        } catch {}
    }

    const togglePlay = () => {
        if (!ytReadyRef.current) return;

        playing ? ytRef.current.pauseVideo() : ytRef.current.playVideo();
    }

    const seek = delta => {
        if (!ytReadyRef.current) return;

        ytRef.current.seekTo(ytRef.current.getCurrentTime() + delta, true);
    }

    const SPEEDS = [0.5, 0.75, 1, 1.25];

    const changeSpeed = direction => {
        const idx = SPEEDS.indexOf(speed);
        const nextIdx = direction === undefined
            ? (idx + 1) % SPEEDS.length
            : Math.min(SPEEDS.length - 1, Math.max(0, idx + direction));
        const next = SPEEDS[nextIdx];

        setSpeed(next);

        if (ytReadyRef.current) ytRef.current.setPlaybackRate(next);
    }

    const changeVolume = delta => {
        if (!ytReadyRef.current) return;

        const next = Math.min(100, Math.max(0, volume + delta));

        setVolume(next);

        ytRef.current.setVolume(next);
    }

    const handleScroll = source => () => {
        if (syncingScroll.current) return;

        const from = source === 'orig' ? origScrollRef.current : transScrollRef.current;
        const to = source === 'orig' ? transScrollRef.current : origScrollRef.current;

        if (!from || !to) return;

        const fromMax = from.scrollHeight - from.clientHeight;
        const ratio = fromMax > 0 ? from.scrollTop / fromMax : 0;
        const toMax = to.scrollHeight - to.clientHeight;

        syncingScroll.current = true;

        to.scrollTop = ratio * toMax;

        requestAnimationFrame(() => { syncingScroll.current = false });
    }

    const uniqueSources = [...new Set(lyrics.filter(l => l.lang !== 'tr').map(l => l.source))];
    const uniqueLangs = [...new Set(lyrics.filter(l => l.lang !== 'tr').map(l => l.lang))];

    if (!currentTrack)
        return (
            <AppLayout>
        <div className={styles.empty}>
          <p>No track selected.</p>
          <button className={styles.linkBtn} onClick={() => router.push('/library')}>Open Library →</button>
        </div>
      </AppLayout>
        );

    return (
        <AppLayout>
      <div className={styles.root}>

        <div className={styles.top}>
          <div className={styles.trackInfo}>
            <span className={styles.artist}>{currentTrack.artist}</span>
            <span className={styles.title}>{currentTrack.title}</span>
          </div>

          <div className={styles.controls}>
            <button className={styles.ctrl} onClick={() => seek(-10)} title='-10s'>
              <SkipBack size={16} />
            </button>
            <button className={`${styles.ctrl} ${styles.playBtn}`} onClick={togglePlay}>
              {playing ? <Pause size={18} /> : <Play size={18} />}
            </button>
            <button className={styles.ctrl} onClick={() => seek(10)} title='+10s'>
              <SkipForward size={16} />
            </button>
            <button className={`${styles.ctrl} ${styles.speed}`} onClick={() => changeSpeed()}>
              {speed}x
            </button>
            <div className={styles.volumeIndicator} title='Volume (↑ / ↓ to change, M to mute)'>
              {volume === 0 ? <VolumeX size={15} /> : <Volume2 size={15} />}
              <span>{volume}%</span>
            </div>
            <button className={styles.ctrl} onClick={() => setShowShortcuts(true)} title='Keyboard shortcuts (?)'>
              <Keyboard size={16} />
            </button>
          </div>

          <div className={styles.trackActions}>
            <div className={styles.stars}>
              {[1, 2, 3, 4, 5].map(s => (
                <Star
                  key={s}
                  size={15}
                  className={s <= currentTrack.rating ? styles.starOn : styles.starOff}
                  onClick={() => setRating(s)}
                />
              ))}
            </div>
            <button
              className={`${styles.iconBtn} ${currentTrack.is_favorite ? styles.favOn : ''}`}
              onClick={toggleFav}
              title='Favorite'
            >
              <Heart size={16} />
            </button>
            <button
              className={`${styles.iconBtn} ${currentTrack.is_listened ? styles.listenedOn : ''}`}
              onClick={markListened}
              title='Mark as listened'
            >
              <Check size={16} />
            </button>
            {currentTrack.is_listened && (
              <button
                className={styles.iconBtn}
                onClick={reExtractVocab}
                disabled={reExtracting}
                title='Re-extract vocabulary (clears old entries and rebuilds them)'
              >
                <BookOpen size={16} className={reExtracting ? styles.spin : ''} />
              </button>
            )}
          </div>
        </div>

        {currentTrack.yt_id && (
          <div className={styles.ytWrap}>
            <div id='yt-player' className={styles.ytPlayer} />
          </div>
        )}

        <div className={styles.lyricsArea}>
          <div className={styles.lyricsHeader}>
            <div className={styles.sourceControls}>
              <span className={styles.lyricsLabel}>Translation</span>
              {uniqueLangs.length > 0 && (
                <select
                  className={styles.select}
                  value={selectedLang}
                  onChange={e => setSelectedLang(e.target.value)}
                >
                  {uniqueLangs.map(l => <option key={l} value={l}>{l.toUpperCase()}</option>)}
                </select>
              )}
              {uniqueSources.length > 0 && (
                <select
                  className={styles.select}
                  value={selectedSource || ''}
                  onChange={e => setSelectedSource(e.target.value)}
                >
                  {uniqueSources.map(s => <option key={s} value={s}>{s}</option>)}
                </select>
              )}
            </div>
            <div className={styles.lyricsActions}>
              <button className={styles.actionBtn} onClick={fetchLyrics} disabled={fetching}>
                <RefreshCw size={13} className={fetching ? styles.spin : ''} />
                {fetching ? 'Fetching...' : 'Fetch'}
              </button>
              <button className={styles.actionBtn} onClick={() => setShowAiPanel(v => !v)}>
                <Wand2 size={13} /> AI
              </button>
            </div>
          </div>

          {showAiPanel && (
            <div className={styles.aiPanel}>
              <input
                className={styles.aiInput}
                type='password'
                placeholder='OpenRouter API key'
                value={openrouterKey}
                onChange={e => saveSettings({ openrouter_key: e.target.value })}
              />
              <input
                className={styles.aiInput}
                placeholder='Model'
                value={aiModel}
                onChange={e => saveSettings({ openrouter_model: e.target.value })}
              />
              <button className={styles.aiBtnRed} onClick={translateWithAi} disabled={translating}>
                {translating ? 'Translating...' : 'Translate with AI'}
              </button>
            </div>
          )}

          <div className={styles.lyricsColumns}>
            <div className={styles.column}>
              <div className={styles.colHeader}>
                Turkish (original)
                {hasSync && <span className={styles.sourceTag} title='Synced via lrclib — auto-scrolls with playback'>synced</span>}
              </div>
              <div className={styles.lines} ref={origScrollRef} onScroll={handleScroll('orig')}>
                {origLines.length === 0 ? (
                  <div className={styles.noLyrics}>No lyrics — click Fetch</div>
                ) : origLines.map((line, i) => {
                  const text = typeof line === 'string' ? line : (line.text || '');

                  return (
                    <div
                      key={i}
                      ref={el => { lineRefsOrig.current[i] = el }}
                      className={`${styles.line} ${activeLine === i ? styles.activeLine : ''} ${hoveredLine === i ? styles.hoveredLine : ''}`}
                      onClick={() => handleLineClick(i)}
                      onMouseEnter={() => setHoveredLine(i)}
                      onMouseLeave={() => setHoveredLine(null)}
                    >
                      <LyricLine
                        text={text}
                        fullLine={text}
                        direction='tr_to_native'
                        lyricsCache={wordCache}
                        onCacheUpdate={bumpCacheVersion}
                      />
                    </div>
                  );
                })}
              </div>
            </div>

            <div className={styles.divider} />

            <div className={styles.column}>
              <div className={styles.colHeader}>
                {selectedLang ? selectedLang.toUpperCase() : 'Translation'}
                {selectedSource && <span className={styles.sourceTag}>{selectedSource}</span>}
              </div>
              <div className={styles.lines} ref={transScrollRef} onScroll={handleScroll('trans')}>
                {transLines.length === 0 ? (
                  <div className={styles.noLyrics}>No translation — fetch or use AI</div>
                ) : transLines.map((line, i) => {
                  const text = typeof line === 'string' ? line : (line.translation || line.text || '');
                  const origText = typeof origLines[i] === 'string' ? origLines[i] : (origLines[i]?.text || '');

                  return (
                    <div
                      key={i}
                      className={`${styles.line} ${activeLine === i ? styles.activeLine : ''} ${hoveredLine === i ? styles.hoveredLine : ''}`}
                      onClick={() => handleLineClick(i)}
                      onMouseEnter={() => setHoveredLine(i)}
                      onMouseLeave={() => setHoveredLine(null)}
                    >
                      <LyricLine
                        text={text}
                        fullLine={origText}
                        direction='native_to_tr'
                        lyricsCache={wordCache}
                        onCacheUpdate={bumpCacheVersion}
                      />
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>

      </div>

      {showShortcuts && (
        <div className={styles.shortcutsOverlay} onClick={() => setShowShortcuts(false)}>
          <div className={styles.shortcutsModal} onClick={e => e.stopPropagation()}>
            <div className={styles.shortcutsHeader}>
              <span>Keyboard shortcuts</span>
              <button className={styles.close} onClick={() => setShowShortcuts(false)}>×</button>
            </div>
            <div className={styles.shortcutsList}>
              <div className={styles.shortcutRow}>
                <kbd>Space</kbd>
                <span>Play / Pause</span>
              </div>
              <div className={styles.shortcutRow}>
                <kbd>←</kbd>
                <span>Rewind 5s</span>
              </div>
              <div className={styles.shortcutRow}>
                <kbd>→</kbd>
                <span>Forward 5s</span>
              </div>
              <div className={styles.shortcutRow}>
                <kbd>↑</kbd>
                <span>Volume up 5%</span>
              </div>
              <div className={styles.shortcutRow}>
                <kbd>↓</kbd>
                <span>Volume down 5%</span>
              </div>
              <div className={styles.shortcutRow}>
                <kbd>M</kbd>
                <span>Mute / unmute</span>
              </div>
              <div className={styles.shortcutRow}>
                <kbd>[</kbd>
                <span>Slower playback</span>
              </div>
              <div className={styles.shortcutRow}>
                <kbd>]</kbd>
                <span>Faster playback</span>
              </div>
              <div className={styles.shortcutRow}>
                <kbd>?</kbd>
                <span>Toggle this menu</span>
              </div>
            </div>
            <div className={styles.shortcutsHint}>
              Shortcuts work anywhere on the page, except while typing in a text field.
            </div>
          </div>
        </div>
      )}
    </AppLayout>
    );
}
