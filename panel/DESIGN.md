# Panel design notes

Direction: macOS System Settings / Apple Notes / Linear-light. Content first, calm hierarchy, generous space.

- Colour: neutral greys, hairline separators, one accent (`#0071e3` light, `#0a84ff` dark). Green, red and amber appear only as small semantic tints. Theme: `color-scheme: light dark` with `light-dark()` tokens; the manual override sets `data-theme` on `<html>` (`?theme=dark` also works).
- Type: system stack, a rem scale (`--fs-xs` to `--fs-3xl`), tabular figures for numbers, no uppercase labels.
- Space: 4 px scale (`--s1`..`--s12`). Radii 12 px controls, 16 px cards.
- Surfaces: white cards on grey page, no borders on cards, shadows only on overlays. Translucent blurred top bar.
- Motion: 150-220 ms ease-out, disabled under `prefers-reduced-motion`.
- Icons: one inline set, 24 px grid, stroke 1.5, defined once in `index.html`.
- Charts: hand-built SVG, thin lines, one accent. Axis labels are HTML so they never scale with the SVG.
- Honesty rules: a ranking with fewer than 3 posts is greyed and says so; demo data is always bannered.
- CSP: no inline script, handler or `style=""`; dynamic widths use `data-w` applied through the CSSOM.
