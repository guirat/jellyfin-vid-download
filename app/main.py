from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import yt_dlp
import os
import re
import json
import subprocess
import urllib.request
import urllib.error
from pathlib import Path
from typing import Optional
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Jellyfin Video Downloader")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
CONFIG_FILE = "/app/config.json"
DEFAULT_LIBRARY_PATH = "/data/library"

def load_config():
    """Load configuration from file or use defaults"""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                config = json.load(f)
                return config.get('library_path', DEFAULT_LIBRARY_PATH)
        except Exception as e:
            logger.error(f"Error loading config: {e}")
            return DEFAULT_LIBRARY_PATH
    return DEFAULT_LIBRARY_PATH

def save_config(library_path: str):
    """Save configuration to file"""
    config = {'library_path': library_path}
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=2)

DAILYMOTION_URL_RE = re.compile(
    r'(?:dailymotion\.com/video/|dai\.ly/)([a-zA-Z0-9]+)'
)
DAILYMOTION_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


def is_dailymotion_url(url: str) -> bool:
    return bool(DAILYMOTION_URL_RE.search(url))


def _extract_dailymotion_id(url: str) -> str:
    match = DAILYMOTION_URL_RE.search(url)
    if not match:
        raise ValueError(f"Could not extract Dailymotion video ID from: {url}")
    return match.group(1)


def _fetch_dailymotion_metadata(video_id: str) -> dict:
    api_url = f"https://www.dailymotion.com/player/metadata/video/{video_id}"
    req = urllib.request.Request(api_url, headers={"User-Agent": DAILYMOTION_UA})
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode())


def _get_dailymotion_m3u8_url(metadata: dict) -> str:
    for quality in metadata.get("qualities", {}).values():
        for stream in quality:
            if stream.get("type") == "application/x-mpegURL":
                return stream["url"]
    raise ValueError("No HLS stream found in Dailymotion metadata.")


def _sanitize_filename(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', '_', name).strip()


def download_dailymotion(url: str, library_path: str) -> str:
    """Download a Dailymotion video via HLS+ffmpeg. Returns the title."""
    video_id = _extract_dailymotion_id(url)
    logger.info(f"Dailymotion video ID: {video_id}")

    try:
        metadata = _fetch_dailymotion_metadata(video_id)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Failed to fetch Dailymotion metadata: HTTP {e.code}")

    title = metadata.get("title", video_id)
    m3u8_url = _get_dailymotion_m3u8_url(metadata)

    output_path = os.path.join(library_path, _sanitize_filename(title) + ".mp4")
    logger.info(f"Downloading Dailymotion video '{title}' to {output_path}")

    cmd = [
        "ffmpeg",
        "-i", m3u8_url,
        "-c", "copy",
        "-bsf:a", "aac_adtstoasc",
        "-y",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr.strip()[-500:]}")

    return title


class DownloadRequest(BaseModel):
    url: str
    library_path: Optional[str] = None

class ConfigRequest(BaseModel):
    library_path: str

@app.get("/")
async def read_root():
    """Serve the frontend"""
    return FileResponse('/app/static/index.html')

@app.get("/api/config")
async def get_config():
    """Get current configuration"""
    library_path = load_config()
    return {"library_path": library_path}

@app.post("/api/config")
async def update_config(config: ConfigRequest):
    """Update configuration"""
    try:
        save_config(config.library_path)
        return {"message": "Configuration updated successfully", "library_path": config.library_path}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/download")
async def download_video(request: DownloadRequest):
    """Download video from URL"""
    library_path = request.library_path or load_config()

    # Ensure library path exists
    Path(library_path).mkdir(parents=True, exist_ok=True)

    # Dailymotion: yt-dlp can't reliably resolve their HLS streams, so use the
    # dedicated metadata-API + ffmpeg path instead.
    if is_dailymotion_url(request.url):
        try:
            title = download_dailymotion(request.url, library_path)
            return {
                "status": "success",
                "message": f"Video '{title}' downloaded successfully",
                "title": title,
            }
        except (ValueError, RuntimeError) as e:
            logger.error(f"Dailymotion download error: {e}")
            raise HTTPException(status_code=400, detail=f"Download failed: {e}")
        except Exception as e:
            logger.error(f"Unexpected Dailymotion error: {e}")
            raise HTTPException(status_code=500, detail=f"An error occurred: {e}")

    # Configure yt-dlp options
    ydl_opts = {
        'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
        'outtmpl': os.path.join(library_path, '%(title)s.%(ext)s'),
        'merge_output_format': 'mp4',
        'noplaylist': False,  # Download playlists
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # Extract info first to get video/playlist info
            info = ydl.extract_info(request.url, download=False)
            
            if 'entries' in info:
                # It's a playlist
                playlist_title = info.get('title', 'Playlist')
                logger.info(f"Downloading playlist: {playlist_title} with {len(info['entries'])} videos")
                
                # Download the playlist
                ydl.download([request.url])
                
                return {
                    "status": "success",
                    "message": f"Playlist '{playlist_title}' downloaded successfully",
                    "videos_count": len(info['entries'])
                }
            else:
                # It's a single video
                video_title = info.get('title', 'Video')
                logger.info(f"Downloading video: {video_title}")
                
                # Download the video
                ydl.download([request.url])
                
                return {
                    "status": "success",
                    "message": f"Video '{video_title}' downloaded successfully",
                    "title": video_title
                }
                
    except yt_dlp.utils.DownloadError as e:
        logger.error(f"Download error: {e}")
        raise HTTPException(status_code=400, detail=f"Download failed: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        raise HTTPException(status_code=500, detail=f"An error occurred: {str(e)}")

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}

# Mount static files
app.mount("/static", StaticFiles(directory="/app/static"), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
