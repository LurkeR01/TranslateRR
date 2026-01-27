import subprocess

def extract_audio(video_path, audio_path):
    subprocess.call([
        "ffmpeg", "-i", video_path,
        "-vn",  # вимкнути відео
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
        "-y",
        audio_path
    ])
