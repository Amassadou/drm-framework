"""
DRM Framework CLI — batch operations via command line.

Usage:
    python cli.py protect image.png
    python cli.py verify <cid>
    python cli.py register <cid> <hash>
"""
import typer
import asyncio
import time
from threading import Thread
from pathlib import Path
from rich.console import Console
from rich.table import Table

app = typer.Typer(name="drm", help="DRM Framework CLI")
console = Console()


def _blockchain_is_configured() -> bool:
    from core.config import get_settings

    settings = get_settings()
    return bool(settings.PRIVATE_KEY and settings.CONTRACT_ADDRESS)


def _run_async(coro):
    """Run a coroutine from sync CLI code, even if an event loop already exists."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    result: dict[str, object] = {}
    error: dict[str, BaseException] = {}

    def runner() -> None:
        try:
            result["value"] = asyncio.run(coro)
        except BaseException as exc:  # pragma: no cover - thread handoff
            error["exc"] = exc

    thread = Thread(target=runner, daemon=True)
    thread.start()
    thread.join()

    if "exc" in error:
        raise error["exc"]
    return result["value"]


@app.command()
def protect(
    image_path: Path = typer.Argument(..., help="Path to image file"),
    model: str = typer.Option("resnet50", help="ResNet model: resnet50 or resnet101"),
    alpha: float = typer.Option(0.005, help="Watermark embedding strength"),
    skip_ipfs: bool = typer.Option(False, help="Skip IPFS upload"),
    skip_blockchain: bool = typer.Option(False, help="Skip blockchain registration"),
):
    """Full DRM protection pipeline on a local image."""
    from watermarking.fwht import embed_watermark
    from ai.resnet_analyzer import analyze_image

    if not image_path.exists():
        console.print(f"[red]File not found: {image_path}[/red]")
        raise typer.Exit(1)

    image_bytes = image_path.read_bytes()
    console.print(f"\n[bold]🛡️ DRM Protection Pipeline[/bold]\n")

    # Step 1: Watermark
    with console.status("Embedding FWHT watermark..."):
        wm_key = f"drm-cli-{int(time.time())}"
        wm_bytes, metrics = embed_watermark(image_bytes, wm_key, alpha=alpha)

    out_path = image_path.parent / f"drm_{image_path.name}"
    out_path.write_bytes(wm_bytes)
    console.print(f"[green]✅ Step 1 — Watermark:[/green] PSNR={metrics['psnr_db']} dB, NC={metrics['nc']}")
    console.print(f"   Saved: {out_path}")

    # Step 2: AI Analysis
    with console.status("Analyzing with ResNet..."):
        ai_result = analyze_image(wm_bytes, model)
    console.print(f"[green]✅ Step 2 — AI Hash:[/green] {ai_result['watermarkHash'][:32]}...")

    # Step 3: IPFS
    if not skip_ipfs:
        from ipfs.pinata_client import get_pinata_client
        try:
            with console.status("Uploading to IPFS via Pinata..."):
                pinata = get_pinata_client()
                ipfs_result = _run_async(pinata.pin_file(wm_bytes, out_path.name))
        except ValueError as exc:
            if "PINATA_JWT" in str(exc):
                console.print("[red]❌ Step 3 — IPFS upload failed[/red]")
                console.print("   Set `PINATA_JWT` in `.env`, or rerun with `--skip-ipfs`.")
                raise typer.Exit(1)
            console.print(f"[red]❌ Step 3 — IPFS upload failed:[/red] {exc}")
            raise typer.Exit(1)
        except Exception as exc:
            console.print(f"[red]❌ Step 3 — IPFS upload failed:[/red] {exc}")
            raise typer.Exit(1)
        console.print(f"[green]✅ Step 3 — IPFS CID:[/green] {ipfs_result['cid']}")
    else:
        ipfs_result = {"cid": "skipped"}
        console.print("[yellow]⏭️ Step 3 — IPFS skipped[/yellow]")

    # Step 4: Blockchain
    blockchain_skipped_reason: str | None = None
    if not skip_blockchain and ipfs_result["cid"] != "skipped":
        if not _blockchain_is_configured():
            blockchain_skipped_reason = "Missing `PRIVATE_KEY` or `CONTRACT_ADDRESS` in `.env`."
        else:
            from blockchain.web3_client import get_blockchain_client
            try:
                with console.status("Registering on blockchain..."):
                    bc = get_blockchain_client()
                    bc_result = bc.register_asset(ipfs_result["cid"], ai_result["watermarkHash"])
            except ValueError as exc:
                console.print(f"[red]❌ Step 4 — Blockchain registration failed:[/red] {exc}")
                console.print("   Set blockchain values in `.env`, or rerun with `--skip-blockchain`.")
                raise typer.Exit(1)
            except Exception as exc:
                console.print(f"[red]❌ Step 4 — Blockchain registration failed:[/red] {exc}")
                raise typer.Exit(1)
            console.print(f"[green]✅ Step 4 — TX:[/green] {bc_result['tx_hash']}")
    if skip_blockchain or ipfs_result["cid"] == "skipped" or blockchain_skipped_reason:
        console.print("[yellow]⏭️ Step 4 — Blockchain skipped[/yellow]")
        if blockchain_skipped_reason:
            console.print(f"   {blockchain_skipped_reason}")

    # Summary
    table = Table(title="DRM Protection Summary")
    table.add_column("Field", style="bold")
    table.add_column("Value")
    table.add_row("PSNR", f"{metrics['psnr_db']} dB")
    table.add_row("NC", str(metrics['nc']))
    table.add_row("WatermarkHash", ai_result['watermarkHash'])
    table.add_row("CID", ipfs_result.get('cid', 'N/A'))
    table.add_row("Output", str(out_path))
    console.print(table)


@app.command()
def verify(cid: str = typer.Argument(..., help="IPFS CID to verify")):
    """Verify DRM rights for a CID on the blockchain."""
    from blockchain.web3_client import get_blockchain_client
    bc = get_blockchain_client()
    asset = bc.get_asset_by_cid(cid)
    if asset:
        console.print(f"[green]✅ Asset found[/green]")
        console.print(f"  Owner: {asset['owner']}")
        console.print(f"  Hash:  {asset['watermarkHash']}")
        console.print(f"  Time:  {asset['timestamp']}")
    else:
        console.print(f"[red]❌ No asset found for CID: {cid}[/red]")


@app.command()
def register(
    cid: str = typer.Argument(...),
    watermark_hash: str = typer.Argument(...),
):
    """Manually register an asset on the blockchain."""
    from blockchain.web3_client import get_blockchain_client
    bc = get_blockchain_client()
    result = bc.register_asset(cid, watermark_hash)
    console.print(f"[green]✅ Registered — TX: {result['tx_hash']}[/green]")


if __name__ == "__main__":
    app()
