"""Shared helpers: paths, json, settings, text helpers (incl. Hindi), ffmpeg/ffprobe wrappers.

Copied from ClipKaro's clipper/common.py (same owner, MIT licence) and adapted for EditKaro:
EditKaro's settings, a fuller `probe` (exact frame rate, codecs, audio tracks), and `sound_key` from
ClipKaro's clipper/asrbench.py (compare Hindi and Roman spellings by sound).
"""
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = Path(os.environ.get('EDITKARO_OUTPUT') or (ROOT / 'output'))
DATA = ROOT / 'data'
CACHE = Path(os.environ.get('EDITKARO_CACHE', Path.home() / '.cache' / 'editkaro'))

# settings.json at the repo root holds the owner's defaults (all optional). Every key has a comment
# saying what it does; docs/usage.md lists them in plain words.
DEFAULT_SETTINGS = {
    'language': 'auto',          # auto | hinglish | en | hi   (only Hindi, Hinglish and English are supported)
    'model': 'auto',             # speech model: auto | large-v3-turbo | large-v3 | medium | small | ...
    'hinglish_model': 'auto',    # Hindi / Hinglish: auto (the Hinglish model on an NVIDIA card, large-v3-turbo
                                 # otherwise), or a model name
    'device': 'auto',            # auto (NVIDIA GPU if usable, else CPU) | cuda | cpu
    'max_pause': 0.6,            # pauses longer than this (seconds) are shortened in the clean cut
    'pad': 0.25,                 # seconds of quiet kept around the words where a pause is shortened
    'cut_fillers': True,         # "um" / "uh" sounds inside a shortened pause go too (never real words)
    'retake_window': 180,        # a line said again within this many seconds counts as a possible retake
    # EK-019 (the owner's review of a finished edit)
    'face_share_rule': False,    # true: the rule before (your face about 60 % of the video, at most about 60 % clips in a
                                 # minute): notes at --place and the critic's facts. false: the share is only a number
    'corner_pictures': False,    # true: small pictures beside your face are planned again (jokes, gestures). false: B-roll is
                                 # full screen; one place small: "asked": true on it (say "Beat 7: small, in the corner")
    'teaser_look': 'bw',         # a video that opens with lines from later: they look like a teaser (black and white, "COMING
                                 # UP") until the TV beep, in a video longer than teaser_min_s; "none" = plain, as before
    'teaser_min_s': 600,         # ... seconds (10 minutes)
    'keep_action': True,         # 2.1.0: an action with no words (you walk out, hold something up) is listed with a picture, and the cut keeps it when it ends the video or comes after the goodbye (false: such pauses are trimmed as before)
    'retakes_by_meaning': True,  # EK-019: `takes` also offers a thought said again in other words within 90 s (the M groups: a guess by code and one reading; false: only repeated words)
    'arrange': False,            # EK-021, "Story order": true = every full edit offers the video put in order by topic (the plan shows
                                 # the order, his yes is always needed); false = only when he asks (project.json "arrange": true)
    'takes_other_words': True,   # 2.1.0: `takes` also finds a sentence broken off and said in new words, the same idea said again, a phrase said twice, a stray word (false: only what 2.0.0 found)
    'jump_zoom': True,           # a subtle zoom-in on every other piece hides the jumps (on: the
                                 # owner's choice, 2026-11-17)
    'jump_zoom_resolve': True,   # 0.12.1: the jump zoom in the Resolve timeline too (Inspector zoom; false: plain cuts)
    'jump_zoom_scale': 1.08,     # how far that zoom goes in (1.08 = 8 % closer)
    'center_face': True,         # 2.1.2: your face in the middle of the picture, however the camera stood: a small zoom moves
                                 # it there, stretch by stretch (false: the picture as recorded, only the jump zoom)
    'resolve_copies': 'auto',    # edit copies for DaVinci Resolve: auto (Linux: yes, Windows/macOS: no) | yes | no
    'edit_copy_codec': 'dnxhr_sq',  # dnxhr_sq (the owner's choice, 2026-11-17: YouTube-grade) | dnxhr_lb | dnxhr_hq |
                                    # prores_proxy | prores_lt | prores_422
    'edit_copy_used_only': False,   # true: edit copies of the kept parts only (+ handles): smaller, but a
                                    # removed take can't be brought back in Resolve without the full copy
    # EK-048: how much work goes into a video (modes.py: the table, and who wins)
    'mode': 'standard',          # basic | standard | advanced for a new video; "off" = every switch below as it stands here; one for each kind
                                 # too: {"default": "advanced", "gaming": "standard"}. Written into project.json when a project begins
    'card': 'auto',              # EK-038: which graphics card EditKaro uses: auto (NVIDIA, else AMD, else Intel, else the processor)
                                 # | nvidia (as before) | amd | intel | off (the processor does everything)
    'encoder': 'auto',           # clean.mp4: auto (the card's encoder where it helps, else the processor) | card (the card's, also
                                 # where it isn't faster) | nvenc | x264
    'export_kbps': 'auto',       # 2.1.0: the MP4's quality on Resolve's Deliver page, Kb/s: auto (YouTube's rate) | a number | 0 (Resolve decides)
    'critic_hears_cut': True,    # 2.1.0: the critic gets, as facts, every fumble the cut kept (takes.json groups) and the joins a listening pass flagged (false: left out)
    'lessons_to_helpers': True,  # 2.1.0 (011 phase 3): each helper gets a short LESSONS part (his rules that fit this video and its step, people notes, the critic's CHECK AGAIN) instead of every rule (false: the files as before)
    'preferences_to_helpers': True,  # 2.1.0: your CLAUDE.local.md bullets go into the planner's, the judge's and the take decider's input files (false: left out)
    'graphics_in_hook': False,   # 2.1.0: a rank, divider, topic tag, like or subscribe graphic may show in the cold open (false: kept out)
    'stack_words': True,         # 2.1.0: words behind his head, 3 words or more: one word a line, stacked (false: one line)
    'names_check': 'start',      # 2.1.0: the names-and-numbers list comes right after `takes` (start) | at the end with the caption check (end)
    'style': 'movie-review',     # the style card later phases follow (styles/<name>/style.json)
    'style_by_kind': True,       # EK-037: a gaming video follows the card of the gaming videos you chose (`style gaming`), only the
                                 # lines you said yes to; false = EditKaro's own numbers, whatever that card says
    'separate_voice': False,     # style card: split the voice off to measure sound effects and music (Demucs);
                                 # needs about 9 GB of free memory, so off by default on a 14 GB laptop
    'asset_cache_gb': 30,        # Phase 3: the asset library's size limit
    'library_db': '',            # 010: the B-roll library's database ('' = ~/.cache/editkaro/library.db, next to the
                                 # downloads folder; what was learned about every clip, kept when its files go)
    'library_first': True,       # 2.1.0 (vision 010 phase 3): the B-roll library is asked first; a person whose places it covers
                                 # needs no web research; false = the research as before
    'library_low_last': True,    # EK-018: a low-quality library clip (small, soft, a watermark, filmed in a cinema) never covers a
                                 # place: a better copy is searched first, it comes last; false = as before
    'library_meaning': True,     # 2.1.0 (vision 010 phase 5): the library's moments found by meaning too, not only by their
                                 # words (a 53 MB model, downloaded once); false = words alone, as before
    'models_gpu': True,          # EK-016 phase 2: the small models (hands, expression, sounds, voice cleaner) on the graphics
                                 # card where they are faster there (each tried once on this computer); false = the processor
    'video_gpu': True,           # EK-016 phase 3: the video jobs (reading your recording, writing clips) on the graphics card
                                 # where they are faster there; false = as before
    'steps_together': True,      # EK-016: several pictures or sounds looked at together on the processor's cores, and steps that
                                 # don't need each other side by side; false = one after the other, as before
    'vision_gpu': True,          # 2.1.2: the picture model and the text reader of the B-roll search on the graphics card
                                 # (Windows; much faster, and better matches); false = on the processor, as before
    'cookies_file': '',          # 1.0.0: your YouTube login for its sign-in check ('' = a *cookies*.txt in the
                                 # EditKaro folder, else in ClipKaro's); used only when YouTube asks
    'download_pace_s': 6,        # EK-017: one YouTube video is opened every so many seconds, by all downloads together, so
                                 # YouTube refuses less; 0 = no pace (bursts, as before)
    'stop_at_clear_match': True, # EK-017 phase 2: a place whose best-titled video (or his links, or the subject's pool)
                                 # has a clear match takes no more videos; false = up to 4 for every place, as before
    'scene_links': True,         # EK-017 phase 2: an exact scene that a title names is fetched alone, and shown whole to
                                 # the judge when no moment in it is clear; false = as before
    # Phase 4 (polish)
    'sounds_folder': '',         # your sound effects, one folder per mood ('' = EditKaro's sounds/, or ClipKaro's
                                 # next to EditKaro when EditKaro's is empty)
    'music_folder': '',          # your music, one folder per mood (same rule)
    'brand_folder': '',          # logo.png and outro.mp4, or one folder per brand (same rule; 1.0.0: ClipKaro's brand
                                 # folders, e.g. brand/mychannel/logo.png)
    'brand': '',                 # 1.0.0: the brand most of your videos are for, when you have several (a folder's
                                 # name; best in settings.local.json). "Brand: name" in a message wins for a video
    'logo_shape': 'circle',      # 1.0.0: a logo whose background fills its square is made round (as ClipKaro 2.17);
                                 # "square" leaves every logo as it is
    'max_zoom': 0,               # the strongest punch-in (0 = by the footage: 120 % for 1080p, 150 % for 4K)
    'still_motion': 'auto',      # still pictures zoom slowly: auto (if the style card's channels do it) | true | false
    'logo': True,                # your logo in a corner, 70 % visible (when brand/logo.png exists)
    'logo_corner': 'bottom-right',
    'outro': True,               # your outro after the last line (when brand/outro.mp4 exists)
    # 0.7.0
    'storyboard': True,          # an edit with B-roll or finishing touches renders only after you approve its
                                 # storyboard (python run.py storyboard <project>); false = render straight away
    'search_steps': True,        # 2.1.0 (vision 011): B-roll: every place knows its need (who, doing what, where) and the
                                 # search goes step by step (specific, one detail more or less, other names, fan words),
                                 # judged by the titles; false = the searches as before 2.1.0
    'search_steps_max': 6,       # ... the most YouTube searches one place gets
    'search_memory': True,       # 2.1.0 (vision 011 phase 5): every search is remembered (library.db); one that worked for
                                 # the same people and need is step 1 next time, one that failed is not run again;
                                 # false = nothing remembered, nothing asked
    # 1.3.0
    'first_storyboard': True,    # 2.1.0: a full edit shows you its main places (where each picture goes, a still of
                                 # you at each) after the plan and before any search (storyboard --first); false = no
    'plan_first': True,          # a full edit: Claude looks at you line by line (`read`) and shows you a short plan
                                 # (`brief`) before the B-roll search; false = the storyboard's directions and openings
                                 # (before 1.3.0). "no plan, just edit" in a message: false for that video
    'sound_onset': 'moment',     # a sound effect starts on its word, at most 0.1 s early (ClipKaro's timing);
                                 # "peak" = its loudest point just before the word (before 1.3.0)
    # 1.4.0
    'critic': True,              # a full edit: a fresh critic looks at pictures of the finished edit before you do
                                 # (python run.py critic); false = straight to the storyboard. "no critic" in a
                                 # message: false for that video
    # 1.5.0
    'research': 'deep',          # B-roll: researchers find where each person's or film's footage is (official, fan
                                 # edits, scene packs, GIFs) before the search, and each source gets a map kept for
                                 # later videos; "quick" = the plain search (before 1.5.0). "quick B-roll" in a message;
                                 # EK-048: "library" = no researchers; the library, the search steps and newer footage stay
    'broll_only': 'all',         # EK-048: "named" = B-roll only for the films, games and people you name (and what you ask for)
    'gemini': True,              # Gemini maps B-roll from the internet (never your recordings), once keys.json has a
                                 # "gemini" key; false = Claude's sheets alone. "no Gemini" in a message
    'gemini_model': 'gemini-4-hydrogen',   # the Gemini model that maps them (free on Google's free tier)
    'gemini_model_busy': 'gemini-3.8-flash',   # ... asked when that one stays busy ("" = none)
    # 1.6.0
    'proof_cards': True,         # EK-025: a fact you state (a number, a record, a law) gets a proof card on the storyboard and
                                 # the real page that proves it on screen; false = no cards, no search for sources
    'ask_unclear_words': 8,      # EK-033: at most this many words that were hard to hear are asked, once a video, on a page where you
                                 # hear each one (python run.py unclear); a clear recording has none. 0 = never asked, as before
    'remember_names': True,      # EK-033: a name you corrected is put right by itself in the next video of the same game or series,
                                 # and told; kept on this computer. false = nothing kept, nothing put right
    'gestures': True,            # a full edit: code looks at your face and hands 5 times a second (a heart with your
                                 # hands, a hand on your chest, a laugh) for the reader and the effects; false = the
                                 # reader's pictures alone. "no gesture effects" in a message: false for that video
    # 2.0.0 (sound and knowledge)
    'sounds_per_min': 3,         # sound effects a minute at most across the video (a button's clicks count once, a
                                 # song played whole not at all): the build leaves routine whooshes out first; 0 = no cap
    'vary_repeats': True,        # the same sound used again plays slightly higher or lower and a little quieter
    'still_note_s': 45,          # polish --check notes a stretch this long with nothing new on screen; 0 = never
    'screen_text': '',           # the language of the words on screen: english | hinglish (Roman letters) | hindi
                                 # (Devanagari); '' = not asked yet (a full edit asks once; best in settings.local.json)
    # 2.0.0 (the score)
    'min_score': 9.5,            # the critic's score out of 10 an edit must reach; under it, Claude fixes the list and
                                 # the critic looks again (posting warns under it, never blocks)
    'viewer_looks': 2,           # EK-048: how often a stranger may watch a gaming video before you do (0, 1 or 2)
    'strangers': 3,              # EK-053: so many strangers watch it each time (1 to 3: one from the meme pages, a cheeky one, one who came for the game)
    'fun_score': True,           # EK-053: what they say makes a second mark, "fun", beside the critic's "clean edit", and both must reach min_score;
                                 # false = one stranger, no fun mark, the critic's alone decides, as before
    'max_fix_rounds': 3,         # at most this many rounds of fixes after the critic's first look; then it stops with
                                 # the honest score. 1.4.0's way: "min_score": 10, "max_fix_rounds": 1
    # 2.0.0 (learning from your edit in Resolve)
    'learn': True,               # remind you to save your finished timeline (Workspace > Scripts > EditKaro save my
                                 # edit) so `learn` can offer rules from your changes; false: no reminders
    'learn_views': True,         # EK-035: `learn` compares who is on screen (your large face in a gaming video, which of two recordings)
                                 # and the rules you said yes to are followed; false = not compared, no such rule followed
    'learn_viewers': True,       # SH-004: what the viewers of your own uploaded videos did (PostKaro reads it from YouTube, from about 1,000 plays on)
                                 # is laid over your edit, and what 3 videos show is offered as a rule; false = not asked, not shown
    'graphics': True,            # 2.0.0: moving graphics (subscribe, title cards, words behind you ...) on V6; false: none
                                 # (as before 2.0.0); one video: project.json "graphics": false ("no motion graphics")
    'my_channels': [],           # 2.0.0: your channels (links, @handles): a reference clip from them is never sent to
                                 # Gemini (refclip; a file on this computer never is either)
    # 0.8.0
    'burn_captions': 'vertical',  # captions burned into preview.mp4: "vertical" (vertical videos only) | true | false;
                                  # the .srt files are always written
    'captions_script': 'as_heard',  # "roman": Devanagari words in the captions written in Roman letters (roughly)
    'text_motion': True,         # the pop-ups slide up and fade in the preview (Resolve: no motion)
    'text_animations': 'full',   # EK-043: a gaming video's jokes and titles move as creators' texts do; "simple" = they only pop, as before
    # 0.9.0
    'builtin_sounds': True,      # simple sound effects made by code when no sounds folder has files (yours win)
    'vertical_broll': 'band',    # a vertical video: a landscape B-roll clip as a band away from the face | "full"
    # 0.9.2 / 0.9.3
    'broll_fan_material': True,  # B-roll: fan art / fan edits when nothing official shows it (the owner's rule)
    'gif_alongside': True,       # 2.1.0 (vision 012): a short place (5 s or less) or a mood / reaction place gets GIFs
                                 # beside the YouTube clips in the judge's sheet; false: GIFs only after the videos
    'broll_gif_sources': ['giphy', 'tumblr', 'klipy', 'hunt'],   # 2.1.0 (vision 012 phase 2): the GIF sources in order
                                 # (a source without its key is skipped); ["giphy"] = as before 2.1.0
    'broll_video_sites': ['youtube', 'dailymotion', 'archive'],   # 2.1.0 (vision 012 phase 3): video sites in order
                                 # (Dailymotion when YouTube gives too few; the Internet Archive for old material);
                                 # ["youtube"] = as before 2.1.0
    'gif_hunt': True,            # a place still empty gets the researchers' web search for GIF pages (broll --hunt)
    'gif_hunt_max': 10,          # ... at most this many web searches in a video (2 a place)
    'clip_edges': True,          # EK-020: broll --place moves a clip that starts or ends on a flash of another shot or
                                 # on black, and names the same shot in two places (false: the clips as chosen)
    'check_links': True,         # 2.1.0 (vision 009): the researchers' links looked at together after --research --check
                                 # (4 at a time, no download): a dead one dropped, a very long one named; false: as before
    'downloads_at_once': 3,      # 2.1.0 (vision 009): B-roll downloads run this many at a time (the 360p copies, the pieces,
                                 # the GIFs); back to one at a time when YouTube says "too many requests"; 1 = as before
    'rebuild_all': False,        # 2.1.0 (vision 009): polish --build keeps the effects, the held last frame and the
                                 # graphics when nothing they depend on changed; true = everything drawn again, as before
    'resolve_placeholders': True,   # a purple card clip on V2 in Resolve where a picture is still needed
    # 0.10.0
    'voice_clean': 'auto',       # a noisy recording's voice cleaned (DPDFNet): auto | always | off
    'voice_clean_below_db': 15,  # auto: noisy when the voice is less than this above the background
    'game_voice': 'lift',        # EK-053: a gaming video: the game's own voices lifted where nobody in the room talks (gamevoice.py), in videos begun from
    #                               1 January 2027 on; "always" = older ones too; "as recorded" = never, as before (one video: the same word in its project.json)
    'voice_clean_limit_db': None,   # None: remove as much as it can; a number keeps some background
    # 0.11.0 (the owner, 2026-11-26: DaVinci Resolve is where an edit is checked, finished and exported)
    'save_video': 'when_asked',  # clean.mp4 / preview.mp4 made only when you ask ("save the video", "render it") |
                                 # "always" (every edit, as before 0.11.0)
    'final_folder': '',          # where the EditKaro button tells Resolve's Deliver page to save ('' = output/<project>/final)
    # 0.12.0
    'cleanup': 'keep_edit',      # the clean-up Claude suggests after your export: keep_edit | all (it always asks first)
    # 0.14.0 (Windows)
    'resolve_clean_voice': True,  # Resolve reads your original files (Windows, Mac, --originals): its voice track plays
                                  # the cleaned voice of a noisy recording (false: the recording's own sound, as before)
    'resolve_app': '',           # where DaVinci Resolve is, when it isn't in the usual place (e.g. "D:\\Resolve\\Resolve.exe")
    # EK-028 (gaming videos with a webcam)
    'gaming': True,              # `ingest` looks whether the recording is a game (a webcam in a corner that never moves) and
                                 # edits it as one: silence judged with the game, your face large only on a real reaction;
                                 # false = every video as a talking video. One video: "treat it as a normal video"
    'gaming_face_size': 0.5,     # your face large on a real reaction: this share of the picture's height (0.25-0.9; a small webcam
                                 # gets soft when it is larger)
    'gaming_quiet_s': 8,         # a ride or walk where nothing is said and nothing happens for longer than this many
                                 # seconds loses its middle (2 s stay at each end); a larger number cuts less
    # EK-030 (a video made from a whole stream)
    'gaming_pace': 'auto',       # "tight": every gap from 1.5 s on where nothing is said and nothing happens goes; "calm": only
                                 # the long ones; auto: tight for a video made with `stream`, else calm
    'gaming_face_moves': 'auto',  # how your face gets large: auto (the picture glides, jumps or creeps to your webcam, by the
                                 # moment), "large" (always the big face in the middle, as before)
    # EK-034 (the words of a whole stream)
    'gaming_fun': True,           # EK-040: a gaming video gets memes, captions, freezes and sounds where they fit; "light" = no
    #                               clips; false = none (also per video: project.json "gaming_fun")
    'gaming_entertainment': True, # EK-041: a video from a stream is made to be fun: no number of memes, the moment decides; false = the numbers of
    #                               before (per video: project.json "gaming_kind": "entertainment" or "walkthrough")
    'gaming_gameplay': True,      # EK-051: a stream's scenes are rated for good gameplay too, not only for what you say; the story decides what of it comes in.
    #                               false = rated by the words alone, as before
    'stream_teaser': 'seen',      # EK-052: a stream's video opens with moments in which something is seen to happen, with your reaction; "words" = with
    #                               your strongest lines, whatever the picture shows, as before
    'teaser_trim': True,          # ... and every second of it earns its place: the seconds in which a fresh helper sees nothing new are taken off; false = the
    #                               parts stay as long as they were chosen
    'teaser_words': True,         # EK-052: in that opening a line that is hard to hear gets its words on screen, and so does your strongest one; false = none
    # 1 Jan 2027 (what had to be mended by hand in two stream videos). "new" = in videos begun from that day on: a finished one that is built again stays as
    # you saw it; true = in every video; false = as before (one video: the same word in its project.json)
    'stop_at_joins': 'new',       # a joke that stops the video right after your sentence may stop it at the cut itself, however little was cut out there
    'title_at_join': 'new',       # a chapter card (a title that covers the picture) on the first word of a new scene lies over the jump itself: the new scene no longer blinks before it (fun.py)
    'teaser_pages': 'new',        # the words over a stream's opening: a new page at each sentence, and each begins when its first word is said (teaserwords.py)
    'meme_bright_start': 'new',   # a meme that comes up out of black begins with its first bright picture; no word of it is lost (funbright.py)
    'captions_neighbours': 'new', # more of the house spellings, also of words that are English, too ("ke lie" = ke liye, "too" = tu), in captions and an opening's words (captions.py)
    'joke_calm_place': 'new',     # of its usual places a written joke takes the one with a much calmer picture behind it, white letters a dark one (funcalm.py)
    # EK-055 (2 Jan 2027, small faults of the last stream videos): the same words, "new" = videos begun from 2 January 2027 on
    'joke_off_face': 'new',       # a written joke that would lie on your large face goes to the next usual place of its design ("where" always wins; funplace.py)
    'teaser_hear_twice': 'new',   # the words that stand large in a stream's opening: where they sound odd (one word three times in a row, a word of over a second, an unsure
    #                               one) those seconds are heard again by a second model, and a line two ears hear differently is named (hearagain.py)
    'teaser_small_words': 'new',  # an aside in the opening ("bhai kya hai?": at most three small words by themselves) keeps no second in which nothing new is seen; "line": true on its
    #                               part, or those words written over it, and it stays (opening.py, trimmed)
    'stop_after_game_line': 'new',  # a stop waits until the line the game has on the picture is gone, as it waits for the end of your sentence, at most 1.6 s in all (fun.py,
    #                               after_the_line; "at_once": true on the joke = it doesn't wait)
    'autopilot': 'streams',       # EK-042: which videos go through without questions: "streams" = one made from a whole stream; true = every video;
    #                               false = only when you say "autopilot" (per video: project.json "autopilot")
    'stream_videos': 'auto',      # EK-046: after a stream's first video: is there another one in it that somebody would click by itself? "one" = never look
    #                               (one stream: "only one video from this stream", project.json "stream_whole": {"videos": "one"})
    'watch_page': True,           # EK-044: a video made on autopilot ends on a page: the video, a button for every place to look at, a box for your
    #                               feedback; false = only the message, as before
    'claude_app': 'auto',         # EK-044: where "Send my feedback" opens Claude when no window waits: auto, "vscode", "desktop" or "terminal"
    'film_shelves': 'new',       # EK-054: film lines come from a shelf for each kind of moment, and two fresh choosers pick the one for the scene (funshelves.py):
                                # "new" = videos begun from 1 January 2027 on, true = all, false = the editor chooses from the library alone, as before
    'ask_film_lines': True,      # EK-054: where the two do not agree he is asked on the watch page, and nothing waits; false: never asked
    'shelf_care': True,          # EK-054: the same film line comes only once, a line of many videos steps back, and when no video is edited the shelves are looked
    #                               after: a clearer copy for a poor one, new lines for the thinnest shelves (funcare.py); false = none of it
    'adult_humour': True,         # EK-053: cheeky jokes, double meanings and controversial ones are jokes like any other (nobody fully naked, nothing pornographic,
    #                               nobody under 18 in such a way); false = EditKaro adds none (also per video: project.json)
    'fun_starter': True,          # EK-049: the first gaming video fetches a first set of memes, sounds and music, once, beside the edit;
    #                               false = only with `fun --fill`, or your own folder
    'music_new_first': True,      # EK-045: the music his videos had least often is offered first, a new piece is checked first; false = the order of before, no check
    'fun_fresh': True,            # EK-041: the memes and sounds are looked at for new ones by themselves before a stream edit; false = only by hand
    'fun_fresh_days': 7,          # ... when the last look is this many days old
    'fun_now': True,              # EK-045: the list of what people in India laugh about now, looked up again before a stream is edited; false = none
    'fun_now_days': 7,            # ... when it is this many days old (code reads the channels and lists of fun/sources.json as often, beside your work)
    'joke_versions': 3,           # EK-045: so many different ideas for each written joke, and a fresh judge picks one or none; 1 = one idea, as before
    'joke_stranger': True,        # EK-052: that judge gets what a viewer gets, two pictures and the last words heard, and may say "I don't get it"; false = he is told what happens
    'fun_from_picture': True,     # EK-052: a helper who hears nothing looks for what is funny in the picture of a video made to entertain; false = only what your words give
    'joke_designs': True,         # EK-048: written jokes drawn as real things (a poster, a warning light); false = as plain letters
    'gaming_music_looks': True,   # EK-048: music at a moment and looks over the whole picture in a video made to entertain; false = none
    'fun_replays': True,          # EK-045: what viewers of other gaming videos watch again, a few videos a week; the editor sees only what is clear; false = none
    'fun_folder': None,           # EK-040: your own memes, stickers and sounds: a folder with one folder per feeling (fail, shock, win ...)
    'stream_words': 'auto',      # auto = "two-pass" on an NVIDIA card: a quick listen to the whole stream to choose the best parts,
                                 # then a careful one to what goes into the video; "careful" = every minute the slow way, as before
    # EK-029 (two recordings at once: your camera and your screen, or two cameras)
    'auto_views': True,          # EditKaro chooses which of the two is seen when (a tutorial, a podcast); false = both lined up
                                 # and cut together, the camera shown, the other one on its track in Resolve, switched off
    # EK-032 (documentaries: only your voice, the pictures tell the story)
    'voice_only': 'auto',        # a sound file (.wav, .mp3, .m4a, .flac, .ogg) starts a video that is all pictures: every second gets
    'history_first': True,        # EK-032: a documentary: old pictures from museums first (oldsources.py)
    'maps': True,                # EK-032: the maps of output/<project>/maps.json (maps.py); false = none, as before
                                 # one, nothing looks for your face; false = EditKaro asks for a video file, as before
    'voice_model': '',           # EK-047: where the voice model is, when it isn't in EditKaro's cache: a folder with env, code and weights in it,
    #                              or {"python": ..., "code": ..., "weights": ...} (only read, never written to)
    # 1.1.1
    'cold_open_break': 'tv',     # between a cold open and the video's real start: "tv" (colour bars and a beep, 1 s),
                                 # the path of a video of yours with its sound, or false (a straight cut)
    'background_blur': 'ask',               # EK-022: never without his yes: asked once, when the edit is approved (bgblur.mode)
    'background_blur_model': 'matanyone-e',  # ... the better outline model, once its files are here (matanyone.py); 'rvm': today's
}

