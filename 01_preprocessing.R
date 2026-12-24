# ============================================================
# 01_preprocessing.R
# Load raw customer journey data and reconstruct ordered paths
# ============================================================

library(dplyr)
library(lubridate)

cat("=== 01 Preprocessing ===\n")

BASE_DIR <- file.path(dirname(dirname(getwd())),
                      "multi_touch_attribution")

# Helper to resolve project root regardless of how the script is called
get_project_root <- function() {
  script_dir <- tryCatch(
    dirname(normalizePath(sys.frame(1)$ofile)),
    error = function(e) getwd()
  )
  # Walk up if we're in r_scripts/
  if (grepl("r_scripts", script_dir, fixed = TRUE))
    return(dirname(script_dir))
  return(script_dir)
}

PROJECT_ROOT <- get_project_root()
DATA_PATH    <- file.path(PROJECT_ROOT, "data", "customer_journeys.csv")

cat("Loading data from:", DATA_PATH, "\n")
raw <- read.csv(DATA_PATH, stringsAsFactors = FALSE)
cat("Raw rows:", nrow(raw), " | Columns:", paste(names(raw), collapse=", "), "\n")

# ── Standardise column names ────────────────────────────────
names(raw) <- tolower(gsub("\\.", "_", names(raw)))

# Detect cookie/user column
user_col <- intersect(c("cookie","user_id","userid"), names(raw))[1]
if (is.na(user_col)) stop("No user/cookie column found!")
raw <- raw %>% rename(Cookie = !!user_col)

# Detect channel column
chan_col <- intersect(c("channel","marketing_channel","source"), names(raw))[1]
raw <- raw %>% rename(Channel = !!chan_col)

# Detect time column
time_col <- intersect(c("time","timestamp","date_time","datetime","visit_time"), names(raw))[1]
raw <- raw %>% rename(Time = !!time_col)

# Detect conversion column
conv_col <- intersect(c("conversion","converted","is_conversion","h_conversion"), names(raw))[1]
raw <- raw %>% rename(Conversion = !!conv_col)

raw$Conversion <- as.integer(raw$Conversion)
# BigQuery UTC timestamps: "2017-03-27 15:57:46.000000 UTC"
raw$Time       <- parse_date_time(raw$Time,
                                  orders = c("ymd HMS","ymd HM","ymd","dmy HMS","mdy HMS","ymd HMS z"),
                                  quiet = TRUE)

cat("Raw conversions in preprocessing:", sum(raw$Conversion, na.rm = TRUE), "\n")
cat("Rows with missing Time after parsing:", sum(is.na(raw$Time)), "\n")
if (sum(is.na(raw$Time)) > 0) {
  cat("First few failed time strings:", paste(head(raw$Time[is.na(raw$Time)]), collapse=", "), "\n")
}

# ── Build per-user journeys ─────────────────────────────────
journeys <- raw %>%
  filter(!is.na(Time), !is.na(Channel), Channel != "") %>%
  arrange(Cookie, Time) %>%
  group_by(Cookie) %>%
  summarise(
    path        = paste(Channel, collapse = " > "),
    n_touches   = n(),
    converted   = max(Conversion, na.rm = TRUE),
    first_touch = first(Channel),
    last_touch  = last(Channel),
    channels    = list(Channel),
    .groups = "drop"
  ) %>%
  filter(n_touches >= 1)

cat("\nJourneys reconstructed:", nrow(journeys))
cat("\nConverted users:", sum(journeys$converted))
cat("\nConversion rate:", round(mean(journeys$converted)*100, 2), "%\n")
cat("\nChannel distribution:\n")
print(sort(table(raw$Channel), decreasing = TRUE))

# Save processed journeys
out_path <- file.path(PROJECT_ROOT, "data", "journeys_processed.rds")
saveRDS(journeys, out_path)
cat("\n✓ Processed journeys saved to:", out_path, "\n")

# Also save raw for downstream scripts
saveRDS(raw, file.path(PROJECT_ROOT, "data", "raw_processed.rds"))
