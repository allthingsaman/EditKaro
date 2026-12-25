# Glossary: editing words in plain language

The words below appear in EditKaro's docs, messages and review reports. Each one is explained in a
few short sentences, with an everyday example where it helps. They are in alphabetical order.

Written 2026-11-17.

---

## A

**A-roll**
The main footage: you, talking to the camera. In EditKaro it sits on track V1. Everything else (movie
clips, images, memes) is laid on top of it.

**AAC**
The usual sound format inside phone and camera MP4 files. It is small because it is compressed. The
free DaVinci Resolve on Linux can't read it, which is one reason EditKaro makes edit copies there.

**Asset**
Any extra piece of media EditKaro brings into your video: a movie clip, a poster, a photo, a meme, a
sound effect or a music track. The **asset library** is EditKaro's shelf of assets it has already
downloaded, so it doesn't fetch the same trailer twice.

## B

**B-roll**
Any picture shown instead of (or beside) your face while you keep talking. Example: you say "take the
new Batman movie", and for three seconds the viewer sees Batman walking in the rain while your voice
continues. In EditKaro it sits on track V2.

**Beat**
One moment of the edit where something changes: a clip comes in, a zoom, a title, a sound. The storyboard shows
one picture per beat, numbered, so you can say "Beat 7: no zoom".

## C

**Clip**
One piece of media placed on the timeline. A 3-second piece of a trailer is a clip; one kept stretch
of your talking is a clip too.

**Cold open**
Starting a video with a strong moment from later in it, as a teaser, before the video begins from its start.
Example: "you'll be totally surprised, your jaw will drop" plays first; the same line comes again 40 seconds in.

**Codec**
The way a video or sound is squeezed into a file. Different codecs trade file size against how easy
the file is to edit. H.264, DNxHR and ProRes are codecs.

**Constant vs variable frame rate (CFR / VFR)**
Constant frame rate (CFR) means every frame lasts exactly the same time, for example 1/25 of a
second. Variable frame rate (VFR) means the phone sped up or slowed down a little while recording, to
save effort. Editors such as Resolve can drift out of sync on VFR footage, so EditKaro makes
constant-frame-rate edit copies of it.

**Contact sheet**
One image that holds many small thumbnails, each labelled with its time. It is like a page of photo
prints laid out on a table. EditKaro shows Claude contact sheets instead of whole videos, because one
image costs far less of your Claude usage than watching footage.

**Content ID**
YouTube's automatic system that compares every upload with videos and songs that rights owners have
registered. On a match, the rights owner can take the ad money of your video, block it in some
countries, or mute part of it. It is a robot match, not a judge, so it can claim a video even when your
use is fair (see `assets-and-copyright.md`).

**Cut**
The point where one clip ends and the next one starts. "A cut every 2.8 seconds" means the picture
changes, on average, every 2.8 seconds.

## D

**Dead air**
Silence or empty time where nothing useful happens: before you start talking, after you finish, or a
long pause while you look at your notes. EditKaro removes it or shortens it.

**DNxHR**
A video codec made for editing: every frame is stored whole, so an editor can jump to any frame
quickly, but files are big. It is one of the two codecs EditKaro can use for edit copies on Linux.

**Ducking**
Turning the music down automatically while someone speaks, and back up in the gaps. It is like a
radio presenter lowering the song while they talk over it.

## E

**Edit copy**
A copy of your footage in a format your editor can read easily. On Linux, the free DaVinci Resolve
can't open normal phone MP4 files, so EditKaro makes copies in DNxHR or ProRes with PCM sound. Your
originals are never changed.

**EDL**
Edit decision list: a very old, very simple text format that lists cuts as times. It can't carry
much (no proper markers with notes, no several video tracks), so EditKaro uses OTIO and FCP 7 XML
instead.

**Export**
Writing the edit in a form another program can open. EditKaro exports your timeline for DaVinci
Resolve (`timeline.otio` and `timeline.xml`). Export is not the same as render: an export holds the
instructions, not a finished video.

## F

**Fade**
A smooth change instead of a sudden one. A sound fade lowers or raises the volume over a moment, so a
cut doesn't make a click. A picture fade goes to or from black.

**False start**
When you begin a sentence, stop, and start it again. Example: "Ravan ne Sita ko... Ravan ne Sita ko
uthaya aur Lanka le gaya." The first half-sentence is the false start.

**FCP 7 XML**
A timeline file format first made for Final Cut Pro 7. Many editors, including DaVinci Resolve, can
import it. EditKaro writes one (`resolve/timeline.xml`) next to the OTIO file, because it can carry
some extras such as zoom and position settings.

**Frame grid**
The fixed steps of time at which a video has frames. At 25 frames per second, the grid is every 0.04
seconds. EditKaro moves every cut onto this grid, so the picture and the sound of a clip always start
and end on the same frame and stay in sync.

**Frame rate**
How many still pictures (frames) a video shows per second. 25 fps (frames per second) is common in
India; phones often record at 30 or 60.

**Fumble**
A slip while speaking: a stutter ("ki ki ki"), a mumbled word, or a word cut off and said again.

## G

**GIF slot**
A spot in your video where EditKaro thinks a meme or reaction GIF would fit, but leaves it for you to
add. It is a blue marker plus a to-do line, for example "a facepalm GIF, about 1.5 s, at 7:45".

## H

**H.264 / H.265**
The everyday video codecs inside phone, camera and YouTube files: small files, but harder for an
editor to jump around in. H.265 (also called HEVC) is the newer, smaller one. The free DaVinci Resolve
on Linux can't read either.

**Handle**
A little extra footage kept before and after the part of a clip that is used. With a 2-second
handle, you can drag the clip's edge in Resolve and reveal up to 2 more seconds.

