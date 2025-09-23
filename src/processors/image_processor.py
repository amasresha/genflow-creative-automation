"""Image processing - resize and add text overlay"""
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from pathlib import Path
import logging
from typing import List, Tuple, Optional
import textwrap


class ImageProcessor:
    """Handle image resizing, text overlay, and basic enhancements"""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def process_image(self, image_path: str, output_path: str,
                     campaign_message: str, product_name: str,
                     aspect_ratio: str, brand_colors: List[str]) -> str:
        """Process image with text overlay and branding"""
        try:
            # Open and validate image
            img = Image.open(image_path)
            if img.mode != 'RGB':
                img = img.convert('RGB')

            # Ensure correct size
            target_size = self._get_target_size(aspect_ratio)
            if img.size != target_size:
                img = img.resize(target_size, Image.Resampling.LANCZOS)
                self.logger.debug(f"Resized image to {target_size}")

            # Add text overlay
            img = self._add_professional_text_overlay(
                img,
                campaign_message,
                product_name,
                brand_colors
            )

            # Basic image enhancement
            img = self._enhance_image(img)

            # Save with high quality
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            img.save(output_path, 'PNG', quality=95, optimize=True)

            self.logger.info(f"Processed image saved: {output_path}")
            return str(output_path)

        except Exception as e:
            self.logger.error(f"Image processing failed: {e}")
            raise

    def _get_target_size(self, aspect_ratio: str) -> Tuple[int, int]:
        """Get target dimensions for aspect ratio (compliance-corrected)"""
        sizes = {
            "1:1": (1024, 1024),        # 1.0000
            "9:16": (1008, 1792),       # 0.5625 (compliant)
            "16:9": (1792, 1008)        # 1.7778 (compliant)
        }
        return sizes.get(aspect_ratio, (1024, 1024))

    def _add_professional_text_overlay(self, img: Image, message: str,
                                     product: str, brand_colors: List[str]) -> Image:
        """Add professional text overlay with branding"""
        width, height = img.size

        # Create overlay layer
        overlay = Image.new('RGBA', img.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)

        # Load fonts
        title_font = self._load_font(int(height * 0.04))
        message_font = self._load_font(int(height * 0.025))

        # Determine text colors
        primary_color = self._get_primary_color(brand_colors)
        secondary_color = (255, 255, 255)  # White for contrast

        # Add semi-transparent background bar
        bar_height = int(height * 0.15)
        bar_y = height - bar_height

        # Gradient background for text area
        self._draw_gradient_bar(draw, width, bar_y, bar_height, primary_color)

        # Add product name (title)
        title_text = product.upper()
        title_bbox = draw.textbbox((0, 0), title_text, font=title_font)
        title_width = title_bbox[2] - title_bbox[0]

        title_x = 30
        title_y = bar_y + 15

        # Add subtle shadow for title
        draw.text((title_x + 2, title_y + 2), title_text, fill=(0, 0, 0, 100), font=title_font)
        draw.text((title_x, title_y), title_text, fill=secondary_color, font=title_font)

        # Add campaign message
        if message:
            # Wrap text if too long
            wrapped_message = self._wrap_text(message, message_font, width - 60)
            message_y = title_y + 45

            for line in wrapped_message:
                draw.text((title_x + 2, message_y + 2), line, fill=(0, 0, 0, 100), font=message_font)
                draw.text((title_x, message_y), line, fill=secondary_color, font=message_font)
                message_y += 25

        # Add decorative element
        self._add_decorative_elements(draw, width, height, primary_color)

        # Combine overlay with original image
        return Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')

    def _load_font(self, size: int) -> ImageFont.FreeTypeFont:
        """Load font with fallback to default"""
        try:
            # Try common font paths
            font_paths = [
                "/System/Library/Fonts/Arial.ttf",  # macOS
                "/Windows/Fonts/arial.ttf",         # Windows
                "/usr/share/fonts/truetype/arial.ttf",  # Linux
                "arial.ttf"
            ]

            for font_path in font_paths:
                try:
                    return ImageFont.truetype(font_path, size)
                except:
                    continue

            # Fallback to default
            return ImageFont.load_default()

        except Exception:
            return ImageFont.load_default()

    def _get_primary_color(self, brand_colors: List[str]) -> Tuple[int, int, int]:
        """Get primary brand color or default"""
        if brand_colors:
            try:
                color_hex = brand_colors[0].replace('#', '')
                r = int(color_hex[0:2], 16)
                g = int(color_hex[2:4], 16)
                b = int(color_hex[4:6], 16)
                return (r, g, b)
            except:
                pass

        # Default brand color (professional blue)
        return (70, 130, 180)

    def _draw_gradient_bar(self, draw: ImageDraw, width: int, y: int,
                          height: int, color: Tuple[int, int, int]):
        """Draw gradient background bar"""
        r, g, b = color

        for i in range(height):
            # Create gradient effect
            alpha = int(200 * (1 - i / height))  # Fade from solid to transparent
            gradient_color = (r, g, b, alpha)

            draw.rectangle(
                [(0, y + i), (width, y + i + 1)],
                fill=gradient_color
            )

    def _wrap_text(self, text: str, font: ImageFont, max_width: int) -> List[str]:
        """Wrap text to fit within specified width"""
        # Estimate characters per line
        avg_char_width = font.getbbox('A')[2]
        chars_per_line = max(1, max_width // avg_char_width)

        # Wrap text
        wrapper = textwrap.TextWrapper(width=chars_per_line)
        return wrapper.wrap(text)

    def _add_decorative_elements(self, draw: ImageDraw, width: int, height: int,
                               color: Tuple[int, int, int]):
        """Add subtle decorative elements"""
        # Add corner accent
        accent_size = 4
        r, g, b = color

        # Top-right accent
        draw.rectangle(
            [(width - 30, 20), (width - 20, 20 + accent_size)],
            fill=(r, g, b, 180)
        )

        # Bottom-left accent line
        draw.rectangle(
            [(20, height - 30), (100, height - 26)],
            fill=(r, g, b, 150)
        )

    def _enhance_image(self, img: Image) -> Image:
        """Apply basic image enhancements"""
        try:
            # Slightly enhance contrast and color
            enhancer = ImageEnhance.Contrast(img)
            img = enhancer.enhance(1.1)

            enhancer = ImageEnhance.Color(img)
            img = enhancer.enhance(1.05)

            return img

        except Exception as e:
            self.logger.warning(f"Image enhancement failed: {e}")
            return img

    def resize_for_aspect_ratio(self, image_path: str, aspect_ratio: str,
                               output_path: str) -> str:
        """Resize image to specific aspect ratio"""
        try:
            img = Image.open(image_path)
            target_size = self._get_target_size(aspect_ratio)

            # Resize maintaining quality
            img = img.resize(target_size, Image.Resampling.LANCZOS)

            # Save
            img.save(output_path, 'PNG', quality=95)
            return output_path

        except Exception as e:
            self.logger.error(f"Resize failed: {e}")
            raise

    def fix_aspect_ratio_compliance(self, image_path: str, aspect_ratio: str) -> str:
        """Fix aspect ratio compliance issues using precise cropping"""
        try:
            img = Image.open(image_path)
            width, height = img.size
            current_ratio = width / height

            # Define exact target ratios
            target_ratios = {
                "1:1": 1.0,
                "9:16": 9/16,  # 0.5625
                "16:9": 16/9   # 1.7777777...
            }

            if aspect_ratio not in target_ratios:
                self.logger.warning(f"Unknown aspect ratio: {aspect_ratio}")
                return image_path

            target_ratio = target_ratios[aspect_ratio]
            tolerance = 0.005  # 0.5% tolerance - match compliance checker

            # Check if fix is needed
            if abs(current_ratio - target_ratio) < tolerance:
                self.logger.debug(f"Aspect ratio already compliant: {current_ratio:.4f}")
                return image_path

            self.logger.info(f"Fixing aspect ratio: {current_ratio:.4f} → {target_ratio:.4f}")

            # Calculate new dimensions for center crop
            if aspect_ratio == "16:9":
                # Fix 1792x1024 (1.75) → 1792x1008 (1.778)
                new_height = int(width * 9 / 16)  # width * (9/16)
                if new_height > height:
                    # Width needs to be reduced instead
                    new_width = int(height * 16 / 9)
                    crop_left = (width - new_width) // 2
                    img = img.crop((crop_left, 0, crop_left + new_width, height))
                else:
                    # Height needs to be reduced (typical case)
                    crop_top = (height - new_height) // 2
                    img = img.crop((0, crop_top, width, crop_top + new_height))

            elif aspect_ratio == "9:16":
                # Fix for 9:16 - need to crop 1024x1792 to proper 9:16 ratio
                # For 9:16, width should be height * (9/16) = height * 0.5625
                new_width = int(height * 9 / 16)  # 1792 * 9/16 = 1008
                if new_width < width:
                    # Need to crop width (typical case: 1024 -> 1008)
                    crop_left = (width - new_width) // 2  # (1024-1008)/2 = 8
                    img = img.crop((crop_left, 0, crop_left + new_width, height))
                else:
                    # Need to crop height instead
                    new_height = int(width * 16 / 9)
                    crop_top = (height - new_height) // 2
                    img = img.crop((0, crop_top, width, crop_top + new_height))

            elif aspect_ratio == "1:1":
                # Make square by cropping to smallest dimension
                min_dimension = min(width, height)
                crop_left = (width - min_dimension) // 2
                crop_top = (height - min_dimension) // 2
                img = img.crop((crop_left, crop_top,
                              crop_left + min_dimension, crop_top + min_dimension))

            # Save the corrected image
            img.save(image_path, 'PNG', quality=95)

            # Verify the fix
            new_width, new_height = img.size
            new_ratio = new_width / new_height
            self.logger.info(f"Aspect ratio fixed: {new_width}x{new_height} = {new_ratio:.4f}")

            return image_path

        except Exception as e:
            self.logger.error(f"Aspect ratio fix failed: {e}")
            # Return original path if fix fails
            return image_path

    def crop_to_aspect_ratio(self, source_path: str, output_path: str, aspect_ratio: str) -> bool:
        """Crop master image to specific aspect ratio maintaining visual consistency"""
        try:
            img = Image.open(source_path)
            width, height = img.size

            # Define target ratios and exact compliant sizes
            target_specs = {
                "1:1": {"ratio": 1.0, "size": (1024, 1024)},        # 1.0000
                "9:16": {"ratio": 9/16, "size": (1008, 1792)},      # 0.5625 (corrected from 1024)
                "16:9": {"ratio": 16/9, "size": (1792, 1008)}       # 1.7778 (corrected from 1024)
            }

            if aspect_ratio not in target_specs:
                self.logger.error(f"Unsupported aspect ratio: {aspect_ratio}")
                return False

            target_ratio = target_specs[aspect_ratio]["ratio"]
            target_size = target_specs[aspect_ratio]["size"]

            # For square master image (1:1), crop to exact target dimensions
            if aspect_ratio == "1:1":
                # Already square, just resize to target
                img = img.resize(target_size, Image.Resampling.LANCZOS)

            elif aspect_ratio == "16:9":
                # Crop square to 16:9 ratio first, then resize to exact target
                # Calculate crop dimensions to get exact 16:9 ratio
                target_width, target_height = target_size

                # Crop from center to get 16:9 ratio
                # If we want final 1792x1024, work backwards from square source
                new_height = int(width * 9 / 16)  # width * (9/16) for 16:9 ratio
                crop_top = (height - new_height) // 2
                img = img.crop((0, crop_top, width, crop_top + new_height))

                # Now resize to exact target dimensions
                img = img.resize(target_size, Image.Resampling.LANCZOS)

            elif aspect_ratio == "9:16":
                # Crop square to 9:16 ratio first, then resize to exact target
                target_width, target_height = target_size

                # Crop from center to get 9:16 ratio
                # If we want final 1024x1792, work backwards from square source
                new_width = int(height * 9 / 16)  # height * (9/16) for 9:16 ratio
                crop_left = (width - new_width) // 2
                img = img.crop((crop_left, 0, crop_left + new_width, height))

                # Now resize to exact target dimensions
                img = img.resize(target_size, Image.Resampling.LANCZOS)

            # Ensure output directory exists
            output_path_obj = Path(output_path)
            output_path_obj.parent.mkdir(parents=True, exist_ok=True)

            # Save cropped image
            img.save(output_path, 'PNG', quality=95, optimize=True)

            # Verify final dimensions
            final_width, final_height = img.size
            final_ratio = final_width / final_height
            self.logger.debug(f"Final dimensions: {final_width}x{final_height} = {final_ratio:.4f}")

            self.logger.info(f"Cropped {source_path} to {aspect_ratio}: {output_path}")
            return True

        except Exception as e:
            self.logger.error(f"Crop to aspect ratio failed: {e}")
            return False

    def create_thumbnail(self, image_path: str, thumbnail_path: str,
                        size: Tuple[int, int] = (200, 200)) -> str:
        """Create thumbnail version of image"""
        try:
            img = Image.open(image_path)
            img.thumbnail(size, Image.Resampling.LANCZOS)

            thumbnail_path = Path(thumbnail_path)
            thumbnail_path.parent.mkdir(parents=True, exist_ok=True)

            img.save(thumbnail_path, 'PNG')
            return str(thumbnail_path)

        except Exception as e:
            self.logger.error(f"Thumbnail creation failed: {e}")
            raise