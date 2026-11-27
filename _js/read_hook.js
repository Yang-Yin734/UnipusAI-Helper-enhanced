return JSON.stringify({
    gum: (window.__gum || []).slice(-8),
    mr: (window.__mr || []).slice(-8),
    au: (window.__au || []).slice(-8),
    icons: Array.from(document.querySelectorAll('.oral-study-sentence .record-icon')).map(function (n) {
        return (n.className || '').toString();
    })
}, null, 1);