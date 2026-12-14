# da4ml support modules

These Verilog modules are copied unchanged from da4ml 0.6.0
(https://github.com/calad0i/da4ml), which the generated scorer instantiates.
They are da4ml's source and stay under its licence, the GNU Lesser General
Public License version 3 (LICENSE in this directory), which is a set of
additional permissions on the GNU General Public License version 3 (COPYING in
this directory). They are not under ratekeeper's Apache-2.0.

They are committed, not fetched at build time, so that CI and a fresh clone can
lint, simulate and synthesize the scorer without the dataset or the Python
toolchain (docs/adr/0011). To use a modified da4ml, install it and run
`make rtl-export`, which rewrites this directory.
