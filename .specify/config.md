# Specify Configuration Notes

## Specs Directory Location

**Updated**: 2024-09-16

The specs directory has been moved to be local to the ffball2025 project:

- **Old Location**: `/Users/reedbarric/dev/specs`
- **New Location**: `/Users/reedbarric/dev/ffball2025/spec/specs`

## Changes Made

1. **Script Updates**: Updated `.specify/scripts/bash/create-new-feature.sh` to use the local project path:
   - Changed `SPECS_DIR="$REPO_ROOT/specs"` to `SPECS_DIR="$REPO_ROOT/spec/specs"`
   - Updated template path to use `.specify/templates/spec-template.md`

2. **Directory Structure**: All future specify commands will now create specs within the ffball2025 project structure

## Current Spec Files

- `001-fantasy-football-league/spec.md` - Fantasy football league system
- `002-fantasy-football-projection/spec.md` - Projection system
- `003-let-s-create/spec.md` - NFL Data Ingestion System

## Usage

All future `/specify` commands will automatically create new specs in `/Users/reedbarric/dev/ffball2025/spec/specs/` keeping everything organized within the project.