#!/usr/bin/env python3

import click
import json
import sys
from pathlib import Path
from datetime import datetime
import logging

from src.models.campaign_models import CampaignBrief, AspectRatio, load_campaign
from src.processors.image_processor import ImageProcessor
from src.validators.compliance_checker import ComplianceChecker
from src.utils.logger import setup_logger, RequestIDFilter
from src.utils.cache import CacheManager
from src.utils.file_manager import FileManager
from src.utils.helpers import create_request_id, format_duration, calculate_cost_estimate
from src.utils.html_generator import HTMLGenerator
from src.config import Config

Config.ensure_directories()


@click.command()
@click.option('--run', '-r', type=click.Path(exists=True),
              required=True, help='Path to campaign JSON file')
@click.option('--output-dir', '-o', default='./outputs',
              help='Output directory')
@click.option('--verbose', '-v', is_flag=True, help='Verbose output')
@click.option('--no-cache', is_flag=True, help='Disable cache')
@click.option('--use-diffusion', is_flag=True, help='Use local Stable Diffusion instead of OpenAI')
def main(run, output_dir, verbose, no_cache, use_diffusion):
    request_id = create_request_id()
    logger = setup_logger("genflow", Config.LOG_DIR, "DEBUG" if verbose else "INFO")
    logger.addFilter(RequestIDFilter(request_id))

    start_time = datetime.now()

    click.echo("🚀 Starting GenFlow Creative Automation Pipeline")
    click.echo(f"📋 Request ID: {request_id}")

    try:
        config_issues = Config.validate_config()
        if config_issues:
            click.echo("⚠️  Configuration Issues:")
            for issue in config_issues:
                click.echo(f"   - {issue}")

            if not Config.OPENAI_API_KEY and not use_diffusion:
                click.echo("🔧 Will use local Diffusion generator due to missing API key")

        logger.info(f"Loading campaign from {run}")
        campaign = load_campaign(run)
        logger.info(f"✅ Loaded campaign: {campaign.campaign_id}")

        click.echo(f"📊 Campaign: {campaign.campaign_id}")
        click.echo(f"🎯 Products: {len(campaign.products)}")
        click.echo(f"📐 Aspect Ratios: 3 (1:1, 9:16, 16:9)")

        cache_manager = None if no_cache else CacheManager(Config.CACHE_DIR, Config.CACHE_TTL_HOURS)

        generators = []

        # Primary: OpenAI DALL-E 3 (unless diffusion explicitly requested)
        if not use_diffusion and Config.OPENAI_API_KEY and Config.OPENAI_API_KEY != "your_openai_api_key_here":
            try:
                from src.generators.openai_generator import OpenAIImageGenerator
                openai_gen = OpenAIImageGenerator(
                    Config.OPENAI_API_KEY,
                    Config.get_temp_dir(),
                    cache_manager
                )
                generators.append(openai_gen)
                click.echo("🎨 Primary: OpenAI DALL-E 3 generator")
            except (ImportError, TypeError, Exception) as e:
                click.echo(f"⚠️ OpenAI setup failed ({type(e).__name__}), will use fallback")
                if verbose:
                    click.echo(f"   Error: {str(e)}")

        # Fallback: Stable Diffusion (always add to ensure we have a working generator)
        try:
            from src.generators.diffusion_generator import DiffusionGenerator
            diffusion_gen = DiffusionGenerator(Config.get_temp_dir(), cache_manager)
            generators.append(diffusion_gen)

            if use_diffusion:
                click.echo("🎨 Primary: Stable Diffusion generator (requested)")
            elif len(generators) == 1:
                click.echo("🎨 Primary: Stable Diffusion generator (fallback)")
            else:
                click.echo("🎨 Fallback: Stable Diffusion generator")

            try:
                import torch
                from diffusers import StableDiffusionPipeline
                click.echo("   ℹ️ First generation will be slower due to model loading")
            except ImportError:
                click.echo("   ℹ️ Creating enhanced placeholder images")
        except (ImportError, Exception) as e:
            click.echo(f"❌ Diffusion setup failed: {str(e)}")
            if not generators:
                click.echo("   No generators available")
                sys.exit(1)


        processor = ImageProcessor()
        checker = ComplianceChecker()

        results = {
            "campaign_id": campaign.campaign_id,
            "request_id": request_id,
            "started_at": start_time.isoformat(),
            "products": {},
            "summary": {
                "total_generated": 0,
                "cached": 0,
                "failed": 0,
                "compliance_passed": 0,
                "compliance_failed": 0
            },
            "api_calls": {},
            "performance": {}
        }

        # Process each product
        aspect_ratios = ["1:1", "9:16", "16:9"]
        total_tasks = len(campaign.products) * len(aspect_ratios)
        current_task = 0

        click.echo(f"\n🔄 Processing {total_tasks} creative assets...")

        for product in campaign.products:
            click.echo(f"\n📦 Product: {product.name}")
            logger.info(f"Processing product: {product.name}")

            product_results = {"assets": {}, "compliance": {}}

            for ratio in aspect_ratios:
                current_task += 1
                click.echo(f"   [{current_task}/{total_tasks}] Generating {ratio}...")

                logger.info(f"Generating {ratio} for {product.name}")

                # Try generators in order
                generation_result = None
                for generator in generators:
                    generation_result = generator.generate(product, campaign, ratio)

                    # Track API calls
                    provider = generation_result.provider
                    if provider not in results["api_calls"]:
                        results["api_calls"][provider] = 0

                    if not generation_result.cached:
                        results["api_calls"][provider] += 1

                    if generation_result.success:
                        break
                    else:
                        logger.warning(f"{provider} failed: {generation_result.error_message}")

                if generation_result and generation_result.success:
                    # Create output path
                    output_path = FileManager.create_output_path(
                        campaign.campaign_id,
                        product.name,
                        ratio,
                        Path(output_dir)
                    )

                    filename = FileManager.generate_filename(product.name, ratio)
                    final_path = output_path / filename

                    # Process image (add text overlay, branding)
                    try:
                        processed_path = processor.process_image(
                            generation_result.image_path,
                            str(final_path),
                            campaign.campaign_message,
                            product.name,
                            ratio,
                            product.brand_colors
                        )

                        # Compliance check
                        compliance = checker.check_image_compliance(
                            processed_path,
                            product.name,
                            campaign.campaign_message,
                            product.brand_colors
                        )

                        # Fix compliance issues if needed
                        if not compliance.passed or compliance.warnings:
                            # Check for aspect ratio issues
                            aspect_ratio_warnings = [w for w in compliance.warnings
                                                   if "aspect ratio" in w.lower()]
                            if aspect_ratio_warnings:
                                logger.info(f"Fixing aspect ratio compliance for {product.name} - {ratio}")
                                processed_path = processor.fix_aspect_ratio_compliance(
                                    processed_path, ratio
                                )

                                # Re-run compliance check after fix
                                compliance = checker.check_image_compliance(
                                    processed_path,
                                    product.name,
                                    campaign.campaign_message,
                                    product.brand_colors
                                )

                        # Store results
                        product_results["assets"][ratio] = {
                            "path": processed_path,
                            "provider": generation_result.provider,
                            "cached": generation_result.cached,
                            "generation_time": generation_result.generation_time
                        }

                        product_results["compliance"][ratio] = {
                            "passed": compliance.passed,
                            "warnings": compliance.warnings,
                            "errors": compliance.errors,
                            "checks_performed": compliance.checks_performed
                        }

                        # Update summary
                        results["summary"]["total_generated"] += 1
                        if generation_result.cached:
                            results["summary"]["cached"] += 1

                        if compliance.passed:
                            results["summary"]["compliance_passed"] += 1
                        else:
                            results["summary"]["compliance_failed"] += 1

                        # Status feedback
                        status = "✅" if compliance.passed else "⚠️"
                        cached_indicator = " (cached)" if generation_result.cached else ""
                        click.echo(f"      {status} {ratio} completed{cached_indicator}")

                        if compliance.warnings:
                            for warning in compliance.warnings[:2]:  # Show first 2 warnings
                                click.echo(f"         ⚠️ {warning}")

                        logger.info(f"Successfully generated {ratio} for {product.name}")

                    except Exception as e:
                        logger.error(f"Processing failed for {ratio}: {e}")
                        click.echo(f"      ❌ {ratio} processing failed")
                        results["summary"]["failed"] += 1
                else:
                    logger.error(f"Failed to generate {ratio} for {product.name}")
                    click.echo(f"      ❌ {ratio} generation failed")
                    results["summary"]["failed"] += 1

            results["products"][product.name] = product_results

        # Finalize results
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()

        results["completed_at"] = end_time.isoformat()
        results["duration_seconds"] = duration
        results["performance"] = {
            "total_duration": format_duration(duration),
            "avg_time_per_asset": format_duration(duration / max(total_tasks, 1)),
            "cache_hit_rate": results["summary"]["cached"] / max(results["summary"]["total_generated"], 1)
        }

        # Cost estimation
        if results["api_calls"]:
            cost_estimate = calculate_cost_estimate(results["api_calls"])
            results["cost_estimate"] = cost_estimate

        # Save results
        FileManager.save_campaign_results(
            campaign.campaign_id,
            results,
            Path(output_dir)
        )

        # Create summary
        summary_text = FileManager.create_campaign_summary(campaign.campaign_id, Path(output_dir))

        # Generate HTML preview
        html_path = HTMLGenerator.generate_campaign_preview(campaign.campaign_id, results, Path(output_dir))

        # Final output
        click.echo("\n" + "="*60)
        click.echo("🎉 GENERATION COMPLETE")
        click.echo("="*60)
        click.echo(f"📊 Campaign: {campaign.campaign_id}")
        click.echo(f"⏱️  Duration: {format_duration(duration)}")
        click.echo(f"✅ Generated: {results['summary']['total_generated']}")
        click.echo(f"💾 Cached: {results['summary']['cached']}")
        click.echo(f"❌ Failed: {results['summary']['failed']}")
        click.echo(f"✔️  Compliance Passed: {results['summary']['compliance_passed']}")
        click.echo(f"⚠️  Compliance Issues: {results['summary']['compliance_failed']}")

        if results.get("cost_estimate"):
            cost = results["cost_estimate"]["total_estimated_cost"]
            click.echo(f"💰 Estimated Cost: ${cost:.4f}")

        output_path = Path(output_dir) / campaign.campaign_id
        click.echo(f"\n📁 Results saved to: {output_path}")
        click.echo(f"📋 Summary: {output_path / 'campaign_summary.txt'}")
        click.echo(f"📄 Details: {output_path / 'campaign_results.json'}")
        click.echo(f"🌐 HTML Preview: {output_path / 'index.html'}")

        # Cache stats
        if cache_manager and not no_cache:
            cache_stats = cache_manager.get_stats()
            click.echo(f"\n💾 Cache: {cache_stats['valid_entries']} valid entries")

        logger.info("Pipeline completed successfully")

    except KeyboardInterrupt:
        click.echo("\n⏹️  Pipeline interrupted by user")
        sys.exit(1)

    except Exception as e:
        logger.error(f"Pipeline failed: {str(e)}", exc_info=True)
        click.echo(f"\n❌ Error: {str(e)}")
        click.echo("Check logs for detailed error information")
        sys.exit(1)


if __name__ == "__main__":
    main()
