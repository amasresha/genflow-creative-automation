"""DALL-E 3 image generator implementation"""
import os
import time
import requests
import logging
from typing import Optional
from pathlib import Path
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from PIL import Image

from ..models.campaign_models import Product, CampaignBrief, GenerationResult
from ..utils.cache import CacheManager
from ..utils.helpers import build_creative_prompt


class OpenAIImageGenerator:
    """DALL-E 3 implementation with retry logic"""

    def __init__(self, api_key: str, output_dir: Path,
                 cache_manager: Optional[CacheManager] = None):
        self.logger = logging.getLogger(__name__)
        self.cache_manager = cache_manager

        if not api_key:
            raise ValueError("OpenAI API key is required")

        try:
            # Create OpenAI client with minimal configuration to avoid conflicts
            self.client = OpenAI(api_key=api_key)
        except Exception as e:
            self.logger.error(f"Failed to initialize OpenAI client: {e}")
            raise

        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(self, product: Product, campaign: CampaignBrief,
                aspect_ratio: str) -> GenerationResult:
        """Generate image using DALL-E 3 with master image consistency"""
        start_time = time.time()

        try:
            # Create aspect-agnostic prompt for consistency
            base_prompt = build_creative_prompt(
                product.name,
                product.category,
                product.key_features,
                campaign.campaign_message,
                campaign.tone,
                "1:1"  # Always use square for master image
            )

            # Check cache first
            if self.cache_manager:
                cached_path = self.cache_manager.get(base_prompt, aspect_ratio, "openai_dalle3")
                if cached_path:
                    self.logger.info(f"Cache hit for {product.name} - {aspect_ratio}")
                    return GenerationResult(
                        success=True,
                        image_path=cached_path,
                        provider="openai_dalle3",
                        cached=True,
                        generation_time=time.time() - start_time
                    )

            # Check if we have a master image for this product (based on content, not campaign ID)
            master_cache_key = base_prompt  # Use the base prompt as the key for consistency
            master_path = None
            if self.cache_manager:
                master_path = self.cache_manager.get(master_cache_key, "1:1", "openai_dalle3_master")

            # Generate master image if needed
            if not master_path:
                self.logger.info(f"Generating master image for {product.name} using DALL-E 3")
                master_path = self._generate_master_image(base_prompt, product, campaign)

                if master_path and self.cache_manager:
                    self.cache_manager.set(master_cache_key, "1:1", "openai_dalle3_master", master_path)

            if not master_path:
                raise Exception("Master image generation failed")

            # Create aspect ratio specific image from master
            if aspect_ratio == "1:1":
                final_path = master_path
            else:
                final_path = self._create_aspect_from_master(master_path, aspect_ratio, product)

            if final_path:
                # Store in cache
                if self.cache_manager:
                    self.cache_manager.set(base_prompt, aspect_ratio, "openai_dalle3", final_path)

                generation_time = time.time() - start_time
                self.logger.info(f"Generated {aspect_ratio} for {product.name} in {generation_time:.2f}s")

                return GenerationResult(
                    success=True,
                    image_path=final_path,
                    provider="openai_dalle3",
                    cached=False,
                    generation_time=generation_time
                )
            else:
                raise Exception("Image processing returned no path")

        except Exception as e:
            self.logger.error(f"DALL-E 3 generation failed: {str(e)}")
            return GenerationResult(
                success=False,
                error_message=str(e),
                provider="openai_dalle3",
                generation_time=time.time() - start_time
            )

    def _generate_master_image(self, prompt: str, product: Product, campaign: CampaignBrief) -> Optional[str]:
        """Generate high-quality master image using DALL-E 3"""
        try:
            # Generate large square image for best quality
            optimized_prompt = self._optimize_prompt_for_dalle3(prompt)

            self.logger.debug(f"DALL-E 3 master image request - Size: 1024x1024")

            # Make API call for master image
            response = self.client.images.generate(
                model="dall-e-3",
                prompt=optimized_prompt,
                size="1024x1024",  # Square for maximum flexibility
                quality="hd",       # Use HD quality for master image
                style="natural",
                n=1
            )

            if not response.data:
                self.logger.error("No image data in DALL-E 3 response")
                return None

            image_url = response.data[0].url
            self.logger.debug(f"DALL-E 3 master image URL received: {image_url[:50]}...")

            # Download and save master image
            return self._download_and_save_image(
                image_url,
                f"master_{product.name}",
                "1x1"
            )

        except Exception as e:
            self.logger.error(f"DALL-E 3 master generation failed: {str(e)}")
            raise

    def _create_aspect_from_master(self, master_path: str, aspect_ratio: str, product: Product) -> Optional[str]:
        """Create aspect-specific image from master image"""
        try:
            from ..processors.image_processor import ImageProcessor
            processor = ImageProcessor()

            # Generate output filename
            timestamp = int(time.time())
            safe_product_name = product.name.replace(" ", "_").replace("/", "-")[:20]
            aspect_clean = aspect_ratio.replace(":", "x")
            filename = f"dalle3_{safe_product_name}_{aspect_clean}_{timestamp}.png"
            output_path = str(self.output_dir / filename)

            # Crop master image to desired aspect ratio
            success = processor.crop_to_aspect_ratio(master_path, output_path, aspect_ratio)

            if success:
                self.logger.info(f"Created {aspect_ratio} image from master: {output_path}")
                return output_path
            else:
                self.logger.error(f"Failed to crop master image to {aspect_ratio}")
                return None

        except Exception as e:
            self.logger.error(f"Error creating aspect from master: {e}")
            return None

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((requests.RequestException, Exception))
    )
    def _generate_image(self, prompt: str, aspect_ratio: str,
                       product: Product, campaign: CampaignBrief) -> Optional[str]:
        """Generate image using DALL-E 3 with retry logic"""
        try:
            # Map aspect ratios to DALL-E 3 supported sizes
            size_map = {
                "1:1": "1024x1024",
                "9:16": "1024x1792",
                "16:9": "1792x1024"
            }

            if aspect_ratio not in size_map:
                self.logger.error(f"Unsupported aspect ratio: {aspect_ratio}")
                return None

            # Optimize prompt for DALL-E 3 (max 4000 chars)
            optimized_prompt = self._optimize_prompt_for_dalle3(prompt)

            self.logger.debug(f"DALL-E 3 request - Size: {size_map[aspect_ratio]}")

            # Make API call
            response = self.client.images.generate(
                model="dall-e-3",
                prompt=optimized_prompt,
                size=size_map[aspect_ratio],
                quality="standard",  # "standard" or "hd"
                style="natural",     # "natural" or "vivid"
                n=1
            )

            if not response.data:
                self.logger.error("No image data in DALL-E 3 response")
                return None

            image_url = response.data[0].url
            self.logger.debug(f"DALL-E 3 image URL received: {image_url[:50]}...")

            # Download and save image
            return self._download_and_save_image(
                image_url,
                product.name,
                aspect_ratio
            )

        except Exception as e:
            self.logger.error(f"DALL-E 3 generation failed: {str(e)}")
            # Log the specific error for debugging
            if "billing" in str(e).lower():
                self.logger.error("Billing issue detected - check OpenAI account")
            elif "rate limit" in str(e).lower():
                self.logger.error("Rate limit hit - will retry")
            raise

    def _optimize_prompt_for_dalle3(self, prompt: str) -> str:
        """Optimize prompt for DALL-E 3 requirements"""
        # DALL-E 3 has a 4000 character limit
        max_length = 3900  # Leave some buffer

        if len(prompt) <= max_length:
            return prompt

        # Truncate while preserving important information
        self.logger.warning(f"Prompt too long ({len(prompt)} chars), truncating")

        # Keep the beginning and end, remove middle
        keep_start = max_length // 2
        keep_end = max_length - keep_start - 3  # 3 for "..."

        truncated = prompt[:keep_start] + "..." + prompt[-keep_end:]
        return truncated

    def _download_and_save_image(self, image_url: str, product_name: str,
                                aspect_ratio: str) -> Optional[str]:
        """Download image from URL and save to disk"""
        try:
            # Generate unique filename
            timestamp = int(time.time())
            safe_product_name = product_name.replace(" ", "_").replace("/", "-")[:20]
            aspect_clean = aspect_ratio.replace(":", "x")
            filename = f"dalle3_{safe_product_name}_{aspect_clean}_{timestamp}.png"

            filepath = self.output_dir / filename

            # Download with timeout
            response = requests.get(image_url, timeout=60)
            response.raise_for_status()

            # Validate content type
            content_type = response.headers.get('content-type', '')
            if 'image' not in content_type:
                self.logger.error(f"Invalid content type: {content_type}")
                return None

            # Save image
            with open(filepath, 'wb') as f:
                f.write(response.content)

            # Validate saved file
            if not self._validate_generated_image(str(filepath)):
                self.logger.error("Generated image failed validation")
                filepath.unlink(missing_ok=True)
                return None

            self.logger.info(f"DALL-E 3 image saved: {filepath}")
            return str(filepath)

        except requests.RequestException as e:
            self.logger.error(f"Failed to download image: {e}")
            return None
        except Exception as e:
            self.logger.error(f"Error saving image: {e}")
            return None

    def _validate_generated_image(self, image_path: str) -> bool:
        """Validate that the generated image is valid"""
        try:
            with Image.open(image_path) as img:
                # Check basic properties
                if img.size[0] < 100 or img.size[1] < 100:
                    return False
                if img.mode not in ['RGB', 'RGBA']:
                    return False
                return True
        except Exception:
            return False

    def test_connection(self) -> bool:
        """Test OpenAI API connection"""
        try:
            # Simple API test - just list models
            models = self.client.models.list()
            self.logger.info("OpenAI API connection successful")
            return True
        except Exception as e:
            self.logger.error(f"OpenAI API connection failed: {e}")
            return False

    @classmethod
    def create_with_validation(cls, api_key: str, output_dir: Path,
                              cache_manager: Optional[CacheManager] = None) -> Optional['OpenAIImageGenerator']:
        """Create generator with API validation"""
        if not api_key:
            return None

        try:
            generator = cls(api_key, output_dir, cache_manager)
            if generator.test_connection():
                return generator
            else:
                return None
        except Exception:
            return None