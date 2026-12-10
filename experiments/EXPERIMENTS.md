# Neural-network experiment results

## Summary

This report uses the test-split rows in
`experiments/nn/runs/<automaton>/results.json`. The dataset has 3000 runs per
automaton, 64 stored generations after generation 0, and run-level
train/validation/test splits. The model for each horizon was trained directly
to map generation `t` to generation `t + n`.

All 42 automaton/horizon combinations now have CNN test scores. The CNN learned
short horizons nearly perfectly for every automaton. It also remains clearly
better than both baselines at many intermediate horizons:

- Game of Life: clearly useful through `n = 32`; at `n = 64` it is effectively
  equal to the majority baseline.
- Brian's Brain: useful through `n = 8`; `n = 16` is nearly tied, and the
  `n = 32` and `n = 64` rows do not improve over the better baseline.
- Cyclic-4: useful through `n = 32`; at `n = 64` it is essentially tied with
  the two baselines.
- Voter: clearly useful through `n = 64`, although at `n = 64` `grid_exact`
  reaches 9.67% and is below the majority baseline's 11.33%.
- Crystal Growth: clearly useful through `n = 32`; at `n = 64` it beats the
  majority cell-accuracy baseline but still has zero exact grids.
- Rule 30: perfect test accuracy through `n = 4`; useful on cell accuracy at
  `n = 8` and `n = 16`, then it is near the baselines and all grids are wrong
  from `n = 8` onward.

## Experimental setup

The CNN is horizon-aware: each horizon has a separate residual dilated network
with one-hot input, circular 3 x 3 convolutions, and 16 hidden channels.
The receptive radius grows from 1 cell at `n = 1` to 16 for 2D grids at
`n = 16`-`64`. Rule 30 uses the same horizon-aware idea with circular 1D
convolutions and a receptive radius from 1 to 64.

| Setting | 2D CNN runs | Rule 30 run |
| --- | --- | --- |
| States / output | 2, 3, or 4 state logits | 2 state logits |
| Batch size | 256 | 256 |
| Learning rate | 0.001 | 0.001 |
| Weight decay | 0.00001 | 0.00001 |
| Maximum epochs per horizon | 10 | 10 |
| Early-stopping patience | 3 epochs | 10 epochs |
| Seed | 42, horizon seeds 43, 44, 46, 50, 58, 74, 106 | 42, same horizon seeds |
| Optimiser framework | PyTorch 2.14.1+cu132 | PyTorch 2.14.1+cu132 |
| Hardware | NVIDIA GeForce RTX 4070 SUPER | NVIDIA GeForce RTX 4070 SUPER |

For Game of Life, Brian's Brain, Cyclic-4, Voter, and Crystal Growth, the CNN
uses 9618 to 9940 parameters depending on state count and horizon. Rule 30 uses
from 146 to 4850 parameters across horizons. Every horizon was trained for the
full intended 70 horizon runs except Cyclic-4, whose run was recorded at 67
epochs combined across the seven horizons.

Training time was 237.946 seconds for Game of Life, 241.009 seconds for
Brian's Brain, 238.540 seconds for Cyclic-4, 242.714 seconds for Voter,
240.660 seconds for Crystal Growth, and 151.881 seconds for Rule 30.

## Complete CNN test results

Each row is `cell_accuracy / grid_exact / changed_cell_accuracy`. An exact grid
is counted only when every cell is correct.

| Automaton | n = 1 | n = 2 | n = 4 | n = 8 | n = 16 | n = 32 | n = 64 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Game of Life | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 | 0.8889 / 0.0868 / 0.5649 | 0.8867 / 0.0871 / 0.5423 | 0.8900 / 0.0842 / 0.5681 | 0.8958 / 0.0779 / 0.6193 | 0.9046 / 0.0167 / 0.8359 |
| Brian's Brain | 1.0000 / 0.9996 / 1.0000 | 0.9950 / 0.4080 / 0.9746 | 0.9455 / 0.1602 / 0.6828 | 0.9366 / 0.1419 / 0.6272 | 0.9355 / 0.0733 / 0.6027 | 0.9455 / 0.0715 / 0.6936 | 0.9565 / 0.0900 / 0.8803 |
| Cyclic-4 | 1.0000 / 0.9947 / 1.0000 | 0.9876 / 0.0163 / 0.9864 | 0.9184 / 0.0003 / 0.9194 | 0.7636 / 0.0001 / 0.7081 | 0.5846 / 0.0000 / 0.4458 | 0.4577 / 0.0000 / 0.3919 | 0.2514 / 0.0000 / 0.2415 |
| Voter | 1.0000 / 1.0000 / 1.0000 | 0.9990 / 0.8575 / 0.9409 | 0.9984 / 0.8254 / 0.9228 | 0.9975 / 0.7761 / 0.9002 | 0.9965 / 0.7230 / 0.8827 | 0.9943 / 0.6094 / 0.8630 | 0.9472 / 0.0967 / 0.9224 |
| Crystal Growth | 1.0000 / 1.0000 / 1.0000 | 0.9994 / 0.8669 / 0.9755 | 0.9970 / 0.7422 / 0.9566 | 0.9901 / 0.6329 / 0.9169 | 0.9898 / 0.7235 / 0.9237 | 0.9836 / 0.5948 / 0.9517 | 0.7643 / 0.0000 / 0.8823 |
| Rule 30 | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 | 0.8342 / 0.0000 / 0.8319 | 0.5318 / 0.0000 / 0.5409 | 0.4994 / 0.0000 / 0.4774 | 0.5023 / 0.0000 / 0.6350 |

