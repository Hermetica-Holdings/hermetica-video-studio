# Media and model credits

## Original material

The example story *Every God Needs a Human*, its edit, original generated illustrations and synthesized score are licensed by Hermetica Holdings under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Credit **Hermetica Holdings** and retain the archive credits for a copy or adaptation of the sample film. The code is licensed separately under [MIT](LICENSE).

The title was supplied as a creative prompt. The story of Mara and the river is original to this example. Uploads and scripts supplied by a user keep their existing rights.

## Real time-lapse footage

Both excerpts are credited **ESO/B. Tafreshi**. They are edited, resized, transcoded to 24 fps, and presented with original narration, titles or music. The samples show the observatory and landscape. Credit is printed on the shot and included in the export description. [ESO usage terms](https://www.eso.org/public/copyright/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

- [Sunset over Paranal in UHD time-lapse](https://www.eso.org/public/videos/uhd_bt_paranal_15_sun/)
- [Distant time-lapse of Paranal](https://www.eso.org/public/videos/uhd_bt_paranal_01/)

## Museum photographs

The Met Open Access publishes public-domain collection images under CC0. The bundled photographs were resized for editing. Each entry in the [media catalogue](src/hermetica_video/assets/catalog.json) identifies the artist when known, object page, source image and SHA-256 digests for the original and bundled file. [The Met Open Access policy](https://www.metmuseum.org/hubs/open-access) · [CC0](https://creativecommons.org/publicdomain/zero/1.0/)

## Type

DM Sans, Instrument Serif and Space Mono come from the [Google Fonts repository at the source revision](https://github.com/google/fonts/tree/1179807583d55291a13604e30b6affd988d08bb4/ofl). The fonts are bundled with their individual SIL Open Font License texts in the [fonts directory](src/hermetica_video/assets/fonts).

## Software and speech

- Kokoro-82M is an Apache-2.0 speech model. The editor retrieves the upstream English-capable ONNX int8 model and voice bank from the Kokoro ONNX release and verifies both hashes. [Model card](https://huggingface.co/hexgrad/Kokoro-82M) · [Model release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0) · [Voice catalogue](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md)
- FFmpeg, libx264, Pillow, Pillow-Heif, NumPy, ONNX Runtime and the phonemizer dependencies retain their upstream licences. FFmpeg arrives from the imageio-ffmpeg package. [FFmpeg licensing](https://ffmpeg.org/legal.html) · [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) · [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx)
- The optional AI drawing feature works with an installed local model through Ollama. Each model keeps its own licence. [Qwen2.5 0.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct)
