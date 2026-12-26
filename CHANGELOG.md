# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-26

The first release.

### Added

- The `tidymedia` command: it names each photo and video for its date and files it under `YYYY/MM`,
  with `--keep-names`, `--in-place`, `--dry-run` and `--delete-lrf`.
- A Live Photo's video, the JPEG of a RAW, an edited photo, its `.AAE` files, an `.xmp` file, and a
  clip's `.CPF`, `.SRT` and `.LRF` move with their photo and take its name.
- Only photos, videos and their sidecar files move. Any other file stays as it is.
- An iPhone import is split into camera photos, `screenshots/`, `camera-copies/` and `others/`.
- A copy of a file that is already sorted is deleted. Its image data decides.

[0.1.0]: https://github.com/jbsilva/tidymedia/releases/tag/v0.1.0
[unreleased]: https://github.com/jbsilva/tidymedia/compare/v0.1.0...HEAD
