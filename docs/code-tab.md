# EditKaro in the Claude app: no terminal, no code editor

The Claude app for your computer has a tab called **Code**. There you talk to Claude as you always do, and Claude can work
in a folder on your computer. That is all EditKaro needs. You never write code.

On a phone, or sending it to a friend? [The same steps as a PDF](setup-guide.pdf), in phone-sized pages.

The normal **chat** can't do this: it can't open your videos or run EditKaro. It has to be the Code tab.

<p align="center">
  <img src="media/code-tab.svg" width="800" alt="A drawing (not a screenshot) of the Claude app. 1: the Code tab at the top of the left side. Under the message box, a row: 2, Local, where it runs; 3, EditKaro, the folder; 4, Manual, how often it asks; and the model on the right. 5: the message box with 'edit this video' and the path of a video.">
</p>

## What you need
- **A paid Claude plan** (Pro, Max, Ultra, Team or Enterprise). The Code tab isn't in the free plan. EditKaro itself is free.
- **Windows 10 or 11, or a Mac** (Apple Silicon). On Linux the app is a beta, for Ubuntu and Debian.
- **20 GB of free space**, more for long 4K videos. An NVIDIA graphics card makes it much faster, but you don't need one.
  Every number: [requirements.md](requirements.md).

## Once: set it up (about half an hour, mostly waiting)
1. **Install the app** from [claude.com/download](https://claude.com/download), open it, and sign in.
2. **Click Code** at the top of the left side (picture: 1). Only small icons there? Hold the mouse over one to see its name.
   If it asks you to upgrade, your plan has no Code tab.
3. **Say where to work,** in the row under the message box: choose **Local** (2: "on this computer", not Cloud), then the folder
   (3) > **Open folder…** and pick your own user folder, `C:\Users\<you>`. Not Documents or Desktop when OneDrive backs them up:
   videos would fill your OneDrive.
4. **Type this and press Enter:**
   > install https://github.com/allthingsaman/EditKaro

   Claude checks your computer, says what is missing, and sets everything up. It asks before it runs something: read it, then allow it.
   A step that needs your password or the administrator, it gives to you, with the exact line to run.
5. **Start a new session in the EditKaro folder:** the same two choices, **Local**, then **Open folder…** >
   `C:\Users\<you>\EditKaro`. This matters: Claude knows how to edit only when it works in that folder.
6. **See it work** (a few minutes, nothing to prepare): type **try the sample**. EditKaro's mascot talks for a minute and a half and makes mistakes
   on purpose; Claude takes them out and puts four pictures in.

Is the EditKaro folder on your computer already? Skip 3 and 4: open that folder and type **set this up**.

## Every time: edit a video
1. Open the app, click **Code**, and check that the folder says **EditKaro**. One new session for each video.
2. Type what you want, with the path of your video:
   > edit this video: "C:\Users\you\Videos\my video.mp4"

   **The path:** in File Explorer, right-click the video > **Copy as path**, then paste it. (On a Mac: right-click it, hold Option >
   **Copy ... as Pathname**.) Don't drop the video into the chat: the app takes pictures and PDFs there, not videos.
3. Claude asks once: just the mistakes out, or the full edit? Then it works, and tells you how far it is.
4. **DaVinci Resolve opens with your edit** ([resolve.md](resolve.md)). What to say after that: [user-guide.md](user-guide.md).

## Good to know
- **How often it asks** (4): **Manual** asks before every command, good for the first time. **Accept edits** asks less. **Auto** asks
  almost nothing: a second check runs in the background and stops what looks risky. For a long edit while you are away, choose
  Accept edits or Auto, or it may wait for your click. You don't need "Bypass permissions".
- **Leave the app open and the computer awake** until the edit is done: everything runs on your computer. In Windows: Settings >
  System > Power, "Never" sleep while plugged in.
- **It uses the same Claude plan as your chats.** The clean cut uses little, the full edit a lot:
  [BE-SMART-USER.md](../BE-SMART-USER.md).
- **Your videos stay on your computer.** Claude reads the words you said and small pictures from the video, not the video itself.
- **Terminal, VS Code or this app: the same EditKaro.** Your projects and preferences are in its folder, so you can change any time.

## If something goes wrong
| You see | Do this |
|---|---|
| "Git is required" | Update the app (Help > Check for Updates…), or install [Git for Windows](https://git-scm.com/downloads/win) and restart the app |
| Error 403, or "sign in again" | Sign out and in again, then close the app completely and open it |
| Claude doesn't know what "edit this video" means | The folder is the wrong one: start a new session in the EditKaro folder |
| Claude can't find Python or ffmpeg right after installing them | Close the app completely and open it again: it sees new programs only then |
| Anything else | Tell Claude what you see, in your own words. It can look for itself |

*Checked against the app's own help pages on 25 Dec 2026:
[get started](https://code.claude.com/docs/en/desktop-quickstart), [everything the Code tab can do](https://code.claude.com/docs/en/desktop).*
