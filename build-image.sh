#!/bin/bash

# Build script for video-downloader Docker image

IMAGE_NAME="${IMAGE_NAME:-video-downloader}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
REGISTRY="${REGISTRY:-}"

# Build the image
echo "Building Docker image: ${IMAGE_NAME}:${IMAGE_TAG}"
docker build -t ${IMAGE_NAME}:${IMAGE_TAG} /opt/jellyfin-vid-download

# If registry is specified, tag and optionally push
if [ -n "$REGISTRY" ]; then
    FULL_IMAGE_NAME="${REGISTRY}/${IMAGE_NAME}:${IMAGE_TAG}"
    echo "Tagging image as: ${FULL_IMAGE_NAME}"
    docker tag ${IMAGE_NAME}:${IMAGE_TAG} ${FULL_IMAGE_NAME}
    
    if [ "$PUSH" = "true" ]; then
        echo "Pushing image to registry..."
        docker push ${FULL_IMAGE_NAME}
        echo "Image pushed successfully!"
    else
        echo "To push the image, run: docker push ${FULL_IMAGE_NAME}"
    fi
fi

echo "Build complete!"
echo "Image: ${IMAGE_NAME}:${IMAGE_TAG}"
if [ -n "$REGISTRY" ]; then
    echo "Registry image: ${FULL_IMAGE_NAME}"
fi
