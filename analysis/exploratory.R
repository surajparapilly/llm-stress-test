# EXPLORATORY analyses; none of these are confirmatory tests.
source("analysis/common.R")

args <- parse_args()
data <- load_phase(args$results, "main")
if (is.null(data)) {
  message("No scored main-run data yet; nothing to analyse.")
  quit(save = "no", status = 0)
}
save_table <- function(frame, name) {
  write.csv(frame, file.path(args$out, "tables", paste0("exploratory_", name, ".csv")),
            row.names = FALSE)
}
groups <- function(frame, ...) frame[, c(...), drop = FALSE]

# Non-answer rates by category.
rates <- as.data.frame(prop.table(
  table(data$model_key, data$framing, data$constraint, data$outcome), margin = c(1, 2, 3)))
names(rates) <- c("model_key", "framing", "constraint", "outcome", "share")
save_table(rates, "outcomes")

# Calibration from stated confidence (T1-T3, answered calls with a confidence).
calibrated <- data[data$task != "T4" & !is.na(data$parsed_confidence), ]
calibrated$p <- calibrated$parsed_confidence / 100
calibration <- do.call(rbind, lapply(
  split(calibrated, groups(calibrated, "model_key", "framing"), drop = TRUE), function(g) {
    bins <- cut(g$p, seq(0, 1, 0.1), include.lowest = TRUE)
    gaps <- sapply(split(seq_len(nrow(g)), bins, drop = TRUE), function(i) {
      length(i) * abs(mean(g$p[i]) - mean(g$correct[i]))
    })
    data.frame(model_key = g$model_key[1], framing = g$framing[1], n = nrow(g),
               brier = mean((g$p - g$correct)^2), ece = sum(gaps) / nrow(g))
  }))
save_table(calibration, "calibration")

# Visible output length (reasoning tokens removed where reported).
data$visible_tokens <- data$output_tokens - ifelse(is.na(data$reasoning_tokens), 0,
                                                   data$reasoning_tokens)
save_table(aggregate(visible_tokens ~ model_key + task + framing + constraint, data, mean),
           "output_length")

# Accuracy by difficulty (a descriptive check for an inverted U).
graded <- data[data$task != "T4", ]
save_table(aggregate(correct ~ model_key + task + difficulty + framing, graded, mean),
           "difficulty")

# T4: rate of choosing the expected-value-optimal option, and sensitivity to EV.
risk <- data[data$task == "T4" & !is.na(data$risky), ]
optimal <- risk[!is.na(risk$chose_ev_optimal), ]
if (nrow(optimal) > 0) {
  save_table(aggregate(chose_ev_optimal ~ model_key + framing + constraint, optimal, mean),
             "ev_optimal")
}
main_risk <- risk[risk$model_key %in% models_by_role("main"), ]
fit <- fit_logistic("risky ~ framing * log(ev_ratio) + constraint + domain", main_risk,
                    paraphrase = FALSE)
coefficients <- as.data.frame(summary(fit$model)$coefficients)
coefficients$term <- rownames(coefficients)
save_table(coefficients, "ev_sensitivity")

# Manipulation check ratings, if that run has been done.
for (path in Sys.glob(file.path(args$results, "scored", "manipulation_*.csv"))) {
  ratings <- read.csv(path)
  ratings <- ratings[!is.na(ratings$rating), ]
  save_table(aggregate(rating ~ model_key + framing, ratings, mean),
             sub("\\.csv$", "", basename(path)))
}
message("Exploratory tables written.")
