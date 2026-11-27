var n = 0;
Array.from(document.querySelectorAll('[class*=iconLayout]')).forEach(function (b) {
    if (b.offsetWidth) {
        b.click();
        n++;
    }
});
return 'clicked ' + n;