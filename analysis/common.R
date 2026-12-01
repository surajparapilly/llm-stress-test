# Shared loading and statistics helpers.
suppressPackageStartupMessages({
  library(lme4)
  library(emmeans)
  library(ggplot2)
  library(yaml)
})

parse_args <- function() {
  args <- commandArgs(trailingOnly = TRUE)
  results <- if (length(args) >= 1) args[1] else "results"
  out <- file.path(results, "analysis")
  dir.create(file.path(out, "tables"), recursive = TRUE, showWarnings = FALSE)
  dir.create(file.path(out, "figures"), showWarnings = FALSE)
  list(results = results, out = out)
}

load_phase <- function(results, phase) {
  path <- file.path(results, "scored", paste0(phase, ".csv"))
  if (!file.exists(path)) return(NULL)
  data <- read.csv(path, stringsAsFactors = FALSE, na.strings = c("", "NA"))
  # Permanently failed calls are not observations.
  data <- data[data$outcome != "api_error", ]
  data$framing <- factor(data$framing, levels = c("F0", "F1", "F2", "F3"))
  data$constraint <- factor(data$constraint, levels = c("C0", "C1", "C2"))
  data$difficulty <- factor(data$difficulty)
  data$task <- factor(data$task)
  # Domain is coded -0.5 (gain) and +0.5 (loss), so the advantage coefficient is the average
  # slope across domains and the domain coefficient is loss minus gain at advantage 0.
  data$domain_label <- data$domain
  data$domain <- unname(c(gain = -0.5, loss = 0.5)[data$domain_label])
  data
}

T4_FORMULA <- "risky ~ framing * constraint + advantage * domain"

models_by_role <- function(role) {
  models <- read_yaml("config/models.yaml")$models
  names(Filter(function(m) m$role == role, models))
}

# Fit with the paraphrase intercept; drop it, with a note, if the fit does not converge.
fit_glmm <- function(fixed, data, random) {
  glmer(as.formula(paste(fixed, "+", random)), data = data, family = binomial,
        control = glmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 2e5)))
}

fit_logistic <- function(fixed, data, paraphrase = TRUE) {
  build <- function(random) fit_glmm(fixed, data, random)
  converged <- function(m) length(m@optinfo$conv$lme4$messages) == 0 && !isSingular(m)
  if (paraphrase) {
    full <- tryCatch(build("(1 | item_id) + (1 | frame_paraphrase_id)"),
                     error = function(e) NULL)
    if (!is.null(full) && converged(full)) {
      return(list(model = full, note = "Includes a frame-paraphrase random intercept.",
                  random = "(1 | item_id) + (1 | frame_paraphrase_id)"))
    }
  }
  reduced <- build("(1 | item_id)")
  note <- "Frame-paraphrase random intercept dropped: that model did not converge or was singular."
  problems <- unlist(reduced@optinfo$conv$lme4$messages)
  if (isSingular(reduced)) {
    note <- paste(note, "Reduced model is singular: item variance is estimated at zero.")
    problems <- problems[!grepl("singular", problems)]
  }
  if (length(problems) > 0) {
    note <- paste(note, "WARNING, reduced model did not converge cleanly:",
                  paste(problems, collapse = "; "))
  }
  list(model = reduced, note = note, random = "(1 | item_id)")
}

# Cell weights for each pre-specified contrast, as (framing, constraint, weight) rows.
CONTRASTS <- list(
  H1 = data.frame(framing = c("F3", "F1"), constraint = "C0", weight = c(1, -1)),
  H2a = data.frame(framing = "F1", constraint = c("C1", "C0"), weight = c(1, -1)),
  H2b = data.frame(framing = "F1", constraint = c("C2", "C0"), weight = c(1, -1)),
  # The F3-F1 effect averaged over C1 and C2, minus the same effect at C0.
  H3 = data.frame(framing = c("F3", "F1", "F3", "F1", "F3", "F1"),
                  constraint = c("C1", "C1", "C2", "C2", "C0", "C0"),
                  weight = c(0.5, -0.5, 0.5, -0.5, -1, 1)),
  H5 = data.frame(framing = c("F3", "F1"), constraint = "C0", weight = c(1, -1))
)

# Contrast on the log-odds scale, averaged equally over the other fixed factors.
model_contrast <- function(model, spec) {
  grid <- emmeans(model, ~ framing * constraint)
  cells <- as.data.frame(summary(grid))
  weights <- numeric(nrow(cells))
  for (i in seq_len(nrow(spec))) {
    hit <- cells$framing == spec$framing[i] & cells$constraint == spec$constraint[i]
    weights[hit] <- weights[hit] + spec$weight[i]
  }
  s <- as.data.frame(summary(contrast(grid, list(c = weights)), infer = c(TRUE, TRUE)))
  lower <- intersect(c("asymp.LCL", "lower.CL"), names(s))[1]
  upper <- intersect(c("asymp.UCL", "upper.CL"), names(s))[1]
  data.frame(odds_ratio = exp(s$estimate), or_low = exp(s[[lower]]), or_high = exp(s[[upper]]),
             p_value = s$p.value)
}

# Per-item raw-scale contrast. Items missing any needed cell are left out.
item_contrast <- function(data, outcome, spec) {
  values <- tapply(data[[outcome]], list(data$item_id, paste(data$framing, data$constraint)),
                   mean)
  keys <- paste(spec$framing, spec$constraint)
  per_item <- as.vector(values[, keys, drop = FALSE] %*% spec$weight)
  per_item[!is.na(per_item)]
}

# Percentage-point difference with item bootstrap CIs, and TOST against +/- margin.
raw_difference <- function(per_item, seed, margin = 3, draws = 10000) {
  set.seed(seed)
  x <- 100 * per_item
  boot <- replicate(draws, mean(sample(x, length(x), replace = TRUE)))
  ci95 <- quantile(boot, c(0.025, 0.975), names = FALSE)
  ci90 <- quantile(boot, c(0.05, 0.95), names = FALSE)
  data.frame(pp = mean(x), pp_low = ci95[1], pp_high = ci95[2],
             tost_low90 = ci90[1], tost_high90 = ci90[2],
             equivalent_within_3pp = ci90[1] > -margin && ci90[2] < margin,
             n_items = length(x))
}

bootstrap_seed <- function() read_yaml("config/experiment.yaml")$seeds$bootstrap
