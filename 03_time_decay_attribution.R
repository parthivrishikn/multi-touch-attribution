# ============================================================
# 03_time_decay_attribution.R
# Exponential decay: touchpoints closer to conversion get more credit
# ============================================================

library(dplyr)
library(tidyr)
library(lubridate)

cat("=== 03 Time-Decay Attribution ===\n")

PROJECT_ROOT <- tryCatch(
  dirname(normalizePath(dirname(sys.frame(1)$ofile))),
  error = function(e) "c:/Users/LENOVO/Music/ESDA/multi_touch_attribution"
)

raw      <- readRDS(file.path(PROJECT_ROOT, "data", "raw_processed.rds"))
journeys <- readRDS(file.path(PROJECT_ROOT, "data", "journeys_processed.rds"))

# ── Parameters ───────────────────────────────────────────────
HALF_LIFE_DAYS <- 7   # Credit halves every 7 days
lambda <- log(2) / HALF_LIFE_DAYS

# Use raw event-level data for converting users
converting_users <- journeys %>% filter(converted == 1) %>% pull(Cookie)

raw_conv <- raw %>%
  filter(Cookie %in% converting_users) %>%
  arrange(Cookie, Time)

# For each user, find max time (conversion time = last event time)
conv_times <- raw_conv %>%
  group_by(Cookie) %>%
  summarise(conv_time = max(Time, na.rm = TRUE), .groups = "drop")

# Join and compute decay weight
decay_df <- raw_conv %>%
  left_join(conv_times, by = "Cookie") %>%
  mutate(
    days_before_conv = as.numeric(difftime(conv_time, Time, units = "days")),
    days_before_conv = pmax(days_before_conv, 0),
    weight = exp(-lambda * days_before_conv)
  )

# Normalise weights within each user so each journey sums to 1
decay_df <- decay_df %>%
  group_by(Cookie) %>%
  mutate(weight = weight / sum(weight)) %>%
  ungroup()

# Aggregate per channel
time_decay_scores <- decay_df %>%
  group_by(Channel) %>%
  summarise(
    td_conversions = sum(weight),
    appearances    = n(),
    .groups = "drop"
  ) %>%
  mutate(
    td_pct = td_conversions / sum(td_conversions) * 100,
    model  = "Time_Decay"
  ) %>%
  arrange(desc(td_pct))

cat("\nTime-Decay Attribution Results (half-life =", HALF_LIFE_DAYS, "days):\n")
print(time_decay_scores %>% select(Channel, td_conversions, td_pct))

out_path <- file.path(PROJECT_ROOT, "data", "time_decay_scores.rds")
saveRDS(time_decay_scores, out_path)
cat("\n✓ Time-decay scores saved to:", out_path, "\n")
