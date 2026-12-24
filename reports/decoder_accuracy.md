# Decoder accuracy

This result is from real recordings. A simulation can show that a write strategy works inside this model. It does not show that the strategy works in a real brain. The simulation is for debugging the software, comparing write strategies with each other, and checking whether the model is close enough to real recordings for that comparison to mean something. Real validation needs closed-loop animal work or clinical stimulation studies with ethics approval.

Subjects are never pooled. Each row is one session. Logistic regression p-values are from shuffled labels. Factor analysis is the latent baseline; a full Gaussian-process factor analysis is not what was fit. The GRU reads 100 ms bins over the 500 ms after onset.

## Window length

Counts are the spikes in a window of 100, 200, or 500 ms starting at the event. Chance is the majority-class rate.

Image category and old/new on the two recognition sessions (6 and 3 hippocampal units) do not beat a label shuffle. Boundary class on DANDI:000207 likewise stays near chance. Target versus foil does better in one session: subject 11, 14 units, accuracy 0.583, p=0.0498 (200 shuffles); the 9 hippocampal units in that session reach 0.633, p=0.012 (80 shuffles). Other sessions are consistent with chance on the full population. A single subset draw sometimes gets p<0.05 (subjects 2, 4, 7, 13, and 15 in the table below) without a neuron count that works in every subject. Session 19 of DANDI:000207 stores spike times near -7e12 seconds; those trains were shifted so the earliest spike is at zero before binning, which puts them on the same clock as the trial table.

