# Independent R HTTP client. Requires curl and jsonlite, not DB credentials.
# Source this file for gdp_discover() / gdp_read_page(), or run it with Rscript.

gdp_counts <- c(country_economy_year = 1023L, country_wealth_year = 858L,
                eurostat_sector_year = 31248L, eurostat_concentration_year = 1736L)

gdp_get <- function(base_url, route, parameters = list()) {
  if (!grepl("^http://127[.]0[.]0[.]1:[0-9]{1,5}/?$", base_url) ||
      !grepl("^/(vintages|tables/[a-z_]+)$", route)) {
    stop("Use the numeric IPv4 loopback GDP API and a fixed route")
  }
  port <- as.integer(sub("^http://127[.]0[.]0[.]1:([0-9]+)/?$", "\\1", base_url))
  if (is.na(port) || port < 1L || port > 65535L) stop("Invalid port")
  query <- if (length(parameters)) {
    paste0("?", paste(vapply(names(parameters), function(key) {
      paste0(curl::curl_escape(key), "=", curl::curl_escape(as.character(parameters[[key]])))
    }, character(1)), collapse = "&"))
  } else ""
  url <- paste0(sub("/$", "", base_url), "/v1/gdp-resilience", route, query)
  handle <- curl::new_handle(followlocation = FALSE, proxy = "", timeout = 90L,
                             connecttimeout = 10L, accept_encoding = "identity")
  chunks <- list()
  bytes <- 0L
  response <- curl::curl_fetch_stream(url, function(chunk) {
    bytes <<- bytes + length(chunk)
    if (bytes > 2L * 1024L * 1024L) stop("GDP response exceeds byte budget")
    chunks[[length(chunks) + 1L]] <<- chunk
    invisible(NULL)
  }, handle = handle)
  if (response$status_code != 200L) stop("GDP API request rejected")
  jsonlite::fromJSON(rawToChar(do.call(c, chunks)), simplifyVector = FALSE)
}

gdp_hash <- function(value) {
  is.character(value) && length(value) == 1L && !is.na(value) &&
    grepl("^[0-9a-f]{64}$", value)
}

gdp_validate_vintage <- function(value) {
  if (!identical(as.integer(value$model_version), 1L) ||
      !gdp_hash(value$vintage_sha256) || !gdp_hash(value$schema_sha256) ||
      !gdp_hash(value$gold_receipt_sha256) ||
      !is.character(value$target_id) ||
      !grepl("^(local|neon-dev)-[a-z0-9][a-z0-9-]{0,62}$", value$target_id) ||
      !setequal(names(value$tables), names(gdp_counts))) stop("Invalid GDP publication")
  for (name in names(gdp_counts)) {
    entry <- value$tables[[name]]
    if (!identical(as.integer(entry$rows), gdp_counts[[name]]) ||
        !gdp_hash(entry$parquet_sha256) || !gdp_hash(entry$content_sha256)) {
      stop("Unexpected GDP table identity")
    }
  }
  value
}

gdp_discover <- function(base_url = "http://127.0.0.1:8001") {
  lapply(gdp_get(base_url, "/vintages")$vintages, gdp_validate_vintage)
}

gdp_read_page <- function(base_url, vintage, table, filters = list(),
                          limit = 100L, offset = 0L) {
  vintage <- gdp_validate_vintage(vintage)
  if (!(table %in% names(gdp_counts)) || length(limit) != 1L ||
      is.na(limit) || limit != as.integer(limit) || limit < 1L || limit > 100L ||
      length(offset) != 1L || is.na(offset) || offset != as.integer(offset) ||
      offset < 0L || offset > 100000L) stop("Invalid page selection")
  allowed <- c("country_iso3", "geo", "level", "sector", "start_year", "end_year")
  if (length(filters) && (is.null(names(filters)) || anyDuplicated(names(filters)) ||
      !all(names(filters) %in% allowed))) stop("Invalid filters")
  page <- gdp_get(base_url, paste0("/tables/", table), c(
    list(vintage_sha256 = vintage$vintage_sha256, limit = limit, offset = offset), filters))
  if (!identical(gdp_validate_vintage(page$vintage), vintage) ||
      !identical(page$table, table) || page$limit != limit || page$offset != offset ||
      page$total < 0L || page$total > gdp_counts[[table]] ||
      length(page$rows) != min(limit, max(0L, page$total - offset))) {
    stop("Response differs from selected publication/page")
  }
  for (row in page$rows) {
    if (!identical(row$vintage_sha256, vintage$vintage_sha256)) stop("Row vintage differs")
    for (key in intersect(names(filters), c("country_iso3", "geo", "level", "sector"))) {
      if (!identical(row[[key]], filters[[key]])) stop("Row filter differs")
    }
    if (!is.null(filters$start_year) && row$year < filters$start_year) stop("Year differs")
    if (!is.null(filters$end_year) && row$year > filters$end_year) stop("Year differs")
  }
  # Keep original scalar/null JSON values; callers may convert explicitly to a data frame.
  page
}

gdp_main <- function() {
  args <- commandArgs(trailingOnly = TRUE)
  if (!(length(args) %in% c(1L, 4L, 6L))) {
    stop("Usage: Rscript gdp_reader.R BASE_URL [TARGET VINTAGE TABLE [LIMIT OFFSET]]")
  }
  vintages <- gdp_discover(args[[1]])
  if (length(args) == 1L) {
    cat(jsonlite::toJSON(vintages, auto_unbox = TRUE, null = "null", digits = NA), "\n")
    return(invisible(NULL))
  }
  selected <- Filter(function(v) {
    identical(v$target_id, args[[2]]) && identical(v$vintage_sha256, args[[3]])
  }, vintages)
  if (length(selected) != 1L) stop("Select one exact accepted vintage")
  limit <- if (length(args) == 6L) as.integer(args[[5]]) else 100L
  offset <- if (length(args) == 6L) as.integer(args[[6]]) else 0L
  page <- gdp_read_page(args[[1]], selected[[1]], args[[4]], limit = limit, offset = offset)
  cat(jsonlite::toJSON(page, auto_unbox = TRUE, null = "null", digits = NA), "\n")
  invisible(NULL)
}

if (sys.nframe() == 0L) {
  tryCatch(gdp_main(), error = function(e) {
    message("GDP reader failed: check the API and explicit accepted vintage.")
    quit(status = 1L)
  })
}
