"""HTML preview generator for campaign results"""
from pathlib import Path
from typing import Dict, Any
import json
from datetime import datetime


class HTMLGenerator:
    """Generate interactive HTML previews for campaigns"""

    @staticmethod
    def generate_campaign_preview(campaign_id: str, results: Dict[str, Any], output_dir: Path) -> str:
        """Generate HTML preview of campaign results"""
        html_content = HTMLGenerator._build_html(campaign_id, results)

        html_path = output_dir / campaign_id / "index.html"
        html_path.parent.mkdir(parents=True, exist_ok=True)

        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return str(html_path)

    @staticmethod
    def _build_html(campaign_id: str, results: Dict[str, Any]) -> str:
        """Build complete HTML content"""
        products_html = ""

        for product_name, product_data in results.get("products", {}).items():
            products_html += HTMLGenerator._build_product_section(product_name, product_data)

        summary = results.get("summary", {})
        performance = results.get("performance", {})

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>GenFlow Campaign: {campaign_id}</title>
    <style>
        {HTMLGenerator._get_css()}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>GenFlow Campaign Preview</h1>
            <h2>{campaign_id}</h2>
            <div class="stats">
                <div class="stat">
                    <span class="label">Generated:</span>
                    <span class="value">{summary.get('total_generated', 0)}</span>
                </div>
                <div class="stat">
                    <span class="label">Duration:</span>
                    <span class="value">{performance.get('total_duration', 'N/A')}</span>
                </div>
                <div class="stat">
                    <span class="label">Compliance:</span>
                    <span class="value success">{summary.get('compliance_passed', 0)} passed</span>
                </div>
            </div>
        </header>

        <main>
            {products_html}
        </main>

        <footer>
            <p>Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} by GenFlow Creative Automation</p>
        </footer>
    </div>

    <script>
        {HTMLGenerator._get_javascript()}
    </script>
