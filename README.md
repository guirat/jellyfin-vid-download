# Jellyfin Video Downloader

A simple web application to download videos from YouTube or other sources and automatically add them to your Jellyfin library.

## Features

- Download single YouTube videos
- Download YouTube playlists
- Download videos from other sources (via yt-dlp)
- Simple, responsive web interface
- Configurable library path
- Automatic integration with Jellyfin

## Setup

1. Make sure you have Docker and Docker Compose installed

2. Build and start the services:
```bash
docker-compose up -d
```

3. Access the application:
   - Video Downloader: http://localhost:8000
   - Jellyfin: http://localhost:8096

## Configuration

The default library path is `/data/library` which matches the Jellyfin volume mount. You can change this in the web interface's configuration section.

The configuration is persisted in `./app/config/config.json`.

## Usage

1. Open the web interface at http://localhost:8000
2. Paste a YouTube video URL, playlist URL, or any other video URL supported by yt-dlp
3. Click "Download Video"
4. The video will be downloaded to the configured library path
5. Jellyfin will automatically detect the new video (you may need to refresh the library)

## Notes

- Videos are downloaded in the best available quality
- Playlists are fully supported
- The application uses yt-dlp which supports many video sources beyond YouTube
- Make sure the library path volume is properly mounted and writable
