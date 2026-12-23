/* Live Photos for the gallery lightbox.
   A gallery link with data-live="clip.mp4" opens its still photo as usual; the silent clip then
   fades in over it, plays once, and fades out to the still. Tapping the LIVE badge replays it.
   Hooks into the Magnific Popup lightbox that main.min.js already sets up. */
jQuery(function ($) {
  var $links = $(".image-popup");
  if (!$links.filter("[data-live]").length) return;

  var calm = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var img, video, badge;

  function place() { // keep the clip exactly on top of the photo (which has vertical padding)
    if (!video) return;
    var cs = getComputedStyle(img), pt = parseFloat(cs.paddingTop), pb = parseFloat(cs.paddingBottom);
    var top = img.offsetTop + pt;
    $(video).css({ left: img.offsetLeft, top: top, width: img.offsetWidth, height: img.offsetHeight - pt - pb });
    $(badge).css({ left: img.offsetLeft + 10, top: top + 10 });
  }

  function clear() {
    if (!video) return;
    video.pause();
    $(video).add(badge).remove();
    img = video = badge = null;
  }

  function play() {
    if (!video) return;
    place();
    video.currentTime = 0;
    var p = video.play();
    if (p && p.catch) p.catch(function () {}); // autoplay refused: the still simply stays visible
  }

  function show() {
    clear();
    var mfp = $.magnificPopup.instance, item = mfp.currItem;
    var src = item && item.el && item.el.attr("data-live");
    img = src && mfp.content && mfp.content.find("img.mfp-img")[0];
    if (!img) return;

    var v = video = document.createElement("video");
    v.className = "live-video";
    v.muted = true; // muted + playsinline are required for autoplay on iPhone/iPad
    v.setAttribute("muted", "");
    v.setAttribute("playsinline", "");
    v.preload = "auto";
    v.src = src;
    $(v).on("playing", function () { place(); $(v).addClass("is-playing"); })
        .on("ended error", function () { $(v).removeClass("is-playing"); });

    badge = $('<button type="button" class="live-badge live-badge--button" aria-label="Replay Live Photo">Live</button>')
      .on("click", function (e) { e.stopPropagation(); play(); })[0];

    $(img).after(v, badge);
    if (img.complete && img.naturalWidth) ready(); else $(img).one("load", ready);

    function ready() {
      setTimeout(function () { // let the lightbox finish sizing the photo first
        if (video !== v) return; // already moved on to another photo
        place();
        if (!calm) play();
      }, 50);
    }
  }

  // Magnific Popup reports its events on the first element of the set it was initialised with
  $links.first().on("mfpAfterChange", show).on("mfpClose", clear).on("mfpResize", place);
  $(window).on("resize", function () { setTimeout(place, 50); });
});