</body>
</html>"""

    @staticmethod
    def _build_product_section(product_name: str, product_data: Dict[str, Any]) -> str:
        """Build HTML section for a product"""
        assets = product_data.get("assets", {})
        compliance = product_data.get("compliance", {})

        aspect_ratios = ["1:1", "9:16", "16:9"]
        asset_cards = ""

        for ratio in aspect_ratios:
            if ratio in assets:
                asset = assets[ratio]
                comp = compliance.get(ratio, {})
                asset_cards += HTMLGenerator._build_asset_card(ratio, asset, comp)

        return f"""
        <section class="product-section">
            <h3>{product_name}</h3>
            <div class="assets-grid">
                {asset_cards}
            </div>
        </section>"""

    @staticmethod
    def _build_asset_card(ratio: str, asset: Dict[str, Any], compliance: Dict[str, Any]) -> str:
        """Build HTML card for an asset"""
        full_path = asset.get("path", "")
        provider = asset.get("provider", "unknown")
        cached = asset.get("cached", False)
        generation_time = asset.get("generation_time", 0)

        # Convert absolute path to relative path from the HTML file perspective
        # e.g., "outputs/CAMP_ID/Product/1x1/image.png" -> "Product/1x1/image.png"
        if full_path.startswith("outputs/"):
            path_parts = full_path.split("/")
            if len(path_parts) > 2:
                relative_path = "/".join(path_parts[2:])  # Skip "outputs/CAMP_ID/"
            else:
                relative_path = full_path
        else:
            relative_path = full_path

        compliance_status = "passed" if compliance.get("passed", False) else "failed"
        compliance_class = "success" if compliance_status == "passed" else "error"

        cache_badge = '<span class="badge cache">Cached</span>' if cached else ""

        return f"""
        <div class="asset-card">
            <div class="asset-header">
                <h4>{ratio}</h4>
                <div class="badges">
                    <span class="badge provider">{provider}</span>
                    {cache_badge}
                    <span class="badge compliance {compliance_class}">{compliance_status}</span>
                </div>
            </div>
            <div class="asset-image">
                <img src="{relative_path}" alt="{ratio} asset" onclick="openModal(this.src)">
            </div>
            <div class="asset-info">
                <p>Generation: {generation_time:.2f}s</p>
                <p>Checks: {len(compliance.get('checks_performed', []))}</p>
            </div>
        </div>"""

    @staticmethod
    def _get_css() -> str:
        """Get CSS styles for the HTML preview"""
        return """
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            background: #f5f5f5;
        }

        .container {
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }

        header {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            margin-bottom: 30px;
        }

        h1 {
            color: #2c3e50;
            margin-bottom: 10px;
        }

        h2 {
            color: #3498db;
            font-weight: 300;
            margin-bottom: 20px;
        }

        .stats {
            display: flex;
            gap: 30px;
            flex-wrap: wrap;
        }

        .stat {
            display: flex;
            flex-direction: column;
            gap: 5px;
        }

        .label {
            font-size: 14px;
            color: #666;
            text-transform: uppercase;
        }

        .value {
            font-size: 20px;
            font-weight: 600;
            color: #2c3e50;
        }

        .value.success {
            color: #27ae60;
        }

        .product-section {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            margin-bottom: 30px;
        }

        .product-section h3 {
            color: #2c3e50;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid #ecf0f1;
        }

        .assets-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 20px;
        }

        .asset-card {
            border: 1px solid #ecf0f1;
            border-radius: 8px;
            overflow: hidden;
            transition: transform 0.2s;
        }

        .asset-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 4px 15px rgba(0,0,0,0.1);
        }

        .asset-header {
            padding: 15px;
            background: #f8f9fa;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .asset-header h4 {
            color: #2c3e50;
            font-size: 18px;
        }

        .badges {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
        }

        .badge {
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 500;
            text-transform: uppercase;
        }

        .badge.provider {
            background: #3498db;
            color: white;
        }

        .badge.cache {
            background: #f39c12;
            color: white;
        }

        .badge.compliance.success {
            background: #27ae60;
            color: white;
        }

        .badge.compliance.error {
            background: #e74c3c;
            color: white;
        }

        .asset-image {
            position: relative;
            padding-bottom: 56.25%;
            overflow: hidden;
            background: #ecf0f1;
        }

        .asset-image img {
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            object-fit: cover;
            cursor: pointer;
            transition: transform 0.2s;
        }

        .asset-image img:hover {
            transform: scale(1.05);
        }

        .asset-info {
            padding: 15px;
            background: #f8f9fa;
            display: flex;
            justify-content: space-between;
            font-size: 14px;
            color: #666;
        }

        footer {
            text-align: center;
            padding: 20px;
            color: #666;
            font-size: 14px;
        }

        .modal {
            display: none;
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.9);
        }

        .modal-content {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            max-width: 90%;
            max-height: 90%;
        }

        .modal img {
            width: 100%;
            height: auto;
            border-radius: 8px;
        }

        .close {
            position: absolute;
            top: 20px;
            right: 30px;
            color: white;
            font-size: 30px;
            cursor: pointer;
        }
        """

    @staticmethod
    def _get_javascript() -> str:
        """Get JavaScript for the HTML preview"""
        return """
        function openModal(src) {
            const modal = document.createElement('div');
            modal.className = 'modal';
            modal.innerHTML = `
                <span class="close" onclick="closeModal(this)">&times;</span>
                <div class="modal-content">
                    <img src="${src}" alt="Full size image">
                </div>
            `;
            document.body.appendChild(modal);
            modal.style.display = 'block';

            modal.onclick = function(e) {
                if (e.target === modal) {
                    closeModal(modal.querySelector('.close'));
                }
            };
        }

        function closeModal(element) {
            const modal = element.closest('.modal');
            modal.remove();
        }

        document.addEventListener('keydown', function(e) {
            if (e.key === 'Escape') {
                const modal = document.querySelector('.modal');
                if (modal) {
                    modal.remove();
                }
            }
        });
        """