# 00_ingest_bq_data.R
# Ingests the BigQuery export (bq.csv) and maps it to the standard format.

library(dplyr)
library(lubridate)

cat("=== 00 Ingest BigQuery Data ===\n")

# Path to the raw bq.csv
BQ_CSV_PATH <- "c:/Users/LENOVO/Music/ESDA/bq.csv"

# Helper to resolve project root
get_project_root <- function() {
  script_dir <- tryCatch(
    dirname(normalizePath(sys.frame(1)$ofile)),
    error = function(e) getwd()
  )
  if (grepl("r_scripts", script_dir, fixed = TRUE))
    return(dirname(script_dir))
  return(script_dir)
}

PROJECT_ROOT <- get_project_root()
OUT_FILE     <- file.path(PROJECT_ROOT, "data", "customer_journeys.csv")

if (!file.exists(BQ_CSV_PATH)) {
  stop(paste("BigQuery dataset not found at:", BQ_CSV_PATH))
}

cat("Reading BigQuery data from:", BQ_CSV_PATH, "\n")
raw_bq <- read.csv(BQ_CSV_PATH, stringsAsFactors = FALSE)
cat("Loaded", nrow(raw_bq), "rows.\n")
cat("Columns found:", paste(names(raw_bq), collapse = ", "), "\n")

# Trim whitespace and handle potential issues
names(raw_bq) <- trimws(names(raw_bq))

cat("Transforming columns...\n")
# Map with fallback for missing columns
safe_get <- function(df, col, default = NA) {
  if (col %in% names(df)) df[[col]] else rep(default, nrow(df))
}

df <- data.frame(
  Cookie = as.character(safe_get(raw_bq, "user_id")),
  Time   = safe_get(raw_bq, "visit_time"),
  Interaction = "click",
  # Try both versions of column names
  Conversion_Raw = safe_get(raw_bq, "conversions", safe_get(raw_bq, "h_conversion", "0")),
  Value_Raw = safe_get(raw_bq, "revenue", safe_get(raw_bq, "h_total_transaction_revenue", "0")),
  Source = safe_get(raw_bq, "source", safe_get(raw_bq, "h_source", "(direct)")),
  Medium = safe_get(raw_bq, "medium", safe_get(raw_bq, "h_medium", "(none)")),
  stringsAsFactors = FALSE
) %>%
  mutate(
    # Trim and convert to numeric safely
    Conversion = as.integer(trimws(as.character(Conversion_Raw))),
    Conversion_Value = as.numeric(trimws(as.character(Value_Raw))),
    Channel = paste(Source, Medium, sep = " / ")
  ) %>%
  mutate(
    # Cap Conversion at 1 for binary classification models (logistic regression)
    Conversion = ifelse(Conversion > 0, 1L, 0L)
  ) %>%
  filter(!is.na(Cookie), !is.na(Time))

# Fallback: if Conversion are all NA, try to detect boolean or other formats
if (all(is.na(df$Conversion))) {
  cat("Warning: All conversions are NA. Attempting boolean detection...\n")
  df$Conversion <- ifelse(tolower(trimws(as.character(df$Conversion_Raw))) %in% c("1", "true", "t"), 1L, 0L)
}
df$Conversion[is.na(df$Conversion)] <- 0L
df$Conversion_Value[is.na(df$Conversion_Value)] <- 0.0

cat("Preview of conversions:\n")
print(table(df$Conversion))

# Clean up channel names (e.g., remove "(none)" or "(not set)" if possible, 
# but usually it's better to keep them for attribution)
df$Channel <- gsub(" / \\(none\\)", "", df$Channel)
df$Channel <- gsub("\\(direct\\) / ", "", df$Channel)

cat("Saving cleaned data to:", OUT_FILE, "\n")
dir.create(dirname(OUT_FILE), showWarnings = FALSE, recursive = TRUE)
write.csv(df, OUT_FILE, row.names = FALSE)

cat("✓ Data ingestion complete.\n")
cat("  Final Rows:", nrow(df), "\n")
cat("  Unique Cookies:", length(unique(df$Cookie)), "\n")
cat("  Total Conversions:", sum(df$Conversion), "\n")
