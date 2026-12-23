---
layout: single
title: "Gallery"
permalink: /gallery/
author_profile: true
# Each entry: url = full-size photo (opened in the viewer), image_path = thumbnail shown in the grid.
# Optional: live = short silent clip (Live Photo) that plays once when the photo is opened.
# Paths are relative to /images/; full https:// links (e.g. to Cloudflare R2) also work.
travel:
  - url: gallery/placeholder-1.jpg
    image_path: gallery/placeholder-1-th.jpg
    live: gallery/placeholder-1.mp4
    alt: "Placeholder photo 1"
    title: "Placeholder 1: a landscape photo"
  - url: gallery/placeholder-2.jpg
    image_path: gallery/placeholder-2-th.jpg
    live: gallery/placeholder-2.mp4
    alt: "Placeholder photo 2"
    title: "Placeholder 2: a portrait photo"
  - url: gallery/placeholder-3.jpg
    image_path: gallery/placeholder-3-th.jpg
    alt: "Placeholder photo 3"
    title: "Placeholder 3: a landscape photo"
  - url: gallery/placeholder-4.jpg
    image_path: gallery/placeholder-4-th.jpg
    alt: "Placeholder photo 4"
    title: "Placeholder 4: a square photo"
pickleball:
  - url: gallery/placeholder-5.jpg
    image_path: gallery/placeholder-5-th.jpg
    live: gallery/placeholder-5.mp4
    alt: "Placeholder photo 5"
    title: "Placeholder 5: a landscape photo"
  - url: gallery/placeholder-6.jpg
    image_path: gallery/placeholder-6-th.jpg
    alt: "Placeholder photo 6"
    title: "Placeholder 6: a portrait photo"
  - url: gallery/placeholder-7.jpg
    image_path: gallery/placeholder-7-th.jpg
    alt: "Placeholder photo 7"
    title: "Placeholder 7: a landscape photo"
---

## Travel

{% include gallery id="travel" class="gallery--uniform" caption="Placeholder caption for the travel photos." %}

## Pickleball

{% include gallery id="pickleball" class="gallery--uniform" caption="Placeholder caption for the pickleball photos." %}

<script defer src="{{ site.baseurl }}/assets/js/live-photos.js?v={{ site.time | date: '%s' }}"></script>
