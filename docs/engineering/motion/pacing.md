# Live Windows frame pacing

The native viewer keeps one submitted rendering command buffer at a time. The window thread can handle clicks, raw mouse motion, keyboard shortcuts and focus changes between submission and completion. The game keeps the same DLSS 4.5 Quality setting, ray budgets, current and previous camera records and history tests. The [fixed-step presentation check](measurement.md#timing-and-ray-workload), hidden pause and village reviews, captures and offline replays still use the synchronous queue.

## Ownership over one frame

1. The [viewer](../../../src/viewer.rs) creates the native window hidden, initializes the scene and renderer, then shows the window on a normal launch. Startup still includes loading the scene, constructing acceleration structures, preparing pipelines and creating the upscaler. Clicks on a blank loading surface cannot become delayed game input.
2. Once the previous fence is complete, [image acquisition](../../../src/present.rs) uses zero timeout. A busy swapchain schedules another attempt without consuming the elapsed interval, mouse turn or short movement taps. An out-of-date surface requests recreation. The viewer prefers mailbox presentation on supported surfaces so the most recent complete image can replace an older waiting one. FIFO fallback requests the minimum supported count of at least two images where possible. The driver determines the actual count.
3. On acquisition the viewer samples the elapsed time, advances movement, prepares the pose, updates the label and records the usual full renderer commands. A fresh launch or resize holds the clock for one draw, even after several failed acquisitions. A long interruption still caps the advance at 125 ms. The same swept collision checks apply on every ground step. When an actor moves, the frame reaches the card in two parts. The first holds the wind in the grass and trees, the bodies without their garments, the ray structures of all these, the sky and the hearths. The card works on them while the thread pool solves the clothing, the longest part of the CPU's own work. The second part holds the garments and the rest and carries the fence for both. There is still one frame outstanding, and its inputs are read before either part is submitted. The trees set out even earlier. Their pose depends on the wind clock alone, so the viewer queues them in a small batch of their own right behind the frame before. A barrier holds them back until that frame has traced its last ray. The card then goes straight on to them while the CPU wakes up, presents the finished picture and prepares the next one. Their clock is a guess, one more step as long as the last. The frame keeps them if they stand within 4 ms of its own clock, during which a leaf moves about 0.1 mm. Otherwise, for example after a pause or an uneven frame, it poses them again. Their previous positions are always the ones that were shown, so their motion stays exact. A picture reaches the display queue after these trees, up to a millisecond later than it could. The frames themselves start earlier by about as much. With Frame Generation the generated pictures come first and the trees set out right before the draw.
4. The [queue](../../../src/gpu.rs) submits the rendering work and signals the ready semaphore belonging to the acquired image. Each display image has its own ready semaphore. The single acquire semaphore is reused only after its submission fence retires. An early version issued the present call immediately, asking it to wait on the semaphore. On the tested Windows driver this blocked the window thread for nearly the entire GPU interval. The viewer now returns to the event loop first.
5. The [scheduler](../../../src/viewer/pacing.rs) returns to winit with a timed wake. Its first fence check is scheduled after the render call returns, at 85% of the time the last frame took from there to its fence and between 0.45 and 7 ms. The first estimate is 1.7 ms. Each check waits on the fence itself for up to 0.45 ms, so the thread wakes when the card finishes. If it has not, the loop looks at new input and waits again. A busy image schedules another attempt 0.45 ms later. The actual wake time depends on Windows and the driver. Input can arrive before the first check without pushing it back. A minimized window with no outstanding submit waits for a window event.
6. A pending frame owns the shared GPU inputs, film, histories, command pool and timestamp queries. Local mouse look and keyboard actions can update CPU state while it runs. No next-frame buffer write by the CPU, reset of a pool in use, readback or resize can begin before completion. The trees of the next frame wait on the card itself, in a pool and with timestamps of their own. On a successful nonblocking fence check the viewer reads the timestamps and presents the image with its ready semaphore. The GPU total in the title comes from a completed frame. The driver can still block inside the present call.
7. A resize or out-of-date image retains its recreation request through retirement. If the player minimizes while tracing, the viewer retires the fence, skips the present and replaces the old chain before drawing again. This also retires the acquired image and its signalled ready semaphore. A hidden review window retains a drawable area. Swapchain recreation waits for outstanding presentations before releasing the old image semaphores. On normal close the application drains a pending submit before destroying renderer resources and skips presenting to the closing window. A lost device aborts the loop without retrying the failed fence.

## Reproduction

With a prepared executable and village, run both checks in PowerShell from the project root. The second run excludes validation overhead.

```powershell
.\out\EnglandRPG.exe --village --review-live 144 --validate
.\out\EnglandRPG.exe --village --review-live 420
```

The [hidden probe](../../../src/viewer/pacing_review.rs) requires the explicit `--review-live` option with a count from 32 through 10,000, a live viewer, positive power and the final display. It rejects smoke, capture and replay options. It cannot be activated by environment variables or a normal launch. The probe creates an inactive window, ignores physical input and sends no desktop input. Hidden windows may receive no paint events, so a due wake calls the same draw method directly. During warmup it exercises mouse look, Shift with diagonal travel and steering, Escape, Tab, focus loss, same-size swapchain recreation, a real size change and restoration, the dough-board view when present and a camera reset. It verifies that a final submit is drained and presented on exit and that the corresponding display buffer contains varied opaque pixels.

Require a successful process exit and a `LIVE_WSI` record. The first 24 frames include the control and resize work and are excluded from the time distributions. Counts of unsuccessful fence checks and image retries span the whole run. The report includes the final presentation mode, actual swapchain image count and render dimensions.

| Counter | Measured interval |
|---|---|
| `acquire` | Successful image request only |
| `simulation_through_submit` | Elapsed CPU time from successful acquisition through recording and queue submission |
| `queue_present` | Time spent issuing presentation, including driver waits |
| `frame_interval` | Time between simulation starts, including event delivery, scheduling and retries |
| `gpu` | Timestamp span of the GPU work including the trees sent ahead, display, swapchain copy and any pause between the two parts of a frame |
| `submit_return_to_retirement` | Wall time from return of the rendering call through the fence check and timestamp collection |

These intervals overlap. The last sample deliberately includes the shutdown drain. A hidden run cannot measure physical mouse delivery, visible scan-out or input-to-photon latency. It also cannot reproduce every compositor or fullscreen behavior. In a visible session, check clicking once, turning after releasing the button, releasing the pointer with Escape, switching applications while running, restoring from minimize, resizing, toggling fullscreen, taking a village shortcut and closing while the camera is moving.

The CPU checks run with `cargo test viewer::`, `cargo test present::` and `cargo test live_review_is_explicit`. They cover the wake deadline, movement taps across retries, cursor actions, sweep limits, presentation selection and the explicit review options. See the [control tests](../footing/README.md#cpu-checks) for the expected turning path.

## Windows observations

On 20 December 2026 the hidden village checks on the RTX 5080 used mailbox presentation with three images, DLSS 4.5 Quality at 1,067 × 600 to 1,600 × 900, and a temporary resize to 1,584 × 892. The values below are medians in milliseconds. Each row omits 24 setup frames.

| Build and condition | Timed frames | GPU | Simulation through submit | Present call | Frame interval |
|---|---:|---:|---:|---:|---:|
| 459, immediate present with validation | 120 | 8.988 | 0.993 | 9.383 | 10.412 |
| 462, present after completion with validation | 120 | 9.190 | 1.015 | 0.496 | 11.168 |
| 462, present after completion without validation | 396 | 9.025 | 0.195 | 0.407 | 10.018 |

Issuing present immediately kept the event thread inside the driver during most of the trace. The later build freed that interval for input, with a 0.76 ms longer median frame interval in the validated trial. The 420-frame unvalidated check had 1,597 incomplete fence checks, zero image retries, 0.547 ms p95 inside present and 11.032 ms p95 between simulation starts. These were separate runs on a changing build. They show where the thread waited and do not isolate every cause of frame time variation.
