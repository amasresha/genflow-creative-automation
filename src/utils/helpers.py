"""Helper utilities for GenFlow POC"""
import uuid
import re
from typing import List, Dict, Any
import logging


def create_request_id() -> str:
    """Generate unique request ID for tracking"""
    return f"req_{uuid.uuid4().hex[:8]}"


def build_creative_prompt(product_name: str, category: str,
                         features: List[str], campaign_message: str,
                         tone: str, aspect_ratio: str) -> str:
    """Build optimized prompt for image generation"""

    # Aspect ratio specific composition hints
    composition_hints = {
        "1:1": "square composition, centered subject, balanced layout",
        "9:16": "vertical composition, mobile-optimized, story format, top-bottom flow",
        "16:9": "horizontal composition, wide banner, cinematic landscape"
    }

    # Tone-specific style modifiers
    tone_modifiers = {
        "professional": "clean, corporate, sophisticated",
        "casual": "relaxed, approachable, friendly",
        "energetic": "dynamic, vibrant, action-oriented",
        "elegant": "refined, luxurious, premium",
        "playful": "fun, colorful, engaging"
    }

    # Build core prompt
    prompt_parts = [
        f"Professional commercial photography of {product_name}",
        f"Product category: {category}",
        f"Style: {tone_modifiers.get(tone, 'modern')}, high-quality commercial photography",
        f"Composition: {composition_hints.get(aspect_ratio, 'balanced layout')}"
    ]

    # Add key features if provided
    if features:
        key_features = ", ".join(features[:3])  # Limit to top 3 features
        prompt_parts.append(f"Highlighting: {key_features}")

    # Add campaign message context
    if campaign_message:
        prompt_parts.append(f"Campaign theme: {campaign_message}")

    # Technical requirements
    prompt_parts.extend([
        "Clean background, professional lighting",
        "High resolution, commercial quality",
        "Brand-focused presentation"
    ])

    # Join and clean up the prompt
    prompt = ". ".join(prompt_parts) + "."
    prompt = re.sub(r'\s+', ' ', prompt).strip()

    return prompt


def sanitize_text(text: str) -> str:
    """Remove inappropriate content from text"""
    if not text:
        return text

    # Basic profanity filter (simplified for POC)
    inappropriate_words = [
        'damn', 'hell', 'crap', 'stupid', 'dumb',
        'hate', 'kill', 'die', 'death'
    ]

    sanitized = text
    for word in inappropriate_words:
        # Case-insensitive replacement
        pattern = re.compile(re.escape(word), re.IGNORECASE)
        sanitized = pattern.sub('*' * len(word), sanitized)

    return sanitized


def validate_brand_colors(colors: List[str]) -> List[str]:
    """Validate and clean brand color codes"""
    valid_colors = []

    for color in colors:
        # Remove whitespace
        color = color.strip()

        # Add # if missing
        if not color.startswith('#'):
            color = f"#{color}"

        # Validate hex format
        if re.match(r'^#[0-9A-Fa-f]{6}$', color):
            valid_colors.append(color.upper())
        else:
            logger = logging.getLogger(__name__)
            logger.warning(f"Invalid color format: {color}")

    return valid_colors


def extract_keywords(text: str) -> List[str]:
    """Extract keywords from text for better prompt generation"""
    # Remove common stop words
    stop_words = {
        'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to',
        'for', 'of', 'with', 'by', 'is', 'are', 'was', 'were', 'be',
        'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did',
        'will', 'would', 'could', 'should', 'may', 'might', 'must'
    }

    # Extract words and filter
    words = re.findall(r'\b\w+\b', text.lower())
    keywords = [word for word in words if word not in stop_words and len(word) > 2]

    return keywords[:10]  # Return top 10 keywords


def format_duration(seconds: float) -> str:
    """Format duration in human-readable format"""
    if seconds < 1:
        return f"{seconds:.2f}s"
    elif seconds < 60:
        return f"{seconds:.1f}s"
    else:
        minutes = int(seconds // 60)
        remaining_seconds = seconds % 60
        return f"{minutes}m {remaining_seconds:.1f}s"


def calculate_cost_estimate(api_calls: Dict[str, int]) -> Dict[str, Any]:
    """Calculate estimated API costs (simplified for POC)"""
    # Simplified cost estimation
    costs = {
        'dalle_3': 0.080,  # Per image
        'stable_diffusion': 0.002,  # Per image
    }

    total_cost = 0
    breakdown = {}

    for provider, count in api_calls.items():
        if provider in costs:
            cost = count * costs[provider]
            breakdown[provider] = {
                'calls': count,
                'cost_per_call': costs[provider],
                'total_cost': cost
            }
            total_cost += cost

    return {
        'total_estimated_cost': round(total_cost, 4),
        'breakdown': breakdown,
        'currency': 'USD'
    }


def validate_aspect_ratio(ratio_str: str) -> bool:
    """Validate aspect ratio format"""
    valid_ratios = ['1:1', '9:16', '16:9']
    return ratio_str in valid_ratios


def get_recommended_image_size(aspect_ratio: str) -> tuple:
    """Get recommended image dimensions for aspect ratio"""
    sizes = {
        "1:1": (1024, 1024),
        "9:16": (1024, 1792),
        "16:9": (1792, 1024)
    }
    return sizes.get(aspect_ratio, (1024, 1024))


def create_safe_filename(text: str, max_length: int = 50) -> str:
    """Create filesystem-safe filename from text"""
    # Remove special characters
    safe_text = re.sub(r'[^\w\s-]', '', text)

    # Replace spaces with underscores
    safe_text = re.sub(r'\s+', '_', safe_text)

    # Limit length
    if len(safe_text) > max_length:
        safe_text = safe_text[:max_length]

    return safe_text.strip('_').lower()