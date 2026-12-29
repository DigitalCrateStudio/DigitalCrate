# Third-party notices

Digital Crate includes code adapted from the projects below. Each notice names the source, its license and the
functions in this repository that use it.

## The stateless draw

- Source: `uzu/strudel` at commit `b9fb484`, `packages/pattern/signal.mjs` lines 247–275 (`_murmurHashFinalizer`,
  `_decorrelate`, `randAt`), and its seeded shuffle (`randrun`).
- Copyright: the project's contributors.
- License: GNU Affero General Public License, version 3 or later (the same license as this project).
- Used in: `digitalcrate/static/slicetune.js` (the draw behind every pass, and the shuffle in `vary`) and its Python
  twin `digitalcrate/mix/slicetune.py` (`skip_draw`, `skip_vary`).

## Vary's keep-or-change rule

- Source: `pichenettes/eurorack` at commit `f4cfa76`, `marbles/random/random_sequence.h` lines 160–205, adapted.
- Copyright 2015 Emilie Gillet.
- License: MIT.
- Used in: `digitalcrate/static/slicetune.js` (`vary`) and `digitalcrate/mix/slicetune.py` (`skip_vary`).

```
Copyright 2015 Emilie Gillet.

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

## Signalsmith Stretch

- Source: `digitalcrate/mix/signalsmith/signalsmith-stretch.h` and the headers in `digitalcrate/mix/signalsmith/dsp/`, from
  [Signalsmith Audio](https://signalsmith-audio.co.uk/code/stretch/).
- Copyright (c) 2022 Geraint Luff / Signalsmith Audio Ltd.
- License: MIT, in full in `digitalcrate/mix/signalsmith/LICENSE.txt`.
- Used in: `digitalcrate/mix/ssmap.py`.

## Models fetched by the installer or the app

None of these are in this repository. Each keeps its own license, which this project's license does not change. The full list is in
[`models/README.md`](models/README.md).

- **madmom's trained models** (chords, and a second opinion on beat 1), inside the `madmom` package the installer builds from
  [CPJKU/madmom](https://github.com/CPJKU/madmom). Its code is under a BSD license, copyright (c) 2012-2014 Department of Computational
  Perception, Johannes Kepler University, Linz, and OFAI, Vienna. Its model files are under
  [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/): **not for commercial use**. For that, madmom's license
  names Gerhard Widmer as the contact.
- **Discogs-EffNet** (the styles heard in a song), `discogs-effnet-bsdynamic-1.onnx` from [essentia.upf.edu](https://essentia.upf.edu/models/),
  copyright Universitat Pompeu Fabra 2019-2021. **Not for commercial use** without a license from the university. The license file there
  links to CC BY-NC-SA 4.0, but calls it "Attribution-NonCommercial-NoDerivatives".
- **MelBand RoFormer Karaoke** (the lead voice alone), `mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt`, by aufr33 and viperx,
  fetched by [audio-separator](https://github.com/nomadkaraoke/python-audio-separator) from UVR's model repository. We found no license
  stated for it.
- **UVR-DeEcho-DeReverb** (reverb and echo off a voice), `UVR-DeEcho-DeReverb.pth`, by FoxJoy, fetched the same way. We found no license
  stated for it. [Ultimate Vocal Remover](https://github.com/Anjok07/ultimatevocalremovergui) says that each model keeps the license its author
  set and asks for credit: this is it.
