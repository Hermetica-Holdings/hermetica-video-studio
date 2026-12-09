"""Start the browser studio or render the same project from a local script."""

import argparse
import sys
import threading
import webbrowser
from pathlib import Path

from .project import PHOTO_MOTION, SIZES, STYLES, VOICES, Project, demo_script


def main():
    cli = argparse.ArgumentParser(
        prog="hermetica-video",
        description="Produce a narrated film locally from a script and photographs.",
    )
    sub = cli.add_subparsers(dest="command", required=True)
    studio = sub.add_parser("studio", help="Open the local photo and script editor")
    studio.add_argument("--port", type=int, default=7864)
    studio.add_argument("--library", type=Path)
    studio.add_argument("--no-browser", action="store_true")
    sub.add_parser(
        "voices", help="Download and verify the open narrator for offline use"
    )
    animate = sub.add_parser(
        "animate", help="Turn a single photograph into a silent, looping video"
    )
    animate.add_argument("photo", type=Path)
    animate.add_argument(
        "--motion", choices=("portrait", "water", "brush"), default="portrait"
    )
    animate.add_argument(
        "--brush",
        nargs=5,
        type=float,
        metavar=("X", "Y", "TO_X", "TO_Y", "RADIUS"),
        help="Brush coordinates and radius as fractions from 0 to 1",
    )
    animate.add_argument("--seconds", type=int, default=4)
    animate.add_argument("--crop", choices=("auto", "center"), default="auto")
    animate.add_argument(
        "--waterline",
        type=float,
        default=0.55,
        help="Fraction of image height where the water begins",
    )
    animate.add_argument(
        "--quality", choices=("preview", "720p", "1080p"), default="720p"
    )
    animate.add_argument("--out", type=Path, required=True)
    drawing = sub.add_parser(
        "draw", help="Generate an original image from a text prompt"
    )
    drawing.add_argument("prompt")
    drawing.add_argument(
        "--model", default="", help="Optional locally installed Ollama GGUF model"
    )
    drawing.add_argument("--out", required=True, type=Path)
    for name in ("render", "demo"):
        p = sub.add_parser(
            name,
            help="Render a film folder"
            if name == "render"
            else "Render the complete example film",
        )
        if name == "render":
            p.add_argument("script", type=Path)
            p.add_argument("--title", required=True)
        p.add_argument("--media", type=Path, nargs="*", default=[])
        p.add_argument("--photo-motion", choices=PHOTO_MOTION, default="camera")
        p.add_argument("--out", required=True, type=Path)
        p.add_argument("--quality", choices=SIZES, default="1080p")
        p.add_argument("--style", choices=STYLES, default="cinematic")
        p.add_argument("--voice", choices=VOICES, default="bf_emma")
        p.add_argument("--speed", type=float, default=1.0)
        p.add_argument("--prompt", default="")
        p.add_argument(
            "--illustrator-model",
            default="",
            help="Optional local Ollama model for illustrated films",
        )
        p.add_argument("--no-music", action="store_true")
        p.add_argument("--burn-captions", action="store_true")
    args = cli.parse_args()
    if args.command == "studio":
        import uvicorn

        from .studio import create_app

        if not 1 <= args.port <= 65535:
            cli.error("Port must be between 1 and 65535.")
        if not args.no_browser:
            threading.Timer(
                1.2, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")
            ).start()
        uvicorn.run(create_app(args.library), host="127.0.0.1", port=args.port)
    elif args.command == "animate":
        from .motion import animate_photo

        try:
            animate_photo(
                args.photo,
                args.out,
                mode=args.motion,
                seconds=args.seconds,
                crop=args.crop,
                waterline=args.waterline,
                quality=args.quality,
                **({"brush": args.brush} if args.brush else {}),
                progress=lambda m, f: print(
                    f"{f:5.1%}  {m}", file=sys.stderr, flush=True
                ),
            )
            print(args.out.resolve())
        except (OSError, RuntimeError, ValueError) as exc:
            cli.exit(1, f"Animation failed: {exc}\n")
    elif args.command == "draw":
        from .illustrator import model_plate
        from .motifs import compose

        if args.out.suffix.lower() != ".png":
            cli.error("Choose a .png output filename.")
        if args.out.exists():
            cli.error("Choose a new output filename.")
        try:
            art = (
                model_plate(args.prompt, (1920, 1080), "", args.model)
                if args.model
                else compose(args.prompt, (1920, 1080))
            )
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("xb") as stream:
                art.save(stream, format="PNG")
            print(args.out.resolve())
        except (OSError, ValueError) as exc:
            cli.exit(1, f"Drawing failed: {exc}\n")
    elif args.command == "voices":
        from .voice import ensure_models

        print(ensure_models(progress=lambda m, _: print(m, flush=True)))
    else:
        from .render import render

        try:
            demo = args.command == "demo"
            project = Project(
                "Every God Needs a Human" if demo else args.title,
                demo_script() if demo else args.script.read_text(encoding="utf-8"),
                args.style,
                args.voice,
                args.speed,
                args.quality,
                not args.no_music,
                args.burn_captions,
                args.prompt,
                args.illustrator_model,
                args.photo_motion,
            )
            details = render(
                project,
                args.media,
                args.out,
                lambda m, x: print(f"{x:5.1%}  {m}", file=sys.stderr, flush=True),
            )
            print(
                f"{args.out.resolve() / 'film.mp4'} ({details['duration_seconds']:.1f} seconds)"
            )
        except (OSError, ValueError, RuntimeError) as exc:
            cli.exit(1, f"Render failed: {exc}\n")


if __name__ == "__main__":
    main()
