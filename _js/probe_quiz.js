var out = {hash: location.hash, audio: [], inputs: [], radios: [], selects: [], buttons: [], heads: [], count: {}};
document.querySelectorAll('audio,video').forEach(function (a) {
    out.audio.push({tag: a.tagName, src: (a.currentSrc || a.src || '').slice(0, 120), dur: a.duration});
});
['input', 'textarea', 'select'].forEach(function (tag) {
    document.querySelectorAll(tag).forEach(function (n) {
        out.inputs.push({tag: tag, type: n.type, cls: (n.className || '').toString().slice(0, 40), ph: n.placeholder || '', val: (n.value || '').slice(0, 30)});
    });
});
document.querySelectorAll('[class*=option],[class*=Option],[class*=radio],[class*=choice]').forEach(function (n) {
    var t = (n.innerText || '').replace(/\s+/g, ' ').trim();
    if (t && t.length < 60) out.radios.push(t);
});
out.radios = out.radios.slice(0, 30);
document.querySelectorAll('button,.btn,[class*=btn]').forEach(function (n) {
    var t = (n.innerText || '').replace(/\s+/g, ' ').trim();
    if (t && t.length < 20 && (n.offsetWidth || n.offsetHeight)) out.buttons.push(t + ' ## ' + (n.className || '').toString().slice(0, 40));
});
var main = document.querySelector('.pc-tab-view-container') || document.body;
out.text = (main.innerText || '').replace(/\s+/g, ' ').slice(0, 900);
return JSON.stringify(out, null, 1);