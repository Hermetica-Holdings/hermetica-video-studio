# Media and model credits

## Original material

The example story *Every God Needs a Human*, its edit, original generated illustrations and synthesized score are licensed by Hermetica Holdings under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Credit **Hermetica Holdings** and retain the archive credits for a copy or adaptation of the sample film. The code is licensed separately under [MIT](LICENSE).

The title was supplied as a creative prompt. The story of Mara and the river is original to this example. Uploads and scripts supplied by a user keep their existing rights.

## Animated photograph

The image-to-video example uses The Met Open Access photograph of *Head of a God*, Egypt, Dynasty 18, Rogers Fund, 1907 (07.228.50). The photograph is CC0. The animation is a contemporary interpretation made with Hermetica Video Studio. The sample video and narrated excerpt are released under CC BY 4.0 by Hermetica Holdings. [Museum record](https://www.metmuseum.org/art/collection/search/548634) · [Source photograph](https://images.metmuseum.org/CRDImages/eg/web-large/07.228.50_01.jpg)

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

## Image-to-video models

The portrait feature uses the MIT-licensed LivePortrait human appearance, motion, stitching, eye retargeting and warping/generator weights. The studio downloads the ONNX conversions from a fixed FasterLivePortrait revision and verifies each file’s length and SHA-256. The face detector is the separate MIT-licensed YuNet 2023mar model by Shiqi Yu. The runtime model list is in [portrait.py](src/hermetica_video/portrait.py). [Original weights and model card](https://huggingface.co/KlingTeam/LivePortrait) · [Upstream licence and detection-model terms](https://github.com/KlingAIResearch/LivePortrait/blob/main/LICENSE) · [Pinned ONNX conversion](https://huggingface.co/warmshao/FasterLivePortrait/tree/eb937f4bec7186598df2d1f68e1ddbb488ae1de5/liveportrait_onnx) · [YuNet licence](https://huggingface.co/opencv/face_detection_yunet/blob/3cc26e7f1014a5ee5d74a42acee58bafc9d0a310/LICENSE)

The studio runs the models locally with ONNX Runtime. It uses OpenCV for optical-flow interpolation, water and brush motion. The original upstream notices are included in the [model licences directory](src/hermetica_video/assets/model-licenses). [OpenCV licence](https://github.com/opencv/opencv/blob/4.x/LICENSE) · [ONNX Runtime licence](https://github.com/microsoft/onnxruntime/blob/main/LICENSE)
