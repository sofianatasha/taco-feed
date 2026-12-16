# Taco Feed

Static AI + SEO news deck, live at https://sofianatasha.github.io/taco-feed/ (noindex).

- `data/posts.json` holds every post. `data/themes.json` holds the topic chips and their 3-line briefs (`"archived": true` hides a chip but keeps its tags on older cards). `data/takeaways.json` holds the Key takeaways (max 6, each linked to a topic).
- `build/enrich.py` adds posts with real photos and text. `build/peek.py` lists what the feed holds. `build/build.py` writes `index.html` with the last 28 days, grouped by week.
- Two scheduled tasks keep it fresh: a refresh at noon and 8 PM ART, and a Tuesday rewrite of the topics and takeaways.
- Source links: every person or report named in a topic line or takeaway links to the post or report it comes from, written as `[Name](https://url)`. The page turns these into clickable links. `build/build.py` prints a LINK CHECK after each build. Fix every warning before you push.
- The Health and YMYL SEO topic (`health`) tracks how health content ranks and gets cited in Google and AI answers. Tag posts about medical, pharma or YMYL search with `health`.
