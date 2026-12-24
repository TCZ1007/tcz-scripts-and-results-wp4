# Figures of the WP4 report section

This folder holds figures of the WP4 part of the report, the scripts that draw them, and the only data they need that are
not already among the records of the experiment. The text is written on Overleaf and is not in this repository.

| Files | What it shows | Data | In the report |
|---|---|---|---|
| [`figures/wp4_pipeline.pdf`](figures/wp4_pipeline.pdf) | workflows of Methods A and B | none, it is a drawing | yes |
| [`figures/wp4_examples.pdf`](figures/wp4_examples.pdf) | renderings of one evaluation view per scene | [`data/renders/`](data/renders) | yes |
| [`figures/wp4_relative.pdf`](figures/wp4_relative.pdf) | PSNR of each configuration relative to the map trained on accurate poses | `final_v23.json` | replaced |
| [`figures/wp4_levels.pdf`](figures/wp4_levels.pdf) | PSNR against the size of the perturbation | `final_v23.json` | replaced |
| [`figures/wp4_errors.pdf`](figures/wp4_errors.pdf) | both errors of the training poses before and after the correction | `final_v23.json` | replaced |

Since 24 December one figure that another member of the team draws from the same `final_v23.json` replaces the last three in the
report. It is not in this folder.

`final_v23.json` is the result table of the final experiment,
[`../experiments/wp4-v4-pilot/outputs/final_v23/final_v23.json`](../experiments/wp4-v4-pilot/outputs/final_v23/final_v23.json).
It has one entry per condition, configuration, scene and seed. The records of every run it is made from are in the same folder
(see its [README](../experiments/wp4-v4-pilot/outputs/final_v23/README.md)). The experiment is still running. Until it ends, the
grey areas and dotted lines in `wp4_levels.pdf` hold the place of results that are not there yet, and all values are from the validation
set.

## Draw the figures again

No GPU is needed, only Python with `numpy`, `matplotlib` and `pillow`:

```bash
python report_wp4/figures/make_results.py          # all figures but the workflows
python report_wp4/figures/make_wp4_pipeline.py     # the workflows
```

The same data give the same files. With matplotlib 3.11.2, the PDF and PNG files are identical to the stored ones.
`figures/export_examples.sh` wrote `data/renders/`. It needs the trained maps, which are too large for this repository.

`figures/make_results.py` also holds the functions that compute the tables and the numbers quoted in the report.

## Credits

The two camera images (`data/renders/*_image.jpg`, also in `wp4_examples.pdf`) are from the
[TUM RGB-D benchmark](https://cvg.cit.tum.de/data/datasets/rgbd-dataset) (J. Sturm, N. Engelhard, F. Endres, W. Burgard and
D. Cremers, "A Benchmark for the Evaluation of RGB-D SLAM Systems", IROS 2012), licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The one of the desk scene was undistorted first, both were saved
again as JPEG, and `wp4_examples.pdf` also shows enlarged parts of them. The other images are renderings of maps that were trained on the same recordings.