# filler sounds: never words with a meaning, so a shortened pause may drop them (settings "cut_fillers").
# Hinglish "matlab", "toh", "na", "like", "basically" are NOT here: they are real words most of the time,
# and EditKaro never drops a real word by itself (Claude may, in cut.json, with a reason).
FILLERS = {'um', 'uh', 'umm', 'uhh', 'uhm', 'hmm', 'hm', 'mm', 'er', 'erm', 'ah', 'aah',
           'उम्म', 'उम', 'अं', 'हम्म', 'उह', 'उंह', 'अ'}
# "aa" (आ) is the word "come" ("aa raha hai", "maja aa gaya"), said in 0.02-0.24 s in the owner's recordings; only held this
# long is it the sound "aaa" (EK-019: it was cut out of his sentences)
COME = {'aa', 'आ'}
AA_HELD_S = 0.5
SENT_END = '.?!।॥'                 # sentence ends, incl. the Hindi danda
_CLOSERS = '"\'”’)]»'


def die(msg):
    print(f'ERROR: {msg}', file=sys.stderr)
    sys.exit(1)


def local_settings_file():
    """settings.local.json (1.0.0, as ClipKaro 2.16): your private settings. What is in it wins over settings.json, and
    git never sees it, so your folders, your default brand or a personal choice stay on your computer. The
    EDITKARO_LOCAL_SETTINGS environment variable names another file, or "off" for none (the tests, so they don't
    depend on yours)."""
    env = os.environ.get('EDITKARO_LOCAL_SETTINGS')
    if env is None:
        return ROOT / 'settings.local.json'
    return None if env.strip().lower() in ('', 'off', 'none') else Path(env)


