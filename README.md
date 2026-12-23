# The som registry

Which versions each package of [som](https://github.com/Somfic/som) has. A program names one in its
`@package.som`, by its name and the version it needs:

```
Package {
    name: "game"
    uses: [package("wgpu", "0.1")]
}
```

It gets the lowest version that will do for everything in the program that uses the package, and its
`@package.lock` says which. `som package update` moves it to the newest that breaks nothing.

## The files

`packages/<name>` is a package: its repository, and then a line for each version, oldest first, with the
commit it is. What a version uses, packages and C libraries, is in its own `@package.som`.

```
repository github.com/som-language/sdl
0.1.0 eff4d4e12b61f9e547f2b1b453be5893d6bd1e1d
0.1.1 6cb17b952ff7b84cefbcf7fad7263680c8498a4f
```

Versions are only ever added, and only by the registry. `changes/<name>/<version>.md` is what changed in each.

## Versions

A package doesn't say what version it is: it has no number to raise and no tags to make. Each commit on its `main` that passes its CI and changes its code becomes a version here, whose number
is worked out from what changed in what it lets others use (`som api`):

| What changed | 0.x | From 1.0 on |
|---|---|---|
| Something was changed or taken away | 0.3.1 → 0.4.0 | 1.3.1 → 2.0.0 |
| Something was added | 0.3.1 → 0.3.2 | 1.3.1 → 1.4.0 |
| Only how it does it | 0.3.1 → 0.3.2 | 1.3.1 → 1.3.2 |

The version is the registry's; a release on GitHub is only for people to read. The shared CI makes one for each version
the registry has of its package.

So a program that asks for `0.3` can always be given a later 0.3.x. A change that isn't ready for that goes on
another branch, which a program can use by `git("github.com/owner/repo", "branch")`.

## Adding a package

Open a pull request with a file for it, without versions. The name is the first's to ask for it, and the one
its `@package.som` gives. Its CI is a workflow called `ci.yaml` that runs on `main`; som-language's own share
[one](https://github.com/som-language/.github).
