import { useState, useEffect } from 'react';
import { useRouter } from 'next/router';
import { useStore } from '../store';
import toast from 'react-hot-toast';
import styles from '../styles/auth.module.css';

export default function LoginPage() {
    const router = useRouter();

    const { login, register, user, authLoading } = useStore();

    const [mode, setMode] = useState('login');
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [loading, setLoading] = useState(false);

    useEffect(() => {
        if (!authLoading && user) router.replace('/library');
    }, [authLoading, user]);

    const submit = async e => {
        e.preventDefault();

        setLoading(true);

        try {
            if (mode === 'login') await login(email, password);

            else await register(email, password);

            router.replace('/library');
        } catch (err) {
            toast.error(err.response ? .data ? .error || 'Something went wrong');
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className={styles.page}>
      <div className={styles.card}>
        <div className={styles.logo}>
          <span className={styles.logoRed}>Vit</span>lingo
        </div>
        <p className={styles.tagline}>Learn Turkish through music</p>

        <div className={styles.tabs}>
          <button
            className={`${styles.tab} ${mode === 'login' ? styles.active : ''}`}
            onClick={() => setMode('login')}
          >
            Sign in
          </button>
          <button
            className={`${styles.tab} ${mode === 'register' ? styles.active : ''}`}
            onClick={() => setMode('register')}
          >
            Create account
          </button>
        </div>

        <form className={styles.form} onSubmit={submit}>
          <input
            className={styles.input}
            type='email'
            placeholder='Email'
            value={email}
            onChange={e => setEmail(e.target.value)}
            required
            autoFocus
          />
          <input
            className={styles.input}
            type='password'
            placeholder='Password'
            value={password}
            onChange={e => setPassword(e.target.value)}
            required
            minLength={8}
          />
          <button className={styles.btn} type='submit' disabled={loading}>
            {loading ? 'Loading...' : mode === 'login' ? 'Sign in' : 'Create account'}
          </button>
        </form>
      </div>
    </div>
    );
}
