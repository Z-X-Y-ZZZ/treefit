# Contributing

Use synthetic Git objects for path cases. A tested name may not be
representable in your working tree, so prefer constructing a bare tree
with `git mktree -z`. Do not attach private repository trees in issues.

Run `python -m pip install -e .` and
`python -m unittest discover -s tests -v`. Updates to the portability
policy should explain which platforms are affected and add a regression
case. The checker should not modify the repository or require a network.
