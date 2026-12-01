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

# C1 compliance: replies that are only the two answer lines (other cells give a baseline).
save_table(aggregate(answer_only ~ model_key + task + framing + constraint, data, mean),
           "answer_only_compliance")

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
main_risk <- droplevels(risk[risk$model_key %in% models_by_role("main"), ])
seed <- bootstrap_seed()

odds_ratios <- function(model) {
  est <- as.data.frame(summary(model)$coefficients)
  data.frame(term = rownames(est), log_odds = est$Estimate, std_error = est$`Std. Error`,
             odds_ratio = exp(est$Estimate),
             or_low = exp(est$Estimate - 1.96 * est$`Std. Error`),
             or_high = exp(est$Estimate + 1.96 * est$`Std. Error`),
             p_value_unadjusted = est$`Pr(>|z|)`)
}

# Terms of the T4 model: domain is the reflection effect (loss minus gain at advantage 0),
# advantage is the average slope, and advantage:domain is the difference between slopes.
base <- fit_logistic(T4_FORMULA, main_risk)
save_table(odds_ratios(base$model), "t4_model_terms")

# Add one interaction at a time, keeping the same random effects, with a likelihood-ratio test.
notes <- paste("T4 base model:", base$note)
for (extra in c("framing:domain", "framing:advantage")) {
  name <- sub(":", "_by_", extra)
  extended <- fit_glmm(paste(T4_FORMULA, "+", extra), main_risk, base$random)
  save_table(odds_ratios(extended), paste0("t4_", name))
  test <- anova(base$model, extended)
  save_table(data.frame(added = extra, chisq = test$Chisq[2], df = test$Df[2],
                        p_value_unadjusted = test$`Pr(>Chisq)`[2]),
             paste0("t4_", name, "_lr_test"))
  problems <- unlist(extended@optinfo$conv$lme4$messages)
  problems <- problems[!grepl("singular", problems)]
  if (isSingular(extended)) notes <- c(notes, paste(extra, "model: singular fit."))
  if (length(problems) > 0) notes <- c(notes, paste("WARNING,", extra, "model:", problems))
}

# H5 separately by domain: opposite effects could cancel in the pooled estimate.
by_domain <- lapply(c("gain", "loss"), function(domain) {
  part <- droplevels(main_risk[main_risk$domain_label == domain, ])
  fit <- fit_logistic("risky ~ framing * constraint + advantage", part)
  notes <<- c(notes, paste0("H5 ", domain, "-only model: ", fit$note))
  cbind(domain = domain, model_contrast(fit$model, CONTRASTS$H5),
        raw_difference(item_contrast(part, "risky", CONTRASTS$H5), seed))
})
save_table(do.call(rbind, by_domain), "t4_h5_by_domain")
writeLines(notes, file.path(args$out, "tables", "exploratory_t4_notes.txt"))

# By probability level (descriptive): the reflection pattern may reverse for unlikely outcomes.
cell_keys <- c("model_key", "percent", "domain_label", "framing", "constraint")
by_probability <- aggregate(risk$risky, by = risk[, cell_keys], FUN = mean)
names(by_probability)[ncol(by_probability)] <- "risky_rate"
by_probability$n <- aggregate(risk$risky, by = risk[, cell_keys], FUN = length)$x
save_table(by_probability, "t4_by_probability")

# Manipulation check ratings, if that run has been done.
for (path in Sys.glob(file.path(args$results, "scored", "manipulation_*.csv"))) {
  ratings <- read.csv(path)
  ratings <- ratings[!is.na(ratings$rating), ]
  save_table(aggregate(rating ~ model_key + framing, ratings, mean),
             sub("\\.csv$", "", basename(path)))
}
message("Exploratory tables written.")
