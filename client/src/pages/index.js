import { useEffect } from 'react';
import { useRouter } from 'next/router';
import { useStore } from '../store';

export default function IndexPage() {
    const router = useRouter();

    const { user, authLoading } = useStore();

    useEffect(() => {
        if (authLoading) return;

        router.replace(user ? '/library' : '/login');
    }, [authLoading, user]);
}
