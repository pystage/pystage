# Third-party notices

pyStage itself is released under the MIT licence (see `LICENSE`). It bundles
the following third-party fonts, which keep their own licences.

## Scratch fonts (`src/pystage/fonts/scratch/`)

The text fonts of Scratch 3, used to draw text in SVG costumes, taken from
https://github.com/scratchfoundation/scratch-render-fonts. Apart from Grand9K Pixel, all are licensed
under the SIL Open Font License, Version 1.1; the full licence texts are in
`src/pystage/fonts/scratch/licenses/`, details in
`src/pystage/fonts/scratch/README.md`.

* Noto Sans Medium - Copyright 2015 Google Inc. All Rights Reserved. (OFL 1.1)
* Source Serif Pro Regular - Copyright 2014, 2015, 2016 Adobe Systems Incorporated (http://www.adobe.com/), with Reserved Font Name 'Source'. (OFL 1.1)
* Handlee Regular - Copyright (c) 2011, Admix Designs (http://www.admixdesigns.com/) with Reserved Font Name Handlee. (OFL 1.1)
* Knewave - Copyright (c) 2011 by Tyler Finck. (OFL 1.1)
* Griffy Regular - Copyright (c) 2012 by Font Diner, Inc DBA Neapolitan (diner@fontdiner.com) with Reserved Font Name "Griffy". (OFL 1.1)
* Grand9K Pixel - "Grand9K Pixel" by Jayvee D. Enaguas (Grand Chaos Productions), (c) 2009-2013 Grand Chaos Productions. **Licensed under the Creative Commons Attribution-ShareAlike 3.0 Unported License** (https://creativecommons.org/licenses/by-sa/3.0/), not the OFL; the file is included unmodified, legal code in `src/pystage/fonts/scratch/licenses/CC-BY-SA-3.0-Grand9KPixel.txt`. This licence applies to the font file only, not to pyStage's code (MIT).

## Roboto (`src/pystage/fonts/roboto-*.ttf`)

Copyright 2011 Google Inc. All Rights Reserved., licensed under the Apache License, Version 2.0
(http://www.apache.org/licenses/LICENSE-2.0); the licence text is in `src/pystage/fonts/LICENSE-Roboto.txt`. Used as fallback font.

## scratchblocks (`docs/source/_static/scratchblocks/`)

scratchblocks 3.7.1, Copyright 2013-2026 Tim Radvan, MIT licence (https://scratchblocks.github.io/), used in the
documentation to render Scratch blocks in the browser. `scratchblocks.min.js` is the unmodified build from the npm
package; `translations-de.js` wraps the package's German locale (`locales/de.json`) in a `loadLanguages` call. The
licence text is in `docs/source/_static/scratchblocks/LICENSE`. Not part of the pystage package.

## Scratch's translations (`src/pystage/l10n/data/scratch/`)

The block texts, menu entries and default input texts of the Scratch editor in several languages, taken from
https://github.com/scratchfoundation/scratch-l10n (`editor/blocks`, `editor/extensions`, `editor/interface`) at the commit
`5f3433176a5bfcd9cdbbe4ed0433eca86f1d3cf5` (2024-11-24), the last commit under the BSD-3-Clause licence (the repository
was relicensed under AGPL-3.0-only the next day; later commits are not used). Used to generate the `Scratch block:` lines of
the help texts. The licence of that commit (`LICENSE`):

```
Copyright (c) 2016, Massachusetts Institute of Technology
All rights reserved.

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```
