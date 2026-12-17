# Fixed Timestep & Frame Pacing Reference

```cpp
constexpr double FIXED_DT = 1.0 / 60.0;
double accumulator = 0.0;

void tick_frame(double raw_dt) {
    accumulator += std::min(raw_dt, 0.25); // clamp to prevent spiral of death
    while (accumulator >= FIXED_DT) {
        step_simulation(FIXED_DT);
        accumulator -= FIXED_DT;
    }
    const double alpha = accumulator / FIXED_DT;
    render_interpolated(alpha);
}
```
- **Frametime Budget**: Track `p99` frame time (1% lows), not just mean FPS.
