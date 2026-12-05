# NodeJS port of UserPromptSubmit Hook for Claude Code

Node.js ESM port of original Python UserPromptSubmit Hook for Claude Code. Requires "type: module" in package.json file. All setup and functionality the same.

## Added Features

Added -r / -research flag to instruct Claude Code to conduct online research to solve a given problem.
Made hh (without quotes) work the same as "-hh" command to avoid CLI errors.  
Added detection of hook flags at the beginning of the command as well as at the end of the command (personal preference).