def keep_local_setting(key, value):
    """2.0.0: put one answer of yours into settings.local.json (the rest of it kept). -> the file, or None when there
    is no private settings file (EDITKARO_LOCAL_SETTINGS "off")."""
    path = local_settings_file()
    if path is None:
        return None
    have = load_json(path, {}) if path.exists() else {}
    save_json(path, {**(have or {}), key: value})
    return path


def settings():
    """DEFAULT_SETTINGS, then settings.json, then your private settings.local.json, then (tests) the file named by
    EDITKARO_SETTINGS."""
    s = dict(DEFAULT_SETTINGS)
    local = local_settings_file()
    paths = [ROOT / 'settings.json'] + ([local] if local else [])
    paths += [Path(os.environ['EDITKARO_SETTINGS'])] if os.environ.get('EDITKARO_SETTINGS') else []
    for path in paths:
        if path is local and not path.exists():
            continue
        try:
            s.update(load_json(path, {}) or {})
        except (ValueError, OSError) as e:
            print(f'   ! {path.name} ignored ({e})')
    return s


def rebuild_all():
    """2.1.0 (vision 009): settings "rebuild_all": true: nothing kept from the last build (effects, the held last frame,
    graphics are all drawn again)."""
    return bool(settings().get('rebuild_all'))


