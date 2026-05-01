import streamlit as st
import requests
import random
import os
import logging
from moviepy.editor import *
import google.generativeai as genai

# ------------------ Setup ------------------
st.set_page_config(page_title="AI Viral Shorts Generator", layout="centered")
st.title("🎬 AI Viral Shorts Generator")
st.markdown("Generate a funny YouTube Short using AI – no editing required.")

# API keys from Streamlit secrets
PEXELS_KEY = st.secrets.get("PEXELS_API_KEY")
PIXABAY_KEY = st.secrets.get("PIXABAY_API_KEY")
GEMINI_KEY = st.secrets.get("GEMINI_API_KEY")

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
    url = f"https://api.pexels.com/videos/search?query={query}&per_page=15"
    headers = {"Authorization": PEXELS_KEY}
    resp = requests.get(url, headers=headers).json()
    videos = resp.get('videos', [])
    if videos:
        video_url = random.choice(videos)['video_files'][0]['link']
        return video_url
    return None

def search_pixabay(query):
    url = f"https://pixabay.com/api/videos/?key={PIXABAY_KEY}&q={query}&per_page=15"
    resp = requests.get(url).json()
    hits = resp.get('hits', [])
    if hits:
        return random.choice(hits)['videos']['medium']['url']
    return None

def get_hook():
    # Try Pexels first
    url = search_pexels("funny animal fail")
    if url and download_video(url, "hook.mp4"):
        return "hook.mp4"
    # Then Pixabay
    url = search_pixabay("cat fail")
    if url and download_video(url, "hook.mp4"):
        return "hook.mp4"
    # Fallback – you can add a default clip in your repo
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

def make_video():
    with st.spinner("Downloading hook video..."):
        hook_file = get_hook()
    if not hook_file:
        st.error("Could not download hook video. Check API keys.")
        return None

    with st.spinner("Downloading reaction clip..."):
        reaction_file = get_reaction()
    if not reaction_file:
        st.error("Could not download reaction clip.")
        return None

    with st.spinner("Generating AI caption..."):
        caption = get_caption()

    with st.spinner("Mixing video, adding caption, and effects..."):
        try:
            hook = VideoFileClip(hook_file).subclip(0, min(5, VideoFileClip(hook_file).duration))
            reaction = VideoFileClip(reaction_file).subclip(0, min(3, VideoFileClip(reaction_file).duration))
            reaction = reaction.resize(0.25).set_position(("right", "bottom"))

            # Simple random effect: zoom on reaction
            if random.choice([True, False]):
                reaction = reaction.resize(lambda t: 1 + 0.5 * t / reaction.duration)

            txt_clip = TextClip(caption, fontsize=30, color='white', font='Arial', size=hook.size)
            txt_clip = txt_clip.set_position(('center', 'top')).set_duration(hook.duration)

            final = CompositeVideoClip([hook, reaction, txt_clip])
            output_path = "final_video.mp4"
            final.write_videofile(output_path, codec='libx264', audio_codec='aac', logger=None, verbose=False)
            return output_path
        except Exception as e:
            st.error(f"Video mixing failed: {e}")
            return None

# ------------------ UI Button ------------------
if st.button("🚀 Generate Viral Short", use_container_width=True):
    video_path = make_video()
    if video_path and os.path.exists(video_path):
        st.success("Video ready! Download below.")
        with open(video_path, "rb") as f:
            st.download_button("📥 Download MP4 (YouTube Short)", f, file_name="viral_short.mp4", mime="video/mp4")
    else:
        st.error("Generation failed. Check the logs or try again.")
