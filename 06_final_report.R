# ============================================================
# 06_final_report.R
# Synthesise all model outputs → comparative plots + ranking
# ============================================================

library(dplyr)
library(tidyr)
library(ggplot2)
library(reshape2)
library(scales)
library(networkD3)
library(htmlwidgets)

cat("=== 06 Final Comparative Report ===\n")

PROJECT_ROOT <- tryCatch(
  dirname(normalizePath(dirname(sys.frame(1)$ofile))),
  error = function(e) "c:/Users/LENOVO/Music/ESDA/multi_touch_attribution"
)
DATA_DIR    <- file.path(PROJECT_ROOT, "data")
OUT_DIR     <- file.path(PROJECT_ROOT, "outputs")
dir.create(OUT_DIR, showWarnings = FALSE, recursive = TRUE)

# ── Load all model results ────────────────────────────────────
linear_s   <- readRDS(file.path(DATA_DIR, "linear_scores.rds"))
td_s       <- readRDS(file.path(DATA_DIR, "time_decay_scores.rds"))
markov_s   <- readRDS(file.path(DATA_DIR, "markov_scores.rds"))
heuristic_s<- readRDS(file.path(DATA_DIR, "heuristic_scores.rds"))
logistic_s <- readRDS(file.path(DATA_DIR, "logistic_scores.rds"))

# Python outputs (E-CLOG, GRU)
eclog_path <- file.path(OUT_DIR, "eclog_scores.csv")
gru_path   <- file.path(OUT_DIR, "gru_scores.csv")

eclog_s <- if (file.exists(eclog_path)) {
  read.csv(eclog_path) %>% select(Channel, eclog_pct)
} else { cat("WARNING: E-CLOG scores not found\n"); NULL }

gru_s <- if (file.exists(gru_path)) {
  read.csv(gru_path) %>% select(Channel, gru_pct)
} else { cat("WARNING: GRU scores not found\n"); NULL }

# ── Build unified comparison table ───────────────────────────
scores_list <- list(
  Linear     = linear_s   %>% select(Channel, pct = linear_pct),
  Time_Decay = td_s       %>% select(Channel, pct = td_pct),
  Markov     = markov_s   %>% select(Channel, pct = markov_pct),
  First_Touch = heuristic_s %>% select(Channel, pct = first_touch) %>%
                  mutate(pct = pct/sum(pct)*100),
  Last_Touch  = heuristic_s %>% select(Channel, pct = last_touch) %>%
                  mutate(pct = pct/sum(pct)*100)
)
if (!is.null(eclog_s)) scores_list[["E_CLOG"]] <- eclog_s %>% rename(pct = eclog_pct)
if (!is.null(gru_s))   scores_list[["GRU"]]    <- gru_s   %>% rename(pct = gru_pct)

combined <- bind_rows(lapply(names(scores_list), function(m) {
  scores_list[[m]] %>% mutate(Model = m)
}))

cat("\n=== Combined Attribution Table ===\n")
print(combined %>% pivot_wider(names_from = Model, values_from = pct) %>%
        arrange(desc(Linear)))

# ── PLOT 1: Comparative Bar Chart ────────────────────────────
model_colors <- c(
  "Linear"     = "#4C72B0",
  "Time_Decay" = "#DD8452",
  "Markov"     = "#55A868",
  "First_Touch"= "#C44E52",
  "Last_Touch" = "#8172B3",
  "E_CLOG"     = "#937860",
  "GRU"        = "#DA8BC3"
)
model_order <- c("First_Touch","Last_Touch","Linear","Time_Decay","Markov","E_CLOG","GRU")
model_order <- model_order[model_order %in% unique(combined$Model)]

p1 <- ggplot(combined, aes(x = reorder(Channel, pct), y = pct, fill = Model)) +
  geom_col(position = position_dodge(width = 0.8), width = 0.75, alpha = 0.9) +
  scale_fill_manual(values = model_colors, limits = model_order) +
  scale_y_continuous(labels = function(x) paste0(round(x,1),"%")) +
  coord_flip() +
  labs(
    title    = "Multi-Touch Attribution: Channel Scores by Model",
    subtitle = "Higher % = greater attributed contribution to conversions",
    x        = NULL, y = "Attribution Score (%)",
    fill     = "Attribution Model",
    caption  = "Models: First/Last Touch (heuristic), Linear, Time-Decay, Markov Chain, E-CLOG, GRU"
  ) +
  theme_minimal(base_size = 13) +
  theme(
    plot.title    = element_text(face = "bold", size = 15),
    plot.subtitle = element_text(color = "grey40"),
    legend.position = "bottom",
    panel.grid.major.y = element_blank(),
    strip.text  = element_text(face = "bold")
  ) +
  guides(fill = guide_legend(nrow = 2))

