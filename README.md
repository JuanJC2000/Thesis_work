# Pokémon Thesis Data Processing & Analysis

This README acts to show and explain the entirity of the scripts, notebooks, and datasets used for the thesis submission. Most importantly, they include tools for processing reddit comments, performing NER, sentiment analysis, and the visualising tools used for the results within the domain of Pokemon trading cards for market trends.


---

## CSV Data Files

- **2022_comments_cleaned.csv**  
  Pre-processed and cleaned Reddit comments dataset from 2022. Used as input for NER.

- **2022_comments_merged_ner.csv**  
  2022 dataset with merged NER (Named Entity Recognition) annotations included, ready to use for sentiment analysis.

- **2024_comments_cleaned.csv**  
   Pre-processed and cleaned Reddit comments dataset from 2022. Used as input for NER.

- **2024_comments_merged_ner.csv**  
  2024 dataset with merged NER (Named Entity Recognition) annotations included, ready to use for sentiment analysis.

- **meta_information_table_2022_for_analysis.csv**  
  Aggregated monthly/entity-level dataset for 2022, used for trend analysis and model training.

- **PokeDexCompleteFinal.csv**  
  Complete Pokédex reference table (Pokémon names and identifiers). Used as a knowledge base for NER.

- **pokemon_cards.csv**  
  Dataset of Pokémon trading cards with pricing data. Mainly used to aggregrate pricing data to the meta database.

- **pokemon-tcg-data-master 1999-2023.csv**  
  Master dataset of Pokémon TCG cards from 1999–2023, covering sets, series, and card details.

- **sentiment_comments_2024_pokemon_with_sentiment.csv**  
  2024 dataset enriched with sentiment analysis results.

- **sentiment_test_comments_2022_with_sentiment.csv**  
  2022 dataset enriched with sentiment analysis results.

---

## Python Scripts

- **cleaner.py**  
  Utility script for mainly cleaning Reddit comments in CSV format, removing redundant columns for readability and usability.

- **json_to_csv.py**  
  Converts JSON/JSONL Reddit exports into structured CSV files. 

- **pokemon_thesis_results_pipeline.py**  
  Main analysis pipeline. Loads datasets, performs entity/sentiment aggregation, runs models, and outputs results.

- **pokemon_thesis_visualizations.py**  
  Visualization utilities for generating plots (sentiment distributions, entity counts, etc.).

- **preprocessor.py**  
  Handles preprocessing steps for reddit comments. Conversion cause a lot of special characters to appear, this deals with them as well as applying basic regular expressions.

- **pushshift_filter.py**  
  Filters Pushshift-exported JSONL dumps (Reddit comments/submissions) to a defined timeframe.

- **reddit_scraper.py (REDUNDANT)**  
  Reddit API/Pushshift scraper script for collecting comments and submissions related to Pokémon investing. Was initally used but outputs were limited to 14 day increments. Left in to show development cycle.

- **sentiment_ollama2.py**  
  Runs sentiment analysis on datasets using a local Ollama LLM backend. Takes CSV as input, appends sentiment labels.

---

##  Notebooks

- **spacy_scispacy_ner.ipynb**  
  Jupyter Notebook which performs NER on given input files, applying entity rulers as knowledge bases.

##  JSON Files

- **pokeinvesting_comments_2022_enitre.json**  
  JSON file extracted from the PushShift meta database, containing all comments from r/PokeInvesting for 2022.

- **pokeinvesting_comments_2024_enitre.json**  
  JSON file extracted from the PushShift meta database, containing all comments from r/PokeInvesting for 2024.


---

##  Usage Overview

1. **Data Collection & Cleaning**  
   - Use `pushshift_filter.py` to gather raw Reddit data from the provided JSON files.  
   - convert JSONL to CSV with `json_to_csv.py`, then clean with `preprocess.py`. Use `cleaner.py` to remove redundant columns.

2. **Entity & Sentiment Processing**  
   - Apply NER with notebooks `spacy_scispacy_ner.ipynb` 
   - Run sentiment analysis with `sentiment_ollama2.py`.  
 




