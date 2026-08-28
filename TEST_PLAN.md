# VideoTranscriber Test Plan

## Automated regression suite

Run `make test`. The suite covers project persistence, readable project folders, duplicate-import prevention, caption parsing, URL validation, source-platform recognition, project and transcript API operations, static Help pages, recent-search encoding, TXT/SRT/CSV/DOCX/Markdown/JSON exports, error responses, traversal protection, caption-first processing, missing local files, cancellation safety, and friendly source errors.

## Manual functional checks

| Area | Test cases | Expected result |
| --- | --- | --- |
| Launch | First launch; relaunch; Help links | App opens on localhost; each Help link opens a new browser tab. |
| Projects | Create names with spaces, Unicode, punctuation, duplicate names; delete project | Readable Documents folders; duplicate gets `(2)`; only selected project is removed. |
| Online links | YouTube captioned source; unsupported URL; 5 URLs; duplicate URL; blocked/private URL | Captions preferred; invalid input rejected; progress visible; duplicates skipped; recovery guidance shown. |
| Local import | MP4, MOV, MP3, WAV, M4A, WebM; unsupported extension; same file twice | File is retained in `imports`; supported items queue; bad type is rejected; duplicate original is reused. |
| Recording | Allow microphone; deny microphone; stop recording; record twice | Recording stays local; permission message is clear; stop automatically queues transcription; no duplicate original is created. |
| Transcript work | Search, edit/save, copy, delete, recent history | Changes persist after relaunch; correct result is copied/deleted; history opens its project. |
| Exports | Item TXT/SRT/CSV/DOCX; project Markdown/JSON; Unicode text | Files download, open, and retain text/timestamps/Unicode. |
| Local processing | 1-minute WAV, 30-minute MP4, source with no captions | UI advances through preparing/transcribing/saving; result persists; app stays responsive. |
| Recovery | Network loss, 429/bot challenge, private source, remove imported file before processing | Friendly explanation; no crash; project remains usable; local-file fallback is offered. |

## Performance and stability acceptance checks

- Measure launch to ready state: target under 5 seconds on a supported Apple Silicon Mac.
- Transcribe a 60-minute local recording; verify the UI remains usable, temporary work is cleaned, and transcript persists after relaunch.
- Queue five local files; verify sequential progress, cancellation behavior, and no duplicate imports.
- Repeat import/record/complete cycle ten times; check `Documents/VideoTranscriber/imports` has one original per unique file and `tmp` has no completed-job directories.
- Open/export a project containing at least 100 saved transcripts; verify search, export, and recent history remain responsive.
- Test on a second Apple Silicon Mac without Homebrew, Python, yt-dlp, ffmpeg, or Whisper installed.

## Release checks

1. Run `make test`.
2. Build the DMG with `make dmg`.
3. Run `hdiutil verify dist/VideoTranscriber-2.0.0-arm64.dmg`.
4. Install to a clean Mac account and perform the launch, local import, recording, export, and blocked-source recovery tests.
5. Before public distribution, sign and notarize the app with an Apple Developer ID.
