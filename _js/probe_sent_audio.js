var s = document.querySelectorAll('.oral-study-sentence')[0];
var audios = Array.from(s.querySelectorAll('audio')).map(function (a) {
    return {src: (a.currentSrc || a.src || '').slice(0, 100), dur: a.duration, paused: a.paused};
});
var html = (s.innerHTML || '').replace(/\s+/g, ' ').slice(0, 600);
return JSON.stringify({audios: audios, html: html}, null, 1);