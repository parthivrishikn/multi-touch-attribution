# ============================================================
# 05_logistic_regression.R
# Logistic regression: binary channel-presence features → conversion
# Identifies assistive vs closing channels via odds ratios
# ============================================================

library(dplyr)
library(tidyr)

cat("=== 05 Logistic Regression Attribution ===\n")

PROJECT_ROOT <- tryCatch(
  dirname(normalizePath(dirname(sys.frame(1)$ofile))),
  error = function(e) "c:/Users/LENOVO/Music/ESDA/multi_touch_attribution"
)

journeys <- readRDS(file.path(PROJECT_ROOT, "data", "journeys_processed.rds"))

# ── Wide binary feature matrix ────────────────────────────────
# One column per channel (1 if that channel appeared in journey)
all_channels <- journeys %>%
  unnest(cols = channels) %>%
  pull(channels) %>% unique() %>% sort()

feature_matrix <- journeys %>%
  select(Cookie, channels, converted) %>%
  unnest(channels) %>%
  rename(Channel = channels) %>%
  mutate(present = 1L) %>%
  distinct(Cookie, Channel, .keep_all = TRUE) %>%
  pivot_wider(
    id_cols     = c(Cookie, converted),
    names_from  = Channel,
    values_from = present,
    values_fill = 0L
  )

cat("Feature matrix:", nrow(feature_matrix), "users x", ncol(feature_matrix) - 2, "channels\n")
cat("Conversion rate:", round(mean(feature_matrix$converted)*100, 2), "%\n")

# ── Logistic Regression ──────────────────────────────────────
# Clean column names for formula
colnames(feature_matrix) <- make.names(colnames(feature_matrix))
chan_cols <- setdiff(names(feature_matrix), c("Cookie", "converted"))
formula_str <- paste("converted ~", paste(chan_cols, collapse = " + "))

model <- glm(as.formula(formula_str), data = feature_matrix, family = binomial(link = "logit"))
cat("\nModel summary:\n")
print(summary(model)$coefficients)

# ── Odds Ratios & 95% CI ─────────────────────────────────────
coefs <- coef(model)
# Use confint.default (Wald intervals) which is much faster than profiling
conf  <- tryCatch(confint.default(model), error = function(e) matrix(NA, length(coefs), 2))

or_table <- data.frame(
  Channel  = names(coefs),
  log_OR   = coefs,
  OR       = exp(coefs),
  OR_lower = exp(conf[, 1]),
  OR_upper = exp(conf[, 2]),
  p_value  = summary(model)$coefficients[, 4],
  stringsAsFactors = FALSE
) %>%
  filter(Channel != "(Intercept)") %>%
  mutate(
    significant  = p_value < 0.05,
    role         = case_when(
      OR > 1.0 & significant ~ "Closing / Assistive",
      OR < 1.0 & significant ~ "Negative",
      TRUE                   ~ "Neutral"
    )
  ) %>%
  arrange(desc(OR))

cat("\nOdds Ratios by Channel:\n")
print(or_table %>% select(Channel, OR, OR_lower, OR_upper, p_value, role))

saveRDS(or_table, file.path(PROJECT_ROOT, "data", "logistic_scores.rds"))
saveRDS(model,    file.path(PROJECT_ROOT, "data", "logistic_model.rds"))
cat("\n✓ Logistic regression results saved.\n")