The complete test row counts include 19,200 pairs at `n = 1`, 18,900 at
`n = 2`, 18,300 at `n = 4`, 17,100 at `n = 8`, 14,700 at `n = 16`,
9900 at `n = 32`, and 300 at `n = 64`. The smaller `n = 64` set contains one
pair per test run, from generation 0.

## Comparison with baselines

This table reports the CNN and the better baseline for each automaton and
horizon. Baseline values are the maximum available copy/majority score;
cell accuracy and grid exact can belong to different baselines. The table uses
`cell_accuracy / grid_exact`.

| Automaton | n = 1 | n = 2 | n = 4 | n = 8 | n = 16 | n = 32 | n = 64 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Game of Life CNN | 1.000 / 1.000 | 1.000 / 1.000 | 0.889 / 0.087 | 0.887 / 0.087 | 0.890 / 0.084 | 0.896 / 0.078 | 0.905 / 0.017 |
| Better baseline | 0.887 / 0.035 | 0.873 / 0.085 | 0.876 / 0.084 | 0.880 / 0.083 | 0.886 / 0.081 | 0.895 / 0.074 | 0.905 / 0.017 |
| Brian's Brain CNN | 1.000 / 1.000 | 0.995 / 0.408 | 0.946 / 0.160 | 0.937 / 0.142 | 0.936 / 0.073 | 0.946 / 0.072 | 0.956 / 0.090 |
| Better baseline | 0.916 / 0.067 | 0.919 / 0.068 | 0.923 / 0.070 | 0.928 / 0.072 | 0.936 / 0.073 | 0.945 / 0.097 | 0.956 / 0.090 |
| Cyclic-4 CNN | 1.000 / 0.995 | 0.988 / 0.016 | 0.918 / 0.000 | 0.764 / 0.000 | 0.585 / 0.000 | 0.458 / 0.000 | 0.251 / 0.000 |
| Better baseline | 0.670 / 0.000 | 0.392 / 0.000 | 0.251 / 0.000 | 0.373 / 0.000 | 0.437 / 0.000 | 0.320 / 0.000 | 0.251 / 0.000 |
| Voter CNN | 1.000 / 1.000 | 0.999 / 0.857 | 0.998 / 0.825 | 0.998 / 0.776 | 0.997 / 0.723 | 0.994 / 0.609 | 0.947 / 0.097 |
| Better baseline | 0.991 / 0.790 | 0.990 / 0.788 | 0.988 / 0.781 | 0.985 / 0.766 | 0.982 / 0.728 | 0.973 / 0.597 | 0.641 / 0.113 |
| Crystal Growth CNN | 1.000 / 1.000 | 0.999 / 0.867 | 0.997 / 0.742 | 0.990 / 0.633 | 0.990 / 0.723 | 0.984 / 0.595 | 0.764 / 0.000 |
| Better baseline | 0.990 / 0.810 | 0.982 / 0.807 | 0.970 / 0.800 | 0.956 / 0.786 | 0.945 / 0.751 | 0.918 / 0.631 | 0.640 / 0.000 |
| Rule 30 CNN | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 0.834 / 0.000 | 0.532 / 0.000 | 0.499 / 0.000 | 0.502 / 0.000 |
| Better baseline | 0.505 / 0.000 | 0.503 / 0.000 | 0.502 / 0.000 | 0.502 / 0.000 | 0.501 / 0.000 | 0.501 / 0.000 | 0.498 / 0.000 |

