if (!window.__gum) {
    window.__gum = [];
    var md = navigator.mediaDevices;
    if (md && md.getUserMedia) {
        var orig = md.getUserMedia.bind(md);
        md.getUserMedia = function (c) {
            window.__gum.push('call:' + JSON.stringify(c || {}).slice(0, 80));
            return orig(c).then(function (s) {
                window.__gum.push('ok');
                return s;
            }).catch(function (e) {
                window.__gum.push('err:' + e.name);
                throw e;
            });
        };
    }
    var OM = window.MediaRecorder;
    window.__mr = [];
    if (OM) {
        window.MediaRecorder = function (s, o) {
            window.__mr.push('new');
            return new OM(s, o);
        };
    }
    var AU = window.AudioContext || window.webkitAudioContext;
    window.__au = [];
    if (AU) {
        window.AudioContext = function () {
            window.__au.push('new');
            return new AU();
        };
    }
}
return 'hooked gum=' + typeof navigator.mediaDevices.getUserMedia;