def preferences_block(cfg=None):
    """2.1.0: [lines] with the owner's own preferences (the bullets of CLAUDE.local.md; its opening paragraph and
    anything not a bullet are left out; a wrapped bullet becomes one line), under a title that says they come before
    the playbook. [] when there is no such file, no bullet, or settings "preferences_to_helpers" is false. The
    EDITKARO_PREFERENCES environment variable names another file (the tests)."""
    if not (settings() if cfg is None else cfg).get('preferences_to_helpers', True):
        return []
    env = os.environ.get('EDITKARO_PREFERENCES')
    path = Path(env) if env else ROOT / 'CLAUDE.local.md'
    try:
        raw = path.read_text(encoding='utf-8').splitlines()
    except OSError:
        return []
    bullets = []
    for ln in raw:
        if ln.startswith(('- ', '* ')):
            bullets.append(ln[2:].strip())
        elif bullets and ln.startswith('  ') and ln.strip():
            bullets[-1] += ' ' + ln.strip()
        elif not ln.strip() or not ln.startswith(' '):
            if not ln.strip():
                continue
            bullets.append(None)               # a paragraph or heading ends the bullet before it
    bullets = [b for b in bullets if b]
    if not bullets:
        return []
    return ["YOUR PREFERENCES (the owner's own; they come before EditKaro's defaults and the playbook; follow them):"] \
        + [f'- {b}' for b in bullets]


