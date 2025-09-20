#!/usr/bin/env python3
"""
GenFlow Creative Automation Pipeline - CLI Entry Point
"""

import click

@click.command()
@click.option('--brief', '-b', type=click.Path(exists=True), help='Path to campaign brief JSON')
@click.option('--output-dir', '-o', default='./outputs', help='Output directory')
@click.option('--verbose', '-v', is_flag=True, help='Verbose output')
def main(brief, output_dir, verbose):
    """GenFlow Creative Automation Pipeline"""
    click.echo("GenFlow POC - Coming soon!")
    
if __name__ == '__main__':
    main()
