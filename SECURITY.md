# Security Policy

`tidymedia` is a local command-line tool maintained by one person in their spare time. It reads the
tags of photos and videos with exiftool, renames and moves the files, and deletes copies. This
document explains how to report a security problem and what I can promise in return. It also shows
where bugs in this tool end and the choices you make when you run it begin.

This is a solo, unpaid, hobby project under the MIT license. There is no company, no security team,
no service-level agreement, and no bug bounty. I will still take security reports seriously and do
my best to fix real problems quickly.

## Supported Versions

`tidymedia` is pre-1.0 software and follows Semantic Versioning. Security fixes ship for the latest
released line only. Upgrading is how you get the fix.

## Reporting a Vulnerability

Report privately through GitHub's
[security advisories](https://github.com/jbsilva/tidymedia/security/advisories/new). Please do not
open a public issue for a vulnerability.

Tell me what you did, what happened, and what you expected. A reproduction is worth more than a
scanner finding. I will confirm receipt within a week and tell you what I intend to do about it.

## What is in scope

This tool moves and deletes files on the machine that runs it. In scope:

- A tag or a file name that makes it write, move or delete a file outside the folder it was given.
- A file name that exiftool reads as an option.
- A file that is overwritten, or deleted when no copy of it stays.
- Anything in this package that executes a string as a shell command.

A photo that lands under the wrong name is a bug, not a vulnerability. Please open an issue for it.

## What is not in scope

- **exiftool itself.** This tool runs the `exiftool` it finds on `PATH`. Keep it up to date, because
  it parses files that you did not make. Report a problem in it to its author.
- **A date folder that you made a link.** The run follows it, by design, and files go where it
  leads.
- **Another program that changes the folder during a run.** The plan is made before the first file
  moves.