PLAYBOOK = DATA / 'editing-playbook.md'
GENRES = ('talking-head', 'review', 'vlog', 'tutorial', 'explainer', 'podcast', 'gaming', 'documentary', 'short-story')
CARD_GENRES = {'movie-review': ('review', 'talking-head')}    # which kinds of video a style card speaks for


def genre_of(pdir):
    """The kind of video (project.json "genre", set at the start from data/editing-playbook.md), or None."""
    g = (load_json(Path(pdir) / 'project.json', {}) or {}).get('genre')
    return g if g in GENRES else None


def film_of(*docs):
    """The film a video is about: the first of these (plan.json, project.json) that names one, as {'title', 'year' ...};
    {} when none does. EK-020: plain text counts too ("Ramayana (2026)" is the title and the year)."""
    for d in docs:
        film = (d or {}).get('film')
        if isinstance(film, dict) and film:
            return film
        if isinstance(film, str) and film.strip():
            m = re.fullmatch(r'(.+?)\s*\(((?:19|20)\d\d)\)', film.strip())
            return {'title': m.group(1), 'year': int(m.group(2))} if m else {'title': film.strip()}
    return {}


def card_fits(niche, genre):
    """Does the style card for `niche` speak for this kind of video? (No kind set: yes, as before.)"""
    return genre is None or genre in CARD_GENRES.get(niche, (niche,))


def card_for(genre, cfg=None, pdir=None):
    """The style card for this kind of video (its folder in styles/): settings "style" where that card speaks for it, as always. EK-037: a
    kind with a card of its own (gaming) gets that one, once you said yes to a line of it (pdir: and this video follows it)."""
    cfg = settings() if cfg is None else cfg
    niche = cfg.get('style') or 'movie-review'
    if card_fits(niche, genre):
        return niche
    from . import stylekinds
    return genre if stylekinds.in_use(genre, pdir, cfg) else niche


