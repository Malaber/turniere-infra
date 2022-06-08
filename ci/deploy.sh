#!/bin/bash
# verify supported project
projects=("turniere-frontend" "turniere-backend")
if [[ ! "${projects[*]}" =~ $SOURCE_PROJECT ]]; then
  echo "unsupport project $SOURCE_PROJECT"
  exit 1
fi

project_suffix="$(echo "$SOURCE_PROJECT" | cut -d- -f2)"

# update values
values_path="applications/values.yaml"
values_tmp=$(mktemp)

filter=".turniere[\"${project_suffix}\"][\"tag\"] = \"${IMAGE_COMMIT_SHA}\""
yq -y "$filter" "$values_path" > "$values_tmp"
mv "$values_tmp" "$values_path"

git diff -- "$values_path"

# setup git config
git remote set-url origin "git@gitlab.com:$CI_PROJECT_PATH.git"
git config user.email "${GIT_COMMIT_EMAIL}"
git config user.name "${GIT_COMMIT_NAME}"

# commit
git commit -m "CI version update $SOURCE_PROJECT" -- applications/values.yaml

# push
export GIT_SSH_COMMAND="ssh -o UserKnownHostsFile=/dev/null -o StrictHostKeyChecking=no -o IdentityFile=$GIT_SSH_PRIVKEY"
git push -o ci.skip origin HEAD:master
