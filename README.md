# A Deep Learning Based Recommendation System for www.aftenposten.no Online Newspaper

Master's thesis project, Machine Learning, KTH Royal Institute of Technology.

**Author:** Dmytro Siniukov
**Supervisor:** Johan Boye, Tobias Norlund
**Examiner:** Viggo Kann
**Host company:** Schibsted Media Group

The unfinished report is in [`docs/Master_Thesis.pdf`](docs/Master_Thesis.pdf). The task is to predict whether a reader of the Norwegian newspaper Aftenposten will click an article shown on the front page. The model is a feed-forward network trained on historical impression and click events. Article text is represented with a 100-topic Latent Dirichlet Allocation embedding, following the feature design of Zheng et al., *DRN: A Deep Reinforcement Learning Framework for News Recommendation* (WWW 2018).

## Layout

```
src/                         feature code and the Snowflake collection script
  article_entry.py           packed article record (timestamps, LDA vectors, tags)
  mean_computation.py        running means used for standardization
  variance_computation.py    running variances used for standardization
  collect_interactions.py    query impressions, join clicks, write TFRecords
notebooks/
  01_article_cache.ipynb     build the on-disk article hash table from the content API
  02_data_collection.ipynb   exploratory collection of the labelled dataset
  03_preprocessing.ipynb     mean/variance and a PCA experiment that was not used
  04_keras_training.ipynb    training runs on the later dataset
  05_keras_training_experiments.ipynb
sql/fetch_impressions.sql    the impression/click query (Appendix A of the report)
data/stats/                  section and tag maps, and the fitted mean/variance
models/                      smaller Keras checkpoints (linear, baseline, wider nets)
environment/                 conda environment used on the GPU machine
vendor/media-content-tools   content-API client used to fetch article bodies
docs/Master_Thesis.pdf       draft report
```

Run scripts and notebooks from the repository root is not required. Notebooks add `src/` to `sys.path` themselves and read `../data` and `../models`. `src/collect_interactions.py` expects the working directory to be the repository root.

## What is not in git

These files stay on the machine that produced them. They are listed in `.gitignore`.

| Path | Why it is absent |
| --- | --- |
| `data/articles/table.dat`, `data/table.dat` | Article hash table, about 575 MB |
| `data/data2.dat`, `data/*.tfrecords` | Labelled training sets |
| `data/lda/lda.pickle`, `data/lda/dictionary.pickle` | LDA model downloaded from `s3://euan-data-dev/green/lda/` |
| `models/model_61_percent.h5`, `models/model_the_best.h5` | Full checkpoints, about 400 MB each |

The smaller networks (`model_linear.h5`, `model_baseline.h5`, `model_2.h5`, `model_more_complex.h5`, and the `*_new` variants that exist) are committed.

## Pipeline

1. **Article cache.** Fetch Aftenposten articles, embed the body and the title with LDA, and store a fixed-width record in `data/articles/table.dat`. See `notebooks/01_article_cache.ipynb` and `src/article_entry.py`.
2. **Labels.** `sql/fetch_impressions.sql` reads impressions and clicks from Snowflake. A click within the lag window is a positive label. Negative impressions are downsampled. Recent and older click histories are kept separately and averaged into two user vectors.
3. **Standardization.** `mean_computation.py` and `variance_computation.py` compute per-feature moments. The fitted objects are in `data/stats/`.
4. **Classification.** A Keras network (TensorFlow 1.10) with dense layers, ReLU, batch normalization, and dropout. The input width used in the notebooks is 333: article LDA vector, two user vectors, position, click-time features, and a one-hot section plus calendar features. Training notebooks are `04` and `05`.

## Setup

The original runs used the conda environment locked in `environment/tf_gpu2.lock.yml` (Python 3.6, TensorFlow 1.10 GPU, CUDA 8). A shorter specification is `environment/environment.yml`.

```bash
conda env create -f environment/environment.yml
conda activate tf_gpu2
pip install -e vendor/media-content-tools
```

Collection talks to Snowflake (Okta) and the Plan3 content API. Passwords are read from the environment and are not stored in this repository.

```bash
export SNOWFLAKE_USER="you@example.com"
export SNOWFLAKE_ACCOUNT="schibsted.eu-west-1"
export CAPI_USERNAME="data_prod"
export CAPI_PASSWORD="..."
python src/collect_interactions.py
```

## Credentials

Do not commit API passwords, Artifactory tokens, or Snowflake extracts. The behavioural tables identify real readers.
