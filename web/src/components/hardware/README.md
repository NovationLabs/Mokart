# Zen Circuit Lab focus view

This component embeds the official published Mokart Build V2 simulator
(`by4vqhj4kh`) directly. It does not proxy Zen, reimplement its renderer,
inject CSS into its document or access its cross-origin DOM.

The iframe uses a fixed 1600 × 960 CSS-pixel viewport. The surrounding Mokart
card scales and clips the viewport, not the circuit itself, to present the
interactive canvas without Zen's toolbar, project banner, help and zoom
buttons. A fixed internal viewport prevents the provider's responsive layout
from changing when the card is resized. The dimensions were tested at desktop
and narrow mobile layouts; if Zen updates its layout or the published build
changes shape, recheck the initial fit, chrome and pan/zoom at both sizes.
Only the interaction hints and Reset circuit control are displayed outside the iframe.

Reset circuit reloads the published simulation. The iframe is mounted near the
viewport, and removed after 45 seconds away to release the separate simulator.
Returning after that interval reloads the published circuit. No second
browser, copied simulator or additional JS dependency is required.

For future revisions, update the project ID and version together; recheck the
viewport fit with the new project. The V2 landscape circuit uses a shorter
virtual viewport than V1 so all components fit within the cropped canvas.