ggsave(file.path(OUT_DIR, "01_comparative_attribution.png"), p1,
       width = 12, height = 7, dpi = 150)
cat("✓ Plot 1 saved: 01_comparative_attribution.png\n")

# ── PLOT 2: Channel Ranking Heatmap ─────────────────────────
rank_df <- combined %>%
  group_by(Model) %>%
  mutate(rank = rank(-pct, ties.method = "first")) %>%
  ungroup()

p2 <- ggplot(rank_df, aes(x = Model, y = reorder(Channel, -rank), fill = rank)) +
  geom_tile(color = "white", linewidth = 0.5) +
  geom_text(aes(label = rank), size = 4, fontface = "bold") +
  scale_fill_gradient(low = "#2196F3", high = "#FF7043",
                      name = "Rank\n(1=best)") +
  labs(
    title    = "Channel Ranking Across Attribution Models",
    subtitle = "Rank 1 = highest attributed contribution; blue = better",
    x = "Model", y = "Channel"
  ) +
  theme_minimal(base_size = 13) +
  theme(
    plot.title     = element_text(face = "bold", size = 15),
    axis.text.x    = element_text(angle = 30, hjust = 1),
    panel.grid     = element_blank()
  )

ggsave(file.path(OUT_DIR, "02_channel_ranking_heatmap.png"), p2,
       width = 10, height = 6, dpi = 150)
cat("✓ Plot 2 saved: 02_channel_ranking_heatmap.png\n")

# ── PLOT 3: Markov Transition Matrix Heatmap ─────────────────
trans_mat <- readRDS(file.path(DATA_DIR, "markov_transition_matrix.rds"))

# trans_mat is a data.frame with channel_from, channel_to, transition_probability
tm_clean <- trans_mat %>%
  filter(!channel_from %in% c("(start)","(null)","(conversion)"),
         !channel_to   %in% c("(start)","(null)","(conversion)")) %>%
  mutate(
    channel_from = trimws(channel_from),
    channel_to   = trimws(channel_to)
  )

p3 <- ggplot(tm_clean, aes(x = channel_to, y = channel_from, fill = transition_probability)) +
  geom_tile(color = "white") +
  geom_text(aes(label = round(transition_probability, 3)), size = 3, color = "white") +
  scale_fill_gradient(low = "#1565C0", high = "#E53935") +
  labs(
    title    = "Markov Chain Transition Matrix",
    subtitle = "P(next channel | current channel)",
    x = "To Channel", y = "From Channel",
    fill = "Prob."
  ) +
  theme_minimal(base_size = 12) +
  theme(
    plot.title  = element_text(face = "bold", size = 14),
    axis.text.x = element_text(angle = 40, hjust = 1),
    panel.grid  = element_blank()
  )

ggsave(file.path(OUT_DIR, "03_markov_transition_matrix.png"), p3,
       width = 10, height = 8, dpi = 150)
cat("✓ Plot 3 saved: 03_markov_transition_matrix.png\n")

# ── PLOT 4: Logistic Regression Forest Plot ───────────────────
lr <- logistic_s %>%
  filter(Channel != "(Intercept)") %>%
  mutate(
    Channel = gsub("\\.", " ", Channel),
    signif  = ifelse(p_value < 0.05, "p < 0.05", "p ≥ 0.05")
  )

p4 <- ggplot(lr, aes(x = OR, y = reorder(Channel, OR),
                      xmin = OR_lower, xmax = OR_upper, color = signif)) +
  geom_vline(xintercept = 1, linetype = "dashed", color = "grey50") +
  geom_errorbarh(height = 0.3, linewidth = 0.8) +
  geom_point(size = 3.5) +
  scale_color_manual(values = c("p < 0.05" = "#E53935", "p ≥ 0.05" = "#78909C")) +
  scale_x_log10() +
  labs(
    title    = "Logistic Regression: Channel Odds Ratios",
    subtitle = "OR > 1 = positive association with conversion; error bars = 95% CI",
    x = "Odds Ratio (log scale)", y = NULL, color = "Significance"
  ) +
  theme_minimal(base_size = 13) +
  theme(
    plot.title  = element_text(face = "bold", size = 14),
    legend.position = "bottom"
  )

