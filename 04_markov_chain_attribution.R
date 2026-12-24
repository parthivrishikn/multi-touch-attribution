# ============================================================
# 04_markov_chain_attribution.R
# Markov Chain attribution: transition matrix + removal effect
# Uses the ChannelAttribution package
# ============================================================

library(dplyr)
library(ChannelAttribution)

cat("=== 04 Markov Chain Attribution ===\n")

PROJECT_ROOT <- tryCatch(
  dirname(normalizePath(dirname(sys.frame(1)$ofile))),
  error = function(e) "c:/Users/LENOVO/Music/ESDA/multi_touch_attribution"
)

journeys <- readRDS(file.path(PROJECT_ROOT, "data", "journeys_processed.rds"))

# ── Prepare ChannelAttribution input ─────────────────────────
# heuristic_models / markov_model expect:
#   path      : "Ch1 > Ch2 > Ch3"   (separator " > ")
#   total_conversions : integer
#   total_null        : integer (non-converting)

ca_input <- journeys %>%
  group_by(path, converted) %>%
  summarise(n = n(), .groups = "drop") %>%
  tidyr::pivot_wider(names_from = converted, values_from = n, values_fill = 0)

# Ensure both columns exist before renaming
if (!"1" %in% names(ca_input)) ca_input$`1` <- 0
if (!"0" %in% names(ca_input)) ca_input$`0` <- 0

ca_input <- ca_input %>%
  rename(
    total_conversions = any_of(c("1")),
    total_null        = any_of(c("0"))
  )

cat("Unique paths for Markov model:", nrow(ca_input), "\n")

# ── Markov Chain (order 1) ───────────────────────────────────
cat("Running Markov chain model (order 1)...\n")
markov_result <- markov_model(
  ca_input,
  var_path          = "path",
  var_conv          = "total_conversions",
  var_null          = "total_null",
  order             = 1,
  var_value         = NULL,
  sep               = " > ",
  out_more          = TRUE   # gives transition matrix + removal effects
)

markov_scores <- markov_result$result %>%
  rename(Channel = channel_name, markov_conversions = total_conversions) %>%
  mutate(
    markov_pct = markov_conversions / sum(markov_conversions) * 100,
    model      = "Markov_Chain"
  ) %>%
  arrange(desc(markov_pct))

cat("\nMarkov Chain Attribution Results:\n")
print(markov_scores %>% select(Channel, markov_conversions, markov_pct))

# ── Transition Matrix ────────────────────────────────────────
trans_mat <- markov_result$transition_matrix
cat("\nTransition matrix dimensions:", nrow(trans_mat), "x", ncol(trans_mat), "\n")

# Save both
saveRDS(markov_scores, file.path(PROJECT_ROOT, "data", "markov_scores.rds"))
saveRDS(trans_mat,     file.path(PROJECT_ROOT, "data", "markov_transition_matrix.rds"))
cat("\n✓ Markov scores and transition matrix saved.\n")

# ── Also compute heuristic baselines (first/last touch) ──────
heuristic_result <- heuristic_models(
  ca_input,
  var_path = "path",
  var_conv = "total_conversions",
  sep      = " > "
)

heuristic_scores <- heuristic_result %>%
  rename(Channel = channel_name)

saveRDS(heuristic_scores, file.path(PROJECT_ROOT, "data", "heuristic_scores.rds"))
cat("✓ Heuristic (first/last touch) scores saved.\n")
