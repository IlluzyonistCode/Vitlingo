import { useState } from 'react';
import { X } from 'lucide-react';
import api from '../../utils/api';
import toast from 'react-hot-toast';
import styles from './Modal.module.css';

export default function AddTrackModal({ playlists, onClose, onAdded }) {
    const [artist, setArtist] = useState('');
    const [title, setTitle] = useState('');
    const [ytUrl, setYtUrl] = useState('');
    const [playlistId, setPlaylistId] = useState('');
    const [loading, setLoading] = useState(false);

    const submit = async e => {
        e.preventDefault();

        setLoading(true);

        try {
            await api.post('/tracks/', {
                artist: artist.trim(),
                title: title.trim(),
                yt_url: ytUrl.trim() || null,
                playlist_id: playlistId || null
            });

            toast.success('Track added');

            onAdded();
        } catch (err) {
            toast.error(err.response ? .data ? .error || 'Failed to add track');
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className={styles.overlay} onClick={onClose}>
      <div className={styles.modal} onClick={e => e.stopPropagation()}>
        <div className={styles.header}>
          <span>Add track</span>
          <button className={styles.close} onClick={onClose}><X size={16} /></button>
        </div>
        <form className={styles.form} onSubmit={submit}>
          <label className={styles.label}>Artist *</label>
          <input
            className={styles.input}
            value={artist}
            onChange={e => setArtist(e.target.value)}
            placeholder='e.g. Batu Akdeniz'
            required
            autoFocus
          />
          <label className={styles.label}>Title *</label>
          <input
            className={styles.input}
            value={title}
            onChange={e => setTitle(e.target.value)}
            placeholder='e.g. Eksik'
            required
          />
          <label className={styles.label}>YouTube or YouTube Music URL / ID (optional)</label>
          <input
            className={styles.input}
            value={ytUrl}
            onChange={e => setYtUrl(e.target.value)}
            placeholder='https://music.youtube.com/watch?v=... or youtube.com/watch?v=...'
          />
          <label className={styles.label}>Playlist (optional)</label>
          <select
            className={styles.select}
            value={playlistId}
            onChange={e => setPlaylistId(e.target.value)}
          >
            <option value=''>— No playlist —</option>
            {playlists.map(pl => (
              <option key={pl.id} value={pl.id}>{pl.name}</option>
            ))}
          </select>
          <button className={styles.btn} type='submit' disabled={loading}>
            {loading ? 'Adding...' : 'Add track'}
          </button>
        </form>
      </div>
    </div>
    );
}
