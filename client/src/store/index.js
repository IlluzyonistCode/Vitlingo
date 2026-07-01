import { create } from 'zustand';
import api from '../utils/api';

export const useStore = create((set, get) => ({
    user: null,
    token: null,
    authLoading: true,
    currentTrack: null,
    sidebarOpen: true,

    init: () => {
        const token = localStorage.getItem('vl_token');

        if (!token) {
            set({ authLoading: false });

            return;
        }

        set({ token });

        api.get('/auth/me')
            .then(r => set({ user: r.data, authLoading: false }))
            .catch(() => {
                localStorage.removeItem('vl_token');

                set({ token: null, user: null, authLoading: false });
            });
    },

    login: async (email, password) => {
        const r = await api.post('/auth/login', { email, password });

        localStorage.setItem('vl_token', r.data.token);

        set({ token: r.data.token, user: { email: r.data.email }, authLoading: false });
    },

    register: async (email, password) => {
        const r = await api.post('/auth/register', { email, password });

        localStorage.setItem('vl_token', r.data.token);

        set({ token: r.data.token, user: { email: r.data.email }, authLoading: false });
    },

    logout: () => {
        localStorage.removeItem('vl_token');

        set({ token: null, user: null, currentTrack: null, authLoading: false });
    },

    setCurrentTrack: track => set({ currentTrack: track }),
    toggleSidebar: () => set(s => ({ sidebarOpen: !s.sidebarOpen }))
}))
