"""Simple data models for GenFlow POC without pydantic"""
from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid
import json


class TargetAudience:
    """Target audience specification"""

    def __init__(self, age_range: str, interests: List[str], location: str, language: str = "en"):
        self.age_range = age_range
        self.interests = interests
        self.location = location
        self.language = language


class Product:
    """Product specification"""

    def __init__(self, name: str, category: str, key_features: List[str],
                 brand_colors: Optional[List[str]] = None):
        self.name = name
        self.category = category
        self.key_features = key_features
        self.brand_colors = brand_colors or []

        # Validate brand colors
        self._validate_brand_colors()

    def _validate_brand_colors(self):
        """Basic validation for color codes"""
        valid_colors = []
        for color in self.brand_colors:
            if color.startswith('#') and len(color) == 7:
                valid_colors.append(color)
        self.brand_colors = valid_colors


class CampaignBrief:
    """Campaign brief specification"""

    def __init__(self, products: List[Dict], target_region: str,
                 target_audience: Dict, campaign_message: str,
                 tone: str = "professional", campaign_id: Optional[str] = None):

        # Generate campaign ID if not provided
        if campaign_id is None:
            self.campaign_id = f"CAMP_{datetime.now().strftime('%Y%m%d')}_{uuid.uuid4().hex[:8]}"
        else:
            self.campaign_id = campaign_id

        # Convert products from dict to Product objects
        self.products = []
        for prod_data in products:
            product = Product(
                name=prod_data['name'],
                category=prod_data['category'],
                key_features=prod_data['key_features'],
                brand_colors=prod_data.get('brand_colors', [])
            )
            self.products.append(product)

        # Validate minimum products
        if len(self.products) < 2:
            raise ValueError("Campaign must have at least 2 products")

        self.target_region = target_region

        # Convert target_audience from dict to TargetAudience object
        self.target_audience = TargetAudience(
            age_range=target_audience['age_range'],
            interests=target_audience['interests'],
            location=target_audience['location'],
            language=target_audience.get('language', 'en')
        )

        self.campaign_message = campaign_message

        # Validate tone
        valid_tones = ['professional', 'casual', 'energetic', 'elegant', 'playful']
        if tone.lower() not in valid_tones:
            raise ValueError(f"Tone must be one of: {', '.join(valid_tones)}")
        self.tone = tone.lower()


class AspectRatio:
    """Aspect ratio specification"""

    def __init__(self, ratio: str, width: int, height: int):
        self.ratio = ratio
        self.width = width
        self.height = height

    @classmethod
    def get_standard_ratios(cls) -> Dict[str, 'AspectRatio']:
        """Get standard aspect ratios"""
        return {
            "1:1": cls(ratio="1:1", width=1024, height=1024),
            "9:16": cls(ratio="9:16", width=1024, height=1792),
            "16:9": cls(ratio="16:9", width=1792, height=1024)
        }


class GenerationResult:
    """Result of image generation"""

    def __init__(self, success: bool, image_path: Optional[str] = None,
                 error_message: Optional[str] = None, provider: Optional[str] = None,
                 cached: bool = False, generation_time: Optional[float] = None):
        self.success = success
        self.image_path = image_path
        self.error_message = error_message
        self.provider = provider
        self.cached = cached
        self.generation_time = generation_time


class ComplianceResult:
    """Result of compliance checking"""

    def __init__(self, passed: bool, warnings: Optional[List[str]] = None,
                 errors: Optional[List[str]] = None, checks_performed: Optional[List[str]] = None):
        self.passed = passed
        self.warnings = warnings or []
        self.errors = errors or []
        self.checks_performed = checks_performed or []


def load_campaign(file_path: str) -> CampaignBrief:
    """Load campaign brief from JSON file"""
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    return CampaignBrief(**data)