| subject | task | population | units | trials | classes | chance | acc_100ms | acc_200ms | acc_500ms | lda_500ms | fa_500ms | gru | p_logreg | perms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P15HMH | image_category | all_units | 20 | 100 | 5 | 0.200 | 0.230 | 0.150 | 0.170 | 0.140 | 0.190 | 0.110 | 0.761 | 200 |
| P15HMH | old_new | all_units | 20 | 100 | 2 | 0.500 | 0.550 | 0.620 | 0.540 | 0.620 | 0.610 | 0.550 | 0.308 | 200 |
| P15HMH | image_category | hippocampus | 6 | 100 | 5 | 0.200 | 0.250 | 0.200 | 0.190 | 0.240 | 0.210 | 0.190 | 0.654 | 80 |
| P15HMH | old_new | hippocampus | 6 | 100 | 2 | 0.500 | 0.530 | 0.520 | 0.560 | 0.570 | 0.540 | 0.560 | 0.222 | 80 |
| P16HMH | image_category | all_units | 18 | 100 | 5 | 0.200 | 0.120 | 0.240 | 0.230 | 0.220 | 0.170 | 0.250 | 0.234 | 200 |
| P16HMH | old_new | all_units | 18 | 100 | 2 | 0.500 | 0.330 | 0.480 | 0.530 | 0.590 | 0.550 | 0.500 | 0.393 | 200 |
| P16HMH | image_category | hippocampus | 3 | 100 | 5 | 0.200 | 0.200 | 0.180 | 0.260 | 0.280 | 0.270 |  | 0.122 | 40 |
| P16HMH | old_new | hippocampus | 3 | 100 | 2 | 0.500 | 0.420 | 0.520 | 0.510 | 0.490 | 0.490 |  | 0.585 | 40 |
| 10 | recognition_target_foil | hippocampus | 27 | 180 | 2 | 0.500 | 0.456 | 0.522 | 0.489 | 0.489 | 0.489 | 0.550 | 0.704 | 80 |
| 10 | recognition_boundary | hippocampus | 27 | 180 | 3 | 0.333 | 0.372 | 0.322 | 0.289 | 0.300 | 0.322 | 0.311 | 0.864 | 80 |
| 11 | recognition_target_foil | all_units | 14 | 180 | 2 | 0.500 | 0.450 | 0.567 | 0.583 | 0.578 | 0.544 | 0.517 | 0.050 | 200 |
| 11 | recognition_boundary | all_units | 14 | 180 | 3 | 0.333 | 0.367 | 0.322 | 0.372 | 0.356 | 0.356 | 0.361 | 0.154 | 200 |
| 11 | recognition_target_foil | hippocampus | 9 | 180 | 2 | 0.500 | 0.528 | 0.561 | 0.633 | 0.611 | 0.583 | 0.567 | 0.012 | 80 |
| 11 | recognition_boundary | hippocampus | 9 | 180 | 3 | 0.333 | 0.383 | 0.383 | 0.389 | 0.394 | 0.361 | 0.394 | 0.123 | 80 |
| 12 | recognition_target_foil | all_units | 28 | 180 | 2 | 0.500 | 0.550 | 0.539 | 0.494 | 0.506 | 0.494 | 0.533 | 0.597 | 200 |
| 12 | recognition_boundary | all_units | 28 | 180 | 3 | 0.333 | 0.356 | 0.283 | 0.306 | 0.350 | 0.328 | 0.344 | 0.791 | 200 |
| 12 | recognition_target_foil | hippocampus | 11 | 180 | 2 | 0.500 | 0.522 | 0.511 | 0.494 | 0.478 | 0.494 | 0.439 | 0.642 | 80 |
| 12 | recognition_boundary | hippocampus | 11 | 180 | 3 | 0.333 | 0.294 | 0.267 | 0.283 | 0.300 | 0.367 | 0.339 | 0.901 | 80 |
| 13 | recognition_target_foil | all_units | 48 | 180 | 2 | 0.500 | 0.489 | 0.522 | 0.550 | 0.533 | 0.533 | 0.578 | 0.164 | 200 |
| 13 | recognition_boundary | all_units | 48 | 180 | 3 | 0.333 | 0.261 | 0.378 | 0.306 | 0.300 | 0.267 | 0.333 | 0.766 | 200 |
| 13 | recognition_target_foil | hippocampus | 15 | 180 | 2 | 0.500 | 0.467 | 0.439 | 0.461 | 0.483 | 0.511 | 0.433 | 0.864 | 80 |
| 13 | recognition_boundary | hippocampus | 15 | 180 | 3 | 0.333 | 0.367 | 0.328 | 0.283 | 0.261 | 0.322 | 0.217 | 0.877 | 80 |
| 14 | recognition_target_foil | all_units | 30 | 180 | 2 | 0.500 | 0.411 | 0.422 | 0.472 | 0.472 | 0.506 | 0.478 | 0.701 | 200 |
| 14 | recognition_boundary | all_units | 30 | 180 | 3 | 0.333 | 0.317 | 0.256 | 0.317 | 0.333 | 0.272 | 0.406 | 0.677 | 200 |
| 14 | recognition_target_foil | hippocampus | 25 | 180 | 2 | 0.500 | 0.433 | 0.450 | 0.494 | 0.450 | 0.511 | 0.450 | 0.667 | 80 |
| 14 | recognition_boundary | hippocampus | 25 | 180 | 3 | 0.333 | 0.372 | 0.256 | 0.322 | 0.339 | 0.333 | 0.339 | 0.630 | 80 |
| 15 | recognition_target_foil | all_units | 31 | 180 | 2 | 0.500 | 0.511 | 0.567 | 0.483 | 0.494 | 0.528 | 0.517 | 0.697 | 200 |
| 15 | recognition_boundary | all_units | 31 | 180 | 3 | 0.333 | 0.311 | 0.333 | 0.333 | 0.322 | 0.306 | 0.344 | 0.562 | 200 |
| 15 | recognition_target_foil | hippocampus | 20 | 180 | 2 | 0.500 | 0.550 | 0.511 | 0.456 | 0.489 | 0.544 | 0.500 | 0.864 | 80 |
| 15 | recognition_boundary | hippocampus | 20 | 180 | 3 | 0.333 | 0.289 | 0.261 | 0.244 | 0.256 | 0.367 | 0.306 | 0.951 | 80 |
| 16 | recognition_target_foil | all_units | 14 | 180 | 2 | 0.500 | 0.439 | 0.467 | 0.522 | 0.539 | 0.528 | 0.528 | 0.333 | 200 |
| 16 | recognition_boundary | all_units | 14 | 180 | 3 | 0.333 | 0.322 | 0.311 | 0.261 | 0.261 | 0.278 | 0.294 | 0.960 | 200 |
| 16 | recognition_target_foil | hippocampus | 9 | 180 | 2 | 0.500 | 0.461 | 0.489 | 0.517 | 0.533 | 0.556 | 0.544 | 0.444 | 80 |
| 16 | recognition_boundary | hippocampus | 9 | 180 | 3 | 0.333 | 0.322 | 0.328 | 0.322 | 0.300 | 0.294 | 0.311 | 0.654 | 80 |
| 17 | recognition_target_foil | all_units | 27 | 180 | 2 | 0.500 | 0.472 | 0.444 | 0.506 | 0.472 | 0.533 | 0.500 | 0.537 | 200 |
| 17 | recognition_boundary | all_units | 27 | 180 | 3 | 0.333 | 0.311 | 0.344 | 0.300 | 0.339 | 0.311 | 0.378 | 0.791 | 200 |
| 17 | recognition_target_foil | hippocampus | 12 | 180 | 2 | 0.500 | 0.467 | 0.494 | 0.461 | 0.461 | 0.472 | 0.450 | 0.790 | 80 |
| 17 | recognition_boundary | hippocampus | 12 | 180 | 3 | 0.333 | 0.267 | 0.233 | 0.244 | 0.278 | 0.306 | 0.272 | 1.000 | 80 |
| 18 | recognition_target_foil | all_units | 29 | 180 | 2 | 0.500 | 0.528 | 0.556 | 0.572 | 0.600 | 0.533 | 0.556 | 0.070 | 200 |
| 18 | recognition_boundary | all_units | 29 | 180 | 3 | 0.333 | 0.278 | 0.344 | 0.311 | 0.272 | 0.283 | 0.289 | 0.697 | 200 |
| 18 | recognition_target_foil | hippocampus | 23 | 180 | 2 | 0.500 | 0.522 | 0.556 | 0.561 | 0.589 | 0.594 | 0.583 | 0.136 | 80 |
| 18 | recognition_boundary | hippocampus | 23 | 180 | 3 | 0.333 | 0.300 | 0.339 | 0.317 | 0.300 | 0.250 | 0.322 | 0.691 | 80 |
| 1 | recognition_target_foil | all_units | 43 | 180 | 2 | 0.500 | 0.467 | 0.511 | 0.506 | 0.489 | 0.517 | 0.428 | 0.448 | 200 |
| 1 | recognition_boundary | all_units | 43 | 180 | 3 | 0.333 | 0.317 | 0.372 | 0.317 | 0.306 | 0.344 | 0.344 | 0.677 | 200 |
| 1 | recognition_target_foil | hippocampus | 12 | 180 | 2 | 0.500 | 0.500 | 0.528 | 0.517 | 0.522 | 0.494 | 0.533 | 0.370 | 80 |
| 1 | recognition_boundary | hippocampus | 12 | 180 | 3 | 0.333 | 0.394 | 0.317 | 0.317 | 0.306 | 0.294 | 0.344 | 0.617 | 80 |
| 2 | recognition_target_foil | all_units | 45 | 180 | 2 | 0.500 | 0.556 | 0.444 | 0.444 | 0.478 | 0.433 | 0.433 | 0.881 | 200 |
| 2 | recognition_boundary | all_units | 45 | 180 | 3 | 0.333 | 0.417 | 0.306 | 0.339 | 0.294 | 0.311 | 0.256 | 0.483 | 200 |
| 2 | recognition_target_foil | hippocampus | 31 | 180 | 2 | 0.500 | 0.539 | 0.456 | 0.439 | 0.456 | 0.500 | 0.478 | 0.901 | 80 |
| 2 | recognition_boundary | hippocampus | 31 | 180 | 3 | 0.333 | 0.461 | 0.322 | 0.344 | 0.328 | 0.311 | 0.317 | 0.469 | 80 |
| 3 | recognition_target_foil | all_units | 31 | 180 | 2 | 0.500 | 0.422 | 0.522 | 0.494 | 0.517 | 0.617 | 0.583 | 0.567 | 200 |
| 3 | recognition_boundary | all_units | 31 | 180 | 3 | 0.333 | 0.289 | 0.239 | 0.278 | 0.278 | 0.194 | 0.306 | 0.920 | 200 |
| 3 | recognition_target_foil | hippocampus | 17 | 180 | 2 | 0.500 | 0.500 | 0.489 | 0.539 | 0.533 | 0.500 | 0.578 | 0.185 | 80 |
| 3 | recognition_boundary | hippocampus | 17 | 180 | 3 | 0.333 | 0.311 | 0.289 | 0.322 | 0.300 | 0.244 | 0.328 | 0.617 | 80 |
| 4 | recognition_target_foil | all_units | 35 | 180 | 2 | 0.500 | 0.472 | 0.472 | 0.578 | 0.561 | 0.494 | 0.567 | 0.080 | 200 |
| 4 | recognition_boundary | all_units | 35 | 180 | 3 | 0.333 | 0.400 | 0.300 | 0.306 | 0.344 | 0.356 | 0.306 | 0.731 | 200 |
| 4 | recognition_target_foil | hippocampus | 25 | 180 | 2 | 0.500 | 0.389 | 0.494 | 0.583 | 0.572 | 0.528 | 0.639 | 0.062 | 80 |
| 4 | recognition_boundary | hippocampus | 25 | 180 | 3 | 0.333 | 0.333 | 0.317 | 0.311 | 0.328 | 0.400 | 0.333 | 0.728 | 80 |
| 5 | recognition_target_foil | all_units | 30 | 180 | 2 | 0.500 | 0.506 | 0.461 | 0.511 | 0.450 | 0.522 | 0.528 | 0.478 | 200 |
| 5 | recognition_boundary | all_units | 30 | 180 | 3 | 0.333 | 0.317 | 0.278 | 0.233 | 0.283 | 0.328 | 0.311 | 0.990 | 200 |
| 5 | recognition_target_foil | hippocampus | 16 | 180 | 2 | 0.500 | 0.472 | 0.444 | 0.433 | 0.406 | 0.506 | 0.506 | 0.938 | 80 |
| 5 | recognition_boundary | hippocampus | 16 | 180 | 3 | 0.333 | 0.283 | 0.322 | 0.311 | 0.289 | 0.294 | 0.367 | 0.691 | 80 |
| 6 | recognition_target_foil | all_units | 19 | 180 | 2 | 0.500 | 0.489 | 0.489 | 0.539 | 0.522 | 0.511 | 0.567 | 0.234 | 200 |
| 6 | recognition_boundary | all_units | 19 | 180 | 3 | 0.333 | 0.350 | 0.350 | 0.317 | 0.328 | 0.317 | 0.389 | 0.697 | 200 |
| 6 | recognition_target_foil | hippocampus | 6 | 180 | 2 | 0.500 | 0.550 | 0.450 | 0.539 | 0.533 | 0.533 | 0.533 | 0.198 | 80 |
| 6 | recognition_boundary | hippocampus | 6 | 180 | 3 | 0.333 | 0.317 | 0.339 | 0.356 | 0.344 | 0.306 | 0.344 | 0.358 | 80 |
| 7 | recognition_target_foil | all_units | 34 | 180 | 2 | 0.500 | 0.456 | 0.472 | 0.600 | 0.594 | 0.567 | 0.578 | 0.020 | 200 |
| 7 | recognition_boundary | all_units | 34 | 180 | 3 | 0.333 | 0.383 | 0.356 | 0.350 | 0.339 | 0.356 | 0.333 | 0.408 | 200 |
| 7 | recognition_target_foil | hippocampus | 20 | 180 | 2 | 0.500 | 0.506 | 0.489 | 0.550 | 0.522 | 0.461 | 0.550 | 0.099 | 80 |
| 7 | recognition_boundary | hippocampus | 20 | 180 | 3 | 0.333 | 0.361 | 0.394 | 0.383 | 0.406 | 0.339 | 0.356 | 0.123 | 80 |
| 8 | recognition_target_foil | all_units | 33 | 180 | 2 | 0.500 | 0.528 | 0.478 | 0.511 | 0.539 | 0.517 | 0.544 | 0.468 | 200 |
| 8 | recognition_boundary | all_units | 33 | 180 | 3 | 0.333 | 0.278 | 0.356 | 0.356 | 0.322 | 0.311 | 0.422 | 0.338 | 200 |
| 8 | recognition_target_foil | hippocampus | 26 | 180 | 2 | 0.500 | 0.561 | 0.500 | 0.561 | 0.589 | 0.539 | 0.633 | 0.123 | 80 |
| 8 | recognition_boundary | hippocampus | 26 | 180 | 3 | 0.333 | 0.311 | 0.322 | 0.339 | 0.306 | 0.294 | 0.372 | 0.506 | 80 |
| 9 | recognition_target_foil | all_units | 31 | 180 | 2 | 0.500 | 0.594 | 0.544 | 0.483 | 0.500 | 0.528 | 0.550 | 0.627 | 200 |
| 9 | recognition_boundary | all_units | 31 | 180 | 3 | 0.333 | 0.300 | 0.328 | 0.289 | 0.306 | 0.367 | 0.356 | 0.891 | 200 |
| 9 | recognition_target_foil | hippocampus | 16 | 180 | 2 | 0.500 | 0.506 | 0.450 | 0.472 | 0.506 | 0.489 | 0.467 | 0.728 | 80 |
| 9 | recognition_boundary | hippocampus | 16 | 180 | 3 | 0.333 | 0.339 | 0.306 | 0.333 | 0.294 | 0.333 | 0.372 | 0.444 | 80 |
| 19 | recognition_target_foil | all_units | 16 | 180 | 2 | 0.500 | 0.494 | 0.594 | 0.494 | 0.522 | 0.533 | 0.544 | 0.577 | 200 |
| 19 | recognition_boundary | all_units | 16 | 180 | 3 | 0.333 | 0.317 | 0.378 | 0.344 | 0.328 | 0.311 | 0.322 | 0.413 | 200 |
| 19 | recognition_target_foil | hippocampus | 12 | 180 | 2 | 0.500 | 0.494 | 0.533 | 0.522 | 0.539 | 0.506 | 0.506 | 0.346 | 80 |
| 19 | recognition_boundary | hippocampus | 12 | 180 | 3 | 0.333 | 0.283 | 0.317 | 0.250 | 0.256 | 0.328 | 0.272 | 0.938 | 80 |

