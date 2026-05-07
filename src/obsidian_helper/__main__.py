import click

@click.group()
def cli():
    pass

@cli.command()
@click.option("--full", is_flag=True, help="Reprocess every note, ignoring state.")
@click.option("--dry-run", is_flag=True, help="Print planned changes; write nothing.")
@click.option("--config", "config_path", default="config.yaml", show_default=True)
def sync(full: bool, dry_run: bool, config_path: str):
    """Sync the vault: scan, analyze changed notes, write synthesis."""
    click.echo(f"sync (full={full}, dry_run={dry_run}, config={config_path})")

if __name__ == "__main__":
    cli()
