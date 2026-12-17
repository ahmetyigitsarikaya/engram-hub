---
name: game-dev-graphics
description: >-
  Engineer deterministic real-time games and graphics pipelines using fixed
  timestep loops, cache-friendly ECS layouts, Vulkan/DirectX 12/WebGPU shader
  discipline, frame pacing, asset streaming, and CPU/GPU profiling.
triggers:
  - game loop
  - ecs
  - vulkan
  - dx12
  - directx
  - webgpu
  - shader
  - physics
  - frame pacing
  - gamedev
tools:
  - tools/code_quality_auditor.py
  - memory:search_memory
priority: high
---

# Game Development & Real-Time Graphics Engineering

Real-time software has a hard deadline every frame (`16.67ms` at 60 FPS, `8.33ms` at 120 FPS). Predictable frame pacing beats high-variance average FPS.

## 1. Fixed Timestep Loop & ECS Data Layout
- **Decouple Simulation from Rendering**: Advance physics and game logic at a fixed `dt` (e.g., `1/60s` or `1/120s`) using an accumulator clamped to prevent the spiral of death (`max_frame_dt = 0.25s`), and interpolate render transforms with `alpha = accumulator / fixed_dt`. See [references/frame-pacing-ecs.md](./references/frame-pacing-ecs.md).
- **Cache-Friendly ECS**: Store hot components contiguously in dense arrays (archetype or sparse-set SoA) so movement, collision, and culling systems stream linearly through L1/L2 cache with zero heap allocations per frame.
- **Zero Per-Frame Heap Churn**: Pre-allocate object pools, scratch arenas, command buffers, and vertex/index ring buffers during level load.

## 2. GPU Pipelines, Shaders & Asset Discipline
- **Minimize State Changes & Draw Calls**: Sort draw calls by pipeline/shader -> material -> mesh; use instancing, texture atlases/bindless descriptors, and frustum/occlusion culling.
- **Explicit Synchronization (Vulkan / DX12 / WebGPU)**: Validate every pipeline with GPU validation layers (`VK_LAYER_KHRONOS_validation`, D3D12 Debug Layer) during development—zero validation warnings allowed.
- **Profile Both Sides**: Separate CPU-bound vs GPU-bound bottlenecks using Tracy, RenderDoc, PIX, or Nsight Graphics before optimizing.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** multiply physics velocity/gravity directly by raw unclamped `frame_dt` (causes tunneling and frame-rate-dependent jumps).
- **NEVER** allocate heap memory (`new`, `std::vector` growth, GC boxing, string formatting) inside the per-frame render or physics tick.
- **NEVER** stall the GPU pipeline mid-frame with synchronous CPU readbacks (`glReadPixels` / `vkDeviceWaitIdle`) in production frames.

## 4. Verification Commands
```bash
# Run headless simulation determinism tests + shader compilation validation
# glslangValidator / dxc / naga shader checks
```

## 5. Pre-Delivery Checklist
- [ ] Fixed-timestep simulation verified deterministic across 30/60/144Hz frame rates.
- [ ] Zero heap allocations in hot frame loop; GPU validation layers report `0` errors.
- [ ] Assets compressed (BC7/ASTC/KTX2) and streamed asynchronously without frame hitches.
