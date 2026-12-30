# Independent second version of the main step, written from the frozen note only (not from code/).
# Reads the raw records, builds the sample, the essay scores and the covariates, fits the mixed model
# with lme4 (REML), and prints the Task 1 and Task 2 contrasts as JSON.
# Usage: Rscript test/independent.R <records folder>
suppressPackageStartupMessages({library(jsonlite); library(lme4)})
args <- commandArgs(trailingOnly = TRUE)
d <- args[1]
assign <- read.csv(file.path(d, "assignment.csv"), colClasses = "character")
base <- read.csv(file.path(d, "baseline_survey.csv"), colClasses = "character")
ess <- stream_in(file(file.path(d, "essays.jsonl")), verbose = FALSE)
ans <- readLines(file.path(d, "judge_answers.jsonl"))
ans <- lapply(ans[nchar(ans) > 0], fromJSON)
# essay score: mean over runs of each item, then over items (all 35 values when complete)
sc <- do.call(rbind, lapply(ans, function(x) data.frame(essay_id = x$essay_id, run = x$run, item = names(x$scores), v = unlist(x$scores))))
item_mean <- aggregate(v ~ essay_id + item, sc, mean)
q <- aggregate(v ~ essay_id, item_mean, mean); names(q)[2] <- "quality"
# sample: both essays and a baseline questionnaire
nt <- tapply(ess$task, ess$participant_id, function(t) length(unique(t)))
both <- names(nt)[nt == 2]
keep <- assign[assign$participant_id %in% both & assign$participant_id %in% base$participant_id, ]
b <- base[match(keep$participant_id, base$participant_id), ]
freq <- c("once per month", "once per week", "a few times per week", "daily", "a few times daily")
skill <- c("beginner", "novice", "intermediate", "advanced", "expert")
uses <- strsplit(tolower(b$ai_use_2), ";")
keep$wp <- sapply(uses, function(u) as.integer(any(trimws(u) %in% c("professional writing", "creative writing"))))
keep$freq <- match(tolower(b$ai_use_1), freq)
keep$skill <- match(tolower(b$skill), skill)
keep$td <- as.numeric(b$meta_5)
keep$ev <- as.numeric(b$ai_meta_5)
keep$pr <- as.numeric(b$ai_meta_1)
keep$treat <- as.integer(keep$condition == "scaffold")
e <- ess[ess$participant_id %in% keep$participant_id, c("participant_id", "task", "topic", "seconds_on_task")]
e$essay_id <- paste0(e$participant_id, "-t", e$task)
e <- merge(e, q, by = "essay_id")
e <- merge(e, keep[, c("participant_id", "treat", "wp", "freq", "skill", "td", "ev", "pr")], by = "participant_id")
e$second <- as.integer(e$task == 2)
e$city <- as.integer(e$topic == "city_workweek")
m <- lmer(quality ~ treat * second + city + wp + freq + skill + td + ev + pr + (1 | participant_id), data = e, REML = TRUE)
fe <- fixef(m); V <- as.matrix(vcov(m))
g <- setNames(rep(0, length(fe)), names(fe)); g["treat"] <- 1; g["treat:second"] <- 1
# robustness model of Table A7, right column: + log time on task (seconds); added by the second check, 29 December 2026
e$logsec <- log(as.numeric(e$seconds_on_task))
m2 <- lmer(quality ~ treat * second + city + wp + freq + skill + td + ev + pr + logsec + (1 | participant_id), data = e, REML = TRUE)
out <- list(n_essays = nrow(e), n_participants = length(unique(e$participant_id)),
            n_control = sum(keep$treat == 0), n_scaffold = sum(keep$treat == 1),
            task1 = unname(fe["treat"]), task1_se = sqrt(V["treat", "treat"]),
            task2 = sum(g * fe), task2_se = sqrt(as.numeric(t(g) %*% V %*% g)),
            quality_min = min(e$quality), quality_max = max(e$quality),
            rob_task1 = unname(fixef(m2)["treat"]), rob_logsec = unname(fixef(m2)["logsec"]))
cat(toJSON(out, auto_unbox = TRUE, digits = 10))
