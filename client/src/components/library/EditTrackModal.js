import { useState } from 'react';
import { X, Search } from 'lucide-react';
import api from '../../utils/api';
import toast from 'react-hot-toast';
import { extractYtId } from '../../utils/yt';
import { useStore } from '../../store';
import styles from './Modal.module.css';

const LANG_LABELS = { ru: 'Russian', en: 'English', de: 'German', fr: 'French', es: 'Spanish' };

export default function EditTrackModal({ track, onClose, onSaved }) {
    const settings = useStore(s => s.settings);

    const [artist, setArtist] = useState(track.artist);
    const [title, setTitle] = useState(track.title);
    const [ytUrl, setYtUrl] = useState(track.yt_id || '');
    const [originLang, setOriginLang] = useState(track.origin_lang || 'tr');
    const [loading, setLoading] = useState(false);
    const [searching, setSearching] = useState(false);

    const nativeLang = settings?.native_lang || 'ru';
    const nativeLabel = LANG_LABELS[nativeLang] || nativeLang.toUpperCase();

    const submit = async e => {
        e.preventDefault();

        setLoading(true);

        try {
            const ytId = extractYtId(ytUrl.trim());

            const r = await api.patch(`/tracks/${track.id}`, {
                artist: artist.trim(),
                title: title.trim(),
                yt_id: ytId || null,
                origin_lang: originLang
            });

            toast.success('Track updated');

            onSaved(r.data);
        } catch (err) {
            toast.error(err.response?.data ?.error || 'Failed to update track');
        } finally {
            setLoading(false);
        }
    }

    const findOnYoutube = async () => {
        setSearching(true);

        try {
            const youtubeKey = settings?.youtube_api_key || undefined;
            
            const r = await api.post(`/tracks/${track.id}/find-on-youtube`, { youtube_api_key: youtubeKey });

            setYtUrl(r.data.yt_id);

            toast.success('Found a match on YouTube');
        } catch (err) {
            toast.error(err.response?.data?.error || 'Search failed');
        } finally {
            setSearching(false);
        }
    }

    return (
        <div className={styles.overlay} onClick={onClose}>
      <div className={styles.modal} onClick={e => e.stopPropagation()}>
        <div className={styles.header}>
          <span>Edit track</span>
          <button className={styles.close} onClick={onClose}><X size={16} /></button>
        </div>
        <form className={styles.form} onSubmit={submit}>
          <label className={styles.label}>Artist *</label>
          <input
            className={styles.input}
            value={artist}
            onChange={e => setArtist(e.target.value)}
            required
            autoFocus
          />
          <label className={styles.label}>Title *</label>
          <input
            className={styles.input}
            value={title}
            onChange={e => setTitle(e.target.value)}
            required
          />
          <label className={styles.label}>YouTube or YouTube Music URL / ID</label>
          <div className={styles.keyRow}>
            <input
              className={styles.input}
              value={ytUrl}
              onChange={e => setYtUrl(e.target.value)}
              placeholder='https://music.youtube.com/watch?v=...'
            />
            <button
              type='button'
              className={styles.eyeBtn}
              onClick={findOnYoutube}
              disabled={searching}
              title='Auto-find on YouTube'
            >
              <Search size={15} />
            </button>
          </div>
          <label className={styles.label}>Track language</label>
          <select
            className={styles.select}
            value={originLang}
            onChange={e => setOriginLang(e.target.value)}
          >
            <option value='tr'>Turkish song → translate to {nativeLabel}</option>
            <option value={nativeLang}>{nativeLabel} song → translate to Turkish</option>
          </select>
          <button className={styles.btn} type='submit' disabled={loading}>
            {loading ? 'Saving...' : 'Save changes'}
          </button>
        </form>
      </div>
    </div>
    );
}