## Per-automaton findings

### Game of Life

The CNN reaches perfect test cell and grid accuracy at `n = 1` and `n = 2`.
It remains above the baselines on both cell accuracy and grid exact at
`n = 4`, `8`, `16`, and `32`. At `n = 64`, its 90.4551% cell accuracy and
1.6667% grid exact are effectively identical to the majority baseline
(90.4606% and 1.6667%). `changed_cell_accuracy` rises to 83.5871% at
`n = 64`, even though no full-grid improvement remains.

### Brian's Brain

Brian's Brain is learned almost perfectly at `n = 1`: 99.9999% cell accuracy,
99.9635% grid exact, and 99.9994% changed-cell accuracy. The model is clearly
ahead at `n = 2` and `n = 4`, and remains ahead of the baselines at `n = 8`.
At `n = 16`, all CNN and baseline values are nearly tied. At `n = 32`, its
94.5505% cell accuracy is slightly above baseline but grid exact is below the
copy baseline. At `n = 64`, the CNN reproduces the better-baseline result
(95.6475% cell accuracy and 9.0% grid exact). This indicates a strong
short-horizon learned rule but no useful improvement at the longest horizon.

### Cyclic-4

Cyclic-4 is nearly perfect at `n = 1` (99.9994% cells and 99.4687% grids).
It remains far ahead of the baselines through `n = 32`: cell accuracy falls
from 98.7641% at `n = 2` to 45.7656% at `n = 32`, while exact grids fall
quickly after `n = 2`. At `n = 64`, 25.1436% cell accuracy is effectively the
best-baseline value of 25.14%, with both grid-exact scores at zero.

### Voter

Voter is the strongest long-horizon 2D result. The CNN is perfect at `n = 1`
and retains 99.7438% cell accuracy through `n = 8`, 99.4338% at `n = 32`,
and 94.7223% at `n = 64`. Grid exact is 100% at `n = 1`, 85.746% at `n = 2`,
and 60.9394% at `n = 32`. It beats the copy baseline at every horizon. At
`n = 64`, it greatly improves cell accuracy and changed-cell accuracy but does
not exceed the majority baseline's 11.33% grid exact.

### Crystal Growth

Crystal Growth is learned with 100% test accuracy at `n = 1`. It remains
strong through `n = 32`, with 98.3620% cell accuracy and 59.4848% grid exact
at `n = 32`. It beats the copy baseline on both reported metrics through
`n = 32`, despite the von Neumann rule not matching the CNN's full 3 x 3
convolution neighbourhood. At `n = 64`, 76.4336% cell accuracy improves over
the majority baseline's 64.04%, but the grid-exact result remains zero for
both model and baseline.

### Rule 30

The 1D CNN learns Rule 30 perfectly in test at `n = 1`, `2`, and `4`. At
`n = 8`, cell accuracy is 83.4232% with 83.1948% changed-cell accuracy, but
no complete grid is exact. At `n = 16`, 53.1768% cell accuracy is still above
the approximately 50% baselines, while `n = 32` and `n = 64` are at baseline
level. This confirms the expected sensitivity to horizon while also showing
that a model with sufficient receptive radius learns the rule precisely for
the shortest tested horizons.

## Interpretation and limitations

- The 80/10/10 dataset split is run-level, so test runs are not seen during
  training or validation.
- All reported findings use test metrics. Validation history was not used for
  the final conclusions.
- `changed_cell_accuracy` is especially useful for class-imbalanced automata,
  but it is not included in the baseline JSON files.
- `grid_exact` is strict and often drops sharply because one incorrect cell
  makes a world wrong.
- The `n = 64` test set has only 300 pairs, so small differences from its
  baselines should not be over-interpreted.
- Direct prediction was trained separately at every horizon. These results do
  not test repeatedly feeding one-step predictions back into the model.
- Rule 30 has 128 cells per row, compared with 1024 cells in the 32 x 32
  grids, so raw grid-exact results are not perfectly comparable across all
  automata.
- The training budget is at most 10 epochs per horizon. A result close to a
  baseline can reflect the horizon, the training budget, or both.

## Result files

- CNN test results: `experiments/nn/runs/<automaton>/results.json`
- Example predictions: `experiments/nn/runs/<automaton>/predictions.npz`
- Training histories: `experiments/nn/runs/<automaton>/training_history.csv`
- Loss plots: `experiments/nn/runs/<automaton>/loss_n*.png`
- Model weights: `experiments/nn/runs/<automaton>/weights/`
