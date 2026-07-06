import { useState, useEffect, useCallback } from 'react';
import { useRouter } from 'next/router';
import AppLayout from '../components/layout/AppLayout';
import { useStore } from '../store';
import { useRequireAuth } from '../hooks/useRequireAuth';
import api from '../utils/api';
import toast from 'react-hot-toast';
import {
    Plus,
    Upload,
    Search,
    Star,
    Heart,
    Check,
    Trash2,
    FolderPlus,
    ChevronDown,
    Play,
    Filter,
    Edit2,
    Film,
    FileText
} from 'lucide-react';
import AddTrackModal from '../components/library/AddTrackModal';
import EditTrackModal from '../components/library/EditTrackModal';
import ImportModal from '../components/library/ImportModal';
import PlaylistSidebar from '../components/library/PlaylistSidebar';
import styles from '../styles/library.module.css';

function loadStoredFilter(key, fallback) {
    if (typeof window === 'undefined') return fallback;

    try {
        const raw = localStorage.getItem(key);

        if (raw === null) return fallback;

        return JSON.parse(raw);
    } catch {
        return fallback;
    }
}

function saveStoredFilter(key, value) {
    if (typeof window === 'undefined') return;

    try {
        localStorage.setItem(key, JSON.stringify(value));
    } catch {}
}