def set_by_you(key, shared=True):
    """Did you write this setting yourself (settings.json, settings.local.json), or is it EditKaro's default? (EK-037: what you wrote
    is stronger than a style card. shared=False, EK-048: only your private file counts: settings.json comes with EditKaro.)"""
    local = local_settings_file()
    more = os.environ.get('EDITKARO_SETTINGS')
    for path in (ROOT / 'settings.json' if shared else None, local, Path(more) if more else None):
        try:
            if path is not None and path.exists() and key in (load_json(path, {}) or {}):
                return True
        except (ValueError, OSError):
            continue
    return False


def kind_line(pdir):
    """The planners' line about the kind of video and its playbook section (and the vertical rules, 0.9.0)."""
    g = genre_of(pdir)
    pj = load_json(Path(pdir) / 'project.json', {}) or {}
    tall = (' The video is VERTICAL (9:16): also follow "Vertical videos".'
            if (pj.get('height') or 0) > (pj.get('width') or 0) else '')
    if g:
        return f'KIND OF VIDEO: {g}. Follow data/editing-playbook.md: "Universal" and "{g}".' + tall
    return ('KIND OF VIDEO: not set. Decide it from these lines (data/editing-playbook.md, "Which kind of video"), write it '
            'into project.json as "genre", and follow "Universal" and that section.' + tall)


def direction_line(pdir):
    """The planners' line about the direction you chose (project.json "direction", 0.7.0), or None."""
    d = (load_json(Path(pdir) / 'project.json', {}) or {}).get('direction')
    if not d:
        return None
    amounts = '; '.join(f'{k}: {d[k]}' for k in ('pace', 'zooms', 'text', 'sfx', 'music', 'broll') if d.get(k))
    return (f"DIRECTION (the owner chose it; it comes before the style card's amounts): {d.get('name')}: {d.get('what')}"
            + (f' ({amounts})' if amounts else ''))


NEW_FROM = '2027-01-01'
NEW_LATER = dict.fromkeys(('joke_off_face', 'teaser_hear_twice', 'teaser_small_words', 'stop_after_game_line'), '2027-01-02')      # (changes that came after that day: EK-055)


def for_new(pdir, key, cfg=None):
    """Does this video get a change of 1 Jan 2027 or later (settings[key]: "new", true or false; its project.json is stronger)? "new": only a video begun
    from the day of the change on, so that a finished one that is built again, for one small wish of his, stays as he saw it."""
    project = (load_json(Path(pdir) / 'project.json', {}) or {}) if pdir else {}
    want = project.get(key, (settings() if cfg is None else cfg).get(key, 'new'))
    return want if isinstance(want, bool) else str(project.get('created') or '') >= NEW_LATER.get(key, NEW_FROM)


def is_sentence_end(word):
    """True when a transcript word ends a sentence: '.', '?', '!' or the Hindi danda '।'."""
    return word.strip().rstrip(_CLOSERS)[-1:] in SENT_END


def has_devanagari(text):
    return any('ऀ' <= c <= 'ॿ' for c in text or '')


@functools.lru_cache(maxsize=100_000)
def norm_token(text):
    """Comparable form of a word: lower case, letters + Hindi vowel signs + digits only, and one
    spelling for nukta letters (ज़ = ज). 'करेंगे।' -> 'करेंगे', 'Business,' -> 'business'. (The same word is asked for
    again and again: 570,000 times in one `polish --check`. What it is never changes, so it is remembered.)"""
    t = unicodedata.normalize('NFC', text or '').lower().replace('़', '')
    return ''.join(c for c in t if unicodedata.category(c)[0] in 'LMN' or c in "$%'")


def is_filler(word, seconds=None):
    """Is this a filler sound ("um", "uh", a drawn-out "aaa") and no word? word: a word of words.json (its length is known)
    or its text (seconds: how long it was, when known)."""
    if isinstance(word, dict):
        word, seconds = word['w'], (word['e'] - word['s'] if 'e' in word and 's' in word else None)
    t = norm_token(word)
    if t in COME:
        return seconds is not None and seconds >= AA_HELD_S
    return t in FILLERS or bool(re.fullmatch('a{3,}h*', t))


def slugify(text, maxlen=50):
    text = unicodedata.normalize('NFC', text)
    # keep letters, digits and combining marks (Hindi vowel signs), drop punctuation
    text = ''.join(c for c in text if unicodedata.category(c)[0] in 'LMN' or c in ' \t_-').strip().lower()
    text = re.sub(r'[\s_-]+', '-', text)
    text = text[:maxlen].strip('-') or 'video'
    return f'{text}-video' if text in WINDOWS_RESERVED else text


# 0.14.0 (Windows): names Windows keeps for devices (a folder "con" or "nul" can't be made there), and the letters it
# forbids in file names. EditKaro's own file names avoid both on every system, so a project moves between computers.
WINDOWS_RESERVED = {'con', 'prn', 'aux', 'nul', *(f'com{k}' for k in range(1, 10)), *(f'lpt{k}' for k in range(1, 10))}
_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(text, fallback='file'):
    """A file name every system accepts: Windows' forbidden letters (< > : " / \\ | ? *) become "-", no dot or space
    at the end, never a device name (con, nul, com1 ...). Hindi and other letters stay."""
    text = _FORBIDDEN.sub('-', str(text or '')).strip().rstrip('. ') or fallback
    return f'{text}-{fallback}' if text.split('.')[0].lower() in WINDOWS_RESERVED else text


# ---------------- comparing words by sound (from ClipKaro's clipper/asrbench.py) ----------------
# Hinglish is written both in Devanagari and in Roman letters, and Roman Hindi has no fixed spelling.
# Two takes of one line can come back as "kya" and "क्या": the retake finder compares sounds, not letters.

_CONS = {'क': 'k', 'ख': 'kh', 'ग': 'g', 'घ': 'gh', 'ङ': 'n', 'च': 'ch', 'छ': 'chh', 'ज': 'j', 'झ': 'jh', 'ञ': 'n',
         'ट': 't', 'ठ': 'th', 'ड': 'd', 'ढ': 'dh', 'ण': 'n', 'त': 't', 'थ': 'th', 'द': 'd', 'ध': 'dh', 'न': 'n',
         'प': 'p', 'फ': 'ph', 'ब': 'b', 'भ': 'bh', 'म': 'm', 'य': 'y', 'र': 'r', 'ल': 'l', 'व': 'v', 'श': 'sh',
         'ष': 'sh', 'स': 's', 'ह': 'h', 'क़': 'q', 'ख़': 'kh', 'ग़': 'g', 'ज़': 'z', 'फ़': 'f', 'ड़': 'r', 'ढ़': 'rh',
         'य़': 'y', 'ळ': 'l'}
