# WCAG 2.2 AA Verification Checklist

1. **Perceivable**: `<html lang>`, descriptive `alt` (or `alt=""` if decorative), `4.5:1` text contrast, `3:1` UI component contrast, works at 200% zoom without horizontal scroll.
2. **Operable**: Complete keyboard navigation, visible `:focus-visible`, modal focus trap + Esc close + focus restore, `>= 24x24px` target size, `prefers-reduced-motion`.
3. **Understandable**: Explicit `<label>` on all inputs, inline accessible errors (`aria-invalid` + `aria-describedby`), predictable navigation order.
4. **Robust**: Valid HTML landmarks, no duplicate `id` attributes, correct ARIA widget roles (`dialog`, `tablist`, `switch`, `combobox`).