export default function LibraryPage() {
    const router = useRouter();

    const { user } = useRequireAuth();

    const setCurrentTrack = useStore(s => s.setCurrentTrack);
    const settings = useStore(s => s.settings);

    const [tracks, setTracks] = useState([]);
    const [playlists, setPlaylists] = useState([]);
    const [selectedPlaylist, setSelectedPlaylist] = useState(null);
    const [search, setSearch] = useState('');
    const [filterRating, setFilterRating] = useState(() => loadStoredFilter('vl_filter_rating', 0));
    const [filterFav, setFilterFav] = useState(() => loadStoredFilter('vl_filter_fav', false));
    const [filterUnlistened, setFilterUnlistened] = useState(() => loadStoredFilter('vl_filter_unlistened', false));
    const [filterHasVideo, setFilterHasVideo] = useState(() => loadStoredFilter('vl_filter_has_video', null));
    const [filterHasLyrics, setFilterHasLyrics] = useState(() => loadStoredFilter('vl_filter_has_lyrics', null));
    const [sort, setSort] = useState(() => loadStoredFilter('vl_filter_sort', 'artist'));
    const [order, setOrder] = useState(() => loadStoredFilter('vl_filter_order', 'asc'));
    const [loading, setLoading] = useState(true);
    const [showAdd, setShowAdd] = useState(false);
    const [showImport, setShowImport] = useState(false);
    const [editingTrack, setEditingTrack] = useState(null);
    const [batchSearching, setBatchSearching] = useState(false);
    const [batchProgress, setBatchProgress] = useState(null);
    const [lyricsSearching, setLyricsSearching] = useState(false);
    const [lyricsProgress, setLyricsProgress] = useState(null);

    useEffect(() => {
        saveStoredFilter('vl_filter_rating', filterRating);
        saveStoredFilter('vl_filter_fav', filterFav);
        saveStoredFilter('vl_filter_unlistened', filterUnlistened);
        saveStoredFilter('vl_filter_has_video', filterHasVideo);
        saveStoredFilter('vl_filter_has_lyrics', filterHasLyrics);
        saveStoredFilter('vl_filter_sort', sort);
        saveStoredFilter('vl_filter_order', order);
    }, [filterRating, filterFav, filterUnlistened, filterHasVideo, filterHasLyrics, sort, order]);

    const loadTracks = useCallback(async () => {
        setLoading(true);

        try {
            const params = { sort, order };

            if (selectedPlaylist) params.playlist_id = selectedPlaylist;
            if (search) params.q = search;
            if (filterRating) params.rating = filterRating;
            if (filterFav) params.favorite = '1';
            if (filterUnlistened) params.unlistened = '1';
            if (filterHasVideo !== null) params.has_video = filterHasVideo;
            if (filterHasLyrics !== null) params.has_lyrics = filterHasLyrics;

            const r = await api.get('/tracks/', { params });

            setTracks(r.data);
        } catch {
            toast.error('Failed to load tracks');
        } finally {
            setLoading(false);
        }
    }, [selectedPlaylist, search, filterRating, filterFav, filterUnlistened, filterHasVideo, filterHasLyrics, sort, order]);

    useEffect(() => { loadTracks() }, [loadTracks]);

    useEffect(() => {
        api.get('/tracks/playlists').then(r => setPlaylists(r.data)).catch(() => {})
    }, []);

    const openTrack = track => {
        setCurrentTrack(track);

        router.push('/player');
    }

    const toggle = async (track, field) => {
        try {
            const r = await api.patch(`/tracks/${track.id}`, {
                [field]: !track[field]
            });

            setTracks(ts => ts.map(t => t.id === track.id ? { ...t, ...r.data } : t));
        } catch {
            toast.error('Update failed');
        }
    }

    const setRating = async (track, rating) => {
        const newRating = track.rating === rating ? 0 : rating;

        try {
            const r = await api.patch(`/tracks/${track.id}`, { rating: newRating });

            setTracks(ts => ts.map(t => t.id === track.id ? { ...t, ...r.data } : t));
        } catch {
            toast.error('Update failed');
        }
    }

    const deleteTrack = async id => {
        if (!confirm('Delete this track?')) return;

        try {
            await api.delete(`/tracks/${id}`);

            setTracks(ts => ts.filter(t => t.id !== id));

            toast.success('Deleted');
        } catch {
            toast.error('Failed to delete');
        }
    }

    const runBatchYoutubeSearch = async () => {
        setBatchSearching(true);
        setBatchProgress(null);

        try {
            const youtubeKey = settings?.youtube_api_key || undefined;
            
            const start = await api.post('/tracks/find-on-youtube-batch', { limit: 200, youtube_api_key: youtubeKey });

            if (start.data.total === 0) {
                toast.success('All tracks already have a YouTube link');

                setBatchSearching(false);

                return;
            }

            pollBatchProgress();
        } catch (err) {
            toast.error(err.response?.data?.error || 'Batch search failed to start');

            setBatchSearching(false);
        }
    }

    const pollBatchProgress = async () => {
        try {
            const r = await api.get('/tracks/find-on-youtube-progress');
            const data = r.data;

            if (data.status === 'idle') {
                setBatchSearching(false);

                return;
            }

            setBatchProgress(data);

            if (data.status === 'running') {
                setTimeout(pollBatchProgress, 1000);

                return;
            }

            if (data.stopped_early)
                toast.error(`Stopped after ${data.found} found — YouTube is likely rate limiting, wait a few minutes before trying again`);

            else toast.success(`Found ${data.found} of ${data.processed} — run again for more`);

            setBatchSearching(false);

            loadTracks();
        } catch (err) {
            toast.error('Lost connection to search progress');

            setBatchSearching(false);
        }
    }

    const runBatchLyricsFetch = async () => {
        setLyricsSearching(true);
        setLyricsProgress(null);

        try {
            const nativeLang = settings?.native_lang || 'ru';
            const openrouterKey = settings?.openrouter_key || undefined;
            const musixmatchKey = settings?.musixmatch_key || undefined;
            const model = settings?.openrouter_model || 'deepseek/deepseek-v4-flash';

            const start = await api.post('/lyrics/fetch-batch', {
                limit: 50,
                target_lang: nativeLang,
                openrouter_key: openrouterKey,
                musixmatch_key: musixmatchKey,
                model
            });

            if (start.data.total === 0) {
                toast.success('All tracks already have lyrics and a translation');

                setLyricsSearching(false);

                return;
            }

            pollLyricsProgress();
        } catch (err) {
            toast.error(err.response?.data?.error || 'Lyrics fetch failed to start');

            setLyricsSearching(false);
        }
    }

    const pollLyricsProgress = async () => {
        try {
            const r = await api.get('/lyrics/fetch-batch-progress');
            
            const data = r.data;

            if (data.status === 'idle') {
                setLyricsSearching(false);

                return;
            }

            setLyricsProgress(data);

            if (data.status === 'running') {
                setTimeout(pollLyricsProgress, 1500);

                return;
            }

            toast.success(`Found lyrics/translation for ${data.found} of ${data.processed} — run again for more`);

            setLyricsSearching(false);
        } catch (err) {
            toast.error('Lost connection to lyrics fetch progress');

            setLyricsSearching(false);
        }
    }

    return (
        <AppLayout>
      <div className={styles.root}>
        <PlaylistSidebar
          playlists={playlists}
          selected={selectedPlaylist}
          onSelect={setSelectedPlaylist}
          onReload={() => api.get('/tracks/playlists').then(r => setPlaylists(r.data))}
        />

        <div className={styles.content}>
          <div className={styles.header}>
            <div className={styles.searchRow}>
              <div className={styles.searchWrap}>
                <Search size={15} className={styles.searchIcon} />
                <input
                  className={styles.search}
                  placeholder='Search tracks...'
                  value={search}
                  onChange={e => setSearch(e.target.value)}
                />
              </div>
              <div className={styles.actions}>
                <button className={styles.btnIcon} onClick={() => setShowImport(true)} title='Import from text'>
                  <Upload size={15} />
                </button>
                <button className={styles.btnIcon} onClick={runBatchYoutubeSearch} disabled={batchSearching} title='Auto-find missing YouTube links'>
                  <Search size={15} className={batchSearching ? styles.spin : ''} />
                </button>
                <button className={styles.btnIcon} onClick={runBatchLyricsFetch} disabled={lyricsSearching} title='Auto-fetch missing lyrics and translations'>
                  <FileText size={15} className={lyricsSearching ? styles.spin : ''} />
                </button>
                <button className={styles.btnPrimary} onClick={() => setShowAdd(true)}>
                  <Plus size={15} /> Add track
                </button>
              </div>
            </div>

            <div className={styles.filters}>
              <button
                className={`${styles.filterChip} ${filterFav ? styles.active : ''}`}
                onClick={() => setFilterFav(v => !v)}
              >
                <Heart size={12} /> Favorites
              </button>
              <button
                className={`${styles.filterChip} ${filterUnlistened ? styles.active : ''}`}
                onClick={() => setFilterUnlistened(v => !v)}
              >
                <Check size={12} /> Unlistened
              </button>
              <button
                className={`${styles.filterChip} ${filterHasVideo === '1' ? styles.active : ''}`}
                onClick={() => setFilterHasVideo(v => v === '1' ? null : '1')}
              >
                <Film size={12} /> Has video
              </button>
              <button
                className={`${styles.filterChip} ${filterHasVideo === '0' ? styles.active : ''}`}
                onClick={() => setFilterHasVideo(v => v === '0' ? null : '0')}
              >
                <Film size={12} /> No video
              </button>
              <button
                className={`${styles.filterChip} ${filterHasLyrics === '1' ? styles.active : ''}`}
                onClick={() => setFilterHasLyrics(v => v === '1' ? null : '1')}
              >
                <FileText size={12} /> Has lyrics
              </button>
              <button
                className={`${styles.filterChip} ${filterHasLyrics === '0' ? styles.active : ''}`}
                onClick={() => setFilterHasLyrics(v => v === '0' ? null : '0')}
              >
                <FileText size={12} /> No lyrics
              </button>
              {[1, 2, 3, 4, 5].map(r => (
                <button
                  key={r}
                  className={`${styles.filterChip} ${filterRating === r ? styles.active : ''}`}
                  onClick={() => setFilterRating(filterRating === r ? 0 : r)}
                >
                  <Star size={12} /> {r}+
                </button>
              ))}
              <span className={styles.count}>{tracks.length} tracks</span>
            </div>

            {batchProgress && batchProgress.status === 'running' && (
              <div className={styles.batchProgress}>
                <div className={styles.batchProgressBarWrap}>
                  <div
                    className={styles.batchProgressBar}
                    style={{ width: `${(batchProgress.processed / batchProgress.total) * 100}%` }}
                  />
                </div>
                <span className={styles.batchProgressText}>
                  {batchProgress.processed} / {batchProgress.total} checked — {batchProgress.found} found
                  {batchProgress.last_found && <> · last found: {batchProgress.last_found}</>}
                </span>
              </div>
            )}

            {lyricsProgress && lyricsProgress.status === 'running' && (
              <div className={styles.batchProgress}>
                <div className={styles.batchProgressBarWrap}>
                  <div
                    className={styles.batchProgressBar}
                    style={{ width: `${(lyricsProgress.processed / lyricsProgress.total) * 100}%` }}
                  />
                </div>
                <span className={styles.batchProgressText}>
                  {lyricsProgress.processed} / {lyricsProgress.total} checked — {lyricsProgress.found} found
                  {lyricsProgress.last_found && <> · last found: {lyricsProgress.last_found}</>}
                </span>
              </div>
            )}
          </div>

          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th className={styles.colArtist} onClick={() => { setSort('artist'); setOrder(o => o === 'asc' ? 'desc' : 'asc') }}>
                    Artist {sort === 'artist' && (order === 'asc' ? '↑' : '↓')}
                  </th>
                  <th className={styles.colTitle}>Title</th>
                  <th className={styles.colRating}>Rating</th>
                  <th className={styles.colActions}></th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr><td colSpan={4} className={styles.empty}>Loading...</td></tr>
                ) : tracks.length === 0 ? (
                  <tr><td colSpan={4} className={styles.empty}>
                    No tracks yet. Add your first track or import a list.
                  </td></tr>
                ) : tracks.map(track => (
                  <tr
                    key={track.id}
                    className={`${styles.row} ${track.is_listened ? styles.listened : ''}`}
                    onClick={() => openTrack(track)}
                  >
                    <td className={styles.artist}>{track.artist}</td>
                    <td className={styles.title}>
                      {track.title}
                      {track.yt_id ? (
                        <Film size={12} className={styles.videoYes} title='Has YouTube video' />
                      ) : (
                        <Film size={12} className={styles.videoNo} title='No YouTube video yet' />
                      )}
                      {track.has_lyrics ? (
                        <FileText size={12} className={styles.videoYes} title='Has lyrics' />
                      ) : (
                        <FileText size={12} className={styles.videoNo} title='No lyrics yet' />
                      )}
                      {track.playlist_name && (
                        <span className={styles.playlist}>{track.playlist_name}</span>
                      )}
                    </td>
                    <td className={styles.ratingCell} onClick={e => e.stopPropagation()}>
                      <div className={styles.stars}>
                        {[1, 2, 3, 4, 5].map(s => (
                          <Star
                            key={s}
                            size={13}
                            className={s <= track.rating ? styles.starFilled : styles.starEmpty}
                            onClick={() => setRating(track, s)}
                          />
                        ))}
                      </div>
                    </td>
                    <td className={styles.rowActions} onClick={e => e.stopPropagation()}>
                      <button
                        className={`${styles.iconBtn} ${track.is_favorite ? styles.favActive : ''}`}
                        onClick={() => toggle(track, 'is_favorite')}
                        title='Favorite'
                      >
                        <Heart size={14} />
                      </button>
                      <button
                        className={`${styles.iconBtn} ${track.is_listened ? styles.listenedActive : ''}`}
                        onClick={() => toggle(track, 'is_listened')}
                        title='Mark listened'
                      >
                        <Check size={14} />
                      </button>
                      <button
                        className={`${styles.iconBtn} ${styles.playBtn}`}
                        onClick={() => openTrack(track)}
                        title='Open in player'
                      >
                        <Play size={14} />
                      </button>
                      <button
                        className={styles.iconBtn}
                        onClick={() => setEditingTrack(track)}
                        title='Edit'
                      >
                        <Edit2 size={14} />
                      </button>
                      <button
                        className={`${styles.iconBtn} ${styles.deleteBtn}`}
                        onClick={() => deleteTrack(track.id)}
                        title='Delete'
                      >
                        <Trash2 size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {showAdd && (
        <AddTrackModal
          playlists={playlists}
          onClose={() => setShowAdd(false)}
          onAdded={() => { setShowAdd(false); loadTracks(); }}
        />
      )}
      {showImport && (
        <ImportModal
          playlists={playlists}
          onClose={() => setShowImport(false)}
          onImported={() => { setShowImport(false); loadTracks(); }}
        />
      )}
      {editingTrack && (
        <EditTrackModal
          track={editingTrack}
          onClose={() => setEditingTrack(null)}
          onSaved={updated => {
            setTracks(ts => ts.map(t => t.id === updated.id ? { ...t, ...updated } : t));

            setEditingTrack(null);
          }}
        />
      )}
    </AppLayout>
    );
}
