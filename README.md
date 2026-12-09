# Hermetica Video Studio

Make a complete narrated YouTube film from a script and photographs on your own computer. Drop in your pictures, paste every paragraph and click **Render film**. The local narrator reads the script to the end. The edit follows the measured speech, so a longer script produces a longer video. No account, paid API or GPU is required for the default editor.

[Download the example film, *Every God Needs a Human*](https://github.com/Hermetica-Holdings/hermetica-video-studio/releases/tag/v0.1.0) · [Media and model licences](MEDIA.md)

![Opening frame of Every God Needs a Human](src/hermetica_video/assets/web/poster.jpg)

## Open the editor

Install [uv](https://docs.astral.sh/uv/getting-started/installation/). Clone or download this repository. On macOS, double-click **Open Studio.command**. On macOS, Windows or Linux, run the following in the repository folder.

```sh
uv run --frozen hermetica-video studio
```

Open **http://127.0.0.1:7864** in your browser. The first setup installs the open-source software. The first narration downloads two public voice files, about 121 MB in total, and verifies their SHA-256 digests. To prepare the voice in advance, run `uv run --frozen hermetica-video voices`. Once installed, the editor, narration, footage, music and built-in illustrations work offline.

1. Enter a title and paste your full English script. Blank lines separate passages.
2. Drop in JPEG, HEIC, PNG, WebP or TIFF photos, or MP4, MOV or WebM clips. Use the arrows to change their order. If you supply one picture per paragraph, the cuts follow those paragraphs. Other photo sequences repeat in order as the narration continues.
3. Choose a narrator and a resolution. **1080p** is the default YouTube export. **480p** is a faster draft. Choose **2160p** for a 4K frame when your source material supports it.
4. Click **Render film**. Download the MP4, timed SRT subtitles and suggested description with credits. During an active render you can close the browser tab and return on the same device. Keep the local studio process running until the film is ready.

Uploads, scripts and exports stay on the computer running the studio. It listens on loopback. The web editor keeps completed projects under `~/Movies/Hermetica Video Studio`. Give `studio --library DIRECTORY` to choose another destination. The screen shows the sample excerpt until your own render finishes.

## Choose a visual style

| Style | What you get |
| --- | --- |
| Photo essay | Your photos and clips in the selected order with slow camera moves. Portrait photos keep their subjects in frame. A selection of open museum photographs is available when you supply none. |
| Archive cinema | Your own media when supplied. With no uploads, the editor cuts between real observatory time-lapses, public-domain artwork and illustrated scenes chosen from the script. |
| Generated illustrations | Original illustrated landscapes, streets, rivers, objects and abstract compositions generated locally from text. Visual direction controls the scene and palette. An optional locally installed Ollama model can choose and compose illustrated subjects for each shot. |

Generated illustrations have a cut-paper, motion-graphics style. For a specific photographic subject, provide your own photograph or clip. The full example is an original fictional story written for this release. Its archival images illustrate the story.

## Render from a file

```sh
uv run --frozen hermetica-video render my-script.txt --title "My film" --media first.jpg second.heic --style photos --quality 1080p --out renders/my-film
uv run --frozen hermetica-video demo --out renders/every-god-needs-a-human
```

The output folder must be new. A successful run publishes the complete package together. It includes `film.mp4`, `captions.srt`, `transcript.txt`, `poster.jpg`, `youtube-description.txt` and `production.json`. The production record includes the actual speech times, frame boundaries, source credits and MP4 checksum. The film uses H.264, 24 progressive frames per second, stereo AAC at 48 kHz and an embedded English subtitle track. Add `--burn-captions` for visible captions or `--no-music` for voice only.

## Generate a visual from a prompt

```sh
uv run --frozen hermetica-video draw "A copper moon above a blue river" --out river.png
```

To let an open local language model compose a cut-paper scene, start [Ollama](https://ollama.com/) with a locally installed model. For example, `ollama pull qwen2.5:0.5b` installs the Apache-2.0 [Qwen2.5 0.5B model](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct). The renderer checks for a local GGUF model and sends prompts to loopback only.

```sh
uv run --frozen hermetica-video draw "An ochre sailboat under a pale moon" --model qwen2.5:0.5b --out sailboat.png
uv run --frozen hermetica-video render my-script.txt --title "Moon passage" --style illustrated --prompt "Blue river at night" --illustrator-model qwen2.5:0.5b --out renders/moon-passage
```

The built-in programme has no model download for visual generation. The optional Ollama path arranges subjects from the illustrated library. Both produce original PNGs that can be used as photo inputs.

## Verify a build

```sh
uv sync --frozen
uv run pytest -q
uv run hermetica-video render examples/first-film.txt --title "A small film" --media src/hermetica_video/assets/media/stele.jpg src/hermetica_video/assets/media/bridge.jpg --quality preview --style photos --out renders/check
uv run python tests/inspect_export.py renders/check
```

The verifier independently decodes the video and audio, checks frame and subtitle timing, and confirms that the complete script made it through the export. Runtime depends on script length, source material, resolution and the computer. The supplied English narrator supports American and British voices.

## Licences

The studio code is MIT licensed. The original example story, score, illustrations and edited film are offered under CC BY 4.0. Imported material keeps its own terms. When publishing your own video, use the supplied credits for included assets and add credits for media you supplied. [Full credits and source links](MEDIA.md)
