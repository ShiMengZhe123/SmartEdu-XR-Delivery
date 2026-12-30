# MediaPipe Vision Tasks

Vendor distribution of Google MediaPipe Vision Tasks 0.10.21. The published npm archive has SHA-1 `b78df074763e0c7fdf8606c60121d65c9199bbf6`. The package and its source are Apache-2.0. The ESM distribution is named `vision_bundle.js` so the existing Windows development server serves it as JavaScript. The bytes match the upstream `vision_bundle.mjs`.

- Source and license: https://github.com/google-ai-edge/mediapipe/tree/v0.10.21
- Package archive: https://registry.npmjs.org/@mediapipe/tasks-vision/-/tasks-vision-0.10.21.tgz
- [Hand Landmarker](https://developers.google.cn/edge/mediapipe/solutions/vision/hand_landmarker), [Apache-2.0 model card at 74806d5](https://huggingface.co/litert-community/MediaPipe-HandLandmarker-Full/blob/74806d5014cdd5bd6ce94a80a0e4e93ae4cf2f9b/README.md), [float16 revision 1 binary](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task).
- [Pose Landmarker Lite](https://developers.google.cn/edge/mediapipe/solutions/vision/pose_landmarker), [Apache-2.0 model card at 105f65f](https://huggingface.co/litert-community/MediaPipe-PoseLandmarker-Lite/blob/105f65fd3484e46a25fe517a3722932d4392083c/README.md), [float16 revision 1 binary](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task).

| File | SHA-256 |
| --- | --- |
| vision_bundle.js | `40f4123dfcd75cfa58add046919cc6f52fde66f009ff582997c09ba54c6ba27c` |
| wasm/vision_wasm_internal.js | `4a97e2520ba506c680ecd6ba6acfb146888afa0e2746d57f205352bc6ebb82eb` |
| wasm/vision_wasm_internal.wasm | `f00ec4731faa23b3e714d00e88d4d10e2df5c0a427d3a2b4ae6e3526fdd14ef7` |
| models/hand_landmarker.task | `fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1` |
| models/pose_landmarker_lite.task | `59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a` |

The released npm distribution and the models are individually pinned above. The attached Apache License covers the SDK and both model artifacts identified by the upstream model cards. Camera frames are passed to the browser's local WebAssembly runtime. The project ships the SIMD runtime and keeps motion regions, keyboard and touch controls available on browsers without WebAssembly SIMD.
