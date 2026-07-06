import axios from 'axios';

const api = axios.create({
    baseURL: process.env.NEXT_PUBLIC_API_URL + '/api'
});

api.interceptors.request.use(cfg => {
    const token = typeof window !== 'undefined' ? localStorage.getItem('vl_token') : null;

    if (token) cfg.headers['Authorization'] = `Bearer ${token}`;

    return cfg;
});

api.interceptors.response.use(
    r => r,
    err => {
        if (err.response?.status === 401 && typeof window !== 'undefined') {
            localStorage.removeItem('vl_token');

            window.location.href = '/login';
        }

        return Promise.reject(err);
    }
);

export default api;
