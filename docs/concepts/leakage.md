# Data leakage

**Leakage** is information reaching a model during training that it would not have when
making real predictions. It makes test scores look better than the model is, and nothing
crashes to warn you.

Kapoor and Narayanan's survey,
[Leakage and the Reproducibility Crisis in ML-based Science](https://arxiv.org/abs/2207.07048),
sorts leakage into eight types. They make a useful checklist for any pipeline. This is
how the `iris` pipeline answers it:

| Type | Question to ask | In `iris` |
| --- | --- | --- |
| L1.1 No test set | Is the model scored on data it has not seen? | `split` holds out a test set |
| L1.2 Preprocessing on all data | Is every fitted transformation fit on training data only? | `scaler` uses the training split; tested |
| L1.3 Feature selection on all data | Were features chosen without looking at the test set? | No feature selection |
| L1.4 Duplicates | Can one example be in both sets? | `deduplicated_data` runs before `split`; tested |
| L2 Illegitimate features | Would each feature be known at prediction time, and is none a stand-in for the answer? | All four are measurements of the flower |
| L3.1 Temporal leakage | When predicting the future, is the test data later than the training data? | The data has no time order |
| L3.2 Dependent samples | Do related samples (same person, same site) fall on both sides? | Unknown: the dataset does not record groups |
| L3.3 Sampling bias | Does the test set resemble the data the claim is about? | Species are equally common here, which need not hold in nature |

The first four can be checked by code, so they belong in tasks and tests. The rest need
knowledge of where the data came from, so they belong in the pipeline's design notes.

A related trap is choosing settings by their test score. Once the test set has guided a
choice, it no longer measures performance on unseen data. Make choices on separate
validation data and keep the test set for the final measurement.

## Why order in the graph matters

Much of type 1 leakage is an ordering mistake: something is fitted before the split when it
should come after, or cleaned after the split when it should come before. A DAG makes the
order explicit. In `pipelab show iris`, `deduplicated_data` is upstream of `split`, and
`scaler` is downstream of it.
