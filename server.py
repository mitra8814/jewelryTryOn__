"""
FastAPI server for the Jewelry Virtual Try-On Platform.
Provides REST API endpoints and serves the web frontend.
"""

import sys
import uuid
from pathlib import Path
from typing import Optional

import cv2
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import (
    DEBUG,
    HOST,
    MAX_IMAGE_SIZE_MB,
    OUTPUT_DIR,
    PORT,
    STATIC_DIR,
    TEMPLATES_DIR,
    UPLOAD_DIR,
)
from models import (
    CatalogResponse,
    HealthResponse,
    ImageType,
    JewelryCategory,
    TryOnRequest,
    TryOnResult,
    TryOnStatus,
)
from pipeline import TryOnPipeline
from utils.image_utils import save_image

# ── FastAPI App Setup ────────────────────────────────────────────────────────

app = FastAPI(
    title="Jewelry Virtual Try-On API",
    description="AI-powered virtual jewelry try-on platform for e-commerce",
    version="1.0.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Global Pipeline Instance ─────────────────────────────────────────────────

pipeline: Optional[TryOnPipeline] = None


@app.on_event("startup")
async def startup():
    """Initialize the pipeline on startup."""
    global pipeline
    pipeline = TryOnPipeline()
    logger.info("✨ Jewelry Virtual Try-On server started")


@app.on_event("shutdown")
async def shutdown():
    """Cleanup on shutdown."""
    global pipeline
    if pipeline:
        pipeline.close()
    logger.info("Server shutdown complete")


# ── Page Routes ──────────────────────────────────────────────────────────────


@app.get("/", response_class=HTMLResponse)
async def index():
    """Serve the main application page."""
    template_path = TEMPLATES_DIR / "index.html"
    if template_path.exists():
        return HTMLResponse(content=template_path.read_text(encoding="utf-8"))
    return HTMLResponse(content="<h1>Jewelry Try-On Platform</h1><p>Template not found</p>")


# ── API Routes ───────────────────────────────────────────────────────────────


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "ok",
        "version": "1.0.0",
        "engine": pipeline.active_engine if pipeline else "none",
        "ai_available": pipeline.ai.available if pipeline else False,
    }


@app.get("/api/catalog", response_model=CatalogResponse)
async def get_catalog():
    """Get the full jewelry catalog."""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    catalog_dict = pipeline.get_catalog().get_catalog_as_dict()
    return CatalogResponse(categories=catalog_dict)


@app.get("/api/catalog/{category}")
async def get_category(category: str):
    """Get items in a specific category."""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    if category not in ["rings", "bracelets", "necklaces", "earrings"]:
        raise HTTPException(status_code=404, detail=f"Category not found: {category}")

    items = pipeline.get_catalog().get_category_items(category)
    return {
        "category": category,
        "items": [
            {
                "id": item.id,
                "name": item.name,
                "description": item.description,
                "price": item.price,
                "image_url": f"/api/catalog/{category}/{item.id}/image",
                "width_mm": item.width_mm,
                "height_mm": item.height_mm,
                "band_width_mm": item.band_width_mm,
            }
            for item in items
        ],
    }


# MIME type mapping for image formats
_MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".jfif": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


