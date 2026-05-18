# YouTube Video Summarizer

A Streamlit demo app that takes a YouTube URL and returns a structured AI-generated summary. It downloads the video audio, transcribes it with OpenAI Whisper, and summarizes it with GPT-4o.

## How it works

```
YouTube URL
    │
    ▼
yt-dlp          — downloads the best-quality audio stream as a 96 kbps MP3
    │
    ▼
OpenAI Whisper  — transcribes the audio file (whisper-1 model, up to ~40 min / 25 MB)
    │
    ▼
OpenAI GPT-4o   — summarizes the transcript into structured markdown
    │
    ▼
Streamlit UI    — displays Summary, Key Points, Main Takeaways
                  + collapsible full transcript with a .txt download button
```

## Prerequisites

- Python 3.10+
- ffmpeg (required by yt-dlp for audio extraction)
- An [OpenAI API key](https://platform.openai.com/api-keys)

Install ffmpeg on macOS:

```bash
brew install ffmpeg
```

## Setup

```bash
# 1. Clone the repo
git clone <repo-url>
cd yt-summ

# 2. Create and activate a virtual environment (uv recommended)
uv venv .venv
source .venv/bin/activate

# 3. Install dependencies
uv pip install -r requirements.txt

# 4. Configure your API key
cp .env.example .env
# Edit .env and set OPENAI_API_KEY=sk-...
```

## Running

```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

## Usage

1. Paste any `youtube.com` or `youtu.be` URL into the input field
2. Click **Summarize**
3. Watch the three-step progress indicator (download → transcribe → summarize)
4. Read the structured summary; expand the **Full Transcript** section if needed
5. Optionally download the raw transcript as a `.txt` file

## Project structure

```
yt-summ/
├── app.py            # Streamlit app — UI and core pipeline
├── requirements.txt  # Python dependencies
├── .env.example      # Environment variable template
└── .gitignore        # Excludes .env and .venv from version control
```

## Environment variables

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI secret key (`sk-...`) |

## Limitations

- Videos longer than ~40 minutes may exceed the OpenAI Whisper 25 MB file size limit. The app surfaces a clear error in that case.
- Transcription accuracy depends on audio quality and language (Whisper performs best on clear speech in English).
- Private or age-restricted YouTube videos cannot be downloaded.

## Dependencies

| Package | Purpose |
|---|---|
| `streamlit` | Web UI |
| `openai` | Whisper transcription + GPT-4o summarization |
| `yt-dlp` | YouTube audio download |
| `python-dotenv` | `.env` file loading |
