var out = {videos: [], iframes: [], inputs: []};
document.querySelectorAll('video').forEach(function (v) {
    out.videos.push({src: (v.currentSrc || v.src || '').slice(0, 200),
                     dur: v.duration, tag: v.tagName});
    var srcs = v.querySelectorAll('source');
    srcs.forEach(function (s) {
        out.videos.push({src: (s.src || '').slice(0, 200), type: s.type, tag: 'SOURCE'});
    });
});
document.querySelectorAll('iframe').forEach(function (f) {
    out.iframes.push((f.src || '').slice(0, 200));
});
document.querySelectorAll('input[type=text], textarea').forEach(function (n, i) {
    out.inputs.push({i: i, cls: (n.className || '').toString().slice(0, 40),
                     val: (n.value || '').slice(0, 30),
                     ph: n.placeholder || '',
                     vis: !!(n.offsetWidth || n.offsetHeight)});
});
return JSON.stringify(out, null, 1);