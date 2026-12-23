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

`packages/<name>` is a package: its repository, then a line for each version, oldest first, with the
commit it is.

```
repository github.com/som-language/wgpu
0.1.0 2b920d09e7db391feda49ce02a05076d5d80f79c
```

Lines are only ever added. A version is its commit, not its tag, which could be moved.

## Adding a package

Open a pull request with a file for it that has only the `repository` line. The name is the first's to
ask for it, and the one its `@package.som` gives. Its releases are found by their tags, when
one is made or within a quarter of an hour: the ones made by som's release action, `Somfic/som/action`, which works out the version from what
changed in the package's API.
