# ============================================================
# Multi-Touch Attribution - Markov Chain Model (R)
# Uses channelAttribution package for transition modeling
# Called from Python via subprocess
# ============================================================

suppressMessages({
  if (!requireNamespace("channelAttribution", quietly = TRUE)) install.packages("channelAttribution", repos = "https://cran.r-project.org")
  if (!requireNamespace("dplyr", quietly = TRUE)) install.packages("dplyr", repos = "https://cran.r-project.org")
  library(channelAttribution)
  library(dplyr)
})

args <- commandArgs(trailingOnly = TRUE)
input_csv  <- args[1]   # path to journey CSV
output_csv <- args[2]   # path to write results

# ── Load journey data ──────────────────────────────────────
df <- read.csv(input_csv, stringsAsFactors = FALSE)

# df must have columns: path, total_conversions, total_null
# path format: "Organic Search > Direct > Referral"

# ── Markov Chain Attribution ───────────────────────────────
model_markov <- markov_model(
  df,
  var_path        = "path",
  var_conv        = "total_conversions",
  var_null        = "total_null",
  order           = 1,
  out_more        = TRUE
)

attribution   <- model_markov$result
removal_effects <- model_markov$removal_effects

# Merge removal effects into attribution
if (!is.null(removal_effects)) {
  colnames(removal_effects) <- c("channel_name", "removal_effect")
  attribution <- merge(attribution, removal_effects, by = "channel_name", all.x = TRUE)
}

# ── Heuristic Models ───────────────────────────────────────
heuristics <- heuristic_models(
  df,
  var_path = "path",
  var_conv = "total_conversions"
)

# Merge heuristics
result <- merge(attribution, heuristics, by = "channel_name", all.x = TRUE)
result[is.na(result)] <- 0

# ── Write output ───────────────────────────────────────────
write.csv(result, output_csv, row.names = FALSE)
cat("SUCCESS\n")
