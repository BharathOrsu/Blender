"""
main.py — Enhanced CLI for Live Story Animator.

Usage:
  python main.py --prompt "..." --image assets/reference.png [OPTIONS]

Options:
  --prompt      TEXT    Story prompt (required)
  --image       PATH    Reference image path (required)
  --duration    INT     Total duration in seconds (default: 20)
  --style       TEXT    Visual style: cinematic|anime|documentary|comic|dream
  --preset      TEXT    Scene preset: martial_arts|hero_journey|training_montage|custom
  --resolution  WxH     Output resolution (default: 1280x720)
  --fps         INT     Frame rate (default: 24)
  --no-crossfade        Disable crossfade transitions
  --title       TEXT    Optional animation title
  --scenes      PATH    Path to custom scenes JSON file (use with --preset custom)
  --output-dir  PATH    Output directory (default: ./output)
  --serve               Also start the web UI after rendering
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Ensure the package root is on the path when run directly
sys.path.insert(0, str(Path(__file__).parent))

from core.animator import (
    CAMERA_MOTIONS, PRESET_SCENES, STYLE_FILTERS,
    build_story, render_animation,
)

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
    from rich.table import Table
    from rich import print as rprint
    HAS_RICH = True
    console = Console()
except ImportError:
    HAS_RICH = False


def progress_cb(msg: str):
    if HAS_RICH:
        if msg.startswith("[SCENE"):
            console.print(f"[bold cyan]{msg}[/bold cyan]")
        elif "Done ✓" in msg:
            console.print(f"[bold green]{msg}[/bold green]")
        elif msg.startswith("$ "):
            console.print(f"[dim]{msg[:100]}[/dim]")
        elif "frame=" in msg or "time=" in msg:
            # FFmpeg progress — print on same line
            console.print(f"[yellow]{msg[:90]}[/yellow]", end="\r")
        elif "error" in msg.lower():
            console.print(f"[bold red]{msg}[/bold red]")
        else:
            console.print(msg)
    else:
        print(msg, flush=True)


def main():
    parser = argparse.ArgumentParser(
        description="Live Story Animator — turn images into animated stories",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--prompt",      required=True,  help="Story prompt")
    parser.add_argument("--image",       required=True,  help="Reference image path")
    parser.add_argument("--duration",    type=int, default=20, help="Duration in seconds")
    parser.add_argument("--style",       default="cinematic",
                        choices=list(STYLE_FILTERS.keys()), help="Visual style")
    parser.add_argument("--preset",      default="martial_arts",
                        choices=list(PRESET_SCENES.keys()), help="Scene preset")
    parser.add_argument("--resolution",  default="1280x720", help="Output resolution WxH")
    parser.add_argument("--fps",         type=int, default=24, help="Frame rate")
    parser.add_argument("--no-crossfade", action="store_true", help="Disable crossfade")
    parser.add_argument("--title",       default=None, help="Animation title")
    parser.add_argument("--scenes",      default=None, help="Path to custom scenes JSON")
    parser.add_argument("--output-dir",  default=None, help="Output directory (default: ./output)")
    parser.add_argument("--serve",       action="store_true", help="Start web UI after render")
    args = parser.parse_args()

    root      = Path(__file__).parent
    image_path = Path(args.image)
    if not image_path.exists():
        print(f"ERROR: Image not found: {image_path}", file=sys.stderr)
        sys.exit(1)

    output_dir = Path(args.output_dir) if args.output_dir else root / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load custom scenes
    custom_scenes = None
    if args.preset == "custom":
        if not args.scenes:
            print("ERROR: --scenes <file.json> required when --preset custom", file=sys.stderr)
            sys.exit(1)
        custom_scenes = json.loads(Path(args.scenes).read_text())

    if HAS_RICH:
        console.print(Panel.fit(
            f"[bold]Live Story Animator[/bold]\n"
            f"[cyan]Prompt:[/cyan]     {args.prompt[:70]}\n"
            f"[cyan]Image:[/cyan]      {image_path}\n"
            f"[cyan]Style:[/cyan]      {args.style}\n"
            f"[cyan]Preset:[/cyan]     {args.preset}\n"
            f"[cyan]Duration:[/cyan]   {args.duration}s\n"
            f"[cyan]Resolution:[/cyan] {args.resolution} @ {args.fps}fps\n"
            f"[cyan]Crossfade:[/cyan]  {not args.no_crossfade}",
            title="🎬 Configuration",
            border_style="bright_blue",
        ))
    else:
        print(f"\n=== Live Story Animator ===")
        print(f"Prompt:     {args.prompt}")
        print(f"Image:      {image_path}")
        print(f"Style:      {args.style}")
        print(f"Preset:     {args.preset}")
        print(f"Duration:   {args.duration}s")
        print(f"Resolution: {args.resolution} @ {args.fps}fps")
        print(f"Crossfade:  {not args.no_crossfade}\n")

    story = build_story(
        prompt=args.prompt,
        image_path=str(image_path),
        duration=args.duration,
        style=args.style,
        preset=args.preset,
        custom_scenes=custom_scenes,
        title=args.title,
    )

    result = render_animation(
        story=story,
        output_dir=output_dir,
        resolution=args.resolution,
        fps=args.fps,
        crossfade=not args.no_crossfade,
        progress_cb=progress_cb,
    )

    if HAS_RICH:
        tbl = Table(title="Render Results", border_style="bright_blue")
        tbl.add_column("Output", style="cyan")
        tbl.add_column("Path", style="green")
        tbl.add_row("Final Video",     result["final_video"])
        tbl.add_row("Story JSON",      result["story_json"])
        tbl.add_row("Storyboard JSON", result["storyboard_json"])
        for i, c in enumerate(result["clips"], 1):
            tbl.add_row(f"Clip {i}", c)
        console.print(tbl)
        console.print(f"\n✅ [bold green]Done![/bold green] Final video → [yellow]{result['final_video']}[/yellow]\n")
    else:
        print("\n=== Done! ===")
        print(f"Final video:  {result['final_video']}")
        print(f"Story JSON:   {result['story_json']}")
        print(f"Storyboard:   {result['storyboard_json']}")

    if args.serve:
        print("\nStarting web UI…")
        import subprocess
        subprocess.run([sys.executable, str(root / "app.py")])


if __name__ == "__main__":
    main()
