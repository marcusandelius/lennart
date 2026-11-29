// Livetecknet: visar att en videoström verkligen går, även när scenen är helt stilla.
//
// En prick som blinkar i takt med videons egen tid (varje halv sekund). Står videon still
// (inga nya bilder på 3 sekunder) slutar pricken blinka och tecknet blir gult. Det bygger
// på vad webbläsaren faktiskt visar, inte på en klocka i sidan, så att en frusen bild syns.
//
// Livetecken.watch(el, media, texts)
//   el     – elementet som får klasserna "off" (pricken släckt just nu) och "still" (står still)
//   media  – funktion som ger det som syns just nu: ett video-element, eller {age: sekunder sedan
//            senaste bilden, limit: gräns i sekunder (6 om den saknas)} för bilder (MJPEG och
//            stillbilder), eller null (då döljs tecknet)
//   texts  – valfritt {live, still}: texten i elementet i de två lägena
(function () {
  "use strict";
  function watch(el, media, texts) {
    let last = null, moved = 0;
    setInterval(() => {
      const m = media();
      if (!m) { el.hidden = true; last = null; return; }
      el.hidden = false;
      const now = Date.now();
      let alive, tick;
      if (m instanceof HTMLVideoElement) {
        // Avkodade bilder i första hand (fryser avkodningen står de still), annars videons tid.
        const q = m.getVideoPlaybackQuality ? m.getVideoPlaybackQuality().totalVideoFrames : 0;
        const progress = q > 0 ? q : m.currentTime;
        if (progress !== last) { last = progress; moved = now; }
        alive = m.currentTime > 0 && now - moved < 3000;
        tick = Math.floor(m.currentTime * 2) % 2 === 0;
      } else {
        alive = m.age != null && m.age < (m.limit || 6);
        tick = Math.floor(now / 500) % 2 === 0;
      }
      el.classList.toggle("still", !alive);
      el.classList.toggle("off", alive && !tick);
      if (texts) {
        const text = alive ? texts.live : texts.still;
        if (el.textContent !== text) el.textContent = text;
      }
    }, 250);
  }
  window.Livetecken = { watch };
})();
