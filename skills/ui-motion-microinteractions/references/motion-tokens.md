# Motion Tokens & Spring Presets

```css
:root {
  --ease-out-quart: cubic-bezier(0.25, 1, 0.5, 1);
  --ease-snappy: cubic-bezier(0.2, 0, 0, 1);
  --ease-exit: cubic-bezier(0.4, 0, 1, 1);

  --dur-instant: 100ms;
  --dur-fast: 150ms;
  --dur-normal: 220ms;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

### Framer Motion / Spring Presets
- **Snappy Control (switch, tab indicator)**: `{ type: "spring", stiffness: 500, damping: 35, mass: 0.8 }`
- **Panel / Sheet**: `{ type: "spring", stiffness: 380, damping: 32, mass: 1 }`
- **Subtle Press**: `whileTap={{ scale: 0.98 }}` with `100ms` duration.
