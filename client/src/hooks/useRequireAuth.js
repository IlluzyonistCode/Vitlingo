import { useEffect } from 'react';
import { useRouter } from 'next/router';
import { useStore } from '../store';

export function useRequireAuth() {
    const router = useRouter();

    const user = useStore(s => s.user);
    
    const authLoading = useStore(s => s.authLoading);

    useEffect(() => {
        if (!authLoading && !user) router.replace('/login');
    }, [authLoading, user]);

    return { user, authLoading };
}
