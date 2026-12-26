/* Live Photos for the gallery lightbox.
   A gallery link with data-live="clip.mp4" opens its still photo as usual; the silent clip then
   fades in over it, plays once, and fades out to the still. Tapping the LIVE badge replays it.
   Clips start muted, as browsers require; the sound button turns sound on for this and later clips.
   A link with data-video="clip.mp4" is a longer video: it waits for play and has normal controls.
   Hooks into the Magnific Popup lightbox that main.min.js already sets up. */
jQuery(function ($) {
  var $links = $(".image-popup");
  if (!$links.filter("[data-live], [data-video]").length) return;

  var calm = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var img, video, badge, sound, soundOn = false;

  function place() { // keep the clip exactly on top of the photo (which has vertical padding)
    if (!video) return;
    var cs = getComputedStyle(img), pt = parseFloat(cs.paddingTop), pb = parseFloat(cs.paddingBottom);
    var top = img.offsetTop + pt;
    $(video).css({ left: img.offsetLeft, top: top, width: img.offsetWidth, height: img.offsetHeight - pt - pb });
    if (!badge) return;
    $(badge).css({ left: img.offsetLeft + 10, top: top + 10 });
    $(sound).css({ left: img.offsetLeft + 18 + badge.offsetWidth, top: top + 10 });
  }

  function clear() {
    if (!video) return;
    video.pause();
    $(video).add(badge).add(sound).remove();
    img = video = badge = sound = null;
  }

  function setSound(on) {
    soundOn = on;
    if (video) video.muted = !on;
    $(sound).text(on ? "Sound on" : "Sound off").attr("aria-pressed", String(on));
  }

  function play() {
    if (!video) return;
    var v = video;
    place();
    v.currentTime = 0;
    var p = v.play();
    if (p && p.catch) p.catch(function (e) {
      if (video !== v || v.muted || e.name !== "NotAllowedError") return; // the still stays visible
      setSound(false); // sound refused without a tap: play this one muted
      play();
    });
  }

  function show() {
    clear();
    var mfp = $.magnificPopup.instance, item = mfp.currItem;
    var full = item && item.el && item.el.attr("data-video");
    var src = full || (item && item.el && item.el.attr("data-live"));
    img = src && mfp.content && mfp.content.find("img.mfp-img")[0];
    if (!img) return;

    var v = video = document.createElement("video");
    v.className = "live-video";
    v.setAttribute("playsinline", "");
    if (full) {
      $(v).addClass("live-video--full").on("click", function (e) { e.stopPropagation(); });
      v.controls = true;
      v.preload = "metadata";
      v.poster = item.src;
      v.src = src;
      $(img).after(v);
      if (img.complete && img.naturalWidth) ready(); else $(img).one("load", ready);
      return;
    }
    v.muted = !soundOn; // muted + playsinline are required for autoplay on iPhone/iPad
    if (!soundOn) v.setAttribute("muted", "");
    v.preload = "auto";
    v.src = src;
    $(v).on("playing", function () { place(); $(v).addClass("is-playing"); })
        .on("ended error", function () { $(v).removeClass("is-playing"); });

    badge = $('<button type="button" class="live-badge live-badge--button" aria-label="Replay Live Photo">Live</button>')
      .on("click", function (e) { e.stopPropagation(); play(); })[0];

    sound = $('<button type="button" class="live-badge live-badge--button"></button>')
      .on("click", function (e) { e.stopPropagation(); setSound(!soundOn); if (soundOn) play(); })[0];
    setSound(soundOn);

    $(img).after(v, badge, sound);
    if (img.complete && img.naturalWidth) ready(); else $(img).one("load", ready);

    function ready() {
      setTimeout(function () { // let the lightbox finish sizing the photo first
        if (video !== v) return; // already moved on to another photo
        place();
        if (!calm && !full) play();
      }, 50);
    }
  }

  // Magnific Popup reports its events on the first element of the set it was initialised with
  $links.first().on("mfpAfterChange", show).on("mfpClose", clear).on("mfpResize", place);
  $(window).on("resize", function () { setTimeout(place, 50); });
});
