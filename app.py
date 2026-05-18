import os
import glob
import shutil
import tempfile

import streamlit as st
from dotenv import load_dotenv
import openai
import yt_dlp

load_dotenv()

SUMMARIZE_SYSTEM_PROMPT = """\
You are an expert at summarizing YouTube video transcripts.
Produce a clear, structured summary in markdown with these sections:

## Summary
A 3-5 sentence overview of the video.

## Key Points
- Bullet list of the 5-10 most important points.

## Main Takeaways
1-3 sentences on what viewers should remember.

Be concise and factual. Do not invent information not present in the transcript.\
"""

WHISPER_MAX_BYTES = 24 * 1024 * 1024  # 24 MB — safe threshold below the 25 MB API limit

st.set_page_config(
    page_title="YouTube Summarizer",
    page_icon="▶",
    layout="centered",
)

_api_key = os.environ.get("OPENAI_API_KEY")
if not _api_key:
    st.error(
        "OPENAI_API_KEY not set. "
        "Create a `.env` file with `OPENAI_API_KEY=sk-...` and restart the app."
    )
    st.stop()

client = openai.OpenAI(api_key=_api_key)


def download_audio(youtube_url: str) -> str:
    tmp_dir = tempfile.mkdtemp(prefix="yt_summ_")
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(tmp_dir, "%(id)s.%(ext)s"),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "96",
        }],
        "quiet": True,
        "no_warnings": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([youtube_url])
    except yt_dlp.utils.DownloadError as e:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        msg = str(e)
        if "ffmpeg" in msg.lower():
            raise RuntimeError(
                "ffmpeg is not installed. Run `brew install ffmpeg` and restart the app."
            ) from e
        raise RuntimeError(f"Download failed: {msg}") from e
    except Exception as e:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise RuntimeError(f"Unexpected download error: {e}") from e

    mp3_files = glob.glob(os.path.join(tmp_dir, "*.mp3"))
    if not mp3_files:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise RuntimeError(
            "Download completed but no .mp3 file was produced. Is ffmpeg installed?"
        )
    return mp3_files[0]


def transcribe_audio(audio_path: str) -> str:
    file_size = os.path.getsize(audio_path)
    if file_size > WHISPER_MAX_BYTES:
        size_mb = file_size / (1024 * 1024)
        raise ValueError(
            f"Audio file is {size_mb:.1f} MB, which exceeds the OpenAI Whisper 25 MB limit. "
            "Try a shorter video (under ~40 minutes at standard quality)."
        )
    try:
        with open(audio_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                response_format="text",
            )
        return transcript
    except openai.APIStatusError as e:
        raise RuntimeError(f"OpenAI Whisper API error ({e.status_code}): {e.message}") from e
    except openai.APIConnectionError as e:
        raise RuntimeError(f"Network error connecting to OpenAI: {e}") from e


def summarize_transcript(transcript: str) -> str:
    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": SUMMARIZE_SYSTEM_PROMPT},
                {"role": "user", "content": f"Transcript:\n\n{transcript}"},
            ],
            temperature=0.3,
            max_tokens=1000,
        )
        return response.choices[0].message.content
    except openai.APIStatusError as e:
        raise RuntimeError(f"OpenAI GPT API error ({e.status_code}): {e.message}") from e
    except openai.APIConnectionError as e:
        raise RuntimeError(f"Network error connecting to OpenAI: {e}") from e


def cleanup_temp_dir(tmp_dir: str) -> None:
    shutil.rmtree(tmp_dir, ignore_errors=True)


def main():
    st.title("YouTube Video Summarizer")
    st.caption(
        "Paste a YouTube URL below. The app downloads the audio, transcribes it with "
        "OpenAI Whisper, then summarizes it with GPT-4o."
    )

    for key in ("transcript", "summary", "last_url"):
        if key not in st.session_state:
            st.session_state[key] = None

    url_input = st.text_input(
        label="YouTube URL",
        placeholder="https://www.youtube.com/watch?v=...",
        help="Supports youtube.com and youtu.be URLs",
    )
    submit = st.button(
        "Summarize",
        type="primary",
        disabled=not bool(url_input.strip()),
    )

    if submit and url_input.strip():
        st.session_state.transcript = None
        st.session_state.summary = None
        tmp_dir = None
        try:
            with st.status("Processing video...", expanded=True) as status:
                st.write("Step 1/3 — Downloading audio from YouTube...")
                audio_path = download_audio(url_input.strip())
                tmp_dir = os.path.dirname(audio_path)
                file_mb = os.path.getsize(audio_path) / (1024 * 1024)
                st.write(f"Audio downloaded ({file_mb:.1f} MB).")

                st.write("Step 2/3 — Transcribing with OpenAI Whisper (whisper-1)...")
                transcript = transcribe_audio(audio_path)
                st.session_state.transcript = transcript
                word_count = len(transcript.split())
                st.write(f"Transcription complete ({word_count:,} words).")

                st.write("Step 3/3 — Summarizing with GPT-4o...")
                summary = summarize_transcript(transcript)
                st.session_state.summary = summary
                st.session_state.last_url = url_input.strip()

                status.update(label="Complete!", state="complete", expanded=False)

        except ValueError as e:
            st.error(str(e))
        except RuntimeError as e:
            st.error(str(e))
        except openai.AuthenticationError:
            st.error(
                "Invalid OpenAI API key. "
                "Check your `.env` file and ensure the key starts with `sk-`."
            )
        except openai.RateLimitError:
            st.error(
                "OpenAI rate limit or quota exceeded. "
                "Wait a moment, or check your billing at platform.openai.com."
            )
        except Exception as e:
            st.error(f"Unexpected error: {e}")
        finally:
            if tmp_dir:
                cleanup_temp_dir(tmp_dir)

    if st.session_state.summary:
        st.divider()
        st.subheader("Summary")
        st.markdown(st.session_state.summary)

    if st.session_state.transcript:
        with st.expander("Full Transcript", expanded=False):
            st.text_area(
                label="transcript",
                value=st.session_state.transcript,
                height=300,
                disabled=True,
                label_visibility="collapsed",
            )
            st.download_button(
                label="Download transcript as .txt",
                data=st.session_state.transcript,
                file_name="transcript.txt",
                mime="text/plain",
            )


if __name__ == "__main__":
    main()