@app.get("/api/catalog/{category}/{item_id}/image")
async def get_jewelry_image(category: str, item_id: str):
    """Get the jewelry item image."""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    item = pipeline.get_catalog().get_item(category, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    image_path = Path(item.image_path)
    if not image_path.exists():
        raise HTTPException(status_code=404, detail="Image file not found")

    suffix = image_path.suffix.lower()
    media_type = _MIME_TYPES.get(suffix, "image/png")

    return FileResponse(
        str(image_path),
        media_type=media_type,
        filename=f"{item_id}{suffix}",
    )


@app.get("/api/catalog/{category}/{item_id}/thumbnail")
async def get_jewelry_thumbnail(category: str, item_id: str):
    """Get a thumbnail of the jewelry item."""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    item = pipeline.get_catalog().get_item(category, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    image_path = Path(item.thumbnail_path)
    if not image_path.exists():
        raise HTTPException(status_code=404, detail="Thumbnail not found")

    suffix = image_path.suffix.lower()
    media_type = _MIME_TYPES.get(suffix, "image/png")

    return FileResponse(
        str(image_path),
        media_type=media_type,
        filename=f"{item_id}_thumb{suffix}",
    )


@app.post("/api/tryon", response_model=TryOnResult)
async def virtual_tryon(
    image: UploadFile = File(..., description="User photo (hand, selfie, or upper body)"),
    category: str = Form(..., description="Jewelry category: rings, bracelets, necklaces, earrings"),
    jewelry_id: str = Form(..., description="Jewelry item ID from catalog"),
    finger: str = Form("ring", description="Target finger for rings: thumb, index, middle, ring, pinky"),
    ear: str = Form("both", description="Target ear for earrings: left, right, both"),
    enable_shadow: bool = Form(True, description="Enable realistic shadows"),
    enable_reflection: bool = Form(True, description="Enable reflection effects"),
    width_mm: Optional[float] = Form(None, description="Override jewelry width in mm"),
    height_mm: Optional[float] = Form(None, description="Override jewelry height in mm"),
    band_width_mm: Optional[float] = Form(None, description="Override ring band width in mm"),
):
    """
    Process a virtual try-on request.
    Upload a photo and specify the jewelry item to try on.
    """
    print(f"\n>>> TRY-ON REQUEST RECEIVED: category={category}, jewelry_id={jewelry_id}")
    logger.info(f"Try-on request: category={category}, jewelry_id={jewelry_id}")

    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    # Validate category
    try:
        jewelry_category = JewelryCategory(category)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid category: {category}. Must be one of: rings, bracelets, necklaces, earrings",
        )

    # Validate jewelry item exists
    item = pipeline.get_catalog().get_item(category, jewelry_id)
    if not item:
        raise HTTPException(
            status_code=404,
            detail=f"Jewelry item not found: {category}/{jewelry_id}",
        )

    # Validate image file
    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Uploaded file must be an image")

    # Save uploaded image
    try:
        upload_id = str(uuid.uuid4())[:8]
        ext = Path(image.filename or "photo.jpg").suffix or ".jpg"
        upload_filename = f"upload_{upload_id}{ext}"
        upload_path = UPLOAD_DIR / upload_filename

        contents = await image.read()
        if len(contents) > MAX_IMAGE_SIZE_MB * 1024 * 1024:
            raise HTTPException(
                status_code=400,
                detail=f"Image too large. Maximum size: {MAX_IMAGE_SIZE_MB}MB",
            )

        with open(upload_path, "wb") as f:
            f.write(contents)

        logger.info(f"Image uploaded: {upload_path} ({len(contents)} bytes)")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save image: {str(e)}")

    # Create try-on request
    request = TryOnRequest(
        jewelry_category=jewelry_category,
        jewelry_id=jewelry_id,
        finger=finger,
        ear=ear,
        enable_shadow=enable_shadow,
        enable_reflection=enable_reflection,
        width_mm=width_mm,
        height_mm=height_mm,
        band_width_mm=band_width_mm,
    )

    # Process the try-on
    result = pipeline.process(request, str(upload_path))

    if result.status == TryOnStatus.FAILED:
        # Use 400 for validation errors (body part not detected), 500 for others
        error_msg = result.error or "Try-on processing failed"
        validation_keywords = [
            "No hand", "No wrist", "No neck", "No face",
            "Fingers are not", "No ears", "not clearly visible",
        ]
        is_validation = any(kw in error_msg for kw in validation_keywords)
        status_code = 400 if is_validation else 500
        raise HTTPException(status_code=status_code, detail=error_msg)

    return result


@app.get("/api/tryon/{result_id}/result")
async def get_tryon_result(result_id: str):
    """Get the result image of a try-on request."""
    # Find the output file
    for ext in [".png", ".jpg"]:
        output_path = OUTPUT_DIR / f"tryon_{result_id}{ext}"
        if output_path.exists():
            return FileResponse(
                str(output_path),
                media_type=f"image/{ext[1:]}",
                filename=f"tryon_result_{result_id}{ext}",
            )

    raise HTTPException(status_code=404, detail="Result not found")


@app.get("/api/tryon/{result_id}/image")
async def get_tryon_image(result_id: str):
    """Get the output image directly."""
    for ext in [".png", ".jpg"]:
        output_path = OUTPUT_DIR / f"tryon_{result_id}{ext}"
        if output_path.exists():
            return FileResponse(
                str(output_path),
                media_type=f"image/{ext[1:]}",
            )

    raise HTTPException(status_code=404, detail="Image not found")


# ── Mount Static Files (MUST be after all API routes) ────────────────────────
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# ── Main Entry Point ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "server:app",
        host=HOST,
        port=PORT,
        reload=False,  # Disabled to prevent reload issues during development
        log_level="info",
    )
