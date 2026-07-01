import { useState } from 'react';
import { FolderPlus, Folder, FolderOpen, Trash2, Music } from 'lucide-react';
import api from '../../utils/api';
import toast from 'react-hot-toast';
import styles from './PlaylistSidebar.module.css';

export default function PlaylistSidebar({ playlists, selected, onSelect, onReload }) {
    const [creating, setCreating] = useState(false);
    const [name, setName] = useState('');

    const create = async e => {
        e.preventDefault();

        if (!name.trim()) return;

        try {
            await api.post('/tracks/playlists', { name: name.trim() });

            setName('');
            setCreating(false);
            onReload();

            toast.success('Playlist created');
        } catch {
            toast.error('Failed to create playlist');
        }
    }

    const del = async (e, id) => {
        e.stopPropagation();

        if (!confirm('Delete playlist? Tracks will remain.')) return;

        try {
            await api.delete(`/tracks/playlists/${id}`);

            if (selected === id) onSelect(null);

            onReload();
        } catch {
            toast.error('Failed to delete');
        }
    }

    return (
        <aside className={styles.root}>
      <div className={styles.header}>
        <span>Playlists</span>
        <button className={styles.addBtn} onClick={() => setCreating(v => !v)} title='New playlist'>
          <FolderPlus size={14} />
        </button>
      </div>

      {creating && (
        <form className={styles.createForm} onSubmit={create}>
          <input
            className={styles.input}
            value={name}
            onChange={e => setName(e.target.value)}
            placeholder='Playlist name'
            autoFocus
          />
          <button className={styles.saveBtn} type='submit'>Add</button>
        </form>
      )}

      <div className={styles.list}>
        <button
          className={`${styles.item} ${selected === null ? styles.active : ''}`}
          onClick={() => onSelect(null)}
        >
          <Music size={14} />
          <span>All tracks</span>
        </button>
        {playlists.map(pl => (
          <button
            key={pl.id}
            className={`${styles.item} ${selected === pl.id ? styles.active : ''}`}
            onClick={() => onSelect(pl.id)}
          >
            {selected === pl.id ? <FolderOpen size={14} /> : <Folder size={14} />}
            <span className={styles.plName}>{pl.name}</span>
            <span className={styles.cnt}>{pl.track_count}</span>
            <span className={styles.delBtn} onClick={e => del(e, pl.id)}>
              <Trash2 size={12} />
            </span>
          </button>
        ))}
      </div>
    </aside>
    );
}
