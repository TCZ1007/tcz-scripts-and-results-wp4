COLMAP camera PINHOLE 1957x1091 params [1163.2547280302354, 1156.280404988286, 978.5, 545.5]; images 979x546

| | nerfstudio (D2-A, measured) | official 3DGS equivalent at render time | diff |
|---|---|---|---|
| fx | 581.6274 | 581.9246 | -0.051% |
| fy | 578.1402 | 578.6701 | -0.092% |
| cx | 489.2500 | 489.5000 | -0.250 px |
| cy | 272.7500 | 273.0000 | -0.250 px |

official equivalent: fx*979/1957, fy*546/1091 (focal2fov with COLMAP size, rendered at image size); principal point at the image centre (official projection matrix).
