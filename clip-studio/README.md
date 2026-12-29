# osave Clip Studio

Local MVP for finding and exporting short clips from long videos. The Python server runs on your computer. It cannot run on GitHub Pages.

## Windows setup

1. Install Python 3.11 with the py launcher and FFmpeg with libx264 and subtitles support. Confirm `py -3.11 --version` and `ffmpeg -version` work.
2. Open the clip-studio folder and double-click `start-windows.bat`.
3. Open http://127.0.0.1:8765 and keep the terminal open.
4. Select a short video, find highlights, adjust the times and export.

The first run downloads dependencies and a speech model. Processing uses your CPU, disk and electricity. Files are saved in `.osave-data`; stop the server before removing that folder.

## Features and limits

Local transcription with faster-whisper, heuristic highlight ranking, editable intervals and vertical MP4 export with optional captions. Review all suggestions. No paid API, cloud uploads or user accounts. The default model is tiny.

Run `python -m unittest -v` from this folder to test the ranking and caption logic.
