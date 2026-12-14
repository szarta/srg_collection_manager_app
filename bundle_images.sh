#!/bin/bash
# Bundle mobile-optimized card images with the app.
#
# Images come from get-diced's cards/images/mobile; the manifest is the one
# get-diced's build publishes (site/out/api/images/manifest.json), so run
# `invoke build` in get-diced first.

GET_DICED_DIR="${GET_DICED_DIR:-$HOME/data/srg_card_search_website}"
IMAGE_SOURCE_DIR="${IMAGE_SOURCE_DIR:-$GET_DICED_DIR/cards/images}"
MANIFEST="${MANIFEST:-$GET_DICED_DIR/site/out/api/images/manifest.json}"
ASSETS_DIR="app/src/main/assets"

echo "Bundling card images from: $IMAGE_SOURCE_DIR"
echo "Target directory: $ASSETS_DIR"

if [ ! -f "$MANIFEST" ]; then
    echo "ERROR: image manifest not found at $MANIFEST (run 'invoke build' in get-diced)"
    exit 1
fi

# Remove old thumbnails/fullsize if they exist
rm -rf "$ASSETS_DIR/thumbnails" "$ASSETS_DIR/fullsize"

# Create assets directory for mobile images
mkdir -p "$ASSETS_DIR/mobile"

# Copy mobile-optimized images (preserving directory structure)
if [ -d "$IMAGE_SOURCE_DIR/mobile" ]; then
    echo "Copying mobile-optimized images..."
    rsync -av --progress "$IMAGE_SOURCE_DIR/mobile/" "$ASSETS_DIR/mobile/"

    # Count files
    MOBILE_COUNT=$(find "$ASSETS_DIR/mobile" -name "*.webp" | wc -l)
    echo "✓ Copied $MOBILE_COUNT mobile images"

    # Show size
    SIZE=$(du -sh "$ASSETS_DIR/mobile" | cut -f1)
    echo "✓ Mobile images size: $SIZE"
else
    echo "ERROR: Mobile directory not found at $IMAGE_SOURCE_DIR/mobile"
    exit 1
fi

# Copy manifest
echo "Copying image manifest..."
cp "$MANIFEST" "$ASSETS_DIR/images_manifest.json"
echo "✓ Copied images_manifest.json"

echo ""
echo "Image bundling complete!"