## I

**In point and out point**
Where a clip starts and ends inside its source. If a trailer clip runs from 1:03.0 to 1:06.0 of the
trailer, 1:03.0 is the in point and 1:06.0 is the out point.

**Intraframe codec**
A codec that stores every frame complete, on its own: easy and fast to edit, but big files. DNxHR
and ProRes are intraframe codecs. H.264 usually stores only the changes between frames, which is
smaller but slower to edit.

## J

**J cut and L cut**
Cuts where the sound and the picture change at different moments. In a J cut, you hear the next
part before you see it (the sound leads). In an L cut, the picture changes but the old sound keeps
going for a moment (the sound trails). The names come from the shapes these cuts make on a timeline.

**Jump cut**
A cut inside one continuous shot of you, for example where a pause was removed. Your head "jumps" a
little from one position to another. A small zoom or a piece of B-roll over the cut hides it.

## K

**Ken Burns**
A slow zoom or pan across a still image, so a photo or poster feels alive instead of frozen. Named
after a film-maker who used it a lot in documentaries.

**Keyframe**
A saved setting at one moment in time, for example "zoom 100 % at 5.0 s" and "zoom 115 % at 5.3 s".
The editor fills in the change between two keyframes.

## L

**LUFS**
A unit for how loud a video sounds to people, over its whole length. YouTube plays videos at about
-14 LUFS, so EditKaro aims there. A higher number (closer to 0) is louder.

## M

**Marker**
A coloured flag on the timeline at a moment, with a short note. In EditKaro the colours mean: red =
removed retake, yellow = unsure, please check, blue = GIF slot, purple = B-roll still needed. Some
markers have a length, to show how long the missing piece should be.

**Music bed**
Quiet background music that runs under your voice for a stretch of the video, usually ducked so your
words stay clear.

## O

**OTIO**
OpenTimelineIO: an open file format for timelines (`.otio`). DaVinci Resolve imports it (since
version 18.5). EditKaro writes `resolve/timeline.otio` from its own timeline file.

## P

**PCM**
Plain, uncompressed sound. Files are bigger than AAC, but every editor reads PCM without trouble.
EditKaro's edit copies use PCM sound at 48,000 samples per second.

**Picture-in-picture (PiP)**
A small video or image shown in a box over the main picture, for example a movie clip in the corner
while your face stays visible.

**Placeholder card**
A plain labelled card that EditKaro draws in the MP4 preview where you must add something yourself,
for example "ADD B-ROLL: The Batman, Batman in the rain (3 s)". It shows you exactly where the gap is
and how long it should be.

**Proof card**
A green card on the storyboard at a fact you state (a number, a date, a quote). In the video the real page that
proves it plays there, with its line marked and the site and date on screen.

**ProRes**
A family of editing codecs (Proxy, LT, 422 and more) made by Apple and read by most editors. Like
DNxHR, every frame is stored whole. It is the other codec choice for EditKaro's edit copies.

**Proxy**
A small, low-quality copy of a video, used only to make editing or analysis fast. The final video is
always made from the full-quality original. EditKaro analyses small proxies (for example 360p) and
renders from your originals.

**Punch-in (zoom)**
A sudden small zoom on your face, for example from 100 % to 115 %, at a cut or on an important word.
It adds energy and hides jump cuts.

## R

**Render**
Making a finished video file from the timeline, frame by frame. EditKaro renders an MP4 preview; you
can also render the final video from DaVinci Resolve.

**Retake**
Saying a line again because the first try wasn't good. EditKaro keeps the best take and removes the
others.

**Room tone**
The quiet background sound of your room when nobody speaks (a fan, traffic far away). If a cut
suddenly removes it, the silence feels wrong, so EditKaro fades gently at joins.

## S

**Shot**
A stretch of video between two cuts. A trailer is made of many short shots.

**Sidechain**
A way to let one sound control another. In EditKaro, your voice is the "key" that tells the music
when to duck: when you speak, the music goes down.

**Sound effect (SFX)**
A short sound added for effect: a whoosh when a picture flies in, a boom on a shocking line, a
record scratch on a joke. In EditKaro they sit on track A3.

**Split screen**
Two pictures side by side (or one above the other) at the same time, for example the old and the new
version of a scene.

**Storyboard**
The whole edit shown as pictures before anything is rendered: one still per beat, with the clip, zoom, title and logo
drawn where they will be, the words and what happens. Editors use it to agree on a plan before the slow part.

**Style card**
EditKaro's summary of how a kind of video is edited, measured from channels you like: how often the
picture changes, how much of the time your face shows, how soon a named film appears on screen, how
often memes and sound effects come. It is saved as `style.json` (numbers) and `style.md` (readable).

## T

**Take**
One try at saying something. If you said a line three times, there are three takes: A, B and C.

**Timeline**
The edit laid out along time, left to right, with tracks stacked on top of each other. EditKaro's
own timeline file is `output/<project>/timeline.json`; Resolve shows the same edit as a timeline you
can change.

**Track**
One row of the timeline. EditKaro uses six: V1 your camera, V2 B-roll, V3 text and overlays, A1 your
voice, A2 music, A3 sound effects. Higher video tracks cover lower ones, like papers stacked on a
desk.

**Transform**
A change to how a clip sits in the frame: its size (scale), position, rotation or see-through-ness
(opacity). Punch-ins and picture-in-picture are transforms.

**Transition**
How the picture moves from one clip to the next. A plain cut is the simplest; a cross dissolve blends
one picture into the next over a moment; a dip to black fades out and in.

**True peak**
The loudest instant in the sound, measured carefully, including the small overshoots that appear when
a file is played back. EditKaro keeps it at or below -1 dB so the sound never crackles on phones.