## Neurons and trials before accuracy beats chance

A neuron count beats chance when logistic-regression accuracy on a subset of that size exceeds the majority-class rate and a 40-shuffle test gives p < 0.05. Empty cells did not beat chance at any tested size.

| subject | task | units_available | trials_available | neurons_to_beat_chance | accuracy | p_value |
| --- | --- | --- | --- | --- | --- | --- |
| P15HMH | image_category | 20 | 100 |  |  |  |
| P15HMH | old_new | 20 | 100 |  |  |  |
| P16HMH | image_category | 18 | 100 |  |  |  |
| P16HMH | old_new | 18 | 100 |  |  |  |
| 11 | recognition_target_foil | 14 | 180 |  |  |  |
| 11 | recognition_boundary | 14 | 180 |  |  |  |
| 12 | recognition_target_foil | 28 | 180 |  |  |  |
| 12 | recognition_boundary | 28 | 180 |  |  |  |
| 13 | recognition_target_foil | 48 | 180 | 5 | 0.583 | 0.049 |
| 13 | recognition_boundary | 48 | 180 |  |  |  |
| 14 | recognition_target_foil | 30 | 180 |  |  |  |
| 14 | recognition_boundary | 30 | 180 |  |  |  |
| 15 | recognition_target_foil | 31 | 180 | 31 | 0.594 | 0.024 |
| 15 | recognition_boundary | 31 | 180 |  |  |  |
| 16 | recognition_target_foil | 14 | 180 |  |  |  |
| 16 | recognition_boundary | 14 | 180 |  |  |  |
| 17 | recognition_target_foil | 27 | 180 |  |  |  |
| 17 | recognition_boundary | 27 | 180 |  |  |  |
| 18 | recognition_target_foil | 29 | 180 |  |  |  |
| 18 | recognition_boundary | 29 | 180 |  |  |  |
| 1 | recognition_target_foil | 43 | 180 |  |  |  |
| 1 | recognition_boundary | 43 | 180 |  |  |  |
| 2 | recognition_target_foil | 45 | 180 | 2 | 0.578 | 0.024 |
| 2 | recognition_boundary | 45 | 180 |  |  |  |
| 3 | recognition_target_foil | 31 | 180 |  |  |  |
| 3 | recognition_boundary | 31 | 180 |  |  |  |
| 4 | recognition_target_foil | 35 | 180 | 10 | 0.589 | 0.024 |
| 4 | recognition_boundary | 35 | 180 |  |  |  |
| 5 | recognition_target_foil | 30 | 180 |  |  |  |
| 5 | recognition_boundary | 30 | 180 | 2 | 0.389 | 0.049 |
| 6 | recognition_target_foil | 19 | 180 |  |  |  |
| 6 | recognition_boundary | 19 | 180 |  |  |  |
| 7 | recognition_target_foil | 34 | 180 | 10 | 0.578 | 0.024 |
| 7 | recognition_boundary | 34 | 180 | 2 | 0.411 | 0.024 |
| 8 | recognition_target_foil | 33 | 180 |  |  |  |
| 8 | recognition_boundary | 33 | 180 |  |  |  |
| 9 | recognition_target_foil | 31 | 180 |  |  |  |
| 9 | recognition_boundary | 31 | 180 |  |  |  |
| 19 | recognition_target_foil | 16 | 180 |  |  |  |
| 19 | recognition_boundary | 16 | 180 |  |  |  |

Trial subsamples use the full population of that session. Real sessions here have on the order of tens of units, not hundreds, so the curve stops at the units in the file.

## Motor cortex sanity check

MC_Maze_Small, macaque M1 and PMd, DANDI:000140. This is not a memory dataset. The condition decoder uses the same logistic regression, LDA, and factor-analysis path. The Kalman filter reads binned spikes from movement onset and is compared with decoders retrained on shuffled velocity trials.

Maze condition, subject Jenkins: 9 conditions, 100 trials, 142 units. Chance 0.120. Logistic regression at 500 ms 0.6, p=0.004975124378109453 (200 shuffles). LDA 0.61. Factor analysis 0.45. GRU 0.33999999999999997.

Kalman filter, 0.05 s bins, 142 units, 70 train and 30 test trials. Correlation 0.556. Shuffled-velocity mean 0.035. p=0.048 from 20 retrains. Source: real recordings.

Kalman filter, 0.1 s bins, 142 units, 70 train and 30 test trials. Correlation 0.564. Shuffled-velocity mean 0.020. p=0.048 from 20 retrains. Source: real recordings.

Figure: `reports/figures/decoder_neuron_curve.png`.
