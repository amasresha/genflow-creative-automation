"""File and directory management utilities"""
import shutil
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any
import logging


class FileManager:
    """Utility class for file and directory operations"""

    @staticmethod
    def create_output_path(campaign_id: str, product_name: str, aspect_ratio: str,
                          output_dir: Path = Path("./outputs")) -> Path:
        """Create organized output directory structure"""
        # Sanitize names for filesystem compatibility
        product_clean = FileManager._sanitize_filename(product_name)
        aspect_clean = aspect_ratio.replace(":", "x")

        # Create nested directory structure
        path = output_dir / campaign_id / product_clean / aspect_clean
        path.mkdir(parents=True, exist_ok=True)

        return path

    @staticmethod
    def generate_filename(product_name: str, aspect_ratio: str,
                         file_type: str = "png") -> str:
        """Generate unique filename with timestamp"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        aspect_clean = aspect_ratio.replace(":", "x")
        product_clean = FileManager._sanitize_filename(product_name)[:20]

        return f"{product_clean}_{aspect_clean}_{timestamp}.{file_type}"

    @staticmethod
    def save_campaign_results(campaign_id: str, results: Dict[str, Any],
                            output_dir: Path):
        """Save campaign results to JSON file"""
        results_file = output_dir / campaign_id / "campaign_results.json"
        results_file.parent.mkdir(parents=True, exist_ok=True)

        try:
            with open(results_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)

            logger = logging.getLogger(__name__)
            logger.info(f"Campaign results saved to {results_file}")

        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to save campaign results: {e}")
            raise

    @staticmethod
    def load_existing_assets(data_dir: Path) -> Dict[str, str]:
        """Load existing assets from data directory"""
        assets_dir = data_dir / "existing_assets"
        assets = {}

        if not assets_dir.exists():
            return assets

        # Support common image formats
        extensions = ['.png', '.jpg', '.jpeg', '.webp']

        for ext in extensions:
            for asset_file in assets_dir.glob(f"*{ext}"):
                # Use filename without extension as key
                asset_name = asset_file.stem.lower()
                assets[asset_name] = str(asset_file)

        logger = logging.getLogger(__name__)
        logger.info(f"Found {len(assets)} existing assets")

        return assets

    @staticmethod
    def create_campaign_summary(campaign_id: str, output_dir: Path) -> str:
        """Create a text summary of campaign generation"""
        campaign_dir = output_dir / campaign_id
        if not campaign_dir.exists():
            return "Campaign directory not found"

        summary_lines = [
            f"GenFlow Campaign Summary: {campaign_id}",
            f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 50,
            ""
        ]

        # Count products and assets
        product_dirs = [d for d in campaign_dir.iterdir() if d.is_dir()]
        total_assets = 0

        for product_dir in product_dirs:
            if product_dir.name == "temp":
                continue

            product_name = product_dir.name.replace("_", " ")
            summary_lines.append(f"Product: {product_name}")

            aspect_dirs = [d for d in product_dir.iterdir() if d.is_dir()]
            for aspect_dir in aspect_dirs:
                assets = list(aspect_dir.glob("*.png"))
                total_assets += len(assets)
                summary_lines.append(f"  - {aspect_dir.name}: {len(assets)} assets")

            summary_lines.append("")

        summary_lines.extend([
            f"Total Assets Generated: {total_assets}",
            f"Products: {len(product_dirs)}",
            f"Aspect Ratios: 3 (1x1, 9x16, 16x9)"
        ])

        summary_text = "\n".join(summary_lines)

        # Save summary file
        summary_file = campaign_dir / "campaign_summary.txt"
        with open(summary_file, 'w', encoding='utf-8') as f:
            f.write(summary_text)

        return summary_text

    @staticmethod
    def _sanitize_filename(filename: str) -> str:
        """Sanitize filename for cross-platform compatibility"""
        # Remove invalid characters
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '_')

        # Replace spaces with underscores
        filename = filename.replace(' ', '_')

        # Limit length
        if len(filename) > 50:
            filename = filename[:50]

        return filename.strip('_.')

    @staticmethod
    def cleanup_temp_files(temp_dir: Path, max_age_hours: int = 24):
        """Clean up temporary files older than specified hours"""
        if not temp_dir.exists():
            return

        cutoff_time = datetime.now().timestamp() - (max_age_hours * 3600)
        removed_count = 0

        for temp_file in temp_dir.glob("*"):
            if temp_file.is_file():
                file_time = temp_file.stat().st_mtime
                if file_time < cutoff_time:
                    temp_file.unlink()
                    removed_count += 1

        if removed_count > 0:
            logger = logging.getLogger(__name__)
            logger.info(f"Cleaned up {removed_count} temporary files")

    @staticmethod
    def validate_output_structure(output_dir: Path, campaign_id: str) -> bool:
        """Validate that output directory has expected structure"""
        campaign_dir = output_dir / campaign_id
        if not campaign_dir.exists():
            return False

        # Check for results file
        results_file = campaign_dir / "campaign_results.json"
        if not results_file.exists():
            return False

        # Check for at least one product directory
        product_dirs = [d for d in campaign_dir.iterdir()
                       if d.is_dir() and d.name != "temp"]

        return len(product_dirs) > 0