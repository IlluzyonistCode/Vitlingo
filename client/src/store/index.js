import { create } from 'zustand';
import api from '../utils/api';
import { connectSocket, disconnectSocket } from '../utils/socket';

const readSettingsFromLocalStorage = () => ({
    openrouter_key: localStorage.getItem('vl_or_key') || '',
    openrouter_model: localStorage.getItem('vl_or_model') || 'deepseek/deepseek-v4-flash',
    musixmatch_key: localStorage.getItem('vl_musixmatch_key') || '',
    youtube_api_key: localStorage.getItem('vl_youtube_key') || '',
    native_lang: localStorage.getItem('vl_native_lang') || 'ru'
});

export const useStore = create((set, get) => ({
    user: null,
    token: null,
    authLoading: true,
    currentTrack: null,
    sidebarOpen: true,
    settings: {
        openrouter_key: '',
        openrouter_model: 'deepseek/deepseek-v4-flash',
        musixmatch_key: '',
        youtube_api_key: '',
        native_lang: 'ru'
    },

    loadSettings: () => set({ settings: readSettingsFromLocalStorage() }),

    init: () => {
        set({ settings: readSettingsFromLocalStorage() });

        const token = localStorage.getItem('vl_token');

        if (!token) {
            set({ authLoading: false });

            return;
        }

        set({ token });

        api.get('/auth/me')
            .then(r => {
                set({ user: r.data, authLoading: false });
                connectSocket(token);

                const lastTrackId = localStorage.getItem('vl_current_track_id');

                if (lastTrackId) {
                    api.get(`/tracks/${lastTrackId}`)
                        .then(tr => set({ currentTrack: tr.data }))
                        .catch(() => localStorage.removeItem('vl_current_track_id'));
                }
            })
            .catch(() => {
                localStorage.removeItem('vl_token');

                set({ token: null, user: null, authLoading: false });
            });
    },

    login: async (email, password) => {
        const r = await api.post('/auth/login', { email, password });

        localStorage.setItem('vl_token', r.data.token);

        set({ token: r.data.token, user: { email: r.data.email }, authLoading: false });
        
        connectSocket(r.data.token);
    },

    register: async (email, password) => {
        const r = await api.post('/auth/register', { email, password });

        localStorage.setItem('vl_token', r.data.token);

        set({ token: r.data.token, user: { email: r.data.email }, authLoading: false });
        
        connectSocket(r.data.token);
    },

    logout: () => {
        localStorage.removeItem('vl_token');
        localStorage.removeItem('vl_current_track_id');

        set({ token: null, user: null, currentTrack: null, authLoading: false });

        disconnectSocket();
    },

    setCurrentTrack: track => {
        if (track) localStorage.setItem('vl_current_track_id', track.id);

        else localStorage.removeItem('vl_current_track_id');

        set({ currentTrack: track });
    },

    toggleSidebar: () => set(s => ({ sidebarOpen: !s.sidebarOpen }))
}))
