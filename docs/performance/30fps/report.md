# X500 Live · Gazebo and camera transport at 30 FPS

**Keep inline JPEG delivery only.** Across five reference and five inline flights, mean flight peak fell from 86.44 to 57.30 ms and observations above 60 ms fell from 13 to 4. The worst gap of either camera decreased in all five comparisons. The individual front camera increased once (67.3 ms in B2 to 76.5 ms in V2). The highest individual p95 stayed at 36.5 ms. Mean camera FPS was 29.966 versus 29.993. The extra rendering and worker changes were excluded. Only the tested dashboard HTML was installed. A separate browser smoke test checked repeated JPEGs, camera replay and the Blob fallback.

![Flight peak comparison](comparison.png)

## Matched flights

Each value is the longest interval seen on either camera during that flight. Compare the runs by order within each configuration. The first two comparisons span different simulator starts. The next three each use a shared simulator session.

| Reference | Peak (ms) | Inline | Peak (ms) |
|---|---:|---|---:|
| R1 | 70.7 | J1 | 54.3 |
| R2 | 118.3 | J2 | 38.1 |
| B1 | 75.4 | V1 | 66.4 |
| B2 | 101.0 | V2 | 76.5 |
| B3 | 66.8 | V3 | 51.2 |


## Results

Each initial test covers two 2 m SITL hovers. The two restart rows each combine three more flights. FPS averages the two cameras across both flights. Percentiles show the higher of the individual camera-run percentiles. Peaks are the longest browser image load intervals for each view. Intervals over 60 ms count each view separately. All timings are in milliseconds.

| Test | FPS | p95 | p99 | Front peak | Down peak | Over 60 ms |
|---|---:|---:|---:|---:|---:|---:|
| Reference | 29.935 | 36.3 | 43.8 | 118.3 | 118.3 | 7 |
| Gazebo AA ×2 | 29.975 | 35.3 | 37.2 | 67.6 | 84.6 | 3 |
| JPEG workers | 30.000 | 36.3 | 38.1 | 82.7 | 82.7 | 4 |
| Inline JPEG | 30.005 | 36.5 | 37.8 | 54.3 | 54.3 | 0 |
| Inline after restart | 29.985 | 36.5 | 43 | 76.5 | 76.5 | 4 |
| Reference after restart | 29.987 | 36.5 | 39.2 | 75.4 | 101 | 6 |

## Where the delays appeared

These columns show independent maximum intervals. They can occur at different times and should not be added together. The clock column measures a separate local subscriber. It includes listener scheduling. The camera callback sees frames after rendering, readback, Gazebo transport and Python dispatch. Those stages cannot be separated with these probes.

| Test | Clock | Camera callback | Server write | JS receive | Image load |
|---|---:|---:|---:|---:|---:|
| Reference | 30.99 | 73.75 | 75.15 | 74.6 | 118.3 |
| Gazebo AA ×2 | 6.55 | 41.12 | 41.55 | 78.0 | 84.6 |
| JPEG workers | 6.25 | 57.58 | 58.0 | 58.0 | 82.7 |
| Inline JPEG | 10.14 | 40.25 | 40.41 | 62.8 | 54.3 |
| Inline after restart | 11.22 | 43.86 | 43.94 | 70.4 | 76.5 |
| Reference after restart | 10.18 | 44.49 | 44.63 | 69.4 | 101 |

In R2 both cameras had a 118.3 ms pause. During the window around that pause the server completed writes at intervals of at most 42 ms. In W1 the 82.7 ms pause occurred with write intervals no longer than 36.2 ms nearby. Some longer gaps therefore arose after the server wrote the JPEGs. Browser scheduling, image handling, buffering, and WSL forwarding all remain possible contributors. The largest clock subscriber gap in R2 was 31 ms. The Gazebo timestamps in the original callback traces advanced at most 36 ms per frame, consistent with the 4 ms simulation steps.

## Three changes tested independently

1. **G · Camera rendering.** Request two anti-aliasing samples in the SDF camera image instead of the default four. Both sensors still deliver 480 × 270. The renderer may handle that request differently by GPU. Reducing edge quality was not necessary for the best observed result.
2. **W · Camera transport.** Move JPEG compression from the Gazebo callback to one worker per view, retaining at most one pending frame each. It did not reliably reduce interruptions. Baseline time from callback entry through JPEG preparation was at most 2.51 ms.
3. **J · Browser delivery.** For live JPEGs up to 64 KiB, use native Uint8Array.toBase64() to construct an inline image URL with a unique frame identifier. This avoids creating and revoking Blob URLs for every frame. The binary network protocol, image quality and timing rules stay the same. On browsers without native conversion and for larger frames, use the original Blob path. Base64 uses roughly one third more encoded bytes in the replay buffer. Long-session memory use was not measured.

## Per-flight verification

| ID | FPS front / down | Peak front / down | Position samples |
|---|---|---|---:|
| R1 | 30 / 30 | 70.7 / 70.4 | 982 |
| R2 | 29.89 / 29.85 | 118.3 / 118.3 | 981 |
| G1 | 29.96 / 29.96 | 67.6 / 67.6 | 981 |
| G2 | 30.01 / 29.97 | 47.7 / 84.6 | 974 |
| W1 | 30 / 30 | 82.7 / 82.7 | 982 |
| W2 | 30 / 30 | 79.4 / 79.2 | 972 |
| J1 | 30 / 30 | 54.3 / 54.3 | 972 |
| J2 | 30.01 / 30.01 | 38.1 / 38 | 981 |
| V1 | 29.97 / 30 | 62.7 / 66.4 | 977 |
| B1 | 30 / 30 | 75.4 / 75.1 | 970 |
| B2 | 30 / 29.96 | 67.3 / 101 | 985 |
| V2 | 30 / 30 | 76.5 / 76.5 | 982 |
| B3 | 29.96 / 30 | 66.7 / 66.8 | 983 |
| V3 | 29.97 / 29.97 | 51.2 / 51.2 | 974 |

All 13,696 logged position samples reached the browser, with zero stale status checks. Each completed script confirmed landing and disarm. A fresh simulator was used for each initial pair and for each verification sequence (V1, B1, B2, V2 and B3, V3). V uses J and B uses R. All flights used both cameras, the same hover script and safety checks, JPEG quality 84 and headless Chrome at 1300 × 1430 CSS pixels with 1.25 display scale. We warmed up for 11 seconds and measured from script launch to completion. An additional Chrome feature check occurred during the G session.

[Per-view timing CSV](timings.csv) records simulator timestamps, monotonic stage intervals, browser image load intervals and frame counts. Camera and clock probes used the WSL monotonic clock. The write-to-JS spread measures changes in relative timing for matched frame stamps across clocks, not absolute latency. The window around each peak covers browser arrivals from 55 ms before the previous load to 15 ms after the next load, including intervening writes. Individual JPEGs may be coalesced. The test measures browser load events rather than physical screen refresh. Short trials on one computer cannot guarantee a maximum gap or identify a unique cause.
