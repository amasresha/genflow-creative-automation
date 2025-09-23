import logging
from typing import Optional
from pathlib import Path
import time
import hashlib
import json
from datetime import datetime
import sys
import subprocess

DIFFUSION_AVAILABLE = False
torch = None
StableDiffusionPipeline = None
DPMSolverMultistepScheduler = None

try:
    import torch
    from diffusers import StableDiffusionPipeline, DPMSolverMultistepScheduler
    DIFFUSION_AVAILABLE = True
except ImportError:
    pass

from ..models.campaign_models import (
    GenerationResult,
    Product,
    CampaignBrief,
    AspectRatio
)
from ..utils.cache import CacheManager
from ..config import Config


class DiffusionGenerator:

    def __init__(self, cache_dir: str, cache_manager: Optional[CacheManager] = None):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_manager = cache_manager
        self.logger = logging.getLogger(__name__)

        self.model_id = "stabilityai/stable-diffusion-2-1-base"
        self.pipeline = None
        self.model_loaded = False

        if DIFFUSION_AVAILABLE:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = "cpu"
            self.logger.warning("Diffusion libraries not available.")
            self.logger.warning("To enable local Stable Diffusion, install:")
            self.logger.warning("  pip install diffusers transformers accelerate torch torchvision")

    def _load_model(self):
        """Lazy load the Stable Diffusion model with improved error handling"""
        if self.model_loaded or not DIFFUSION_AVAILABLE:
            return

        try:
            self.logger.info(f"Loading Stable Diffusion model '{self.model_id}' on {self.device}...")

            # Check available memory first
            if self.device == "cuda" and torch.cuda.is_available():
                memory_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
                self.logger.info(f"GPU memory available: {memory_gb:.1f}GB")
                if memory_gb < 4:
                    self.logger.warning("Low GPU memory detected, enabling optimizations")

            # Load the pipeline with error handling for different model sources
            # Get HuggingFace token
            hf_token = Config.HUGGINGFACE_API_KEY or Config.STABLE_DIFFUSION_API_KEY

            try:
                # Try loading from HuggingFace Hub
                load_kwargs = {
                    "torch_dtype": torch.float16 if self.device == "cuda" else torch.float32,
                    "safety_checker": None,
                    "requires_safety_checker": False
                }

                if hf_token:
                    load_kwargs["use_auth_token"] = hf_token
                    self.logger.info("Using HuggingFace API token for model access")

                self.pipeline = StableDiffusionPipeline.from_pretrained(
                    self.model_id,
                    **load_kwargs
                )
            except Exception as hub_error:
                self.logger.warning(f"Failed to load from HuggingFace Hub: {hub_error}")
                # Fallback to alternative model
                fallback_model = "runwayml/stable-diffusion-v1-5"
                self.logger.info(f"Trying fallback model: {fallback_model}")

                fallback_kwargs = {
                    "torch_dtype": torch.float16 if self.device == "cuda" else torch.float32,
                    "safety_checker": None,
                    "requires_safety_checker": False
                }

                if hf_token:
                    fallback_kwargs["use_auth_token"] = hf_token

                self.pipeline = StableDiffusionPipeline.from_pretrained(
                    fallback_model,
                    **fallback_kwargs
                )
                self.model_id = fallback_model

            # Use faster scheduler
            self.pipeline.scheduler = DPMSolverMultistepScheduler.from_config(
                self.pipeline.scheduler.config
            )

            # Move to device with error handling
            try:
                self.pipeline = self.pipeline.to(self.device)
            except RuntimeError as device_error:
                if "out of memory" in str(device_error).lower():
                    self.logger.warning("GPU out of memory, falling back to CPU")
                    self.device = "cpu"
                    self.pipeline = self.pipeline.to(self.device)
                else:
                    raise

            # Enable memory efficient optimizations
            if hasattr(self.pipeline, "enable_attention_slicing"):
                self.pipeline.enable_attention_slicing()

            if hasattr(self.pipeline, "enable_sequential_cpu_offload"):
                self.pipeline.enable_sequential_cpu_offload()

            # Additional optimizations for low memory
            if self.device == "cuda":
                try:
                    if hasattr(self.pipeline, "enable_xformers_memory_efficient_attention"):
                        self.pipeline.enable_xformers_memory_efficient_attention()
                        self.logger.info("Enabled xformers memory optimization")
                except Exception:
                    pass  # xformers not available

            self.model_loaded = True
            self.logger.info(f"Stable Diffusion model '{self.model_id}' loaded successfully on {self.device}")

        except Exception as e:
            self.logger.error(f"Failed to load Stable Diffusion model: {e}")
            self.logger.info("Will fallback to enhanced placeholder generation")
            self.model_loaded = False
            self.pipeline = None

    def generate(self, product: Product, campaign: CampaignBrief,
                aspect_ratio: str) -> GenerationResult:
        """Generate image using Stable Diffusion

        Args:
            product: Product information
            campaign: Campaign brief
            aspect_ratio: Aspect ratio (1:1, 9:16, 16:9)

        Returns:
            GenerationResult with generated image path or error
        """
        start_time = time.time()

        # Check if diffusion is available, use enhanced placeholder if not
        if not DIFFUSION_AVAILABLE:
            self.logger.warning("Diffusion not available, creating enhanced placeholder image")
            return self._generate_enhanced_placeholder(product, campaign, aspect_ratio, start_time)

        try:
            # Lazy load model on first use
            if not self.model_loaded:
                self._load_model()

            if not self.model_loaded:
                raise Exception("Failed to load Stable Diffusion model")

            # Create prompt
            prompt = self._create_enhanced_prompt(product, campaign, aspect_ratio)

            # Generate cache key
            cache_key = self._generate_cache_key(prompt, aspect_ratio)

            # Check cache first
            if self.cache_manager:
                cached_path = self.cache_manager.get(prompt, aspect_ratio, "diffusion_local")
                if cached_path:
                    self.logger.info(f"Cache hit for {product.name} - {aspect_ratio}")
                    return GenerationResult(
                        success=True,
                        image_path=cached_path,
                        provider="diffusion_local",
                        cached=True,
                        generation_time=time.time() - start_time
                    )

            # Generate image
            self.logger.info(f"Generating {aspect_ratio} image for {product.name} using Stable Diffusion")

            # Get dimensions for aspect ratio
            width, height = self._get_dimensions(aspect_ratio)

            # Generate with Stable Diffusion
            with torch.no_grad():
                image = self.pipeline(
                    prompt,
                    height=height,
                    width=width,
                    num_inference_steps=25,  # Balance quality vs speed
                    guidance_scale=7.5
                ).images[0]

            # Save image
            filename = f"{product.name.replace(' ', '_')}_{aspect_ratio.replace(':', 'x')}_{int(time.time())}.png"
            image_path = self.cache_dir / filename
            image.save(image_path, 'PNG')

            # Store in cache
            if self.cache_manager:
                self.cache_manager.set(prompt, aspect_ratio, "diffusion_local", str(image_path))

            generation_time = time.time() - start_time
            self.logger.info(f"Generated {aspect_ratio} for {product.name} in {generation_time:.2f}s")

            return GenerationResult(
                success=True,
                image_path=str(image_path),
                provider="diffusion_local",
                cached=False,
                generation_time=generation_time
            )

        except Exception as e:
            self.logger.error(f"Diffusion generation failed: {str(e)}")
            return GenerationResult(
                success=False,
                error_message=str(e),
                provider="diffusion_local",
                generation_time=time.time() - start_time
            )

    def _create_enhanced_prompt(self, product: Product, campaign: CampaignBrief,
                               aspect_ratio: str) -> str:
        """Create an enhanced prompt for Stable Diffusion

        Args:
            product: Product information
            campaign: Campaign brief
            aspect_ratio: Aspect ratio

        Returns:
            Enhanced prompt string
        """
        # Base product description - handle missing description attribute
        description = getattr(product, 'description', f"high quality {product.category}")
        base_prompt = f"Professional product photography of {product.name}, {description}"

        # Add campaign tone
        tone_mapping = {
            "energetic": "vibrant, dynamic, high energy",
            "professional": "clean, modern, sophisticated",
            "casual": "relaxed, friendly, approachable",
            "luxury": "premium, elegant, high-end",
            "playful": "fun, colorful, creative"
        }
        tone_desc = tone_mapping.get(campaign.tone, "professional, high quality")

        # Add composition hints based on aspect ratio
        composition = {
            "1:1": "square composition, centered product, Instagram style",
            "9:16": "vertical composition, mobile-first, Stories format",
            "16:9": "wide cinematic composition, banner style, landscape"
        }
        comp_desc = composition.get(aspect_ratio, "")

        # Add technical quality markers
        quality = "ultra detailed, professional photography, studio lighting, 8k, high resolution"

        # Combine into final prompt
        prompt = f"{base_prompt}, {tone_desc}, {comp_desc}, {quality}"

        # Add negative prompt guidance (what to avoid)
        self.negative_prompt = "low quality, blurry, distorted, deformed, ugly, bad anatomy, watermark, text, logo"

        return prompt

    def _get_dimensions(self, aspect_ratio: str) -> tuple:
        """Get image dimensions for aspect ratio

        Args:
            aspect_ratio: Aspect ratio string

        Returns:
            Tuple of (width, height)
        """
        # Use 512x512 base for SD 2.1, adjust for aspect ratios
        dimensions = {
            "1:1": (512, 512),      # Square
            "9:16": (512, 768),     # Vertical (approximate 9:16)
            "16:9": (768, 512)      # Horizontal (approximate 16:9)
        }
        return dimensions.get(aspect_ratio, (512, 512))

    def _generate_cache_key(self, prompt: str, aspect_ratio: str) -> str:
        """Generate cache key for prompt and settings

        Args:
            prompt: Generation prompt
            aspect_ratio: Aspect ratio

        Returns:
            MD5 hash key
        """
        key_data = f"{prompt}_{aspect_ratio}_{self.model_id}"
        return hashlib.md5(key_data.encode()).hexdigest()

    def _generate_enhanced_placeholder(self, product: Product, campaign: CampaignBrief,
                                      aspect_ratio: str, start_time: float) -> GenerationResult:
        """Generate enhanced placeholder when Diffusion is not available

        Creates a more visually appealing placeholder using Pillow with:
        - Gradient backgrounds
        - Product name display
        - Professional styling
        """
        try:
            from PIL import Image, ImageDraw, ImageFont, ImageFilter
            import random

            # Get dimensions
            width, height = self._get_dimensions(aspect_ratio)
            # Scale up for better quality placeholders
            width = width * 2
            height = height * 2

            # Create base image with gradient
            img = Image.new('RGB', (width, height))
            draw = ImageDraw.Draw(img)

            # Generate gradient colors based on product name hash
            hash_val = hashlib.md5(product.name.encode()).hexdigest()
            hue = int(hash_val[:2], 16) / 255 * 360

            # Create gradient background
            for y in range(height):
                # Calculate gradient color
                ratio = y / height
                r = int(100 + ratio * 100)
                g = int(120 + ratio * 80)
                b = int(180 - ratio * 60)

                # Add some variation based on product
                r = min(255, r + int(hash_val[2:4], 16) // 4)
                g = min(255, g + int(hash_val[4:6], 16) // 4)
                b = min(255, b + int(hash_val[6:8], 16) // 4)

                draw.rectangle([(0, y), (width, y+1)], fill=(r, g, b))

            # Add geometric patterns
            for i in range(5):
                x = random.randint(0, width)
                y = random.randint(0, height)
                size = random.randint(50, 200)
                opacity = random.randint(20, 60)

                overlay = Image.new('RGBA', img.size, (255, 255, 255, 0))
                overlay_draw = ImageDraw.Draw(overlay)

                shape_color = (255, 255, 255, opacity)
                if i % 2 == 0:
                    overlay_draw.ellipse([x-size, y-size, x+size, y+size], fill=shape_color)
                else:
                    overlay_draw.rectangle([x-size//2, y-size//2, x+size//2, y+size//2], fill=shape_color)

                # Composite overlay
                img = Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')

            # Add text
            draw = ImageDraw.Draw(img)

            # Try to use a better font, fallback to default
            try:
                font_size = min(width, height) // 8
                font = ImageFont.truetype("arial.ttf", font_size)
                small_font = ImageFont.truetype("arial.ttf", font_size // 2)
            except:
                font = ImageFont.load_default()
                small_font = font

            # Add product name
            text = product.name.upper()
            bbox = draw.textbbox((0, 0), text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]

            text_x = (width - text_width) // 2
            text_y = (height - text_height) // 2

            # Add shadow
            for offset in [(2, 2), (-2, -2), (2, -2), (-2, 2)]:
                draw.text((text_x + offset[0], text_y + offset[1]), text,
                         fill=(0, 0, 0, 128), font=font)

            # Main text
            draw.text((text_x, text_y), text, fill=(255, 255, 255), font=font)

            # Add campaign tone indicator
            tone_text = f"[{campaign.tone.upper()} STYLE]"
            bbox = draw.textbbox((0, 0), tone_text, font=small_font)
            tone_width = bbox[2] - bbox[0]

            draw.text(((width - tone_width) // 2, text_y + text_height + 20),
                     tone_text, fill=(255, 255, 255, 180), font=small_font)

            # Add aspect ratio indicator
            ratio_text = f"{aspect_ratio}"
            draw.text((10, height - 30), ratio_text, fill=(255, 255, 255, 128), font=small_font)

            # Apply subtle blur for professional look
            img = img.filter(ImageFilter.GaussianBlur(radius=0.5))

            # Save image
            filename = f"{product.name.replace(' ', '_')}_{aspect_ratio.replace(':', 'x')}_{int(time.time())}.png"
            image_path = self.cache_dir / filename
            img.save(image_path, 'PNG', quality=95)

            # Generate prompt for logging
            prompt = self._create_enhanced_prompt(product, campaign, aspect_ratio)

            # Cache the result
            try:
                if self.cache_manager:
                    self.cache_manager.set(prompt, aspect_ratio, "diffusion_placeholder", str(image_path))
            except:
                # Cache operation failed, continue without caching
                pass

            generation_time = time.time() - start_time

            return GenerationResult(
                success=True,
                image_path=str(image_path),
                provider="diffusion_placeholder",
                cached=False,
                generation_time=generation_time
            )

        except Exception as e:
            self.logger.error(f"Enhanced placeholder generation failed: {e}")
            return GenerationResult(
                success=False,
                error_message=str(e),
                provider="diffusion_placeholder",
                generation_time=time.time() - start_time
            )

    def cleanup(self):
        """Clean up resources"""
        if self.pipeline:
            del self.pipeline
            self.pipeline = None
            self.model_loaded = False

            # Clear GPU cache if using CUDA
            if self.device == "cuda" and torch and torch.cuda.is_available():
                torch.cuda.empty_cache()

            self.logger.info("Diffusion generator cleaned up")