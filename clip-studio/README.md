# osave Clip Studio — local MVP

Select a video, transcribe speech locally, rank candidate highlights and export 720 × 1280 MP4 clips with optional burned-in captions. You can also join separated moments into one video. The scoring is a simple heuristic. Review all suggestions before publishing.

## What you need

- Windows with Python 3.11 and the Python launcher (`py`).
- FFmpeg with the libx264 encoder and subtitles/libass filter, available as `ffmpeg` on your command line. See https://ffmpeg.org/download.html.
- Internet for the first dependency and speech-model downloads, free disk space for videos and exports, and enough RAM for the model.

## Start on Windows

1. Download the repository and extract it. Open the `clip-studio` folder.
2. Install Python and FFmpeg if needed. In a new terminal, confirm `py -3.11 --version` and `ffmpeg -version` work.
3. Double-click `start-windows.bat`. The first run creates a virtual environment and installs dependencies.
4. Open http://127.0.0.1:8765 in your browser. Keep the terminal open while using the studio.
5. Select a short test video. Choose a target length in seconds or minutes, 2–6 moments, and the 9:16 phone resolution. Click **Find highlights**.
6. Under **Join different moments**, review the proposed moments, edit their times or order, and click **Export joined video**. If no moments are suggested, select a range above and click **Add selection to joined video**. Repeat for at least two ranges.
7. To change the target or count after analysis, change the settings in section 1 and click **Apply length and moment settings**. This replaces the current list without transcribing again.
8. Layout, resolution and caption settings apply to both single clips and joined videos. Choose 720 × 1280 or 1080 × 1920. The target is approximate and fewer moments may be available.

Manual setup from this folder on Windows

    py -3.11 -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe server.py

On macOS or Linux, create a virtual environment with Python 3.11, install the requirements and run `python server.py` from the activated environment. FFmpeg is also required.

## How it works

The browser copies the chosen file to the local server. FFmpeg extracts mono audio. faster-whisper downloads the multilingual tiny model on first use and transcribes it on the CPU. Python ranks speech segments using text and timing signals. Joined suggestions use shared words to find separated speech moments, then put them in source order. If no related speech moments are found, FFmpeg looks for visual scene changes and proposes intervals around them. Scene changes do not establish whether a moment is interesting. This can miss good moments or pair unrelated ones. You can edit, reorder or remove moments before exporting. FFmpeg renders each moment and joins the results. Fit mode preserves the full frame with padding. Crop mode takes a centered vertical crop and may cut off speakers.

The server listens on this computer only. GitHub Pages cannot run this Python app. This MVP has no cloud upload service, accounts, billing or automatic speaker tracking. It is intended for local testing with videos you have permission to use. Model downloads, power, storage and internet data still have costs.

Use short videos first. On older computers, transcription and rendering may take longer than the video itself. The default model is `tiny`. Set the `OSAVE_MODEL` environment variable to another supported faster-whisper model name before starting if your machine can handle it.

## Files and cleanup

Videos, extracted audio, analyses and exports are saved under `.osave-data` in this folder. Stop the server before removing that folder to reclaim space. Job listings are kept in memory for the current server session. Download exports before stopping the server.

If captions fail, confirm your FFmpeg build includes the subtitles filter or export with captions unchecked. If no highlights are found, adjust the interval manually. Transcription can be inaccurate, especially with noisy audio or mixed languages.

## Tests

From this folder, run `python -m unittest -v`. These tests cover ranking, timing and caption generation without downloading a model. A full end-to-end test requires FFmpeg, the speech model and a sample video.
