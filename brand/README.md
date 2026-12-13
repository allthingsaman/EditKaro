# Your brand: logo, outro, fonts

What EditKaro adds to a full edit: your logo in a corner (70 % visible) and your outro after the last line, and the
font your text pop-ups use. Only this README is on GitHub; your files stay on your computer.

## One channel
Put the files right in this folder:

| File | What |
|---|---|
| `logo.png` | your logo (a PNG with a see-through background looks best; JPG and WebP work). A logo that is a picture with its own background (a square channel picture) is made round, as in ClipKaro; `"logo_shape": "square"` in settings leaves it as it is |
| `outro.mp4` | your outro, 5-20 s (YouTube's end screen needs 5-20 s) |
| `fonts/` | a `.ttf` or `.otf` font for the pop-ups (a Bold one is used first). Hindi text needs a font with Hindi letters; without one, EditKaro uses its own |
| `colours.json` | your colours (1.7.0): `{"background": "#1D1B3A", "text": "#FFFFFF", "accent": "#E63946", "accent2": "#2EC4B6"}`. Easiest: ask Claude, or `python run.py colours <project> --suggest` (from your logo or your room) and `--pick` |

## Several channels
One folder per channel, named after it, each with its own files (the same way ClipKaro keeps them):

    brand/allthings/logo.png
    brand/gamingthings/logo.png   brand/gamingthings/outro.mp4

With several channels EditKaro never guesses which one a video is for (another channel's logo would be worse than
none). Say it in your message, "Brand: allthings", or set your usual one once in `settings.local.json`:
`{"brand": "allthings"}`. `python run.py brand` lists your brands. The video's brand also goes to PostKaro, which
then posts to the accounts named like it.

No brand folder here? When ClipKaro sits next to EditKaro, its `brand/` folder is used.
