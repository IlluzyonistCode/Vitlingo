import { io } from 'socket.io-client';

let socketInstance = null;

function ensureSocket() {
    if (socketInstance) return socketInstance;

    socketInstance = io(process.env.NEXT_PUBLIC_API_URL, {
        autoConnect: false,
        transports: ['polling', 'websocket']
    });

    socketInstance.on('connect_error', err => {
        console.warn('[socket] connect_error:', err.message);
    });

    return socketInstance;
}

export function getSocket() {
    return ensureSocket();
}

export function connectSocket(token) {
    const socket = ensureSocket();
    const authToken = token || (typeof window !== 'undefined' ? localStorage.getItem('vl_token') : null);

    if (!authToken) return socket;

    socket.auth = { token: authToken };

    if (!socket.connected) socket.connect();

    return socket;
}

export function disconnectSocket() {
    if (socketInstance && socketInstance.connected) socketInstance.disconnect();
}
