import { useState, useRef } from 'react';
import api from '../../utils/api';
import { useStore } from '../../store';
import styles from './WordTooltip.module.css';

export default function LyricLine({ text, fullLine, direction, lyricsCache, onCacheUpdate }) {
    const settings = useStore(s => s.settings);
    const [tooltip, setTooltip] = useState(null);
    const [loading, setLoading] = useState(false);
    const containerRef = useRef(null);

    const tokens = text.split(/(\s+)/);

    const handleWordClick = async (e, word) => {
        const clean = word.replace(/[^\p{L}\p{N}]/gu, '');

        if (!clean) return;

        e.stopPropagation();

        const cacheKey = `${direction}:${clean.toLowerCase()}`;
        const rect = e.target.getBoundingClientRect();
        const containerRect = containerRef.current?.getBoundingClientRect();
        const left = rect.left - (containerRect?.left || 0) + rect.width / 2;
        const top = rect.top - (containerRect?.top || 0);

        if (lyricsCache.current[cacheKey]) {
            setTooltip({ word: clean, gloss: lyricsCache.current[cacheKey], left, top });

            return;
        }

        const openrouterKey = settings?.openrouter_key;

        if (!openrouterKey) {
            setTooltip({ word: clean, gloss: 'Add an OpenRouter key in Settings to enable word lookup', left, top, isError: true });

            return;
        }

        setLoading(true);
        setTooltip({ word: clean, gloss: '…', left, top });

        try {
            const r = await api.post('/lyrics/translate-word', {
                word: clean,
                context_line: fullLine,
                direction,
                target_lang: settings?.native_lang || 'ru',
                openrouter_key: openrouterKey,
                model: settings?.openrouter_model || 'deepseek/deepseek-v4-flash'
            });

            lyricsCache.current[cacheKey] = r.data.gloss;

            onCacheUpdate?.();

            setTooltip({ word: clean, gloss: r.data.gloss, left, top });
        } catch (err) {
            setTooltip({ word: clean, gloss: 'Lookup failed', left, top, isError: true });
        } finally {
            setLoading(false);
        }
    };

    return (
        <span ref={containerRef} className={styles.lineWrap}>
            {tokens.map((token, idx) => {
                if (/^\s+$/.test(token)) return token;

                return (
                    <span
                        key={idx}
                        className={styles.word}
                        onClick={e => handleWordClick(e, token)}
                    >
                        {token}
                    </span>
                );
            })}

            {tooltip && (
                <span
                    className={`${styles.tooltip} ${tooltip.isError ? styles.tooltipError : ''}`}
                    style={{ left: tooltip.left, top: tooltip.top }}
                    onClick={e => {
                        e.stopPropagation();

                        setTooltip(null);
                    }}
                >
                    {tooltip.gloss}
                </span>
            )}
        </span>
    );
}
