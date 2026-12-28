# Coding rules

Adapted from [ponytail](https://github.com/DietrichGebert/ponytail) (MIT). Write the smallest change that
fully works. Stop at the first step that does the job:

1. Is it needed at all? Do not add features or options nobody asked for.
2. Is it already in this codebase? Reuse it.
3. Does the standard library or the platform do it?
4. Does an installed dependency do it? Do not add one for a few lines.
5. Is there a clear one-line form?
6. Otherwise, write the minimum code that works.

Never cut: validation of outside input, handling that prevents data loss, security, accessibility, or
anything that was asked for. New non-trivial logic gets a test.

Before pushing, run `scripts/check.ps1`.
