"""
Jewelry catalog manager.
Handles loading, storing, and serving jewelry items from the catalog.
"""

import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

import cv2
import numpy as np
from loguru import logger

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import CATALOG_DIR, JEWELRY_CATEGORIES
from models import JewelryCatalog, JewelryCategory, JewelryItem
from utils.image_utils import ensure_bgra, remove_background_simple


class CatalogManager:
    """Manages the jewelry catalog - loading, querying, and serving items."""

    def __init__(self, catalog_dir: Optional[Path] = None):
        self.catalog_dir = catalog_dir or CATALOG_DIR
        self.catalog = JewelryCatalog()
        self._jewelry_images: Dict[str, np.ndarray] = {}  # Cache loaded images
        self._load_catalog()
        logger.info(
            f"CatalogManager loaded: "
            + ", ".join(f"{cat}={len(items)}" for cat, items in self.catalog.items.items())
        )

    def _load_catalog(self):
        """Load all jewelry items from the catalog directory."""
        for category_name in JEWELRY_CATEGORIES:
            category_dir = self.catalog_dir / category_name
            if not category_dir.exists():
                logger.warning(f"Catalog directory not found: {category_dir}")
                continue

            # Look for metadata JSON file
            metadata_file = category_dir / "catalog.json"
            metadata = {}
            if metadata_file.exists():
                with open(metadata_file, "r") as f:
                    metadata = json.load(f)

            # Scan for image files
            image_extensions = {".png", ".jpg", ".jpeg", ".jfif", ".webp", ".gif"}
            
            # Collect all image files, grouped by stem (item_id)
            # Prefer PNG over other formats when both exist
            stem_files: Dict[str, Path] = {}
            for img_path in sorted(category_dir.iterdir()):
                if img_path.suffix.lower() not in image_extensions:
                    continue
                if img_path.name == "catalog.json":
                    continue
                
                stem = img_path.stem
                existing = stem_files.get(stem)
                if existing is None:
                    stem_files[stem] = img_path
                else:
                    # Prefer PNG over other formats
                    if img_path.suffix.lower() == ".png" and existing.suffix.lower() != ".png":
                        stem_files[stem] = img_path
                    # Keep the first one otherwise
                    pass
            
            for item_id, img_path in stem_files.items():
                item_meta = metadata.get(item_id, {})

                item = JewelryItem(
                    id=item_id,
                    name=item_meta.get("name", img_path.stem.replace("-", " ").replace("_", " ").title()),
                    category=JewelryCategory(category_name),
                    description=item_meta.get("description", ""),
                    image_path=str(img_path),
                    thumbnail_path=str(img_path),  # Use same for thumbnail
                    price=item_meta.get("price"),
                    metadata=item_meta,
                    width_mm=item_meta.get("width_mm", 10.0),
                    height_mm=item_meta.get("height_mm", 10.0),
                    band_width_mm=item_meta.get("band_width_mm", 2.0),
                    scale_override=item_meta.get("scale_override"),
                    rotation_offset=item_meta.get("rotation_offset", 0.0),
                )

                self.catalog.items[category_name].append(item)

        # If catalog is empty, create sample items
        if all(len(items) == 0 for items in self.catalog.items.values()):
            self._create_sample_items()

    def _create_sample_items(self):
        """Create sample jewelry items for demonstration."""
        sample_items = {
            "rings": [
                {"id": "gold-band", "name": "Classic Gold Band", "description": "Elegant 18K gold band ring"},
                {"id": "diamond-solitaire", "name": "Diamond Solitaire", "description": "Platinum diamond solitaire ring"},
                {"id": "ruby-cluster", "name": "Ruby Cluster Ring", "description": "Gold ring with ruby cluster"},
            ],
            "bracelets": [
                {"id": "tennis-bracelet", "name": "Diamond Tennis Bracelet", "description": "Classic diamond tennis bracelet"},
                {"id": "gold-bangle", "name": "Gold Bangle", "description": "22K gold bangle bracelet"},
                {"id": "pearl-bracelet", "name": "Pearl Bracelet", "description": "Freshwater pearl bracelet"},
            ],
            "necklaces": [
                {"id": "pendant-necklace", "name": "Diamond Pendant", "description": "Gold chain with diamond pendant"},
                {"id": "pearl-necklace", "name": "Pearl Strand", "description": "Classic pearl necklace"},
                {"id": "choker", "name": "Gold Choker", "description": "18K gold choker necklace"},
            ],
            "earrings": [
                {"id": "diamond-studs", "name": "Diamond Stud Earrings", "description": "Classic diamond stud earrings"},
                {"id": "pearl-drops", "name": "Pearl Drop Earrings", "description": "Elegant pearl drop earrings"},
                {"id": "gold-hoops", "name": "Gold Hoop Earrings", "description": "18K gold hoop earrings"},
            ],
        }

        for category, items in sample_items.items():
            for item_data in items:
                # Create a placeholder image for each item
                img_path = self._create_placeholder_jewelry(
                    category, item_data["id"], item_data["name"]
                )

                item = JewelryItem(
                    id=item_data["id"],
                    name=item_data["name"],
                    category=JewelryCategory(category),
                    description=item_data["description"],
                    image_path=str(img_path),
                    thumbnail_path=str(img_path),
                    price=999.99,
                )
                self.catalog.items[category].append(item)

    def _create_placeholder_jewelry(
        self, category: str, item_id: str, name: str
    ) -> Path:
        """Create a placeholder jewelry image for demo purposes."""
        category_dir = self.catalog_dir / category
        category_dir.mkdir(parents=True, exist_ok=True)
        img_path = category_dir / f"{item_id}.png"

        if img_path.exists():
            return img_path

        # Create different shapes based on category
        size = 300
        img = np.zeros((size, size, 4), dtype=np.uint8)
        center = size // 2

        if category == "rings":
            # Draw a ring shape
            cv2.circle(img, (center, center), 80, (0, 215, 255, 255), 12)
            cv2.circle(img, (center, center), 80, (50, 200, 230, 200), 6)
            # Add a gemstone
            cv2.circle(img, (center, center - 80), 15, (0, 0, 255, 255), -1)

        elif category == "bracelets":
            # Draw a bracelet/bangle shape
            cv2.ellipse(
                img, (center, center), (100, 50), 0, 0, 360,
                (0, 215, 255, 255), 8
            )
            # Add some sparkle dots
            for angle in range(0, 360, 30):
                x = int(center + 100 * np.cos(np.radians(angle)))
                y = int(center + 50 * np.sin(np.radians(angle)))
                cv2.circle(img, (x, y), 3, (255, 255, 255, 200), -1)

        elif category == "necklaces":
            # Draw a necklace shape (chain with pendant)
            pts = []
            for i in range(20):
                t = i / 19.0
                x = int(50 + t * (size - 100))
                y = int(30 + 80 * np.sin(t * np.pi))
                pts.append((x, y))
            for i in range(len(pts) - 1):
                cv2.line(img, pts[i], pts[i + 1], (0, 215, 255, 255), 3)
            # Pendant
            cv2.circle(img, (center, int(30 + 80)), 20, (0, 0, 255, 255), -1)
            cv2.circle(img, (center, int(30 + 80)), 20, (0, 100, 255, 200), 3)

        elif category == "earrings":
            # Draw an earring shape
            cv2.circle(img, (center - 30, 60), 8, (0, 215, 255, 255), -1)
            cv2.line(img, (center - 30, 68), (center - 30, 120), (0, 215, 255, 255), 2)
            cv2.circle(img, (center - 30, 135), 18, (0, 0, 255, 255), -1)
            cv2.circle(img, (center - 30, 135), 18, (0, 100, 255, 200), 2)

            # Second earring
            cv2.circle(img, (center + 30, 60), 8, (0, 215, 255, 255), -1)
            cv2.line(img, (center + 30, 68), (center + 30, 120), (0, 215, 255, 255), 2)
            cv2.circle(img, (center + 30, 135), 18, (0, 0, 255, 255), -1)
            cv2.circle(img, (center + 30, 135), 18, (0, 100, 255, 200), 2)

        cv2.imwrite(str(img_path), img)
        logger.debug(f"Created placeholder jewelry: {img_path}")
        return img_path

    def get_item(self, category: str, item_id: str) -> Optional[JewelryItem]:
        """Get a specific jewelry item."""
        return self.catalog.get_item(category, item_id)

    def get_category_items(self, category: str) -> List[JewelryItem]:
        """Get all items in a category."""
        return self.catalog.get_category(category)

    def get_all_categories(self) -> Dict[str, List[JewelryItem]]:
        """Get all items organized by category."""
        return self.catalog.items

    def load_jewelry_image(self, item: JewelryItem) -> np.ndarray:
        """
        Load and prepare a jewelry item image.
        Returns BGRA image with transparency.
        """
        cache_key = f"{item.category.value}/{item.id}"

        if cache_key in self._jewelry_images:
            return self._jewelry_images[cache_key].copy()

        img = cv2.imread(item.image_path, cv2.IMREAD_UNCHANGED)
        if img is None:
            raise ValueError(f"Could not load jewelry image: {item.image_path}")

        img = ensure_bgra(img)

        # If the image doesn't have a proper alpha channel, try to create one
        needs_bg_removal = False
        if img.shape[2] == 3:
            needs_bg_removal = True
        elif img.shape[2] == 4:
            alpha = img[:, :, 3]
            transparent_ratio = np.sum(alpha < 128) / alpha.size
            if transparent_ratio < 0.01:
                # Alpha channel exists but is fully opaque (no meaningful transparency)
                needs_bg_removal = True
                img = img[:, :, :3]  # Drop the useless alpha
        
        if needs_bg_removal:
            img = remove_background_simple(img)

        # Cache the image
        self._jewelry_images[cache_key] = img.copy()

        return img

    def get_catalog_as_dict(self) -> Dict[str, List[Dict]]:
        """Get catalog as a dictionary for API responses."""
        result = {}
        for category, items in self.catalog.items.items():
            result[category] = [
                {
                    "id": item.id,
                    "name": item.name,
                    "description": item.description,
                    "category": item.category.value,
                    "price": item.price,
                    "image_url": f"/api/catalog/{category}/{item.id}/image",
                    "thumbnail_url": f"/api/catalog/{category}/{item.id}/thumbnail",
                    "width_mm": item.width_mm,
                    "height_mm": item.height_mm,
                    "band_width_mm": item.band_width_mm,
                }
                for item in items
            ]
        return result

    def clear_cache(self):
        """Clear the jewelry image cache."""
        self._jewelry_images.clear()
