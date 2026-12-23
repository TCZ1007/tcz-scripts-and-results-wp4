# Figures of the WP4 report section

This folder holds the figures of the WP4 section of the report, the scripts that draw them, and the only data they need that are
not already among the records of the experiment. The text of the section is written on Overleaf and is not in this repository.

| Figure | Files | What it shows | Data |
|---|---|---|---|
| 1 | [`figures/wp4_pipeline.pdf`](figures/wp4_pipeline.pdf) | workflows of Methods A and B | none, it is a drawing |
| 2 | [`figures/wp4_relative.pdf`](figures/wp4_relative.pdf) | PSNR of each configuration relative to the map trained on accurate poses | `final_v23.json` |
| 3 | [`figures/wp4_examples.pdf`](figures/wp4_examples.pdf) | renderings of one evaluation view per scene | [`data/renders/`](data/renders) |
| 4 | [`figures/wp4_levels.pdf`](figures/wp4_levels.pdf) | PSNR against the size of the perturbation | `final_v23.json` |
| 5 | [`figures/wp4_errors.pdf`](figures/wp4_errors.pdf) | both errors of the training poses before and after the correction | `final_v23.json` |

`final_v23.json` is the result table of the final experiment,
[`../experiments/wp4-v4-pilot/outputs/final_v23/final_v23.json`](../experiments/wp4-v4-pilot/outputs/final_v23/final_v23.json).
It has one entry per condition, configuration, scene and seed. The records of every run it is made from are in the same folder
(see its [README](../experiments/wp4-v4-pilot/outputs/final_v23/README.md)). The experiment is still running. Until it ends, the
grey areas and dotted lines in Figure 4 hold the place of results that are not there yet, and all values are from the validation
set.

## Draw the figures again

No GPU is needed, only Python with `numpy`, `matplotlib` and `pillow`:

```bash
python report_wp4/figures/make_results.py          # Figures 2 to 5
python report_wp4/figures/make_wp4_pipeline.py     # Figure 1
```

The same data give the same files. With matplotlib 3.11.2, the PDF and PNG files are identical to the stored ones.
`figures/export_examples.sh` wrote `data/renders/`. It needs the trained maps, which are too large for this repository.

`figures/make_results.py` also computes the tables and the numbers in the text of the section, and writes them into the local
draft where that file exists.

## Credits

The two camera images (`data/renders/*_image.jpg`, also in Figure 3) are from the
[TUM RGB-D benchmark](https://cvg.cit.tum.de/data/datasets/rgbd-dataset) (J. Sturm, N. Engelhard, F. Endres, W. Burgard and
D. Cremers, "A Benchmark for the Evaluation of RGB-D SLAM Systems", IROS 2012), licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The one of the desk scene was undistorted first, both were saved
again as JPEG, and Figure 3 also shows enlarged parts of them. The other images are renderings of maps that were trained on the same recordings.
