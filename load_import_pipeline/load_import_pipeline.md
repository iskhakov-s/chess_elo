#  FIDE to DuckDB Pipeline

## Step 1 –– Scrape
`scrape()` in `scrape_orig.py` takes the data off the FIDE website and puts it in the `fide_historical_ratings` folder.

## Step 2 -- Reformat
`reformat.py` provides a suite of functions to fix various errors in data formatting, including inconsistent spacing, blank rows, and placing column indicators. Outputs to `fide_historical_ratings_reformatted`.

## Step 3 -- Import
`import_to_db.py` imports the data from the reformatted CSVs into the local DuckDB database.

## Step 4 -- DBT
The rest of the transformation process is performed with DBT on the MotherDuck cloud server.

## Olimpbase
`import_olimpbase.py` imports the pre-2001 data from the olimpbase source. downloading was performed manually and the olimpbase data required a lot less cleanup to be usable.

## Updating With New Monthly Data
`load_import_new_data.py` Reimplements steps 1-3 but just for months that weren't done already. This is a little more straightforward since the formatting is more consistent in newer months. 