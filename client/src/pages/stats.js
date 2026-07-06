import { useState, useEffect } from 'react';
import AppLayout from '../components/layout/AppLayout';
import { useRequireAuth } from '../hooks/useRequireAuth';
import api from '../utils/api';
import styles from '../styles/stats.module.css';

export default function StatsPage() {
    const { user } = useRequireAuth();

    const [stats, setStats] = useState(null);
    const [vocabStats, setVocabStats] = useState(null);

    useEffect(() => {
        api.get('/stats/').then(r => setStats(r.data)).catch(() => {})
        api.get('/vocab/stats').then(r => setVocabStats(r.data)).catch(() => {})
    }, []);

    if (!stats) return <AppLayout><div className={styles.loading}>Loading...</div></AppLayout>;

    return (
        <AppLayout>
      <div className={styles.root}>
        <h1 className={styles.title}>Stats</h1>

        <div className={styles.topRow}>
          <div className={`${styles.statCard} ${styles.statAccent}`}>
            <div className={styles.streakRow}>
              <span className={styles.statValue}>{stats.streak}</span>
              {stats.streak_frozen && <span className={styles.freezeBadge} title='Streak freeze used — one missed day forgiven'>🧊</span>}
            </div>
            <div className={styles.statLabel}>Day streak</div>
            {stats.longest_streak > stats.streak && (
              <div className={styles.streakBest}>Best: {stats.longest_streak}</div>
            )}
          </div>
          <StatCard value={stats.listened} label='Tracks listened' />
          <StatCard value={stats.favorites} label='Favorites' />
          <StatCard value={stats.sessions} label='Train sessions' />
          <StatCard value={`${stats.accuracy}%`} label='Accuracy' />
          <StatCard value={vocabStats?.total || 0} label='Words in vocab' />
        </div>

        <div className={styles.row}>
          <div className={styles.card}>
            <div className={styles.cardTitle}>Recent activity</div>
            <ActivityGrid data={stats.activity} />
          </div>
        </div>

        <div className={styles.row}>
          <div className={styles.card}>
            <div className={styles.cardTitle}>
              Achievements
              <span className={styles.achieveCount}>{stats.achievements_unlocked} / {stats.achievements_total}</span>
            </div>
            <div className={styles.achieveGrid}>
              {stats.achievements.map(a => (
                <div key={a.id} className={`${styles.achieve} ${a.unlocked ? styles.achieveUnlocked : styles.achieveLocked}`}>
                  <div className={styles.achieveIcon}>{a.unlocked ? '🏆' : '🔒'}</div>
                  <div className={styles.achieveLabel}>{a.label}</div>
                  <div className={styles.achieveDesc}>{a.desc}</div>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className={styles.row}>
          <div className={styles.card}>
            <div className={styles.cardTitle}>Top artists</div>
            {stats.top_artists.length === 0 ? (
              <div className={styles.empty}>No data yet</div>
            ) : (
              <div className={styles.barList}>
                {stats.top_artists.map((a, i) => {
                  const max = stats.top_artists[0].cnt;

                  return (
                    <div key={i} className={styles.barRow}>
                      <span className={styles.barLabel}>{a.artist}</span>
                      <div className={styles.barTrack}>
                        <div className={styles.barFill} style={{ width: `${a.cnt / max * 100}%` }} />
                      </div>
                      <span className={styles.barVal}>{a.cnt}</span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          <div className={styles.card}>
            <div className={styles.cardTitle}>Rating distribution</div>
            {stats.rating_dist.length === 0 ? (
              <div className={styles.empty}>Rate some tracks first</div>
            ) : (
              <div className={styles.barList}>
                {[1,2,3,4,5].map(r => {
                  const found = stats.rating_dist.find(d => d.rating === r);
                  const cnt = found?.cnt || 0;
                  const max = Math.max(...stats.rating_dist.map(d => d.cnt), 1);

                  return (
                    <div key={r} className={styles.barRow}>
                      <span className={styles.barLabel}>{'★'.repeat(r)}</span>
                      <div className={styles.barTrack}>
                        <div className={styles.barFillYellow} style={{ width: `${cnt / max * 100}%` }} />
                      </div>
                      <span className={styles.barVal}>{cnt}</span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        <div className={styles.row}>
          <div className={styles.card}>
            <div className={styles.cardTitle}>Vocabulary</div>
            {vocabStats && (
              <div className={styles.vocabGrid}>
                <div className={styles.vocabItem}>
                  <span className={styles.vocabVal}>{vocabStats.total}</span>
                  <span className={styles.vocabLabel}>Total words</span>
                </div>
                <div className={styles.vocabItem}>
                  <span className={styles.vocabVal} style={{ color: 'var(--green)' }}>{vocabStats.learned}</span>
                  <span className={styles.vocabLabel}>Learned (3+ reps)</span>
                </div>
                <div className={styles.vocabItem}>
                  <span className={styles.vocabVal} style={{ color: 'var(--yellow)' }}>{vocabStats.due}</span>
                  <span className={styles.vocabLabel}>Due today</span>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </AppLayout>
    );
}

function StatCard({ value, label }) {
    return (
        <div className={styles.statCard}>
      <div className={styles.statValue}>{value}</div>
      <div className={styles.statLabel}>{label}</div>
    </div>
    );
}

function ActivityGrid({ data }) {
    const days = {};

    for (const d of data) days[d.day] = d.xp;

    const cells = [];
    const today = new Date();

    for (let i = 364; i >= 0; i--) {
        const d = new Date(today);
        d.setDate(d.getDate() - i);

        const key = d.toISOString().slice(0, 10);
        const xp = days[key] || 0;
        const level = xp === 0 ? 0 : xp < 30 ? 1 : xp < 80 ? 2 : xp < 150 ? 3 : 4;

        cells.push({ key, level, xp });
    }

    return (
        <div className={styles.activityGrid}>
      {cells.map(c => (
        <div
          key={c.key}
          className={`${styles.actCell} ${styles[`act${c.level}`]}`}
          title={`${c.key}: ${c.xp} XP`}
        />
      ))}
    </div>
    );
}
