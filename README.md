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

## Animate a still photo

Open **Animate a photo**, choose a picture or **Use sample photo**, and select a movement. Click **Animate photo** to render a silent, looping H.264 MP4. Use **Add to my film** to put it into the current script and photo sequence. The original picture and script stay on your computer.

| Movement | What moves | How to direct it |
| --- | --- | --- |
| Portrait | LivePortrait generates a head turn and a blink from one still. The surroundings stay steady. | Use a clear, roughly front-facing face. Automatic framing selects the main face. For a stylised face the detector misses, crop your image around the head and choose **Centre crop**. |
| Water | A wave pattern moves the surface in the picture. | Set the waterline on the preview. The area above the line stays still. |
| Motion brush | A selected part of the picture moves along your arrow, then returns. | Drag from the subject to its destination and size the brush. Short strokes work well for fabric, leaves and illustrated details. |

The single-photo editor offers 2 to 8 second loops at 480p, 720p or 1080p. The command line also accepts lengths up to 12 seconds. Portrait synthesis runs on CPU. Its first use downloads **538 MB** of checksum-verified MIT-licensed model files. Water and brush motion work immediately with no model download. Portraits render a 512-pixel face region inside the chosen output resolution.

For a **full narrated film**, upload photos in the film editor, paste the script and set **Motion for uploaded photos**. The selected movement applies to each still and loops for the length of its passage. Existing video clips keep their original movement. To mix styles or draw a different arrow for each picture, create the individual clips first and use **Add to my film**. [Download the animated statue and narrated excerpt](https://github.com/Hermetica-Holdings/hermetica-video-studio/releases/tag/v0.2.0)

```sh
uv run --frozen hermetica-video animate portrait.jpg --motion portrait --seconds 4 --quality 1080p --out portrait-motion.mp4
uv run --frozen hermetica-video animate river.jpg --motion water --waterline 0.58 --out river-motion.mp4
uv run --frozen hermetica-video animate sail.jpg --motion brush --brush 0.47 0.44 0.52 0.42 0.2 --out sail-motion.mp4
uv run --frozen hermetica-video render story.txt --title "My film" --media portrait.jpg --style photos --photo-motion portrait --out renders/my-animated-film
```

Brush coordinates are fractions of the original photo, ordered as start X, start Y, end X, end Y and radius. The radius uses the shorter side of the photo. The output is a 16∶9 video with the complete photo in frame.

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
