#!/usr/bin/env bash

real_git=/usr/bin/git

if [[ ${EVAN_GIT_REQUIRE_WORKTREE:-} != 1 ]]; then
	exec "$real_git" "$@"
fi

original_args=("$@")

while (($#)); do
	case "$1" in
	-C | -c | --config-env | --git-dir | --work-tree | --namespace)
		(($# >= 2)) || break
		shift 2
		;;
	--config-env=* | --git-dir=* | --work-tree=* | --namespace=* | --super-prefix=* | --attr-source=* | --exec-path=* | \
		-p | --paginate | -P | --no-pager | --no-replace-objects | --no-lazy-fetch | --no-optional-locks | --no-advice | \
		--bare | --literal-pathspecs | --glob-pathspecs | --noglob-pathspecs | --icase-pathspecs)
		shift
		;;
	*)
		break
		;;
	esac
done

# The shared Git config defines co as checkout.
case "${1:-}" in
checkout | co | switch) ;;
*) exec "$real_git" "${original_args[@]}" ;;
esac

if [[ ${2:-} == -h || ${2:-} == --help || ($1 != switch && ${2:-} == -- && $# -ge 3) ]]; then
	exec "$real_git" "${original_args[@]}"
fi

is_protected_checkout() {
	local root git_dir common_dir
	root=$("$real_git" "$@" rev-parse --show-toplevel 2>/dev/null) || return 1
	[[ $root == "$EVANS_WORKSPACE/"* || $root == "$HOME/.local/etc" ]] || return 1

	git_dir=$("$real_git" "$@" rev-parse --absolute-git-dir) || return 1
	common_dir=$("$real_git" "$@" rev-parse --path-format=absolute --git-common-dir) || return 1
	[[ $git_dir -ef $common_dir ]]
}

global_arg_count=$((${#original_args[@]} - $#))

if is_protected_checkout "${original_args[@]:0:global_arg_count}"; then
	cat >&2 <<'EOF'
git: Use a linked worktree for branch changes in this checkout.
For a new feature, fetch origin and run
  git worktree add --no-track -b <branch> <path> origin/main
Use the repository's remote default if it differs. For files, use git restore.
EOF
	exit 1
fi

exec "$real_git" "${original_args[@]}"
