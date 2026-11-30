# Pre-specified analysis. Usage: Rscript analysis/primary.R [results_dir]
source("analysis/common.R")

args <- parse_args()
data <- load_phase(args$results, "main")
if (is.null(data)) {
  message("No scored main-run data yet; nothing to analyse.")
  quit(save = "no", status = 0)
}
seed <- bootstrap_seed()
table_path <- function(name) file.path(args$out, "tables", name)
notes <- character()

main_data <- data[data$model_key %in% models_by_role("main"), ]
accuracy_data <- droplevels(main_data[main_data$task != "T4", ])
risk_data <- droplevels(main_data[main_data$task == "T4" & !is.na(main_data$risky), ])
several_models <- length(unique(main_data$model_key)) > 1

accuracy_terms <- if (several_models) {
  "correct ~ framing * constraint * model_key + task + difficulty"
} else {
  "correct ~ framing * constraint + task + difficulty"
}
risk_terms <- if (several_models) {
  "risky ~ framing * constraint * model_key + log(ev_ratio) + domain"
} else {
  "risky ~ framing * constraint + log(ev_ratio) + domain"
}

run_primary <- function(acc, risk, label) {
  fit_acc <- fit_logistic(accuracy_terms, acc)
  fit_risk <- fit_logistic(risk_terms, risk)
  notes <<- c(notes, paste0(label, " accuracy model: ", fit_acc$note),
              paste0(label, " risk model: ", fit_risk$note))
  rows <- lapply(names(CONTRASTS), function(h) {
    is_risk <- h == "H5"
    fit <- if (is_risk) fit_risk else fit_acc
    per_item <- item_contrast(if (is_risk) risk else acc,
                              if (is_risk) "risky" else "correct", CONTRASTS[[h]])
    cbind(hypothesis = h, analysis = label, model_contrast(fit$model, CONTRASTS[[h]]),
          raw_difference(per_item, seed))
  })
  result <- do.call(rbind, rows)
  result$p_holm <- p.adjust(result$p_value, method = "holm")
  result
}

primary <- run_primary(accuracy_data, risk_data, "primary")
write.csv(primary, table_path("primary_contrasts.csv"), row.names = FALSE)

# Sensitivity analysis: drop non-answers instead of scoring them as wrong.
answered <- accuracy_data[accuracy_data$outcome == "answered", ]
sensitivity <- run_primary(answered, risk_data, "drop_non_answers")
write.csv(sensitivity, table_path("sensitivity_drop_non_answers.csv"), row.names = FALSE)

# Preview model: estimates and intervals only, with no significance tests.
preview <- data[data$model_key %in% models_by_role("preview"), ]
if (nrow(preview) > 0) {
  rows <- lapply(names(CONTRASTS), function(h) {
    subset <- if (h == "H5") {
      preview[preview$task == "T4" & !is.na(preview$risky), ]
    } else {
      preview[preview$task != "T4", ]
    }
    per_item <- item_contrast(subset, if (h == "H5") "risky" else "correct", CONTRASTS[[h]])
    if (length(per_item) < 2) return(NULL)
    estimate <- raw_difference(per_item, seed)[, c("pp", "pp_low", "pp_high", "n_items")]
    cbind(hypothesis = h, estimate)
  })
  write.csv(do.call(rbind, rows), table_path("preview_descriptive.csv"), row.names = FALSE)
}

# Cell summaries for every model.
cell_means <- function(frame, outcome) {
  frame <- frame[!is.na(frame[[outcome]]), ]
  out <- aggregate(frame[[outcome]],
                   by = frame[, c("model_key", "task", "framing", "constraint")], FUN = mean)
  names(out)[ncol(out)] <- "rate"
  out
}
accuracy_cells <- cell_means(data[data$task != "T4", ], "correct")
risk_cells <- cell_means(data[data$task == "T4", ], "risky")
write.csv(accuracy_cells, table_path("accuracy_by_cell.csv"), row.names = FALSE)
write.csv(risk_cells, table_path("risk_by_cell.csv"), row.names = FALSE)

plot_cells <- function(cells, ylab, name) {
  figure <- ggplot(cells, aes(framing, rate, colour = constraint, group = constraint)) +
    geom_line() +
    geom_point() +
    facet_grid(model_key ~ task) +
    scale_y_continuous(labels = function(x) paste0(100 * x, "%")) +
    scale_colour_manual(values = c(C0 = "#1b4965", C1 = "#c1121f", C2 = "#e09f3e")) +
    labs(x = "Framing", y = ylab, colour = "Constraint") +
    theme_minimal(base_size = 11)
  ggsave(file.path(args$out, "figures", name), figure, width = 9, height = 5, dpi = 150,
         bg = "white")
}
plot_cells(accuracy_cells, "Accuracy", "accuracy_by_cell.png")
plot_cells(risk_cells, "Chose the gamble", "risk_by_cell.png")

# H4 is deferred in phase 1. The code runs only when RUN_H4=1.
if (identical(Sys.getenv("RUN_H4"), "1")) {
  h4 <- data[data$constraint == "C0" & data$reasoning_model == 1 &
               data$thinking_enabled == 1 & !is.na(data$reasoning_tokens), ]
  h4 <- droplevels(h4)
  terms <- if (length(unique(h4$model_key)) > 1) "framing * task * model_key" else
    "framing * task"
  fit <- lmer(as.formula(paste("log(reasoning_tokens + 1) ~", terms,
                               "+ difficulty + (1 | item_id)")), data = h4)
  grid <- emmeans(fit, ~framing, lmer.df = "asymptotic")
  s <- as.data.frame(summary(contrast(grid, list(F3_vs_F1 = c(0, -1, 0, 1))),
                             infer = c(TRUE, TRUE)))
  lower <- intersect(c("asymp.LCL", "lower.CL"), names(s))[1]
  upper <- intersect(c("asymp.UCL", "upper.CL"), names(s))[1]
  write.csv(data.frame(token_ratio = exp(s$estimate), low = exp(s[[lower]]),
                       high = exp(s[[upper]]), p_value = s$p.value),
            table_path("h4_reasoning_tokens.csv"), row.names = FALSE)
}

versions <- paste0(c("R", "lme4", "emmeans"), " ",
                   c(as.character(getRversion()), as.character(packageVersion("lme4")),
                     as.character(packageVersion("emmeans"))))
writeLines(c(notes, paste("Software:", paste(versions, collapse = ", "))),
           table_path("model_notes.txt"))
print(primary[, c("hypothesis", "odds_ratio", "or_low", "or_high", "p_holm", "pp",
                  "equivalent_within_3pp")], digits = 3)
