import streamlit as st
import requests
import random
import os
import glob
import logging
from moviepy.editor import *
import google.generativeai as genai

# ------------------ Setup ------------------
st.set_page_config(page_title="AI Viral Shorts Generator", layout="centered")
st.title("🎬 AI Viral Shorts Generator")
st.markdown("Generate 16‑55 second YouTube Shorts – hook clips + reaction + AI caption + music.")

# API keys from Streamlit secrets
PEXELS_KEY = st.secrets.get("PEXELS_API_KEY")
PIXABAY_KEY = st.secrets.get("PIXABAY_API_KEY")
GEMINI_KEY = st.secrets.get("GEMINI_API_KEY")

# Target duration (seconds) – slider in UI
if "target_duration" not in st.session_state:
    st.session_state.target_duration = 25

# ------------------ Helper Functions ------------------
def download_video(url, filename):
    try:
        r = requests.get(url, timeout=30)
        with open(filename, 'wb') as f:
            f.write(r.content)
        return True
    except Exception as e:
        st.error(f"Download failed: {e}")
        return False

def search_pexels(query):
    url = f"https://api.pexels.com/videos/search?query={query}&per_page=20"
    headers = {"Authorization": PEXELS_KEY}
    resp = requests.get(url, headers=headers).json()
    videos = resp.get('videos', [])
    if videos:
        video_url = random.choice(videos)['video_files'][0]['link']
        return video_url
    return None

def search_pixabay(query):
    url = f"https://pixabay.com/api/videos/?key={PIXABAY_KEY}&q={query}&per_page=20"
    resp = requests.get(url).json()
    hits = resp.get('hits', [])
    if hits:
        return random.choice(hits)['videos']['medium']['url']
    return None

def get_hook_clip(index):
    """Download one hook clip (funny fail, animal, magic, etc.)"""
    for source in [search_pexels, search_pixabay]:
        url = source("funny animal fail")
        if url and download_video(url, f"hook_{index}.mp4"):
            return f"hook_{index}.mp4"
    return None

def get_reaction():
    url = search_pexels("cat laughing")
    if url and download_video(url, "reaction.mp4"):
        return "reaction.mp4"
    url = search_pixabay("dog shocked")
    if url and download_video(url, "reaction.mp4"):
        return "reaction.mp4"
    return None

def get_caption():
    try:
        genai.configure(api_key=GEMINI_KEY)
        model = genai.GenerativeModel("gemini-1.5-flash")
        prompt = "Write a very short, funny caption (max 12 words) for a YouTube Short where an animal reacts unexpectedly."
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        st.warning(f"Gemini error: {e}. Using fallback caption.")
        return random.choice(["😂 Wait for it...", "POV: You're the main character", "Expectation vs reality"])

def add_music(video_clip, music_folder="music"):
    music_files = glob.glob(f"{music_folder}/*.mp3")
    if music_files:
        audio = AudioFileClip(random.choice(music_files)).subclip(0, video_clip.duration)
        audio = audio.volumex(0.3)  # lower volume so hook audio still audible
        return video_clip.set_audio(audio)
    return video_clip

def make_video(target_seconds):
    # Step 1: Collect enough hook clips to reach target duration
    hook_files = []
    total_duration = 0
    max_attempts = 10
    for i in range(max_attempts):
        clip_path = get_hook_clip(i)
        if not clip_path:
            continue
        clip = VideoFileClip(clip_path)
        clip_duration = min(clip.duration, 10)  # take at most 10s per clip
        hook_files.append((clip_path, clip_duration))
        total_duration += clip_duration
        if total_duration >= target_seconds:
            break

    if not hook_files:
        st.error("Could not download any hook clips.")
        return None

    # Step 2: Load and concatenate hook clips
    clips = []
    for path, duration in hook_files:
        clip = VideoFileClip(path).subclip(0, duration)
        clips.append(clip)

    final_hook = concatenate_videoclips(clips, method="compose")
    # Trim exactly to target seconds
    if final_hook.duration > target_seconds:
        final_hook = final_hook.subclip(0, target_seconds)

    # Step 3: Get reaction overlay
    reaction_path = get_reaction()
    if not reaction_path:
        st.error("Could not download reaction clip.")
        return None

    reaction = VideoFileClip(reaction_path).subclip(0, min(6, VideoFileClip(reaction_path).duration))
    reaction = reaction.resize(0.25).set_position(("right", "bottom"))

    # Optional: tiny zoom effect on reaction
    if random.choice([True, False]):
        reaction = reaction.resize(lambda t: 1 + 0.3 * t / max(0.1, reaction.duration))

    # Step 4: Add AI caption (shows for whole video)
    caption = get_caption()
    txt_clip = TextClip(caption, fontsize=35, color='white', font='Arial', size=final_hook.size)
    txt_clip = txt_clip.set_position(('center', 'top')).set_duration(final_hook.duration)

    # Step 5: Compose final video
    final = CompositeVideoClip([final_hook, reaction, txt_clip])

    # Step 6: Add background music (if available)
    final = add_music(final)

    # Step 7: Write high quality MP4 (1080x1920, 30fps)
    output_path = "final_video.mp4"
    final.write_videofile(
        output_path,
        codec='libx264',
        audio_codec='aac',
        fps=30,
        bitrate="5000k",
        preset="medium",
        logger=None,
        verbose=False
    )
    return output_path

# ------------------ UI ------------------
st.sidebar.header("Settings")
target_sec = st.sidebar.slider("Video length (seconds)", min_value=16, max_value=55, value=25, step=1)
st.session_state.target_duration = target_sec

if st.button("🚀 Generate Viral Short", use_container_width=True):
    with st.spinner(f"Creating {st.session_state.target_duration}‑second Short – this takes 30‑90 seconds..."):
        video_path = make_video(st.session_state.target_duration)
        if video_path and os.path.exists(video_path):
            st.success(f"✅ Video ready ({st.session_state.target_duration}s)! Download below.")
            with open(video_path, "rb") as f:
                st.download_button(
                    "📥 Download MP4 (YouTube Short)",
                    f,
                    file_name=f"viral_short_{st.session_state.target_duration}s.mp4",
                    mime="video/mp4"
                )
        else:
            st.error("Generation failed. Check API keys or network.")
