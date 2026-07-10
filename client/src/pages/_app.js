import '../styles/globals.css';
import Head from 'next/head';
import { useEffect } from 'react';
import { Toaster } from 'react-hot-toast';
import { useStore } from '../store';

export default function App({ Component, pageProps }) {
    const init = useStore(s => s.init);

    useEffect(() => { init() }, []);

    return (
      <>
        <Head>
          <title>Vitlingo — Learn Turkish through music</title>
        </Head>
        <Component {...pageProps} />
        <Toaster position='top-right'
          toastOptions={{
                style: {
                    background: 'var(--bg-3)',
                    color: 'var(--text)',
                    border: '1px solid var(--border)',
                    fontSize: '13px'
                },
                success: { iconTheme: { primary: 'var(--green)', secondary: 'var(--bg-3)' } },
                error: { iconTheme: { primary: 'var(--red)', secondary: 'var(--bg-3)' } }
            }}
        />
      </>
    );
}
