# Demo replay sources

- `indoor-work.mp4` and `outdoor-wide.mp4` are shortened, re-encoded excerpts of the MEVA heavy-carry exemplars 029 and 028. Credit Kitware and IARPA under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [MEVA dataset and citation](https://mevadata.org/resources/README-meva-kf1-data.html)
- `outdoor-close.mp4` is resized and re-encoded from the outdoor construction sequence by Akum20 with sound removed. [Wikimedia Commons, CC0](https://commons.wikimedia.org/wiki/File:Men_at_work_in_building_site.webm)
- `indoor-front.mp4` and `indoor-overhead.mp4` use the cropped RGB views of UR Fall sequence 01. Credit Bogdan Kwolek and Michał Kępski, *Human fall detection on embedded platform using depth maps and wireless accelerometer*, Computer Methods and Programs in Biomedicine 117(3), 2014, pp. 489–501. Academic reuse and adaptations are under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). [UR Fall dataset and synchronization notes](https://fenix.ur.edu.pl/mkepski/ds/uf.html)

`tracks.json` contains model-generated demo observations for the bundled clips. The recorded UR Fall sequence establishes the identity link between its two roughly synchronized views. Hand-checked reference boxes fill intervals when that view's model track drops out and carry no workload score. The outdoor views are separate recordings. Each has its own camera-local IDs.

Regenerate the observations from the repository root with the model files extracted from `work_intensity.zip`.

```sh
PYTHONPATH=apps/api/src:apps/worker uv run --extra work-intensity python \
  apps/worker/export_demo_tracks.py --assets assets/demo-replay --models /path/to/extracted/models
```