_VOW = {'अ': 'a', 'आ': 'aa', 'इ': 'i', 'ई': 'ee', 'उ': 'u', 'ऊ': 'oo', 'ए': 'e', 'ऐ': 'ai', 'ओ': 'o', 'औ': 'au',
        'ऋ': 'ri', 'ऑ': 'o', 'ऍ': 'e'}
_MATRA = {'ा': 'aa', 'ि': 'i', 'ी': 'ee', 'ु': 'u', 'ू': 'oo', 'े': 'e', 'ै': 'ai', 'ो': 'o', 'ौ': 'au', 'ृ': 'ri',
          'ॉ': 'o', 'ॅ': 'e'}
_NUKTA = '़'
_SAME = {'yah': 'ye', 'yeh': 'ye', 'vah': 'vo', 'voh': 'vo', 'woh': 'vo', 'wo': 'vo', 'nahin': 'nahi',
         'nahee': 'nahi', 'naheen': 'nahi', 'naheem': 'nahi'}   # everyday words with several spellings


def roman(word):
    """Devanagari -> plain Roman (k, kh, aa ...), the inherent 'a' dropped at the end of a word."""
    word = word.replace('क' + _NUKTA, 'क़').replace('ज' + _NUKTA, 'ज़').replace('फ' + _NUKTA, 'फ़') \
        .replace('ड' + _NUKTA, 'ड़').replace('ढ' + _NUKTA, 'ढ़').replace(_NUKTA, '')
    out, i = [], 0
    while i < len(word):
        ch = word[i]
        nxt = word[i + 1] if i + 1 < len(word) else ''
        if ch in _CONS:
            out.append(_CONS[ch])
            if nxt in _MATRA:
                out.append(_MATRA[nxt])
                i += 1
            elif nxt == '्':
                i += 1
            elif nxt and (nxt in _CONS or nxt in 'ंँ'):
                out.append('a')
            else:
                out.append('a#')                       # an inherent 'a' at the end: dropped below
        elif ch in _VOW:
            out.append(_VOW[ch])
        elif ch in 'ंँ':
            out.append('n')
        elif ch == 'ः':
            out.append('h')
        elif ch in _MATRA:
            out.append(_MATRA[ch])
        else:
            out.append(ch)
        i += 1
    s = ''.join(out)
    return re.sub(r'a#$', '', s).replace('a#', 'a')


def sound_key(word):
    """A spelling-free key, so one spoken word matches however it is written: "kyaa", "kya" and "क्या";
    "uska" and "उसका" (Hindi drops the inner a); "mein" and "में"; "ye" and "यह"."""
    w = roman(word.lower()) if re.search('[ऀ-ॿ]', word or '') else (word or '').lower()
    w = re.sub(r'[^a-z0-9]', '', w)
    w = _SAME.get(w, w)
    for a, b in (('aa', 'a'), ('ee', 'i'), ('ii', 'i'), ('oo', 'u'), ('ai', 'e'), ('ei', 'e'), ('ae', 'e'),
                 ('au', 'o'), ('ou', 'o'), ('w', 'v'), ('z', 'j'), ('q', 'k'), ('ph', 'f'), ('ck', 'k'), ('c', 'k')):
        w = w.replace(a, b)
    w = w[:1] + w[1:].replace('h', '')                 # kh/bh/th -> k/b/t (aspiration is spelt either way)
    w = w[:1] + w[1:].replace('a', '')                 # the short a inside a word comes and goes in spelling
    if len(w) > 2 and w[-1] in 'nm' and w[-2] in 'eiou':
        w = w[:-1]                                     # a nasal ending: "mein" / "में", "nahin" / "nahi"
    w = re.sub(r'(.)\1+', r'\1', w)                    # doubled letters
    return _SAME.get(w, w)


# ---------------- pictures (Phase 2+; kept here so every step uses the safe versions) ----------------

def open_video(path):
    """cv2.VideoCapture for a video file. On Windows it goes through OpenCV's FFmpeg reader, which
    understands paths with Hindi (or any non-English) letters; Windows' other readers don't."""
    import cv2
    if os.name == 'nt':
        cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
        if cap.isOpened():
            return cap
    return cv2.VideoCapture(str(path))


def imread(path, flags=None):
    """cv2.imread that also works on Windows with non-English letters in the path. None when the file
    is missing or not a picture."""
    import cv2
    import numpy as np
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    if not data.size:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR if flags is None else flags)


def imwrite(path, img, params=()):
    """cv2.imwrite that also works on Windows with non-English letters in the path. -> True when written."""
    import cv2
    ok, buf = cv2.imencode(Path(path).suffix or '.png', img, list(params))
    if ok:
        buf.tofile(str(path))
    return bool(ok)


# ---------------- files ----------------

def load_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding='utf-8'))


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    replace_file(tmp, path)             # never a half-written file, even if the step is stopped


def name_by_content(path):
    """EK-020: a finished file named after what is in it: T01.png -> T01-1a2b3c4d.png. DaVinci Resolve and the picture
    caches know a file by its name and go on showing the one they have; changed content is another file for them, the
    same content the same one. Older ones stay (an earlier timeline in Resolve plays them), as in resolve/fit/."""
    path = Path(path)
    out = path.with_name(f'{path.stem}-{hashlib.sha1(path.read_bytes()).hexdigest()[:8]}{path.suffix}')
    if out.is_file():
        path.unlink()
    else:
        replace_file(path, out)
    return out


def named_by_content(path):
    """Does this file's name carry a code of its content (name_by_content, or a graphic's or an effect's own)?"""
    return bool(re.search(r'-[0-9a-f]{8}$', Path(path or '').stem))


def update_project(pdir, changes):
    """2.1.0: change some keys of project.json NOW: read the file fresh, change, write. A long step must never save the
    copy it read at its start (a change made meanwhile, like the video's name, would be lost). A value None removes
    the key. -> the saved project."""
    path = Path(pdir) / 'project.json'
    project = load_json(path, {}) or {}
    for k, v in changes.items():
        if v is None:
            project.pop(k, None)
        else:
            project[k] = v
    save_json(path, project)
    return project


def replace_file(src, dst, tries=6, wait=0.25):
    """os.replace that waits a moment on Windows (0.14.0): there a file can't be replaced while another program has it
    open (the review studio reading it, a virus scanner looking at a new file, DaVinci Resolve playing it). It tries a
    few times, then stops with a clear message. Linux and macOS never refuse."""
    import time
    for k in range(tries):
        try:
            return os.replace(src, dst)
        except PermissionError:
            if k == tries - 1:
                die(f'{Path(dst).name} is open in another program (DaVinci Resolve or a video player?): close it and run '
                    f'this again ({dst})')
            time.sleep(wait * (k + 1))


def within(child, parent, windows=None):
    """Is `child` inside the folder `parent`? Both are already resolved. Windows paths compare without case and with
    either slash (windows: tests pretend to be on Windows)."""
    win = os.name == 'nt' if windows is None else windows
    c, p = str(child), str(parent).rstrip('\\/')
    if win:
        c, p = c.replace('/', '\\').lower(), p.replace('/', '\\').lower()
        return c.startswith(p + '\\')
    return c.startswith(p + '/')


