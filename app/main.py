from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import yt_dlp
import os
import json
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
