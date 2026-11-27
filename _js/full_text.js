var box = document.querySelector('.layoutBody-container') ||
          document.querySelector('.pc-exam-container') ||
          document.querySelector('.layout-container');
var t = box ? box.innerText : document.body.innerText;
return (t || '').replace(/\n{3,}/g, '\n\n').slice(0, 4000);