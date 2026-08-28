# VideoTranscriber V2 — User Guide

VideoTranscriber is a local-first Mac app for collecting online videos, local audio/video files, and voice notes into private research projects. Your data remains on your Mac.

## Development

This repository contains the application source, tests, packaging scripts, icons, and bundled runtime helpers for Apple Silicon. Build products, virtual environments, and the 141 MB Whisper model are intentionally excluded from Git. Place the model at `resources/models/ggml-base.en.bin` before creating a fully self-contained DMG; `scripts/download-model.sh` explains the expected local model location.

```bash
make test   # run the automated suite
make dmg    # build VideoTranscriber.app and a DMG
```

## Quick start

1. Open **VideoTranscriber** from Applications.
2. Select **New project** and enter a descriptive name.
3. Select the project in the sidebar.
4. Choose **Link**, **Import file**, or **Record**.
5. Select the spoken language when known; otherwise leave **Auto detect**.
6. Start transcription and follow the live status messages.

## Link

Paste up to five public links, one per line. VideoTranscriber supports YouTube, Instagram, Facebook, TikTok, X/Twitter, Bilibili, and direct MP3/MP4 media links.

Websites may restrict automated access. If that happens, download the source only where you have permission and use **Import file**. Local files avoid social-platform rate limits and sign-in checks.

### Optional signed-in browser session

For a source that asks you to sign in, enable **Use my signed-in browser session for these links** in the Link tab. Select Chrome, Firefox, Brave, or Microsoft Edge, open the source, sign in in that same browser profile, return to VideoTranscriber, and choose **Transcribe links**. A failed online source also offers **Sign in & retry**.

The app passes the selected browser profile directly to the downloader for that individual attempt. It does not export cookies to a file, store them in a project, upload them, or sync them to Google Drive. Browser authentication can help with permitted, account-accessible content, but it cannot bypass DRM, private content you cannot view, platform enforcement, or all bot/rate-limit checks.

## Import file

Use **Import file** for MP4, MOV, M4A, MP3, WAV, WebM, MKV, AVI, AAC, OGG, Zoom recordings, and most common audio/video files. The selected original files are kept locally in:

```text
~/Documents/VideoTranscriber/imports/
```

## Record

Open **Record**, allow microphone access, and select **Start recording**. Select it again to stop. The recording stays local; switch to **Import file** and select **Import & transcribe** to process it.

## Projects, history, and search

Projects group related transcripts. Their folders use readable project names, for example:

```text
~/Documents/VideoTranscriber/projects/Customer interviews/
```

Use **Recent transcripts** to search all projects and reopen the relevant one. The search field in a project searches that project’s saved transcripts.

## Edit and export

For each finished transcript you can use:

- **Edit** and save corrections
- **Copy** text
- **TXT**, **SRT**, **timestamped CSV**, and **DOCX** downloads
- **Delete** to remove it from the project

The project header offers **Copy all**, **Markdown**, and **JSON** exports for the complete project.

## Your data folder

```text
~/Documents/VideoTranscriber/
├── projects/      Project folders, transcripts, and metadata
├── imports/       Imported audio and video originals
├── models/        Optional additional local models
├── jobs/          Local job information
└── tmp/           Temporary processing files
```

Back up this folder with Time Machine or copy it to a secure drive. Deleting a transcript removes the project record; it does not automatically delete the imported original file.

## Optional Google Drive sync

Local storage remains the default. With Google Drive for desktop installed and signed in, use **Sync to Drive** in a project to mirror that project, or **Sync all projects** in the sidebar to backfill every existing project and automatically sync future projects too.

The app detects the local **My Drive** folder and copies enabled project JSON (including transcripts and captions) to:

```text
My Drive/VideoTranscriber/projects/<project name>/project.json
```

This is a one-way local-to-Drive backup mirror. It does not upload original imported media, read Drive files back into the app, merge cloud edits, or require a Google password/OAuth setup inside VideoTranscriber. Turning off a project stops future copies; its existing Drive copy is intentionally left in place.

## Accuracy, privacy, and limits

The bundled Whisper model is **Balanced**. The Quality menu identifies Fast and Best Accuracy options, but their corresponding local models must be added to `models/` before they can be used.

Speaker diarization and AI summaries are not enabled in this version because they require additional on-device models. VideoTranscriber does not send transcript content to a cloud AI service.

## First-run note for a shared DMG

This testing build is not notarized with an Apple Developer distribution certificate. If macOS blocks the first launch, Control-click the app and choose **Open**, or approve it in **System Settings → Privacy & Security**.
