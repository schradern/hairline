# The chart examples of the README and the colour guide run as printed, block after block, on a copy of the
# repository's data. Blocks that install something are for readers: a test never changes the library or the fonts.
repository_root <- function() normalizePath(testthat::test_path("..", "..", ".."), mustWork = FALSE)

r_blocks <- function(path) {
  text <- paste(readLines(path, warn = FALSE, encoding = "UTF-8"), collapse = "\n")
  found <- regmatches(text, gregexpr("(?s)```r\n.*?```", text, perl = TRUE))[[1]]
  gsub("^```r\n|```$", "", found)
}

installs <- function(block) grepl("pak::|remotes::|install", block)

test_that("blocks that install are recognised", {
  blocks <- c("pak::pak(\"owner/package/r\")", "install.packages(\"pak\")", "hl_install_font()", "hl_bars(data, \"a\")")
  expect_identical(vapply(blocks, installs, logical(1), USE.NAMES = FALSE), c(TRUE, TRUE, TRUE, FALSE))
})

test_that("the documents' R examples run as printed", {
  root <- repository_root()
  skip_if_not(file.exists(file.path(root, "README.md")) && dir.exists(file.path(root, "gallery", "data")),
              "the documents and the gallery's data come with the repository, not with the package")
  folder <- withr::local_tempdir()
  dir.create(file.path(folder, "gallery"))
  file.copy(file.path(root, "gallery", "data"), file.path(folder, "gallery"), recursive = TRUE)
  file.copy(file.path(root, "brands"), folder, recursive = TRUE)
  withr::local_dir(folder)
  withr::defer(hl_use(brand = FALSE))
  for (document in c("README.md", "docs/guide/colours.md")) {
    names <- new.env(parent = globalenv())
    blocks <- r_blocks(file.path(root, document))
    for (number in which(!installs(blocks))) {
      problem <- tryCatch({
        suppressMessages(suppressWarnings(eval(parse(text = blocks[number]), names)))
        NULL
      }, error = conditionMessage)
      expect_null(problem, label = sprintf("%s, R example %d", document, number))
    }
  }
})

test_that("the survival example states the hazard ratio of its own data", {
  skip_if_not_installed("survival")
  root <- repository_root()
  skip_if_not(file.exists(file.path(root, "gallery", "data", "trial.csv")), "the gallery comes with the repository")
  trial <- utils::read.csv(file.path(root, "gallery", "data", "trial.csv"))
  trial$arm <- stats::relevel(factor(trial$arm), "Standard care")
  found <- summary(survival::coxph(survival::Surv(months, died) ~ arm, data = trial))$conf.int[1, c(1, 3, 4)]
  stated <- sprintf("format_interval(%s)", paste(sprintf("%.2f", found), collapse = ", "))
  for (script in c("python/km_trial.py", "r/km_trial.R")) {
    expect_match(paste(readLines(file.path(root, "gallery", script)), collapse = "\n"), stated, fixed = TRUE)
  }
})
