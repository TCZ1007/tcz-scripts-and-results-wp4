# What each correction does on each kind of input (k4 / k5, trajectory only, post-hoc analysis)

Centre RMSE (cm) / rotation RMS (deg), unaligned. jitter only = B3s (input if no jitter is found); drift only = C1g on the input; both = B3s then C1g.

| scene | k | input | kind | jitter found | X | jitter only | drift only | both |
|---|---|---|---|---|---|---|---|---|
| fr1 | 4 | rot | jitter | True | 0.00 / 7.04 | 0.00 / 1.51 | 0.65 / 7.07 | 0.50 / 1.55 |
| fr1 | 4 | trans | jitter | True | 7.18 / 0.00 | 1.85 / 0.00 | 7.18 / 0.00 | 1.85 / 0.00 |
| fr1 | 4 | mixed | jitter | True | 2.89 / 1.92 | 1.44 / 0.87 | 2.89 / 1.92 | 1.44 / 0.87 |
| fr1 | 4 | yaw | drift | False | 1.39 / 0.95 | 1.39 / 0.95 | 0.18 / 0.11 | 0.18 / 0.11 |
| fr1 | 4 | mixed+yaw | combo | True | 3.23 / 2.06 | 1.98 / 1.18 | 2.90 / 1.93 | 1.48 / 0.92 |
| fr1 | 4 | dtrans | drift | False | 1.98 / 0.00 | 1.98 / 0.00 | 1.96 / 0.08 | 1.96 / 0.08 |
| fr1 | 4 | mixed+dtrans | combo | True | 3.48 / 1.92 | 2.32 / 0.87 | 3.49 / 1.93 | 2.34 / 1.00 |
| fr3 | 4 | rot | jitter | True | 0.00 / 4.52 | 0.00 / 0.75 | 2.87 / 4.56 | 1.29 / 0.88 |
| fr3 | 4 | trans | jitter | True | 11.69 / 0.00 | 2.08 / 0.00 | 11.83 / 0.27 | 2.21 / 0.09 |
| fr3 | 4 | mixed | jitter | True | 2.78 / 2.04 | 1.09 / 0.62 | 3.33 / 2.07 | 1.72 / 0.68 |
| fr3 | 4 | yaw | drift | False | 4.82 / 1.27 | 4.82 / 1.27 | 0.66 / 0.18 | 0.66 / 0.18 |
| fr3 | 4 | mixed+yaw | combo | True | 5.46 / 2.43 | 4.83 / 1.39 | 3.27 / 2.07 | 1.15 / 0.64 |
| fr3 | 4 | dtrans | drift | False | 3.25 / 0.00 | 3.25 / 0.00 | 2.54 / 0.31 | 2.54 / 0.31 |
| fr3 | 4 | mixed+dtrans | combo | True | 4.14 / 2.04 | 3.16 / 0.63 | 3.83 / 2.10 | 2.17 / 0.71 |
| fr1 | 5 | rot | jitter | True | 0.00 / 7.50 | 0.00 / 1.44 | 0.00 / 7.50 | 1.05 / 1.45 |
| fr1 | 5 | trans | jitter | True | 7.45 / 0.00 | 1.86 / 0.00 | 7.46 / 0.15 | 1.86 / 0.00 |
| fr1 | 5 | mixed | jitter | True | 3.00 / 2.04 | 1.33 / 0.86 | 3.00 / 2.04 | 1.33 / 0.86 |
| fr1 | 5 | yaw | drift | False | 1.39 / 0.95 | 1.39 / 0.95 | 0.18 / 0.11 | 0.18 / 0.11 |
| fr1 | 5 | mixed+yaw | combo | True | 3.29 / 2.23 | 1.87 / 1.27 | 3.00 / 2.05 | 1.34 / 0.86 |
| fr1 | 5 | dtrans | drift | False | 1.98 / 0.00 | 1.98 / 0.00 | 1.65 / 0.06 | 1.65 / 0.06 |
| fr1 | 5 | mixed+dtrans | combo | True | 3.51 / 2.04 | 2.22 / 0.86 | 3.32 / 2.05 | 1.81 / 0.88 |
| fr3 | 5 | rot | jitter | True | 0.00 / 4.47 | 0.00 / 0.72 | 2.76 / 4.50 | 1.28 / 0.89 |
| fr3 | 5 | trans | jitter | True | 12.56 / 0.00 | 2.56 / 0.00 | 12.60 / 0.39 | 2.25 / 0.06 |
| fr3 | 5 | mixed | jitter | True | 2.99 / 2.01 | 1.17 / 0.61 | 2.99 / 2.01 | 1.17 / 0.61 |
| fr3 | 5 | yaw | drift | False | 4.82 / 1.27 | 4.82 / 1.27 | 0.66 / 0.18 | 0.66 / 0.18 |
| fr3 | 5 | mixed+yaw | combo | True | 5.75 / 2.41 | 5.04 / 1.48 | 3.10 / 2.03 | 1.29 / 0.65 |
| fr3 | 5 | dtrans | drift | False | 3.25 / 0.00 | 3.25 / 0.00 | 2.01 / 0.23 | 2.01 / 0.23 |
| fr3 | 5 | mixed+dtrans | combo | True | 4.38 / 2.01 | 3.37 / 0.63 | 3.51 / 2.06 | 2.19 / 0.77 |
