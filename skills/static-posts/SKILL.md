---
name: static-posts
description: Builds single-image posts (quote, tip, stat, offer and testimonial graphics) for Instagram and Facebook from finished post text, using the brand's colors, fonts and logo.
---

# Static Posts Skill

## 1. Job
Turn a static post's text into one finished 1080 × 1350 image that stops the scroll and looks like the brand.

## 2. Inputs
- Post packages in **03 Drafts** with `format: "image"` and finished `slides` (one slide)
- `brand/brand-kit.yaml` — colors, fonts, logo
- `brand/visuals.md` — style, text and logo rules
- Brand photos in `brand/assets/` or the brand's Drive folder
- `templates/static.html` — the layout

## 3. Tools
- HTML template
- Playwright (turns the page into an image)
- Pexels API (optional photos, through `python -m agent photo`)
- The brand's own templates in `brand/templates/` (through `python -m agent graphic`)
- Google Drive (read and save)

## 4. Steps
1. Read `brand-kit.yaml` and `visuals.md`.
2. Open the next image package in 03 Drafts.
3. Pick the layout from the package's `static_type`:
   - **tip**: big heading, 1–2 lines of text below
   - **quote**: large quote text, name under it
   - **stat**: one big number, one line explaining it, source in small text
   - **offer**: offer name, price or deal, call to action
   - **testimonial**: customer's words, first name or initials only, star rating
4. If the brand has its own templates (`python -m agent templates` shows at least one ready):
   1. Pick the template whose file name fits the post, for example "whiteboard money math" for a pricing post.
   2. Fill in `graphic` in post.json (see `skills/README.md`): the words for each of the template's text boxes, kept short enough for the box, and `photo_search` if the template has a photo spot.
   3. Run `python -m agent graphic ID`. If it says words are too long for a box, cut them and run it again.
   4. Skip steps 5 to 10 and go to step 11.
5. Otherwise load `templates/static.html` and fill in the brand colors, fonts and logo.
6. Background.
   1. If `photos.brand_photos_first` is true in `config/settings.yaml`, use a brand photo from `brand/assets/` first if one fits.
   2. If not, use a brand color, or a Pexels photo in the style from `visuals.md`: run `python -m agent photo ID "a few plain words"` (start from `photos.pexels.suggested_searches`).
   3. Put a dark or light layer over photos so the text is easy to read.
7. Text.
   1. Main text no more than 12 words.
   2. Main text large enough to read on a phone without tapping (at least 64 pixels).
   3. At least 80 pixels from every edge.
8. Put the logo where `visuals.md` says.
9. The photo command saves the photo's credit in `credits` by itself.
10. Save the image as `image-01.jpg` (1080 × 1350) and add it to `media`.
11. Leave the package in 03 Drafts with `status: "draft"` for quality-check.

## 5. Examples
Put one finished image of each layout in `examples/` with a note on why it works.

## 6. Output
`image-01.jpg`, 1080 × 1350, in the post package folder.

## 7. Checks
- [ ] Image is 1080 × 1350.
- [ ] Main text is 12 words or fewer and easy to read on a phone.
- [ ] Only brand colors and fonts are used.
- [ ] Testimonials use real customer words with first name or initials only.
- [ ] Stats show their source.
- [ ] Any Pexels photo is in `credits`.
- [ ] A stock photo of a person is never paired with a quote or a review, as if that person said it or used the product.