def clock(**fact):
    """EK-016, the stopwatch: one fact about this command (its project, a model on the card ...) for run.py, which
    writes the command's line in output/<project>/timing.jsonl when it ends. Nothing outside run.py; never an error."""
    path = os.environ.get('EDITKARO_CLOCK')
    if path:
        try:
            with open(path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(fact, ensure_ascii=False) + '\n')
        except OSError:
            pass


def project_dir(name_or_path):
    """Accepts a project folder name (inside output/) or a path."""
    p = Path(name_or_path)
    if p.is_dir() and (p / 'project.json').exists():
        clock(project=str(p.resolve()))
        return p.resolve()
    q = OUTPUT / name_or_path
    if (q / 'project.json').exists():
        clock(project=str(q.resolve()))
        return q
    die(f'project not found: {name_or_path}  (look inside {OUTPUT})')


def need(tool):
    if not shutil.which(tool):
        die(f'{tool} is not installed or not on PATH. Run: python install.py')


def run(cmd, quiet=True, check=True, cwd=None):
    """Run a command; on failure print the tail of stderr."""
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', cwd=cwd)
    if check and r.returncode != 0:
        tail = '\n'.join((r.stderr or r.stdout).strip().splitlines()[-25:])
        die(f'command failed: {" ".join(str(c) for c in cmd[:6])} ...\n{tail}')
    if not quiet and r.stdout:
        print(r.stdout)
    return r


def ffmpeg(*args, cwd=None):
    need('ffmpeg')
    return run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *args], cwd=cwd)


def rate(text, default='25/1'):
    """'30000/1001' -> Fraction(30000, 1001); '0/0' or junk -> the default."""
    try:
        f = Fraction(str(text or default))
        return f if f > 0 else Fraction(default)
    except (ValueError, ZeroDivisionError):
        return Fraction(default)


def rate_str(f):
    f = Fraction(f)
    return f'{f.numerator}/{f.denominator}'


def probe(path):
    """What EditKaro needs to know about a video file: duration, exact frame rates, size (after
    rotation), codecs, and its audio tracks."""
    need('ffprobe')
    r = run(['ffprobe', '-v', 'error', '-print_format', 'json', '-show_format', '-show_streams', path])
    info = json.loads(r.stdout)
    streams = info.get('streams') or []
    v = next((s for s in streams if s.get('codec_type') == 'video'
              and not (s.get('disposition') or {}).get('attached_pic')), None)
    audio = [s for s in streams if s.get('codec_type') == 'audio']
    out = {'duration': float((info.get('format') or {}).get('duration') or 0),
           'format': (info.get('format') or {}).get('format_name'),
           'audio': [{'index': k, 'codec': a.get('codec_name'), 'channels': int(a.get('channels') or 0),
                      'sample_rate': int(a.get('sample_rate') or 0),
                      'title': ((a.get('tags') or {}).get('title') or (a.get('tags') or {}).get('handler_name') or '')}
                     for k, a in enumerate(audio)]}
    if v:
        rot = 0
        for sd in v.get('side_data_list', []) or []:
            rot = int(sd.get('rotation', 0) or 0)
        rot = rot or int((v.get('tags') or {}).get('rotate', 0) or 0)
        w, h = int(v['width']), int(v['height'])
        if abs(rot) in (90, 270):
            w, h = h, w
        r_rate, a_rate = rate(v.get('r_frame_rate')), rate(v.get('avg_frame_rate'), v.get('r_frame_rate') or '25/1')
        out.update(color_transfer=v.get('color_transfer'), color_primaries=v.get('color_primaries'))
        out.update(width=w, height=h, rotation=rot, codec=v.get('codec_name'), pix_fmt=v.get('pix_fmt'),
                   r_frame_rate=rate_str(r_rate), avg_frame_rate=rate_str(a_rate),
                   fps=float(a_rate), nb_frames=int(v.get('nb_frames') or 0),
                   start_time=float(v.get('start_time') or 0.0))
    return out


def part_zero(src):
    """1.1.0: the recording time where a part's FILE starts. A part is a file, or since `move` a stretch of one
    (its "in": where the part starts inside the file), so: file time = recording time - part_zero(src)."""
    return float(src.get('offset', 0.0)) - float(src.get('in', 0.0))


def own_clock(t):
    """A time as a video player shows it: 1:41, 1:02:05 (never a tenth, never rounded up)."""
    m, s = divmod(int(max(0.0, t) + 1e-3), 60)
    h, m = divmod(m, 60)
    return f'{h}:{m:02d}:{s:02d}' if h else f'{m}:{s:02d}'


def _own_name(src):
    return src.get('name') or Path(str(src.get('path') or '')).name


def _own_length(src):
    if src.get('stream_s'):
        return own_clock(float(src['stream_s']))
    return own_clock(float(src.get('file_duration') or float(src.get('in', 0.0)) + float(src.get('duration', 0.0))))


def own_files(sources):
    """The names of his own recordings behind the parts (after `move` one file is many parts)."""
    return list(dict.fromkeys(_own_name(s) for s in sources))


def own_time(sources, t):
    """EK-019: (the part, its file's own second) at second t of the recording. EK-028: of a piece fetched from a long
    stream (ingest --from), the stream's own second."""
    src = next((s for s in reversed(sources) if t >= float(s.get('offset', 0.0)) - 1e-6), sources[0])
    return src, max(0.0, t - part_zero(src)) + float(src.get('stream_at') or 0.0)


def own_video(sources, src):
    """A recording as the owner knows it, by its length: "your 3:13 video" (two of one length: the file's name too)."""
    if src.get('stream_at') and not src.get('stream_s'):       # a link that does not say how long it is
        return 'your stream'
    length = _own_length(src)
    twin = {_own_name(s) for s in sources if _own_length(s) == length} != {_own_name(src)}
    what = 'stream' if src.get('stream_at') or src.get('stream_s') else 'video'
    return f'your {length} {what}' + (f' ({_own_name(src)})' if twin else '')


def own_where(sources, t):
    """EK-019 (the owner: "ask with the time in my own recording"): second t of the recording as a time he can play in
    the file he gave: "1:41 in your 3:13 video"."""
    if not sources:
        return own_clock(t)
    src, at = own_time(sources, t)
    return f'{own_clock(at)} in {own_video(sources, src)}'


def fmt_ts(t):
    m, s = divmod(round(max(0.0, t), 1), 60)      # rounded first: 119.97 s is 2:00.0, never 1:60.0
    h, m = divmod(int(m), 60)
    return f'{h}:{m:02d}:{s:04.1f}' if h else f'{m}:{s:04.1f}'


def fmt_size(n_bytes):
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if abs(n_bytes) < 1000 or unit == 'TB':
            return f'{n_bytes:.0f} {unit}' if unit in ('B', 'KB') else f'{n_bytes:.1f} {unit}'
        n_bytes /= 1000.0
