var dlg = document.querySelector('.ant-modal-wrap:not([style*="display: none"]), .ant-drawer-content, .ant-modal-content, [class*=detailContainer], [class*=DetailContainer]');
var txt = (document.body.innerText || '').replace(/\s+/g, ' ');
return JSON.stringify({
    hash: location.hash,
    dialog: dlg ? {cls: (dlg.className || '').toString().slice(0, 80), text: (dlg.innerText || '').replace(/\s+/g, ' ').slice(0, 500)} : null,
    tail: txt.slice(-600)
}, null, 1);