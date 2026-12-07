# Power for H1 on the main model, simulated from pilot C0 accuracy and between-item variance.
# Usage: Rscript analysis/power_sim.R [results_dir] [n_sim]
# Simplification: only the F1 and F3 cells at C0 are simulated, because they carry the H1
# information, and paraphrase variance is not simulated.
source("analysis/common.R")

args <- parse_args()
extra <- commandArgs(trailingOnly = TRUE)
n_sim <- if (length(extra) >= 2) as.integer(extra[2]) else 500L
pilot <- load_phase(args$results, read_yaml("config/experiment.yaml")$items$pilot_phase)
if (is.null(pilot)) stop("no scored pilot data")
pilot <- pilot[pilot$task != "T4" & pilot$constraint == "C0" &
                 pilot$model_key %in% models_by_role("main"), ]
pilot <- droplevels(pilot)

# A task at 0% or 100% has no finite log-odds (complete separation). The fit is then
# meaningless and the whole simulated effect lands on the other tasks, inflating power.
rates <- tapply(pilot$correct, pilot$task, mean)
if (any(rates %in% c(0, 1))) {
  unlink(file.path(args$out, "tables", "power.csv"))
  stop("power cannot be estimated: pilot C0 accuracy is 0% or 100% on ",
       paste(names(rates)[rates %in% c(0, 1)], collapse = ", "),
       ". Change task difficulty and rerun the pilot.")
}

baseline <- glmer(correct ~ task + difficulty + (1 | item_id), data = pilot,
                  family = binomial, control = glmerControl(optimizer = "bobyqa"))
item_sd <- as.data.frame(VarCorr(baseline))$sdcor[1]
config <- read_yaml("config/experiment.yaml")
per_task <- config$items$main_per_task

design <- expand.grid(index = seq_len(per_task), task = levels(pilot$task))
design$item_id <- paste(design$task, design$index)
design$difficulty <- factor((design$index - 1) %% 3 + 1, levels = levels(pilot$difficulty))
design$logit <- predict(baseline, newdata = design, re.form = NA, type = "link")

# Log-odds shift that lowers average accuracy by the target number of points.
shift_for <- function(points) {
  quadrature <- qnorm(ppoints(201)) * item_sd
  average <- function(shift) mean(plogis(outer(design$logit, quadrature, "+") + shift))
  target <- average(0) - points / 100
  uniroot(function(s) average(s) - target, c(-15, 0))$root
}

power_at <- function(points) {
  shift <- shift_for(points)
  hits <- replicate(n_sim, {
    effect <- rnorm(nrow(design), 0, item_sd)
    sim <- rbind(transform(design, framing = "F1", eta = logit + effect),
                 transform(design, framing = "F3", eta = logit + effect + shift))
    sim$correct <- rbinom(nrow(sim), 1, plogis(sim$eta))
    fit <- suppressMessages(suppressWarnings(glmer(
      correct ~ framing + task + difficulty + (1 | item_id), data = sim, family = binomial,
      nAGQ = 0)))
    p <- summary(fit)$coefficients["framingF3", "Pr(>|z|)"]
    c(unadjusted = p < 0.05, strictest_holm = p < 0.01)  # 0.05 / 5 tests
  })
  data.frame(effect_pp = points, power_alpha_05 = mean(hits["unadjusted", ]),
             power_alpha_01 = mean(hits["strictest_holm", ]), n_sim = n_sim)
}

set.seed(config$seeds$bootstrap)
result <- do.call(rbind, lapply(c(2, 3, 4, 5, 6, 8), power_at))
result$items_per_task <- per_task
result$item_sd <- item_sd
write.csv(result, file.path(args$out, "tables", "power.csv"), row.names = FALSE)
print(result, digits = 3)
at_four <- result$power_alpha_05[result$effect_pp == 4]
detectable <- result$effect_pp[result$power_alpha_05 >= 0.8]
message(sprintf("Power for a 4-point H1 effect: %.0f%% (target 80%%). %s", 100 * at_four,
                if (length(detectable)) sprintf("Smallest tested effect with 80%% power: %g points.",
                                                min(detectable))
                else "No tested effect reaches 80% power."))
