---
name: devops-sdd-setup
description: >-
  Overlay the SDD template from etoro-sdd-template-api onto the scaffolded
  repo. Runs team selection and service rename. Preserves scaffold DevOps
  artifacts (.github/, charts/). Used during sdd_setup_in_progress stage.
---

# DevOps SDD Setup Stage

Overlay the spec-driven development template onto the scaffolded AKS repo.

## Prerequisites

The scaffold stage must have completed and stored `clonePath`, `team`, `pascalName`, and `dllName` in workflow context.

## Steps

### 1. Overlay SDD Template

Replace the scaffold's basic .NET source with the SDD template's richer structure, preserving DevOps artifacts:

```bash
SDD_TEMPLATE=~/etoro-sdd-template-api
TARGET={clonePath}

# Back up scaffold DevOps artifacts
cp -r "$TARGET/.github" "/tmp/.github-backup-$$"
cp -r "$TARGET/charts" "/tmp/charts-backup-$$"

# Remove scaffold source (keep .git/)
find "$TARGET" -maxdepth 1 \
  ! -name '.git' ! -name '.github' ! -name 'charts' ! -name '.' \
  -exec rm -rf {} + 2>/dev/null || true

# Copy SDD template
rsync -a --exclude='.git' "$SDD_TEMPLATE/" "$TARGET/"

# Restore scaffold DevOps artifacts
rm -rf "$TARGET/.github" "$TARGET/charts"
cp -r "/tmp/.github-backup-$$" "$TARGET/.github"
cp -r "/tmp/charts-backup-$$" "$TARGET/charts"
rm -rf "/tmp/.github-backup-$$" "/tmp/charts-backup-$$"
```

### 2. Run Team Selection

```bash
cd {clonePath}
make select-team TEAM={team}
```

Verify: `teams/` directory must be removed after selection.

### 3. Run Service Rename

```bash
cd {clonePath}
make rename-service NAME={pascalName}
```

Verify no placeholders remain:

```bash
rg "eToro.Infra.Template.Backend" {clonePath} --type cs --type xml -l 2>/dev/null
rg "eToro.Infra.Template.Backend" {clonePath} -g "*.sln" -l 2>/dev/null
```

### 4. Verify .github/config.yaml Paths

```bash
cd {clonePath}
cat .github/config.yaml | grep -E "app_path|dockerfile_entry_point|unittests_path"
```

Expected:
```yaml
app_path: {pascalName}.Api/{pascalName}.Api.csproj
dockerfile_entry_point: {dllName}
unittests_path: {pascalName}.Tests.Component/
```

### 5. Build Verification

```bash
cd {clonePath}
dotnet restore
dotnet build
```

### 6. Commit

```bash
cd {clonePath}
git add -A
git commit -m "feat: overlay SDD template with {team} team configuration"
```

## Output

Return confirmation with the `clonePath` and build status.
