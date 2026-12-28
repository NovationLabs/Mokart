# Hardware explorer

The website presents a first-party, interactive illustration of Mokart Build V1.
It is a wiring explorer, not an electrical or firmware simulator. A live simulation
can be launched on demand in Zen Circuit Lab's official cross-origin iframe. The
iframe is not mounted until requested; closing the live view removes it.

## Source

- Public project: https://zencircuitlab.com/p/3jah6vipwr
- Export endpoint: https://zencircuitlab.com/api/projects/3jah6vipwr
- Author: Leo
- Snapshot: 7 components, 14 wires; source data SHA-256
  `b7ccd5e532381f87aac4e5d15aeca2fa832d98b2eb27e308168d21f3a0cc9f11`.
- Only the geometry and connectivity necessary for the explorer are retained.
  The public project sketch, firmware, stored settings and other properties are
  not embedded in the website. No external requests are necessary in the default view.

To publish a later physical revision, verify its published circuit, regenerate
or update the native graphics and connectivity descriptions against that export,
update the version and project ID together, and rerun the website tests. Do not
switch the embed URL alone: the native diagram must match the live project.
