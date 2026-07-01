import { useRouter } from 'next/router';
import Link from 'next/link';
import { useStore } from '../../store';
import {
    Library,
    Play,
    Dumbbell,
    BarChart2,
    Settings,
    LogOut,
    Menu,
    BookOpen
} from 'lucide-react';
import styles from './AppLayout.module.css';

const NAV = [
    { href: '/library', icon: Library, label: 'Library' },
    { href: '/player', icon: Play, label: 'Player' },
    { href: '/train', icon: Dumbbell, label: 'Train' },
    { href: '/stats', icon: BarChart2, label: 'Stats' },
    { href: '/vocab', icon: BookOpen, label: 'Vocabulary' },
    { href: '/settings', icon: Settings, label: 'Settings' }
];

export default function AppLayout({ children }) {
    const router = useRouter();
    
    const { user, logout, sidebarOpen, toggleSidebar } = useStore();

    return (
        <div className={styles.root}>
      <aside className={`${styles.sidebar} ${sidebarOpen ? styles.open : styles.collapsed}`}>
        <div className={styles.logo}>
          {sidebarOpen ? (
            <span className={styles.logoText}>
              <span className={styles.logoRed}>Vit</span>lingo
            </span>
          ) : (
            <span className={styles.logoRed}>V</span>
          )}
          <button className={styles.menuBtn} onClick={toggleSidebar}>
            <Menu size={16} />
          </button>
        </div>

        <nav className={styles.nav}>
          {NAV.map(({ href, icon: Icon, label }) => {
            const active = router.pathname.startsWith(href);

            return (
              <Link key={href} href={href} className={`${styles.navItem} ${active ? styles.active : ''}`}>
                <Icon size={18} />
                {sidebarOpen && <span>{label}</span>}
              </Link>
            )
          })}
        </nav>

        <div className={styles.bottom}>
          {sidebarOpen && user && (
            <span className={styles.email}>{user.email}</span>
          )}
          <button className={styles.logoutBtn} onClick={() => { logout(); router.push('/login') }}>
            <LogOut size={16} />
            {sidebarOpen && <span>Sign out</span>}
          </button>
        </div>
      </aside>

      <main className={styles.main}>
        {children}
      </main>
    </div>
    );
}
