# ============================================================
# 02_linear_attribution.R
# Equal credit to every touchpoint in the conversion path
# ============================================================

library(dplyr)
library(tidyr)

cat("=== 02 Linear Attribution ===\n")

PROJECT_ROOT <- tryCatch(
  dirname(normalizePath(dirname(sys.frame(1)$ofile))),
  error = function(e) "c:/Users/LENOVO/Music/ESDA/multi_touch_attribution"
)

raw       <- readRDS(file.path(PROJECT_ROOT, "data", "raw_processed.rds"))
journeys  <- readRDS(file.path(PROJECT_ROOT, "data", "journeys_processed.rds"))

# Only converting journeys get credit distributed
converting <- journeys %>% filter(converted == 1)

cat("Converting journeys:", nrow(converting), "\n")

# Explode: one row per (user, channel) with equal credit = 1/n_touches
linear_scores <- converting %>%
  select(Cookie, channels, n_touches) %>%
  unnest(cols = channels) %>%
  rename(Channel = channels) %>%
  mutate(credit = 1 / n_touches) %>%
  group_by(Channel) %>%
  summarise(
    linear_conversions = sum(credit),
    appearances        = n(),
    .groups = "drop"
  ) %>%
  mutate(
    linear_pct  = linear_conversions / sum(linear_conversions) * 100,
    model      = "Linear"
  ) %>%
  arrange(desc(linear_pct))

cat("\nLinear Attribution Results:\n")
print(linear_scores %>% select(Channel, linear_conversions, linear_pct))

out_path <- file.path(PROJECT_ROOT, "data", "linear_scores.rds")
saveRDS(linear_scores, out_path)
cat("\n✓ Linear scores saved to:", out_path, "\n")
