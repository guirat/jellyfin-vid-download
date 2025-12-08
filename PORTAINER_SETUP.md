# Portainer Setup Guide

This guide explains how to run the video-downloader app in Portainer.

## Option 1: Build Image in Portainer (Recommended)

1. **Upload the project files to your server** (or clone the repository)

2. **In Portainer, go to Stacks → Add Stack**

3. **Name your stack** (e.g., `jellyfin-stack`)

4. **Paste the docker-compose.yml content** (the one with `build: .`)

5. **Make sure the volumes are correct:**
   - `/data/library:/data/library` - Shared with Jellyfin
   - `./app/config:/app/config` - Configuration (adjust path if needed)

6. **Deploy the stack**

Portainer will automatically build the image from the Dockerfile.

## Option 2: Use Pre-built Image

### Step 1: Build the Image

On your local machine or build server:

```bash
# Make the build script executable
chmod +x build-image.sh

# Build the image
./build-image.sh

# Or build with custom name
IMAGE_NAME=my-video-downloader ./build-image.sh

# To push to Docker Hub (optional)
REGISTRY=your-dockerhub-username PUSH=true ./build-image.sh
```

### Step 2: Push to Registry (Optional)

If you want to use a registry:

```bash
# Tag for Docker Hub
docker tag video-downloader:latest your-dockerhub-username/video-downloader:latest

# Push to Docker Hub
docker push your-dockerhub-username/video-downloader:latest
```

### Step 3: Deploy in Portainer

1. **In Portainer, go to Stacks → Add Stack**

2. **Use the docker-compose.image.yml** content, or modify it to use your image:

```yaml
version: "3.8"

services:
  video-downloader:
    image: your-dockerhub-username/video-downloader:latest
    # OR if you built locally and have access to the image:
    # image: video-downloader:latest
    container_name: video-downloader
    environment:
      - TZ=Europe/Paris
    volumes:
      - /data/library:/data/library
      - /path/to/config:/app/config
    ports:
      - 8000:8000
    restart: unless-stopped
```

3. **Deploy the stack**

## Option 3: Deploy as Standalone Container in Portainer

1. **In Portainer, go to Containers → Add Container**

2. **Configure:**
   - **Name**: `video-downloader`
   - **Image**: `video-downloader:latest` (or your registry image)
   - **Port mapping**: `8000:8000`
   - **Volumes**:
     - `/data/library` → `/data/library` (bind mount)
     - `/path/to/config` → `/app/config` (bind mount, optional)
   - **Restart policy**: `Unless stopped`
   - **Environment variables**: `TZ=Europe/Paris`

3. **Deploy the container**

## Access the Application

Once deployed, access the web interface at:
- `http://your-server-ip:8000`

## Notes

- Make sure the `/data/library` path exists and is writable
- The default library path is `/data/library` which should match your Jellyfin setup
- Configuration is saved in `/app/config/config.json` inside the container
- If you mount a config directory, it will persist across container restarts
