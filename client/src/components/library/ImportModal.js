import { useState, useRef } from 'react';
import { X, Upload, FileText } from 'lucide-react';
import api from '../../utils/api';
import toast from 'react-hot-toast';
import styles from './Modal.module.css';

export default function ImportModal({ playlists, onClose, onImported }) {
    const [text, setText] = useState('');
    const [playlistId, setPlaylistId] = useState('');
    const [loading, setLoading] = useState(false);
    const [fileName, setFileName] = useState(null);
    const fileInputRef = useRef(null);

    const handleFile = async file => {
        if (!file) return;

        if (!file.name.toLowerCase().endsWith('.txt')) {
            toast.error('Please choose a .txt file');

            return;
        }

        try {
            const content = await file.text();

            setText(content);
            setFileName(file.name);

            toast.success(`Loaded ${file.name}`);
        } catch {
            toast.error('Could not read file');
        }
    }

    const onFileInputChange = e => handleFile(e.target.files ? . [0]);

    const onDrop = e => {
        e.preventDefault();

        handleFile(e.dataTransfer.files ? . [0]);
    }

    const submit = async e => {
        e.preventDefault();

        const lines = text.split('\n').filter(l => l.trim());

        if (!lines.length) {
            toast.error('Paste or upload a list first');

            return;
        }

        setLoading(true);

        try {
            const r = await api.post('/tracks/import', {
                lines,
                playlist_id: playlistId || null
            });

            const parts = [`${r.data.imported} added`];

            if (r.data.updated) parts.push(`${r.data.updated} updated`);

            if (r.data.skipped) parts.push(`${r.data.skipped} skipped`);

            toast.success(parts.join(', '));

            onImported();
        } catch {
            toast.error('Import failed');
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className={styles.overlay} onClick={onClose}>
      <div className={styles.modal} onClick={e => e.stopPropagation()}>
        <div className={styles.header}>
          <span>Import tracks</span>
          <button className={styles.close} onClick={onClose}><X size={16} /></button>
        </div>
        <p className={styles.hint}>
          Upload a <code>.txt</code> file or paste your list in <code>Artist - Title</code> format,
          one per line. Checkmarks (✅), stars (⭐) and hearts (🩷) are read as
          listened / rating / favorite. Existing tracks with the same artist and
          title are updated — the file always takes priority over what is
          already in your library.
        </p>

        <div
          className={styles.dropzone}
          onClick={() => fileInputRef.current?.click()}
          onDrop={onDrop}
          onDragOver={e => e.preventDefault()}
        >
          <input
            ref={fileInputRef}
            type='file'
            accept='.txt'
            onChange={onFileInputChange}
            style={{ display: 'none' }}
          />
          {fileName ? (
            <>
              <FileText size={18} />
              <span>{fileName}</span>
            </>
          ) : (
            <>
              <Upload size={18} />
              <span>Click to choose a .txt file, or drag it here</span>
            </>
          )}
        </div>

        <form className={styles.form} onSubmit={submit}>
          <textarea
            className={styles.textarea}
            value={text}
            onChange={e => { setText(e.target.value); setFileName(null) }}
            placeholder={'Batu Akdeniz - Eksik ✅ ⭐⭐⭐⭐⭐ 🩷\nBatu Akdeniz - Unutmadım Bizi\n...'}
            rows={8}
          />
          <label className={styles.label}>Add to playlist (optional)</label>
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
            {loading ? 'Importing...' : 'Import'}
          </button>
        </form>
      </div>
    </div>
    );
}
