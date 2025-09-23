# GenFlow Creative Automation

Creative automation pipeline for social media campaigns using AI image generation.

## Setup

```bash
pip install -r requirements.txt
python genflow_cli.py --run inputs/sports_drink_campaign.json
```

## Usage

```bash
# Basic run
python genflow_cli.py --run inputs/sports_drink_campaign.json

# Use local diffusion
python genflow_cli.py --run inputs/organic_snacks_campaign.json --use-diffusion
```

## Structure

- `inputs/` - Campaign JSON files
- `outputs/` - Generated assets organized by campaign
- `src/` - Source code

## Output

Generates creative assets in 3 aspect ratios (1:1, 9:16, 16:9) with compliance checking and text overlays.