ggsave(file.path(OUT_DIR, "04_logistic_forest_plot.png"), p4,
       width = 9, height = 6, dpi = 150)
cat("✓ Plot 4 saved: 04_logistic_forest_plot.png\n")

# ── Summary Table ─────────────────────────────────────────────
cat("\n=== Final Channel Rankings (Multi-Model Consensus) ===\n")
consensus <- combined %>%
  group_by(Channel) %>%
  summarise(
    avg_pct  = mean(pct, na.rm = TRUE),
    min_pct  = min(pct,  na.rm = TRUE),
    max_pct  = max(pct,  na.rm = TRUE),
    .groups  = "drop"
  ) %>%
  arrange(desc(avg_pct)) %>%
  mutate(consensus_rank = row_number())

print(consensus)

# Save final table
write.csv(consensus, file.path(OUT_DIR, "final_channel_rankings.csv"), row.names = FALSE)
cat("\n✓ Final rankings saved: final_channel_rankings.csv\n")

# ── PLOT 5: Sankey Journey Flow ───────────────────────────────
journeys <- readRDS(file.path(DATA_DIR, "journeys_processed.rds"))
raw      <- readRDS(file.path(DATA_DIR, "raw_processed.rds"))

# ── Export Dashboard Data (JS) ────────────────────────────────
cat(">> Exporting dashboard data to JS...\n")
library(jsonlite)
js_data <- list(
  total_journeys = nrow(journeys),
  conv_rate      = round(mean(journeys$converted) * 100, 1),
  top_channel    = as.character(consensus$Channel[1]),
  consensus      = consensus,
  eclog          = if (!is.null(eclog_s)) eclog_s else data.frame(),
  gru            = if (!is.null(gru_s)) gru_s else data.frame()
)
js_content <- paste0("window.DASHBOARD_DATA = ", toJSON(js_data, auto_unbox = TRUE, pretty = TRUE), ";")
writeLines(js_content, file.path(PROJECT_ROOT, "dashboard", "data.js"))
cat("✓ Dashboard data exported: dashboard/data.js\n")

# Build transition counts for top paths (converting only, max depth 4)
top_paths <- journeys %>%
  filter(converted == 1) %>%
  mutate(path_short = sapply(channels, function(ch) {
    short <- head(ch, 4)
    paste(short, collapse = " > ")
  })) %>%
  count(path_short, sort = TRUE) %>%
  head(40)

# Build Sankey links from these paths
all_links <- list()
for (i in seq_len(nrow(top_paths))) {
  path_str <- top_paths$path_short[i]
  nodes_in_path <- c("START", strsplit(path_str, " > ")[[1]], "CONVERSION")
  for (j in seq_len(length(nodes_in_path)-1)) {
    all_links <- c(all_links, list(data.frame(
      source = nodes_in_path[j],
      target = nodes_in_path[j+1],
      value  = top_paths$n[i]
    )))
  }
}
link_df <- bind_rows(all_links) %>%
  group_by(source, target) %>%
  summarise(value = sum(value), .groups = "drop") %>%
  filter(value >= 10)

all_nodes <- unique(c(link_df$source, link_df$target))
node_df   <- data.frame(name = all_nodes)
link_df$source <- match(link_df$source, all_nodes) - 1
link_df$target <- match(link_df$target, all_nodes) - 1

sank <- sankeyNetwork(
  Links  = link_df,
  Nodes  = node_df,
  Source = "source",
  Target = "target",
  Value  = "value",
  NodeID = "name",
  fontSize = 13,
  nodeWidth = 20,
  sinksRight = TRUE
)

sankey_path <- file.path(OUT_DIR, "05_sankey_journey_flow.html")
# Try saving, but don't fail if pandoc is missing for self-contained
tryCatch({
  saveWidget(sank, sankey_path, selfcontained = FALSE)
  cat("✓ Plot 5 saved: 05_sankey_journey_flow.html\n")
}, error = function(e) {
  cat("WARNING: Could not save Sankey widget:", conditionMessage(e), "\n")
})
cat("=== Final Report Complete ===\n")
