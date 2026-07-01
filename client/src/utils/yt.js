export function extractYtId(url) {
    if (!url) return;

    const patterns = [
        /(?:music\.)?youtube\.com\/watch\?(?:.*&)?v=([A-Za-z0-9_-]{11})/,
        /youtu\.be\/([A-Za-z0-9_-]{11})/,
        /(?:m\.)?youtube\.com\/embed\/([A-Za-z0-9_-]{11})/,
        /music\.youtube\.com\/embed\/([A-Za-z0-9_-]{11})/
    ];

    for (const p of patterns) {
        const m = url.match(p);

        if (m) return m[1];
    }

    if (/^[A-Za-z0-9_-]{11}$/.test(url)) return url;

    return;
}
